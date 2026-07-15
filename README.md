# Lab 11 — ETL y Visualización · Caso UNSA (Ejercicio 2)

Proceso ETL con **Pentaho Data Integration (Kettle)** sobre datos **reales** de
proyectos de investigación de la UNSA (portal del VRI), carga a un **Data Warehouse
dimensional en PostgreSQL (Docker)** y **Dashboard Ejecutivo** HTML interactivo.

- **Guía de ejecución paso a paso: [GUIA_EJECUCION.md](GUIA_EJECUCION.md)** ← empieza aquí
- **Documentación técnica (cómo está hecho por dentro): [DOCUMENTACION_TECNICA.md](DOCUMENTACION_TECNICA.md)**
- Plan de trabajo: [PLAN.md](PLAN.md)
- Informe ejecutivo: [informe/INFORME_EJECUTIVO.md](informe/INFORME_EJECUTIVO.md)
- Dashboard: `dashboard/dashboard.html` (abrir en el navegador)

## Estructura

```
├── docker-compose.yml        PostgreSQL 16 (BD origen + staging + DW), puerto 5433
├── data/
│   ├── raw/                  Snapshot real del portal VRI (47 CSV, 14/07/2026)
│   └── fuentes/              F1 CSV · F2 Excel (F3 se carga en Docker desde sql/init)
├── sql/
│   ├── init/                 01 seed BD origen · 02 staging · 03 modelo estrella
│   └── etl/                  04 integración y carga del DW · 05 validaciones
├── etl/                      t1..t3 (.ktr) + job_etl_unsa.kjb  ← abrir en Spoon
├── scripts/                  descarga, preparación, ETL espejo, dashboard
├── dashboard/                dashboard.html (autocontenido)
└── informe/                  Informe ejecutivo (5-6 páginas)
```

## Reproducir en otra máquina

Requisitos: **Docker Desktop**, **Python 3.10+**. Para la vía Pentaho, además
**Java 8/11** y [PDI CE 9.x](https://pentaho.com/products/pentaho-data-integration/)
(zip portable, no se instala).

```powershell
# 1) Clonar y preparar el entorno Python (aislado, no toca el sistema)
git clone <repo> && cd Lab-11-ETL
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt        # Linux/mac: .venv/bin/pip

# 2) Levantar PostgreSQL (crea BD origen + staging + DW automáticamente)
docker compose up -d

# 3) Ejecutar el ETL — dos vías equivalentes:
#    a) Pentaho: abrir etl/job_etl_unsa.kjb en Spoon y ejecutar (o por consola):
#       Kitchen.bat /file:etl\job_etl_unsa.kjb /level:Basic
#    b) Sin Pentaho (espejo del pipeline, útil para validar):
.\.venv\Scripts\python scripts\etl_python.py

# 4) Generar el Dashboard Ejecutivo desde el DW
.\.venv\Scripts\python scripts\generar_dashboard.py
start dashboard\dashboard.html
```

Conexión al DW (pgAdmin/DBeaver/Spoon): `localhost:5433`, BD `unsa_dw`,
usuario `etl`, contraseña `etl2026`.

### Notas

- `data/raw/` es un **snapshot versionado** del portal (14/07/2026): el laboratorio es
  reproducible sin red y aunque el portal cambie. Para refrescarlo:
  `python scripts/descargar_fuentes.py` y luego `python scripts/preparar_fuentes.py`
  (regenera `sql/init/01_origen_seed.sql`; recrear el contenedor con
  `docker compose down -v && docker compose up -d`).
- Si `pip` falla por certificados (redes con inspección TLS), añadir
  `--trusted-host pypi.org --trusted-host files.pythonhosted.org`.
- Validaciones del DW: `scripts/etl_python.py` las imprime al final de cada corrida;
  también pueden ejecutarse manualmente (`sql/etl/05_validaciones.sql`) desde pgAdmin o psql.
