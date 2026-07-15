# -*- coding: utf-8 -*-
"""
Espejo en Python del proceso ETL de Pentaho (mismas reglas que t1/t2/t3 + job).
Permite ejecutar y validar el pipeline completo sin Spoon, p. ej. en CI u otra
máquina. Requiere el contenedor de PostgreSQL levantado (docker compose up -d).

Uso:  python scripts/etl_python.py
"""
import re
from pathlib import Path

import pandas as pd
import psycopg2

ROOT = Path(__file__).resolve().parents[1]
DSN = "host=localhost port=5433 dbname=unsa_dw user=etl password=etl2026"


def normalizar_titulo(t: str) -> str:
    return re.sub(r"\s+", " ", (t or "")).strip().upper()


def limpiar(s):
    if pd.isna(s):
        return None
    return re.sub(r"\s+", " ", str(s)).strip() or None


def t1_proyectos_csv() -> pd.DataFrame:
    df = pd.read_csv(ROOT / "data/fuentes/f1_proyectos_vri.csv",
                     sep=";", encoding="utf-8-sig", dtype=str)
    df.columns = ["anio", "titulo", "investigadores"]
    df["anio"] = pd.to_numeric(df["anio"], errors="coerce")
    df["titulo"] = df["titulo"].map(limpiar)
    df = df.dropna(subset=["anio", "titulo"])                      # tratamiento de nulos
    df["anio"] = df["anio"].astype(int)
    df["titulo_norm"] = df["titulo"].map(normalizar_titulo)        # estandarización
    inv = df["investigadores"].map(limpiar)
    df["investigadores"] = inv
    df["investigador_principal"] = inv.map(lambda v: v.split(";")[0].strip() if v else None)
    df["num_investigadores"] = inv.map(lambda v: len(v.split(";")) if v else 0)
    df = df.drop_duplicates(subset=["anio", "titulo_norm"])        # deduplicación
    return df[["anio", "titulo", "titulo_norm", "investigadores",
               "investigador_principal", "num_investigadores"]]


def t2_esquemas_excel() -> pd.DataFrame:
    df = pd.read_excel(ROOT / "data/fuentes/f2_esquemas_financieros.xlsx",
                       sheet_name="proyectos_esquema", dtype=str)
    df["anio"] = pd.to_numeric(df["anio"], errors="coerce")
    df["id_esquema"] = pd.to_numeric(df["id_esquema"], errors="coerce")
    df["titulo_norm"] = df["titulo"].map(normalizar_titulo)
    df["esquema"] = df["esquema_financiero"].map(limpiar)
    df = df.dropna(subset=["anio", "id_esquema"])
    df = df[df["titulo_norm"] != ""]
    df["anio"] = df["anio"].astype(int)
    df["id_esquema"] = df["id_esquema"].astype(int)
    df = df.drop_duplicates(subset=["anio", "titulo_norm", "id_esquema"])
    return df[["anio", "titulo_norm", "id_esquema", "esquema"]]


def t3_estados(cur) -> pd.DataFrame:
    cur.execute("SELECT anio, titulo, estado FROM origen.proyecto_estado")
    df = pd.DataFrame(cur.fetchall(), columns=["anio", "titulo", "estado"])
    df["anio"] = pd.to_numeric(df["anio"], errors="coerce")
    df["titulo_norm"] = df["titulo"].map(normalizar_titulo)
    df["estado"] = df["estado"].map(limpiar)
    df = df.dropna(subset=["anio"])
    df = df[df["titulo_norm"] != ""]
    df["anio"] = df["anio"].astype(int)
    df = df.drop_duplicates(subset=["anio", "titulo_norm", "estado"])
    return df[["anio", "titulo_norm", "estado"]]


def t3_facultades(cur) -> pd.DataFrame:
    cur.execute("""SELECT cod_facultad, TRIM(facultad), TRIM(esquema),
                          CAST(total AS INTEGER)
                   FROM origen.facultad_esquema
                   WHERE total ~ '^[0-9]+$'
                     AND esquema IS NOT NULL AND TRIM(esquema) <> ''""")
    return pd.DataFrame(cur.fetchall(),
                        columns=["cod_facultad", "facultad", "esquema", "total"])


def cargar(cur, tabla: str, df: pd.DataFrame) -> None:
    cur.execute(f"TRUNCATE {tabla}")
    cols = ",".join(df.columns)
    ph = ",".join(["%s"] * len(df.columns))
    filas = [tuple(None if pd.isna(v) else v for v in fila)
             for fila in df.itertuples(index=False)]
    cur.executemany(f"INSERT INTO {tabla} ({cols}) VALUES ({ph})", filas)
    print(f"  {tabla}: {len(filas)} filas")


def main() -> None:
    with psycopg2.connect(DSN) as con:
        cur = con.cursor()
        print("== EXTRACCIÓN + LIMPIEZA -> STAGING ==")
        cargar(cur, "staging.stg_proyecto", t1_proyectos_csv())
        cargar(cur, "staging.stg_proyecto_esquema", t2_esquemas_excel())
        cargar(cur, "staging.stg_proyecto_estado", t3_estados(cur))
        cargar(cur, "staging.stg_facultad_esquema", t3_facultades(cur))
        con.commit()

        print("== INTEGRACIÓN + CARGA DEL DW (sql/etl/04_carga_dw.sql) ==")
        cur.execute((ROOT / "sql/etl/04_carga_dw.sql").read_text(encoding="utf-8"))
        con.commit()
        for tabla in ["dw.dim_tiempo", "dw.dim_esquema", "dw.dim_estado",
                      "dw.dim_facultad", "dw.fact_proyecto", "dw.fact_facultad_esquema"]:
            cur.execute(f"SELECT COUNT(*) FROM {tabla}")
            print(f"  {tabla}: {cur.fetchone()[0]} filas")

        print("== VALIDACIONES (sql/etl/05_validaciones.sql) ==")
        sql = (ROOT / "sql/etl/05_validaciones.sql").read_text(encoding="utf-8")
        sql = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
        for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
            cur.execute(stmt)
            for fila in cur.fetchall():
                print("  " + " | ".join(str(v) for v in fila))


if __name__ == "__main__":
    main()
