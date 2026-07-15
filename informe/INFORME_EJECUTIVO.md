# Informe Ejecutivo — ETL y Visualización de Proyectos de Investigación UNSA

**Curso:** Tecnologías de Información · 2026A · Laboratorio 11 (Ejercicio 2)
**Herramientas:** Pentaho Data Integration (Kettle) · PostgreSQL 16 (Docker) · Python 3.12 + Pandas · Dashboard HTML interactivo · GitHub
**Fecha:** 14 de julio de 2026

---

## 1. Resumen ejecutivo

La UNSA necesita hacer seguimiento a su actividad científica, pero la información de
proyectos de investigación está dispersa en distintas vistas y formatos del portal del
Vicerrectorado de Investigación (VRI). En este trabajo se implementó un proceso ETL
completo con **Pentaho Data Integration** que extrae **datos reales** del portal
(2,576 registros, 1964–2026), los limpia, los estandariza y los integra en un
**Data Warehouse dimensional** en PostgreSQL. Sobre el DW se construyó un
**Dashboard Ejecutivo** interactivo con los KPIs definidos. Todo el flujo es
reproducible en cualquier máquina mediante Docker y scripts versionados en GitHub.

**Resultado:** un repositorio único con 2,550 proyectos íntegros y validados
(se eliminaron 26 duplicados reales), 100 % con esquema financiero asignado y
99.5 % con estado de seguimiento informado.

## 2. Fuentes de datos

La fuente oficial es el portal público del VRI
(`proyectos-vri.unsa.edu.pe/informacion-investigacion/`). Durante el análisis se
identificó que sus vistas exponen endpoints de exportación CSV, con los que se tomó un
snapshot el 14/07/2026 (47 archivos, versionados en `data/raw/`). Con ese snapshot se
conformaron **tres fuentes heterogéneas**, como exige el caso:

| Fuente | Formato | Contenido | Registros |
|---|---|---|---|
| F1 `f1_proyectos_vri.csv` | CSV (`;`, UTF-8 BOM) | Año, título, investigadores de cada proyecto | 2,576 |
| F2 `f2_esquemas_financieros.xlsx` | Excel (2 hojas) | Proyectos por cada uno de los 19 esquemas financieros | 2,576 |
| F3 BD PostgreSQL `origen` | Tablas relacionales | `proyecto_estado` (estado de seguimiento) y `facultad_esquema` (agregado por facultad) | 2,570 + 210 |

**Problemas de calidad detectados (todos reales, ninguno simulado):**

1. **Duplicados:** 26 proyectos repetidos por (año + título) en el export global.
2. **Código de estado inválido:** 8 proyectos con estado «I», sin significado documentado.
3. **Valores faltantes:** 6 proyectos sin estado (el filtro «Enviado para revisión» del
   portal está roto y no permite recuperarlos); 344 proyectos sin facultad asignada
   (2,232 de 2,576 la tienen).
4. **Formatos inconsistentes:** títulos duplicados con distinta capitalización
   (MAYÚSCULAS vs. mezcla), espacios múltiples y campo multivaluado
   `Detalle` con investigadores concatenados por «;».
5. **Inconsistencia entre vistas:** el total por esquema suma 2,577 mientras el export
   global tiene 2,576; los CSV por facultad incluyen una fila de totales embebida
   (`;258`) sin nombre de esquema.

## 3. Arquitectura y flujo del proceso ETL

```
   FUENTES                 PENTAHO PDI (Kettle)                    DESTINO
┌──────────────┐   ┌─────────────────────────────────┐   ┌─────────────────────────┐
│ F1 CSV       │──►│ T1: extraer→limpiar→deduplicar  │──►│ staging.stg_proyecto    │
│ F2 Excel     │──►│ T2: extraer→estandarizar        │──►│ staging.stg_*_esquema   │
│ F3 PostgreSQL│──►│ T3: extraer→filtrar totales     │──►│ staging.stg_*_estado    │
└──────────────┘   └─────────────────────────────────┘   │ staging.stg_facultad_*  │
                                    │                    └───────────┬─────────────┘
                                    ▼                                ▼
                    job_etl_unsa.kjb (orquestación)      Integración por (año +
                                                         título normalizado) y carga
                                                                     │
                                                                     ▼
                                                    DW PostgreSQL — esquema estrella
                                                    dim_tiempo · dim_esquema · dim_estado
                                                    dim_facultad · fact_proyecto ·
                                                    fact_facultad_esquema
                                                                     │
                                                                     ▼
                                                        Dashboard Ejecutivo (HTML)
```

**Transformaciones implementadas en Pentaho** (`etl/*.ktr`, orquestadas por `job_etl_unsa.kjb`):

| Paso | Transformación | Reglas aplicadas |
|---|---|---|
| Extracción | `CSV Input`, `Excel Input`, `Table Input` | Conexión a las 3 fuentes (act. 6–7) |
| Limpieza | `Modified JavaScript`, filtrado de filas | Trim, colapso de espacios, descarte de nulos, exclusión de filas de totales (act. 8) |
| Estandarización | `Modified JavaScript` | `titulo_norm` en mayúsculas (clave de integración), año a entero, estado «I» → «Sin información» (act. 9) |
| Derivación | `Modified JavaScript` | `num_investigadores`, `investigador_principal`, `es_colaborativo` (act. 10) |
| Deduplicación | `Sort Rows` + `Unique Rows` | Unicidad por (año, título_norm): −26 duplicados |
| Integración | SQL de carga (`sql/etl/04_carga_dw.sql`) | Join de las 3 fuentes por (año + título_norm); esquemas huérfanos a categoría «Otros» (act. 11) |
| Validación | `sql/etl/05_validaciones.sql` | 7 reglas de consistencia (act. 12) |
| Carga | `Table Output` + job SQL | Staging y luego modelo estrella (act. 13) |

**Modelo dimensional (estrella).** Hecho principal `fact_proyecto`
(grano: 1 proyecto) con medidas `num_investigadores` y `es_colaborativo`, rodeado de
`dim_tiempo` (año, década, período), `dim_esquema` (19 esquemas → 6 categorías),
`dim_estado` (8 estados → 5 grupos) y `dim_facultad` (18 facultades → 3 áreas). Un
segundo hecho agregado `fact_facultad_esquema` conserva el indicador por facultad, que
el portal solo publica a nivel acumulado.

**Resultados de la validación (ejecución del 14/07/2026):**

| Regla | Resultado |
|---|---|
| V1 Total de proyectos en el DW | 2,550 (2,576 − 26 duplicados) |
| V2 Duplicados residuales | 0 |
| V3 Hechos huérfanos (sin dimensión) | 0 |
| V4 Cobertura de esquema financiero | 100.0 % |
| V5 Cobertura de estado informado | 99.5 % |
| V7 Total del hecho por facultad | 2,232 = total publicado por el portal ✔ |

## 4. Dashboard Ejecutivo

El dashboard (`dashboard/dashboard.html`) se genera consultando directamente el DW
(act. 14) y es un HTML autocontenido: funciona sin conexión y en cualquier navegador.
Incluye filtro de período (histórico / 2016–2026 / últimos 5 años) que re-calcula
todos los indicadores, tooltips en cada marca, y vista de tabla accesible por gráfico.

**KPIs definidos (Fase 1, act. 3) y su lectura al corte:**

| KPI | Valor | Lectura |
|---|---|---|
| Proyectos registrados | 2,550 | Actividad científica acumulada 2013–2026 |
| Proyectos activos | 738 | En ejecución o en proceso de cierre |
| Tasa de finalización | 53 % | 1,344 proyectos cerrados |
| Proyectos colaborativos | 45.5 % | Con 2 o más investigadores |
| Investigadores por proyecto | 2.7 | Promedio institucional |

**Hallazgos que las visualizaciones permiten responder (act. 16):**

- **Evolución anual:** máximos en 2016 (464) y 2019 (393); caída sostenida en
  2020–2022 (pandemia, mínimo de 105 en 2022) y **recuperación clara desde 2023**
  (186 → 238 → 215; 2026 en curso ya registra 95).
- **Facultades:** Ingeniería de Producción y Servicios lidera con 489 proyectos,
  seguida de Ciencias Biológicas (347) y Ciencias Naturales y Formales (258); el área
  de Ingenierías concentra la mayor producción.
- **Esquemas financieros:** las categorías dominantes son Publicación con afiliación
  UNSA (999) y Tesis (648); la Investigación básica y aplicada suma 450.
- **Estados:** 53 % finalizado y 29 % activo; 332 proyectos (13 %) anulados o
  cancelados, concentrados en 2016–2021, lo que sugiere revisar los criterios de
  aprobación de esas convocatorias.

*(Insertar aquí capturas del dashboard: vista general, filtro aplicado y tooltip.)*

## 5. Recomendaciones

**Sobre la calidad de datos del VRI:**
1. Incorporar una **restricción de unicidad** (año + título) en el sistema de registro:
   el 1 % de los registros públicos son duplicados.
2. Normalizar el **catálogo de estados** (el código «I» y el filtro roto de «Enviado
   para revisión» impiden el seguimiento de una parte de la cartera).
3. Publicar la **facultad a nivel de proyecto** (hoy solo existe como agregado), lo que
   permitiría análisis cruzados facultad × año × esquema.
4. Exponer los datos como **servicio abierto documentado** (API/CSV con diccionario de
   datos) en lugar de exportaciones por vista, reduciendo las inconsistencias entre
   totales (2,576 vs 2,577).

**Sobre el proceso ETL:**
5. Programar el job de Pentaho con un scheduler (Kitchen + cron/Task Scheduler) para
   refrescar el DW periódicamente, conservando el historial de snapshots.
6. Añadir al job un paso de **perfilado automático** que alerte cuando una corrida
   difiera de la anterior más de un umbral (p. ej., ±10 % de registros).
7. Evolucionar el DW con una dimensión de **investigador** (hoy campo multivaluado)
   para medir redes de colaboración, y con el **área OCDE** cuando el portal la
   publique a nivel de proyecto.

---

### Anexo A. Reproducibilidad

Repositorio con `README.md` paso a paso: `docker compose up -d` levanta la BD origen y
el DW ya inicializados; el ETL se ejecuta abriendo `etl/job_etl_unsa.kjb` en Spoon
(PDI 9.x portable, solo requiere Java) o con `scripts/etl_python.py` (espejo del
pipeline para validación sin GUI); `scripts/generar_dashboard.py` regenera el
dashboard desde el DW. El snapshot de datos está versionado, por lo que el proceso no
depende de la disponibilidad del portal.

### Anexo B. Cuestionario de la guía

**1) Riesgos de un ETL sin limpieza/validación/integración adecuadas.** Decisiones
sobre cifras infladas o duplicadas (en este caso real, 26 proyectos duplicados y dos
vistas oficiales que no cuadran entre sí), indicadores no comparables por formatos
inconsistentes, y pérdida de confianza del directorio en el BI. Ejemplo: si el VRI
reportara producción científica sumando las vistas por esquema (2,577) y por año
(2,576) obtendría totales distintos en documentos oficiales; con reglas de
deduplicación y conciliación el DW entrega una única cifra auditada (2,550).

**2) Influencia del diseño del tablero en la toma de decisiones.** Un buen tablero
ejecutivo prioriza pocos KPIs accionables, usa el gráfico adecuado a cada pregunta
(línea para evolución, barras para ranking) y expone el contexto (año en curso,
cobertura de datos). Un mal diseño induce errores: ejes dobles o truncados exageran
tendencias, los gráficos de pastel con categorías similares impiden comparar, y
colorear sin criterio oculta lo importante. Por eso el dashboard usa una paleta
validada para daltonismo, etiquetas directas y tablas de datos accesibles.
