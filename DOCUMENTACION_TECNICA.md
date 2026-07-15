# Documentación Técnica — Cómo se construyó el ETL (Caso UNSA)

Explicación detallada de **cada pieza** del laboratorio: las conexiones, cada paso de
Pentaho y por qué está ahí, los scripts SQL y todo lo necesario para la resolución.

> Para *ejecutar* el laboratorio ve a [GUIA_EJECUCION.md](GUIA_EJECUCION.md).
> Este documento explica *cómo está hecho por dentro*.

---

## Índice

1. [Decisiones de diseño](#1-decisiones-de-diseño)
2. [Infraestructura: Docker y PostgreSQL](#2-infraestructura-docker-y-postgresql)
3. [Las conexiones en Pentaho](#3-las-conexiones-en-pentaho)
4. [Preparación de las fuentes](#4-preparación-de-las-fuentes)
5. [Transformación T1 — CSV](#5-transformación-t1--csv)
6. [Transformación T2 — Excel](#6-transformación-t2--excel)
7. [Transformación T3 — Base de datos](#7-transformación-t3--base-de-datos)
8. [El Job orquestador](#8-el-job-orquestador)
9. [Los scripts SQL](#9-los-scripts-sql)
10. [El modelo dimensional](#10-el-modelo-dimensional)
11. [El dashboard](#11-el-dashboard)
12. [Inventario de scripts](#12-inventario-de-scripts)
13. [Problemas encontrados y cómo se resolvieron](#13-problemas-encontrados-y-cómo-se-resolvieron)

---

## 1. Decisiones de diseño

Antes de la implementación se tomaron cinco decisiones que condicionan todo lo demás:

| Decisión | Alternativa descartada | Razón |
|---|---|---|
| **Datos reales del portal VRI** | Datos inventados | Se descubrió que el portal expone endpoints CSV. Los problemas de calidad son auténticos, lo que enriquece el análisis |
| **Snapshot versionado** (`data/raw/`) | Descargar en cada corrida | El ETL funciona sin red y aunque el portal cambie; hace el lab reproducible y auditable |
| **PostgreSQL en Docker** | Instalación local | Reproducible en otra máquina con un solo comando; sin instalar nada |
| **`(año + título)` como clave** | Un ID de proyecto | El portal **no publica** identificador único; es la única clave natural disponible |
| **Dashboard HTML propio** | Power BI | Indicación expresa del docente de no usar Power BI |

### Por qué tres fuentes y no una

El enunciado exige *"integrar información proveniente de las diferentes fuentes"*. El
portal entrega todo en CSV, así que se distribuyó deliberadamente la información en tres
formatos distintos, simulando el escenario real de una institución con sistemas dispersos:

```
Portal VRI (47 CSV descargados)
      │
      ├──► F1: CSV plano ......... proyectos (año, título, investigadores)
      ├──► F2: Excel .xlsx ....... esquema financiero de cada proyecto
      └──► F3: PostgreSQL ........ estado de cada proyecto + agregado por facultad
```

Cada fuente aporta **atributos distintos del mismo proyecto**. Ninguna está completa por
sí sola: el ETL debe unirlas para tener la foto completa.

---

## 2. Infraestructura: Docker y PostgreSQL

**Archivo:** [docker-compose.yml](docker-compose.yml)

```yaml
services:
  postgres:
    image: postgres:16-alpine
    container_name: unsa_etl_pg
    environment:
      POSTGRES_USER: etl
      POSTGRES_PASSWORD: etl2026
      POSTGRES_DB: unsa_dw
    ports:
      - "5433:5432"
    volumes:
      - ./sql/init:/docker-entrypoint-initdb.d:ro
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U etl -d unsa_dw"]
```

Tres detalles importantes:

**El puerto 5433.** El mapeo `5433:5432` significa que dentro del contenedor PostgreSQL
usa su puerto estándar 5432, pero desde Windows se accede por el **5433**. Es a propósito:
si tuvieras un PostgreSQL instalado localmente ocuparía el 5432 y habría conflicto.

**El volumen mágico.** Todo archivo `.sql` dentro de `/docker-entrypoint-initdb.d` se
ejecuta **automáticamente y en orden alfabético** la primera vez que el contenedor arranca.
Por eso los scripts se llaman `01_`, `02_`, `03_`: al hacer `docker compose up -d`, la base
queda creada y poblada sin intervención manual.

**El healthcheck.** `pg_isready` distingue entre "el contenedor arrancó" (`Up`) y "la base
acepta conexiones" (`healthy`). Si Pentaho se conecta antes del `healthy`, falla.

### Los tres esquemas

Una sola base de datos (`unsa_dw`) contiene tres esquemas con roles distintos:

| Esquema | Rol | Analogía |
|---|---|---|
| `origen` | Fuente 3: simula el sistema transaccional del VRI | El sistema del que "extraes" |
| `staging` | Zona de aterrizaje de datos ya limpios | La mesa de trabajo |
| `dw` | Data Warehouse dimensional | El producto final |

> **Nota conceptual:** en un entorno real `origen` estaría en otro servidor. Aquí conviven
> en el mismo contenedor por simplicidad, pero el ETL los trata como sistemas separados.

---

## 3. Las conexiones en Pentaho

**Conexión única:** `dw_postgres`, definida dentro de cada `.ktr` y del `.kjb`.

| Parámetro | Valor | Nota |
|---|---|---|
| Connection name | `dw_postgres` | Mismo nombre en los 4 archivos |
| Connection type | `PostgreSQL` | |
| Access | `Native (JDBC)` | El driver ya viene con PDI en `lib/` |
| Host Name | `localhost` | El contenedor publica el puerto en el host |
| Database Name | `unsa_dw` | |
| Port Number | `5433` | **No 5432** |
| User Name | `etl` | |
| Password | `etl2026` | Spoon la encripta al guardar |

### Por qué una sola conexión para leer y escribir

Podría parecer que hacen falta dos (una para `origen` y otra para el `dw`), pero como los
tres esquemas viven en la misma base, **una conexión basta**. El esquema se especifica en
cada paso:

- `Table Input` → en el SQL: `SELECT ... FROM origen.proyecto_estado`
- `Table Output` → en los campos *Target schema* = `staging`, *Target table* = `stg_proyecto`

### Detalle sobre la contraseña

En el repositorio la contraseña está en texto plano dentro del XML. Al abrir y guardar
desde Spoon, Pentaho la convierte a su formato ofuscado:

```xml
<password>Encrypted 2be98afc86aa7f2e4cb1cba7c8cc2fd8c</password>
```

Ambas formas funcionan. **No es cifrado real** (es un ofuscado reversible de Pentaho); en
producción se usaría una variable de entorno en `kettle.properties`.

### Rutas relativas

Los pasos de archivo **no usan rutas absolutas**, sino la variable interna de Pentaho:

```
${Internal.Entry.Current.Directory}/../data/fuentes/f1_proyectos_vri.csv
```

`${Internal.Entry.Current.Directory}` se resuelve a la carpeta del `.ktr` (`etl/`), y `..`
sube al raíz del proyecto. **Por eso el laboratorio funciona en cualquier máquina** sin
editar rutas — pero también por eso no debes mover los `.ktr` fuera de `etl/`.

---

## 4. Preparación de las fuentes

Antes del ETL hay dos scripts que construyen el escenario. **No son parte del ETL**: son
el equivalente a "el docente te entrega los archivos".

### `scripts/descargar_fuentes.py` — extracción del portal

Descubrimiento clave: la vista *Proyectos por año* del portal tiene un botón *Exportar*
que apunta a un endpoint con parámetros:

```
/index.php/Proyectos_year/get_timeline_projects
    ?min=1964&max=2026&offset=0&limit=4&termino=&estado=&esquema=
    &download=1&download_all=1
```

- `download=1` → devuelve CSV en vez de HTML
- `download_all=1` → ignora el `limit` y entrega los 2,576 registros
- `esquema=91` → filtra por esquema financiero
- `estado=Cerrado` → filtra por estado

Variando esos parámetros se descargan **47 archivos**: 1 global + 19 por esquema + 9 por
estado + 18 por facultad. Quedan en `data/raw/` como snapshot versionado.

### `scripts/preparar_fuentes.py` — construcción de las 3 fuentes

Reparte el snapshot en los tres formatos:

| Salida | Cómo se construye |
|---|---|
| `data/fuentes/f1_proyectos_vri.csv` | Copia directa del export global |
| `data/fuentes/f2_esquemas_financieros.xlsx` | Concatena los 19 CSV por esquema y añade `id_esquema`; 2 hojas (`proyectos_esquema` + `catalogo`) |
| `sql/init/01_origen_seed.sql` | Genera los `INSERT` de `origen.proyecto_estado` (8 CSV de estado) y `origen.facultad_esquema` (18 CSV de facultad) |

**Importante:** estos scripts **no limpian nada**. Los datos conservan todos sus defectos
(duplicados, estado «I», nulos) porque limpiarlos es trabajo del ETL en Pentaho.

---

## 5. Transformación T1 — CSV

**Archivo:** [etl/t1_proyectos_csv.ktr](etl/t1_proyectos_csv.ktr) · **Fuente 1**

```
[Entrada CSV proyectos] → [Limpiar y derivar campos] → [Ordenar por anio y titulo]
    → [Quitar duplicados] → [Cargar staging.stg_proyecto]
```

### Paso 1 — `Entrada CSV proyectos` (CSV Input)

| Propiedad | Valor | Por qué |
|---|---|---|
| Filename | `${Internal.Entry.Current.Directory}/../data/fuentes/f1_proyectos_vri.csv` | Ruta relativa |
| Delimiter | `;` | El portal exporta con punto y coma |
| Enclosure | `"` | Los títulos contienen comas |
| Header row present | ✔ | La primera fila son nombres |
| Encoding | `UTF-8` | Tildes y ñ |
| Campos | `anio`, `titulo`, `investigadores` — todos **String**, trim `both` | Ver nota |

> **Por qué `anio` se lee como String y no como Integer:** si Pentaho intenta convertirlo
> y encuentra basura, **aborta la transformación** con un error de tipo. Leyéndolo como
> texto, la conversión se hace en el paso siguiente, donde un valor inválido se descarta
> ordenadamente. Es una práctica defensiva estándar en ETL.

### Paso 2 — `Limpiar y derivar campos` (Modified JavaScript Value)

Este único paso resuelve **tres actividades del enunciado** (8, 9 y 10):

```javascript
// --- LIMPIEZA (actividad 8) ---
var t   = (titulo == null) ? "" : titulo.replace(/\s+/g, " ").trim();
var inv = (investigadores == null) ? "" : investigadores.replace(/\s+/g, " ").trim();

// --- ESTANDARIZACIÓN (actividad 9) ---
var titulo_limpio = t;
var titulo_norm   = t.toUpperCase();          // ← clave de integración
var anio_i = null;
if (anio != null && anio.trim() != "") {
  anio_i = parseInt(anio.trim(), 10);
}

// --- COLUMNAS CALCULADAS (actividad 10) ---
var partes = inv.split(";");
var investigador_principal = (inv == "") ? null : partes[0].trim();
var num_investigadores     = (inv == "") ? 0    : partes.length;

// --- TRATAMIENTO DE REGISTROS INVÁLIDOS ---
if (anio_i == null || isNaN(anio_i) || titulo_norm == "") {
  trans_Status = SKIP_TRANSFORMATION;         // descarta la fila
} else {
  trans_Status = CONTINUE_TRANSFORMATION;
}
```

Claves para entender el código:

- **`replace(/\s+/g, " ")`** colapsa espacios/tabs/saltos múltiples en uno solo. Sin esto,
  `"IA  en  educación"` y `"IA en educación"` serían proyectos distintos.
- **`titulo_norm` en mayúsculas** es el corazón de la integración: las tres fuentes generan
  esta misma columna, y es lo que permite unirlas después. Sin normalizar, `"Análisis de..."`
  y `"ANÁLISIS DE..."` no harían match.
- **`SKIP_TRANSFORMATION`** descarta la fila **sin abortar** la transformación. Es el
  tratamiento de valores nulos que pide la actividad 8.
- **`split(";")`** rompe el campo multivaluado. El portal entrega los investigadores
  concatenados en un solo campo; de ahí salen las dos columnas calculadas.

Los campos de salida se declaran en la tabla inferior del paso, con su tipo:

| Fieldname | Type |
|---|---|
| `anio_i` | Integer |
| `titulo_limpio` | String |
| `titulo_norm` | String |
| `investigador_principal` | String |
| `num_investigadores` | Integer |

### Pasos 3 y 4 — `Ordenar` (Sort Rows) + `Quitar duplicados` (Unique Rows)

Van **siempre juntos**. `Unique Rows` solo compara **filas consecutivas**, así que si los
duplicados no están adyacentes no los detecta. Ordenar primero por `(anio_i, titulo_norm)`
los deja pegados.

```
Sort Rows:   anio_i ↑, titulo_norm ↑
Unique Rows: anio_i, titulo_norm (case insensitive)
```

> **Alternativa:** existe el paso *Unique Rows (HashSet)* que no requiere ordenar, pero
> guarda todo en memoria. Con 2,576 filas daría igual; se usó el clásico por ser el
> patrón canónico que se enseña.

**Resultado: 2,576 → 2,550 filas.** Los 26 duplicados reales eliminados.

### Paso 5 — `Cargar staging.stg_proyecto` (Table Output)

| Propiedad | Valor | Por qué |
|---|---|---|
| Connection | `dw_postgres` | |
| Target schema | `staging` | |
| Target table | `stg_proyecto` | |
| Commit size | `1000` | Inserta por lotes, no fila a fila |
| Truncate table | ✔ | Cada corrida parte de cero (carga *full*, no incremental) |
| Specify database fields | ✔ | Mapeo explícito |

El mapeo renombra los campos del flujo a las columnas de la tabla:

| Columna en BD | Campo del flujo |
|---|---|
| `anio` | `anio_i` |
| `titulo` | `titulo_limpio` |
| `titulo_norm` | `titulo_norm` |
| `investigadores` | `investigadores` |
| `investigador_principal` | `investigador_principal` |
| `num_investigadores` | `num_investigadores` |

---

## 6. Transformación T2 — Excel

**Archivo:** [etl/t2_esquemas_excel.ktr](etl/t2_esquemas_excel.ktr) · **Fuente 2**

```
[Entrada Excel esquemas] → [Estandarizar campos] → [Ordenar]
    → [Quitar duplicados] → [Cargar staging.stg_proyecto_esquema]
```

Misma estructura que T1. Lo específico:

### `Entrada Excel esquemas` (Excel Input)

| Propiedad | Valor | Por qué |
|---|---|---|
| Spreadsheet type | `Excel 2007 XLSX (Apache POI Streaming)` | Lee `.xlsx`; el modo *streaming* no carga todo en RAM |
| Sheet name | `proyectos_esquema` | El libro tiene 2 hojas; solo interesa esta |
| Start row / column | `0` / `0` | |
| Campos | `anio`, `titulo`, `investigadores` (String), `id_esquema` (**Number**), `esquema_financiero` (String) | |

> **`id_esquema` se lee como Number, no Integer.** Excel guarda todos los números como
> punto flotante, así que Pentaho los entrega como `Number`. Convertirlo directo a Integer
> puede fallar; se redondea en el script: `Math.round(id_esquema)`.

### `Estandarizar campos` (Modified JavaScript Value)

```javascript
var t = (titulo == null) ? "" : titulo.replace(/\s+/g, " ").trim();
var titulo_norm = t.toUpperCase();            // ← misma regla que T1

var anio_i = null;
if (anio != null && anio.trim() != "") {
  anio_i = parseInt(anio.trim(), 10);
}

var id_esquema_i = null;
if (id_esquema != null) {
  id_esquema_i = Math.round(id_esquema);      // Number → Integer
}

var esquema = (esquema_financiero == null) ? null
            : esquema_financiero.replace(/\s+/g, " ").trim();

if (anio_i == null || isNaN(anio_i) || titulo_norm == "" || id_esquema_i == null) {
  trans_Status = SKIP_TRANSFORMATION;
} else {
  trans_Status = CONTINUE_TRANSFORMATION;
}
```

**La regla de `titulo_norm` es idéntica a la de T1.** Esto es deliberado y crítico: si las
dos fuentes normalizaran distinto, el join posterior no encontraría coincidencias.

La deduplicación es por `(anio, titulo_norm, id_esquema)` — el trío que identifica la
asignación de un proyecto a un esquema.

---

## 7. Transformación T3 — Base de datos

**Archivo:** [etl/t3_estados_facultades_bd.ktr](etl/t3_estados_facultades_bd.ktr) · **Fuente 3**

Esta transformación tiene **dos flujos paralelos independientes** (Pentaho los ejecuta
simultáneamente porque no hay hop entre ellos):

```
[BD origen: proyecto_estado] → [Estandarizar estado] → [Cargar staging.stg_proyecto_estado]

[BD origen: facultad_esquema] ─────────────────────→ [Cargar staging.stg_facultad_esquema]
```

### Flujo A — `BD origen: proyecto_estado` (Table Input)

```sql
SELECT anio, titulo, estado
FROM origen.proyecto_estado
```

Seguido de `Estandarizar estado`, que aplica la **misma** regla de `titulo_norm` y hace
`trim()` al estado. **Nota:** el código inválido «I» **no se corrige aquí**, sino en la
carga del DW (`04_carga_dw.sql`) — ver la explicación en la sección 9.

### Flujo B — `BD origen: facultad_esquema` (Table Input)

Aquí la limpieza se hace **en el propio SQL**, sin paso JavaScript:

```sql
SELECT cod_facultad,
       TRIM(facultad) AS facultad,
       TRIM(esquema)  AS esquema,
       CAST(total AS INTEGER) AS total
FROM origen.facultad_esquema
WHERE total ~ '^[0-9]+$'                              -- solo numéricos
  AND esquema IS NOT NULL AND TRIM(esquema) <> ''     -- descarta filas de totales
```

Las dos condiciones del `WHERE` resuelven un problema real: los CSV por facultad del portal
traen una fila de totales al final, **sin nombre de esquema**:

```csv
"Visita Investigador de Impacto Internacional";14
;258                    ← esta fila es el total, no un esquema
```

Sin ese filtro, el total (258) se contaría como un esquema más y duplicaría las cifras.

> **Por qué aquí SQL y no JavaScript:** cuando la fuente es una base de datos, **filtrar en
> el `WHERE` es más eficiente** — el motor descarta las filas antes de enviarlas por la red.
> Un paso *Filter Rows* en Pentaho traería las 210 filas para luego botar 18. Regla general:
> **empuja el filtro lo más cerca posible del origen**.

**Resultado: 210 → 192 filas.**

---

## 8. El Job orquestador

**Archivo:** [etl/job_etl_unsa.kjb](etl/job_etl_unsa.kjb)

```
[START] → [T1 Proyectos (CSV)] → [T2 Esquemas (Excel)]
    → [T3 Estados y Facultades (BD)] → [Integrar y cargar DW] → [Éxito]
```

### Diferencia entre Job y Transformación

Es la distinción conceptual más importante de Pentaho:

| | Transformación (`.ktr`) | Job (`.kjb`) |
|---|---|---|
| **Qué mueve** | Filas de datos | Control de ejecución |
| **Pasos** | Corren **en paralelo**, en streaming | Corren **en secuencia**, uno espera al otro |
| **Analogía** | Una tubería | Una lista de tareas |

Por eso los `.ktr` procesan datos y el `.kjb` los **coordina**. La carga del DW debe ocurrir
*después* de que las tres transformaciones terminen — eso solo se garantiza en un job.

### Los hops (flechas) condicionales

| Hop | Tipo | Significado |
|---|---|---|
| `START → T1` | Incondicional | Siempre arranca |
| `T1 → T2` | **Verde (éxito)** | T2 solo corre **si T1 terminó bien** |
| `T2 → T3` | Verde (éxito) | |
| `T3 → Integrar y cargar DW` | Verde (éxito) | |
| `Integrar y cargar DW → Éxito` | Verde (éxito) | |

En el XML esto es `<evaluation>Y</evaluation>` + `<unconditional>N</unconditional>`.

**Consecuencia práctica:** si T1 falla, **nada más se ejecuta** y el DW conserva los datos
de la corrida anterior. Es lo deseable: mejor datos viejos consistentes que datos nuevos a
medias.

> **Nota:** las tres transformaciones podrían correr en paralelo (no dependen entre sí),
> pero se encadenaron en secuencia porque el log queda legible y el orden facilita
> depurar. Con 2,576 filas la diferencia de tiempo es irrelevante.

### La entrada `Integrar y cargar DW` (SQL)

| Propiedad | Valor |
|---|---|
| Connection | `dw_postgres` |
| **Use SQL from file** | ✔ |
| SQL file name | `${Internal.Entry.Current.Directory}/../sql/etl/04_carga_dw.sql` |
| Send SQL as single statement | ✘ (ejecuta sentencia por sentencia) |

> **Por qué el SQL está en archivo y no pegado dentro del job:** el script se puede probar
> en pgAdmin, versionar en Git con diffs legibles, y se edita sin abrir Spoon.

---

## 9. Los scripts SQL

### `sql/init/` — se ejecutan solos al crear el contenedor

| Script | Qué hace |
|---|---|
| `01_origen_seed.sql` | Crea el esquema `origen` con las dos tablas de la Fuente 3 (2,570 + 210 filas). **Generado** por `preparar_fuentes.py` |
| `02_staging.sql` | Crea las 4 tablas de `staging`, todas sin claves ni restricciones |
| `03_dw.sql` | Crea el modelo estrella: 4 dimensiones + 2 hechos, con PK, FK e índices |

> **Por qué staging no tiene restricciones:** su trabajo es **recibir datos rápido**, no
> validarlos. Las claves y FK se aplican al pasar al `dw`, que es donde la integridad importa.
> Si staging tuviera restricciones, un dato sucio abortaría la carga en vez de ser tratado.

### `sql/etl/04_carga_dw.sql` — la integración (actividad 11)

Es el script más importante. Corre dentro de una transacción (`BEGIN` … `COMMIT`): si algo
falla, **no queda un DW a medias**.

**a) Limpieza previa**
```sql
TRUNCATE dw.fact_proyecto, dw.fact_facultad_esquema RESTART IDENTITY;
DELETE FROM dw.dim_tiempo;  DELETE FROM dw.dim_esquema;
DELETE FROM dw.dim_estado;  DELETE FROM dw.dim_facultad;
```
Carga *full refresh*. `DELETE` en las dimensiones (no `TRUNCATE`) porque tienen FK apuntando.

**b) Dimensiones con atributos derivados**

Las dimensiones no copian datos: **los enriquecen** con jerarquías que el portal no tiene.

```sql
-- dim_tiempo: de un simple año salen 3 niveles de análisis
INSERT INTO dw.dim_tiempo (anio, decada, periodo)
SELECT DISTINCT anio,
       (anio/10*10)::TEXT || 's',                                    -- '2020s'
       CASE WHEN anio >= 2016 THEN 'Reciente (>=2016)' ELSE 'Histórico' END
FROM staging.stg_proyecto WHERE anio IS NOT NULL;
```

```sql
-- dim_esquema: agrupa 19 esquemas en 6 categorías de negocio
CASE
  WHEN id_esquema IN (91, 95, 105, 109, 114, 98, 96) THEN 'Investigación'
  WHEN id_esquema IN (89, 93, 94, 113)               THEN 'Tesis'
  WHEN id_esquema IN (90, 87)                        THEN 'Publicación'
  WHEN id_esquema IN (92, 102, 76)                   THEN 'Movilidad y eventos'
  WHEN id_esquema IN (23, 100)                       THEN 'Equipamiento'
  WHEN id_esquema IN (99)                            THEN 'Innovación'
  ELSE 'Otros'
END
```

> **Esto es modelado dimensional puro:** 19 esquemas son demasiados para un gráfico
> legible; 6 categorías cuentan la historia. La granularidad fina no se pierde —
> `id_esquema` sigue ahí para hacer *drill down*.

```sql
-- dim_estado: aquí se corrige el código inválido 'I'
SELECT DISTINCT CASE WHEN estado IS NULL OR estado = 'I'
                     THEN 'Sin información' ELSE estado END AS estado_norm
FROM staging.stg_proyecto_estado
UNION SELECT 'Sin información'      -- garantiza que el valor exista siempre
```

> **Por qué el «I» se trata aquí y no en el JavaScript de T3:** la corrección de un valor de
> negocio es una **regla del modelo**, no de la extracción. Si mañana se decide que «I»
> significa "Iniciado", se cambia una línea de SQL sin tocar las transformaciones. Staging
> guarda el dato **tal como vino** (trazabilidad); el DW guarda el dato **interpretado**.

**c) El hecho principal — la integración de las 3 fuentes**

```sql
INSERT INTO dw.fact_proyecto (...)
SELECT t.id_tiempo, pe.id_esquema, est.id_estado, p.titulo,
       p.investigador_principal, p.num_investigadores,
       p.num_investigadores >= 2                     -- es_colaborativo
FROM staging.stg_proyecto p                          -- ← FUENTE 1 (base)
JOIN dw.dim_tiempo t ON t.anio = p.anio
LEFT JOIN LATERAL (                                  -- ← FUENTE 2
    SELECT e.id_esquema FROM staging.stg_proyecto_esquema e
    WHERE e.anio = p.anio AND e.titulo_norm = p.titulo_norm
    ORDER BY e.id_esquema LIMIT 1
) pe ON TRUE
LEFT JOIN LATERAL (                                  -- ← FUENTE 3
    SELECT s.estado FROM staging.stg_proyecto_estado s
    WHERE s.anio = p.anio AND s.titulo_norm = p.titulo_norm
    ORDER BY s.estado LIMIT 1
) se ON TRUE
JOIN dw.dim_estado est
  ON est.estado = CASE WHEN se.estado IS NULL OR se.estado = 'I'
                       THEN 'Sin información' ELSE se.estado END;
```

Tres decisiones dentro de este bloque:

- **`LEFT JOIN LATERAL ... LIMIT 1`** en vez de un `JOIN` normal. Un `JOIN` normal
  **multiplicaría filas** si un proyecto apareciera en dos esquemas (posible por las
  inconsistencias del portal). El `LATERAL` con `LIMIT 1` garantiza **exactamente una fila
  por proyecto** — preserva el grano del hecho, que es la regla de oro del modelado
  dimensional.
- **`LEFT` y no `INNER`**: un proyecto sin esquema o sin estado **no se pierde**, entra con
  `NULL` / "Sin información". Con `INNER` desaparecerían silenciosamente 6 proyectos.
- **`p.num_investigadores >= 2`** produce directamente el booleano `es_colaborativo`.

**d) Esquemas huérfanos**

```sql
INSERT INTO dw.dim_esquema (id_esquema, esquema, categoria)
SELECT 1000 + ROW_NUMBER() OVER (ORDER BY esquema), esquema, 'Otros'
FROM (SELECT DISTINCT s.esquema FROM staging.stg_facultad_esquema s
      WHERE s.esquema IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM dw.dim_esquema e
                        WHERE UPPER(TRIM(e.esquema)) = UPPER(TRIM(s.esquema)))) faltantes;
```

Resuelve un problema real: hay esquemas que aparecen en la vista por facultad pero no en la
vista por esquema. Se les asigna un **ID sintético ≥ 1000** (los reales son < 200, así que
nunca chocan) en vez de descartarlos.

### `sql/etl/05_validaciones.sql` — la actividad 12

Siete consultas ejecutadas tras la carga:

| Regla | Qué comprueba | Resultado |
|---|---|---|
| V1 | Total de proyectos | 2,550 |
| V2 | Duplicados residuales por (año + título) | 0 |
| V3 | Hechos huérfanos (sin dimensión) | 0 |
| V4 | Cobertura de esquema financiero | 100.0 % |
| V5 | Cobertura de estado informado | 99.5 % |
| V6 | Distribución por grupo de estado | Informativa |
| V7 | Total del agregado por facultad | **2,232 = el del portal** ✔ |

> **V7 es la validación más valiosa:** compara contra una cifra **externa e independiente**
> (la que el portal publica). V1–V5 verifican coherencia interna, que es fácil de cumplir
> aunque el ETL esté mal. V7 verifica que el resultado corresponde con la realidad.

---

## 10. El modelo dimensional

**Archivo:** [sql/init/03_dw.sql](sql/init/03_dw.sql)

```
              dim_tiempo                    dim_esquema
          (anio, decada, periodo)      (esquema, categoria)
                    │                          │
                    └──────┐          ┌────────┘
                           ▼          ▼
                    ┌──────────────────────┐
     dim_estado ───►│    fact_proyecto     │
  (estado, grupo,   │  grano: 1 proyecto   │
    es_final)       │  ────────────────    │
                    │  num_investigadores  │
                    │  es_colaborativo     │
                    └──────────────────────┘

     dim_facultad ──►┌────────────────────────┐
   (facultad, area)  │ fact_facultad_esquema  │◄── dim_esquema
                     │ grano: facultad×esquema│
                     │  total_proyectos       │
                     └────────────────────────┘
```

### Por qué dos tablas de hechos

Porque tienen **grano distinto**, y mezclar granos es el error clásico del modelado:

- `fact_proyecto` → **un proyecto por fila** (2,550 filas)
- `fact_facultad_esquema` → **un total por facultad y esquema** (192 filas)

El portal **no publica la facultad de cada proyecto**, solo totales agregados. Meter ambos
en una tabla obligaría a inventar datos o a duplicar filas, inflando los conteos. Dos
hechos separados mantienen ambas verdades sin contaminarse.

### Las dimensiones y sus jerarquías

| Dimensión | Filas | Atributos derivados por el ETL |
|---|---|---|
| `dim_tiempo` | 14 | `decada` ('2020s'), `periodo` (Histórico / Reciente) |
| `dim_esquema` | 19 | `categoria` (6 grupos de negocio) |
| `dim_estado` | 8 | `grupo` (Activo/Finalizado/No ejecutado/En trámite/Sin información), `es_final` |
| `dim_facultad` | 18 | `area` (Biomédicas / Ingenierías / Sociales) |

**Todas las columnas de la derecha son valor agregado del ETL** — ninguna existe en el
portal. Son lo que convierte datos crudos en un modelo analítico.

---

## 11. El dashboard

**Script:** [scripts/generar_dashboard.py](scripts/generar_dashboard.py) → `dashboard/dashboard.html`

### Conexión al DW (actividad 14)

```python
DSN = "host=localhost port=5433 dbname=unsa_dw user=etl password=etl2026"
```

Una consulta construye un **cubo pre-agregado** (año × grupo de estado × categoría) y otra
el ranking por facultad. Los resultados se serializan a JSON y se **incrustan** en el HTML.

> **Por qué se incrusta el JSON en vez de consultar en vivo:** el dashboard queda
> autocontenido — un solo archivo que funciona sin Docker, sin red y sin servidor. Se puede
> enviar por correo o subir al repo y abrirlo en cualquier navegador. La contrapartida es
> que muestra los datos del momento en que se generó; para refrescarlo se re-ejecuta el
> script.

### Diseño de la visualización (actividad 15)

| Elemento | Decisión |
|---|---|
| KPIs | 5 tarjetas de indicador (el valor es el protagonista) |
| Evolución anual | Gráfico de líneas con área tenue y punto final etiquetado |
| Estado / Categoría / Facultad | Barras horizontales (permiten leer nombres largos) |
| Filtro de período | Una sola fila arriba; recalcula **todo** lo de abajo |
| Interactividad | Tooltip en cada marca + `<details>` con tabla de datos |
| Colores | Paleta validada para daltonismo; facultades coloreadas por área |
| Temas | Claro y oscuro (`prefers-color-scheme`) |

Tres criterios de accesibilidad aplicados: **un solo eje por gráfico** (nunca eje doble),
**cada gráfico tiene tabla de datos** (el color nunca es el único canal), y se **advierte
que 2026 está en curso** para que su menor volumen no se lea como caída.

---

## 12. Inventario de scripts

| Archivo | Rol | ¿Parte del ETL? |
|---|---|---|
| `scripts/descargar_fuentes.py` | Descarga los 47 CSV del portal → `data/raw/` | ✘ Preparación |
| `scripts/preparar_fuentes.py` | Construye F1, F2 y el seed de F3 | ✘ Preparación |
| `etl/t1_proyectos_csv.ktr` | **Fuente 1 → staging** | ✔ |
| `etl/t2_esquemas_excel.ktr` | **Fuente 2 → staging** | ✔ |
| `etl/t3_estados_facultades_bd.ktr` | **Fuente 3 → staging** | ✔ |
| `etl/job_etl_unsa.kjb` | **Orquestación** | ✔ |
| `sql/init/01..03` | Crea origen, staging y DW | ✔ (infraestructura) |
| `sql/etl/04_carga_dw.sql` | **Integración y carga del DW** | ✔ |
| `sql/etl/05_validaciones.sql` | Validación de integridad | ✔ |
| `scripts/etl_python.py` | Espejo del ETL sin Spoon | ✘ Verificación |
| `scripts/generar_dashboard.py` | DW → dashboard.html | ✔ Visualización |
| `scripts/generar_informe_docx.py` | Rellena la plantilla del informe | ✘ Entregable |
| `etl/abrir_spoon.bat` | Lanza Spoon con el Java correcto | ✘ Utilidad |

### Sobre `etl_python.py`

Replica **exactamente las mismas reglas** que las transformaciones (misma limpieza, misma
normalización, misma deduplicación) y ejecuta el mismo `04_carga_dw.sql`. Se creó para
validar el pipeline sin GUI y sirve como **documentación ejecutable** de las reglas: si
alguien no entiende qué hace un paso de Spoon, puede leer su equivalente en Python.

**La entrega oficial es Pentaho** (lo exige el enunciado); este script es respaldo.

---

## 13. Problemas encontrados y cómo se resolvieron

Problemas **reales** durante el desarrollo, con su causa y solución:

| Problema | Causa | Solución |
|---|---|---|
| El portal devolvía HTML vacío | Bloqueaba peticiones sin `User-Agent` de navegador | Añadir cabecera `User-Agent: Mozilla/5.0` |
| `curl` fallaba con exit 35 | Inspección TLS en la red | Usar `Invoke-WebRequest` con TLS 1.2 forzado |
| `pip` fallaba por certificados | Misma inspección TLS | `--trusted-host pypi.org --trusted-host files.pythonhosted.org` |
| `NotNullViolation` en `fact_facultad_esquema` | Esquemas presentes solo en la vista por facultad | IDs sintéticos ≥ 1000 en `dim_esquema` |
| Seguía fallando con otro valor | Los CSV por facultad traen fila de totales (`;258`) | Filtro `esquema IS NOT NULL AND TRIM(esquema) <> ''` |
| Los 6 proyectos "Enviado para revisión" no se pueden filtrar | **Bug del portal**: ese filtro devuelve los 2,576 | Se documenta; esos proyectos quedan "Sin información" (V5 = 99.5 %) |
| Totales que no cuadran (2,576 vs 2,577) | Inconsistencia entre vistas del portal | Se toma el export global como fuente de verdad y se valida contra V7 |

> El último es el más interesante para el informe: **es un problema de calidad de datos que
> el ETL no puede arreglar**, solo detectar y documentar. Ilustra por qué la validación
> contra fuentes externas (V7) importa más que la coherencia interna.

---

## Resumen: qué actividad del enunciado resuelve cada pieza

| Actividad | Dónde se resuelve |
|---|---|
| 1. Analizar fuentes | `descargar_fuentes.py` + secciones 1 y 4 |
| 2. Problemas de calidad | Sección 13 + notas en las transformaciones |
| 3. KPIs | `generar_dashboard.py` + [PLAN.md](PLAN.md) §4 |
| 4. Arquitectura ETL | Secciones 2 y 10 |
| 5. Diagrama de flujo | `job_etl_unsa.kjb` (vista en Spoon) |
| 6. Conexiones | Sección 3 — conexión `dw_postgres` |
| 7. Extracción | Pasos `CSV Input`, `Excel Input`, `Table Input` |
| 8. Limpieza | `Modified JavaScript Value` + `Unique Rows` |
| 9. Estandarización | `Modified JavaScript Value` (`titulo_norm`, tipos) |
| 10. Columnas calculadas | `Modified JavaScript Value` (`num_investigadores`, etc.) |
| 11. Integración | `04_carga_dw.sql` (LEFT JOIN LATERAL) |
| 12. Validación | `05_validaciones.sql` (7 reglas) |
| 13. Carga | `Table Output` + entrada SQL del job |
| 14. Conectar visualización | `generar_dashboard.py` (psycopg2) |
| 15. Diseñar dashboard | `dashboard/dashboard.html` |
| 16. Verificar | V7 contra el portal + sección 11 |
