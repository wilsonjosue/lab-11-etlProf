# Plan de Trabajo — Lab 11: ETL y Visualización (Ejercicio 2, Caso UNSA)

**Curso:** Tecnologías de Información — 2026A
**Caso:** Dashboard Ejecutivo de Proyectos de Investigación de la UNSA (Vicerrectorado de Investigación)
**Herramientas:** Pentaho Data Integration (Kettle), PostgreSQL (Docker), Python + Pandas, Dashboard HTML interactivo (en reemplazo de Power BI, según indicación del docente), GitHub.

---

## 1. Contexto y datos reales

La fuente oficial es el portal del VRI-UNSA:
`https://proyectos-vri.unsa.edu.pe/informacion-investigacion/` (sección **Proyectos**).

Durante el análisis se descubrió que el portal expone endpoints de exportación CSV
(`Proyectos_year/get_timeline_projects?...&download=1&download_all=1`), lo que permite
extraer **datos reales**: **2,576 proyectos de investigación (1964–2026)**. Cifras
verificadas contra el portal (captura 14/07/2026):

| Vista del portal | Registros | Uso en el ETL |
|---|---|---|
| Export global (Año; Título; Investigadores) | 2,576 | Fuente 1 (CSV) |
| Export por esquema financiero (19 esquemas, p.ej. `esquema=91`) | ~2,577 | Fuente 2 (Excel) |
| Export por estado (9 estados, p.ej. `estado=Cerrado`) | 2,576 | Fuente 3 (BD origen) |
| Export por facultad (18 facultades, `facultad=IS`, etc.) | 2,232 | Fuente 3 (BD origen) |

Problemas de calidad **reales** detectados: estado con valor «I» (código inválido),
títulos en mayúsculas/minúsculas inconsistentes, investigadores concatenados con «;»
en un solo campo, proyectos sin facultad (2,232 de 2,576), totales que difieren entre
vistas (2,576 vs 2,577), espacios extra y variantes de codificación de caracteres.

## 2. Arquitectura ETL

```
FUENTES                      PENTAHO PDI (Kettle)                DESTINO
─────────                    ────────────────────                ─────────
F1 CSV: proyectos.csv   ──►  T1 extraer + limpiar  ──┐
F2 Excel: esquemas.xlsx ──►  T2 extraer + limpiar  ──┼─► T4 integrar (merge/lookup
F3 PostgreSQL (origen):      T3 extraer + limpiar  ──┘    por año+título), derivar
   estados, facultades                                    columnas, validar
                                                            │
                                                            ▼
                                             DW PostgreSQL (esquema estrella)
                                             dim_tiempo · dim_esquema · dim_estado
                                             dim_facultad · fact_proyecto
                                                            │
                                                            ▼
                                             Dashboard Ejecutivo (HTML interactivo)
```

## 3. Modelo dimensional (estrella)

- **fact_proyecto**: sk_proyecto, id_tiempo (año), id_esquema, id_estado, id_facultad,
  titulo, investigador_principal, num_investigadores, es_colaborativo (≥2 investigadores).
- **dim_tiempo**: año, década, periodo (histórico / reciente).
- **dim_esquema**: esquema financiero + categoría agrupada (Investigación, Tesis,
  Publicación, Movilidad, Infraestructura, Otros).
- **dim_estado**: estado normalizado + bandera activo/finalizado.
- **dim_facultad**: facultad + área académica (Ingenierías, Biomédicas, Sociales).

## 4. KPIs del Dashboard Ejecutivo

1. Total de proyectos registrados (histórico) y del último año.
2. Proyectos en ejecución vs cerrados (tasa de cierre).
3. Evolución anual de proyectos (2013–2026).
4. Ranking de facultades por número de proyectos.
5. Distribución por esquema financiero (categorías).
6. Tasa de proyectos colaborativos (≥2 investigadores) y promedio de investigadores por proyecto.
7. Proyectos anulados/cancelados por año (indicador de riesgo).

## 5. Fases y entregables

| Fase | Actividades | Artefactos |
|---|---|---|
| 1. Análisis y diseño | Explorar fuentes, calidad de datos, KPIs, arquitectura, diagrama de flujo | `PLAN.md`, sección 1–4 del informe |
| 2. ETL en Pentaho | `scripts/descargar_fuentes.py` (extracción del portal), `scripts/preparar_fuentes.py` (genera F1/F2/F3), transformaciones `etl/*.ktr` + job `etl/job_etl_unsa.kjb`, carga al DW | carpeta `etl/`, `sql/` |
| 3. Visualización | `scripts/generar_dashboard.py` consulta el DW y genera `dashboard/dashboard.html` (KPIs + gráficos interactivos) | `dashboard/` |
| 4. Informe | Informe ejecutivo 5–6 páginas: fuentes, flujo ETL, dashboard, recomendaciones | `informe/INFORME_EJECUTIVO.md` |

## 6. Reproducibilidad en otra máquina (respuesta: sí, con Docker)

- **PostgreSQL** (BD origen + Data Warehouse) corre en **Docker Compose**
  (`docker compose up -d`); no requiere instalar nada más que Docker.
- **Pentaho PDI** es portable: se descomprime `pdi-ce-9.x` y se abren los `.ktr/.kjb`
  (requiere Java, ya instalado). Alternativa sin GUI: ejecutar el job con `Kitchen.bat`.
- **Datos**: los CSV descargados se versionan en `data/raw/` (snapshot 14/07/2026), de modo
  que el ETL es reproducible aunque el portal cambie o no haya red. El script de descarga
  permite regenerar el snapshot.
- **Dashboard**: HTML autocontenido; se abre en cualquier navegador.
- Todo el proyecto se sube a **GitHub** con el README de pasos.

## 7. Estructura final del repositorio

```
Lab-11-ETL/
├── PLAN.md                  ← este documento
├── README.md                ← guía de reproducción paso a paso
├── docker-compose.yml       ← PostgreSQL (origen + DW)
├── data/
│   ├── raw/                 ← snapshot real del portal VRI (CSV descargados)
│   └── fuentes/             ← F1 proyectos.csv · F2 esquemas.xlsx · F3 seed SQL
├── sql/                     ← DDL de staging y modelo estrella + validaciones
├── etl/                     ← transformaciones .ktr y job .kjb de Pentaho
├── scripts/                 ← descarga, preparación de fuentes, dashboard
├── dashboard/               ← dashboard.html (Dashboard Ejecutivo)
└── informe/                 ← INFORME_EJECUTIVO.md (5–6 páginas)
```
