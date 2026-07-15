# -*- coding: utf-8 -*-
"""
Fase de EXTRACCIÓN (snapshot): descarga los datos reales de proyectos de
investigación desde el portal público del VRI-UNSA y los guarda en data/raw/.

Uso:  python scripts/descargar_fuentes.py
El snapshot queda versionado en el repositorio para que el resto del ETL sea
reproducible sin conexión al portal.
"""
import csv
import io
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://proyectos-vri.unsa.edu.pe/informacion-investigacion/index.php"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

# Catálogos relevados manualmente del portal (14/07/2026)
ESQUEMAS = {
    98: "Bioterio UNSA",
    23: "Equipamiento Científico para la investigación - UNSA",
    99: "Inventores y Creadores",
    96: "Maestría en Investigación",
    76: "Organización de Eventos - UNSA",
    92: "Pasantías, Ponencias en Eventos y participación en Cursos - UNSA",
    95: "Programas de Investigación de Impacto",
    91: "Proyectos de Investigación Básica y Aplicada - UNSA",
    109: "Proyectos de Investigación en Recursos Genéticos de Planta Nativas y Banco de Germoplasma",
    113: "Proyectos de Tesis - UNSA",
    105: "PROYECTOS UNSA CON FINANCIAMIENTO EXTERNO",
    90: "Publicación con Afiliación a la UNSA",
    87: "Publicación de Libros y Textos Académicos - UNSA",
    114: "Semilleros de Investigación - UNSA",
    100: "Suscripción a librerías electrónicas para uso en Investigación",
    94: "Tesis de Doctorado - UNSA",
    93: "Tesis de Maestría - UNSA",
    89: "Tesis para optar el Título Profesional - UNSA",
    102: "Visita Investigador de Impacto Internacional",
}

ESTADOS = [
    "Anulado", "Cancelado", "Cerrado", "En ejecución", "En proceso de cierre",
    "Enviado para revisión", "I", "Observado", "Registrado",
]

FACULTADES = {
    "AD": "Facultad de Administración",
    "AG": "Facultad de Agronomía",
    "AQ": "Facultad de Arquitectura",
    "CB": "Facultad de Ciencias Biológicas",
    "CF": "Facultad de Ciencias Contables y Financieras",
    "CE": "Facultad de Ciencias de la Educación",
    "CH": "Facultad de Ciencias Histórico Sociales",
    "CN": "Facultad de Ciencias Naturales y Formales",
    "DE": "Facultad de Derecho",
    "EC": "Facultad de Economía",
    "EN": "Facultad de Enfermería",
    "FH": "Facultad de Filosofía y Humanidades",
    "GG": "Facultad de Geología, Geofísica y Minas",
    "IC": "Facultad de Ingeniería Civil",
    "IP": "Facultad de Ingeniería de Procesos",
    "IS": "Facultad de Ingeniería de Producción y Servicios",
    "ME": "Facultad de Medicina",
    "PS": "Facultad de Psicología RR.II y Ciencias de la Comunicación",
}


def _context() -> ssl.SSLContext:
    """En algunas redes hay intercepción TLS; se degrada a no-verificación
    solo para este portal público de datos abiertos."""
    try:
        urllib.request.urlopen(BASE + "/Proyectos", timeout=15)
        return ssl.create_default_context()
    except Exception:
        return ssl._create_unverified_context()


CTX = None


def descargar(url: str, destino: Path) -> int:
    global CTX
    if CTX is None:
        CTX = _context()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120, context=CTX) as r:
        data = r.read()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(data)
    filas = max(data.decode("utf-8-sig", errors="replace").count("\n") - 1, 0)
    print(f"  {destino.relative_to(RAW.parent.parent)}  ({len(data):,} bytes, ~{filas} filas)")
    return filas


def url_proyectos(estado: str = "", esquema: str = "") -> str:
    q = urllib.parse.urlencode({
        "min": 1964, "max": 2026, "offset": 0, "limit": 4, "termino": "",
        "estado": estado, "esquema": esquema, "download": 1, "download_all": 1,
    })
    return f"{BASE}/Proyectos_year/get_timeline_projects?{q}"


def url_facultad(cod: str) -> str:
    q = urllib.parse.urlencode({
        "min": 1964, "max": 2026, "offset": 0, "limit": 4, "termino": "",
        "estado": "", "esquema": "", "facultad": cod, "download": 1,
    })
    return f"{BASE}/Facultades_proyectos_general/get_lista_total_esquema?{q}"


def main() -> None:
    print("1/4 Export global de proyectos (Año; Título; Investigadores)")
    descargar(url_proyectos(), RAW / "proyectos_global.csv")
    time.sleep(0.5)

    print("2/4 Exports por esquema financiero (19)")
    for eid in ESQUEMAS:
        descargar(url_proyectos(esquema=str(eid)), RAW / "esquemas" / f"esquema_{eid}.csv")
        time.sleep(0.4)

    print("3/4 Exports por estado (9)")
    for est in ESTADOS:
        slug = est.lower().replace(" ", "_").replace("ó", "o").replace("í", "i")
        descargar(url_proyectos(estado=est), RAW / "estados" / f"estado_{slug}.csv")
        time.sleep(0.4)

    print("4/4 Exports agregados por facultad (18)")
    for cod in FACULTADES:
        descargar(url_facultad(cod), RAW / "facultades" / f"facultad_{cod}.csv")
        time.sleep(0.4)

    # guarda los catálogos para trazabilidad
    with open(RAW / "catalogo_esquemas.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id_esquema", "esquema"])
        w.writerows(ESQUEMAS.items())
    with open(RAW / "catalogo_facultades.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["codigo", "facultad"])
        w.writerows(FACULTADES.items())
    print("Snapshot completo en data/raw/")


if __name__ == "__main__":
    main()
