# -*- coding: utf-8 -*-
"""
Construye las 3 fuentes heterogéneas del caso a partir del snapshot data/raw/:

  F1  data/fuentes/f1_proyectos_vri.csv          (archivo CSV plano)
  F2  data/fuentes/f2_esquemas_financieros.xlsx  (libro Excel)
  F3  sql/init/01_origen_seed.sql                (BD PostgreSQL "origen":
      tablas proyecto_estado y facultad_esquema, cargadas al iniciar Docker)

Los datos se mantienen tal como los publica el portal (con sus problemas de
calidad reales); la limpieza es responsabilidad del ETL en Pentaho.

Uso:  python scripts/preparar_fuentes.py
"""
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
FUENTES = ROOT / "data" / "fuentes"
SQL = ROOT / "sql" / "init"


def leer_export(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=";", encoding="utf-8-sig", dtype=str)
    df.columns = ["anio", "titulo", "investigadores"]
    return df


def fuente1() -> None:
    FUENTES.mkdir(parents=True, exist_ok=True)
    shutil.copy(RAW / "proyectos_global.csv", FUENTES / "f1_proyectos_vri.csv")
    n = sum(1 for _ in open(FUENTES / "f1_proyectos_vri.csv", encoding="utf-8-sig")) - 1
    print(f"F1: f1_proyectos_vri.csv ({n} filas)")


def fuente2() -> None:
    catalogo = pd.read_csv(RAW / "catalogo_esquemas.csv", sep=";", encoding="utf-8-sig")
    partes = []
    for _, fila in catalogo.iterrows():
        f = RAW / "esquemas" / f"esquema_{fila.id_esquema}.csv"
        df = leer_export(f)
        df["id_esquema"] = fila.id_esquema
        df["esquema_financiero"] = fila.esquema
        partes.append(df)
    todo = pd.concat(partes, ignore_index=True)
    with pd.ExcelWriter(FUENTES / "f2_esquemas_financieros.xlsx", engine="openpyxl") as xw:
        todo.to_excel(xw, sheet_name="proyectos_esquema", index=False)
        catalogo.to_excel(xw, sheet_name="catalogo", index=False)
    print(f"F2: f2_esquemas_financieros.xlsx ({len(todo)} filas, 19 esquemas)")


def _sql_str(v) -> str:
    if pd.isna(v):
        return "NULL"
    return "'" + str(v).replace("'", "''") + "'"


def fuente3() -> None:
    SQL.mkdir(parents=True, exist_ok=True)
    # --- proyecto_estado: 8 archivos válidos; el filtro "Enviado para revisión"
    #     del portal no funciona (devuelve todo), esos 6 proyectos quedan sin
    #     estado en la fuente -> problema de calidad real a tratar en el ETL.
    estados = {
        "estado_anulado.csv": "Anulado",
        "estado_cancelado.csv": "Cancelado",
        "estado_cerrado.csv": "Cerrado",
        "estado_en_ejecucion.csv": "En ejecución",
        "estado_en_proceso_de_cierre.csv": "En proceso de cierre",
        "estado_i.csv": "I",
        "estado_observado.csv": "Observado",
        "estado_registrado.csv": "Registrado",
    }
    filas_estado = []
    for archivo, estado in estados.items():
        df = leer_export(RAW / "estados" / archivo)
        df["estado"] = estado
        filas_estado.append(df)
    pe = pd.concat(filas_estado, ignore_index=True)

    # --- facultad_esquema (agregado real por facultad)
    catalogo_fac = pd.read_csv(RAW / "catalogo_facultades.csv", sep=";", encoding="utf-8-sig")
    filas_fac = []
    for _, fila in catalogo_fac.iterrows():
        df = pd.read_csv(RAW / "facultades" / f"facultad_{fila.codigo}.csv",
                         sep=";", encoding="utf-8-sig", dtype=str)
        df.columns = ["esquema", "total"]
        df["cod_facultad"] = fila.codigo
        df["facultad"] = fila.facultad
        filas_fac.append(df)
    fe = pd.concat(filas_fac, ignore_index=True)

    out = SQL / "01_origen_seed.sql"
    with open(out, "w", encoding="utf-8") as f:
        f.write("-- BD ORIGEN (simula el sistema transaccional del VRI)\n")
        f.write("-- Generado por scripts/preparar_fuentes.py a partir de data/raw/\n")
        f.write("CREATE SCHEMA IF NOT EXISTS origen;\n\n")
        f.write("DROP TABLE IF EXISTS origen.proyecto_estado;\n")
        f.write("CREATE TABLE origen.proyecto_estado (\n"
                "  anio VARCHAR(10), titulo TEXT, investigadores TEXT, estado VARCHAR(50));\n")
        f.write("INSERT INTO origen.proyecto_estado (anio,titulo,investigadores,estado) VALUES\n")
        vals = [f"({_sql_str(r.anio)},{_sql_str(r.titulo)},{_sql_str(r.investigadores)},{_sql_str(r.estado)})"
                for r in pe.itertuples()]
        f.write(",\n".join(vals) + ";\n\n")

        f.write("DROP TABLE IF EXISTS origen.facultad_esquema;\n")
        f.write("CREATE TABLE origen.facultad_esquema (\n"
                "  cod_facultad VARCHAR(5), facultad TEXT, esquema TEXT, total VARCHAR(10));\n")
        f.write("INSERT INTO origen.facultad_esquema (cod_facultad,facultad,esquema,total) VALUES\n")
        vals = [f"({_sql_str(r.cod_facultad)},{_sql_str(r.facultad)},{_sql_str(r.esquema)},{_sql_str(r.total)})"
                for r in fe.itertuples()]
        f.write(",\n".join(vals) + ";\n")
    print(f"F3: sql/init/01_origen_seed.sql (proyecto_estado={len(pe)} filas, facultad_esquema={len(fe)} filas)")


if __name__ == "__main__":
    fuente1()
    fuente2()
    fuente3()
