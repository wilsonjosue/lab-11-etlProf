# Guía de Ejecución — Lab 11: ETL y Visualización (Caso UNSA)

Cómo levantar y ejecutar todo el laboratorio, y **qué debe estar corriendo** para que
funcione. Verificado en Windows 10 con Docker 26, Java 17 y PDI CE 9.4.

---

## 1. Qué debe estar corriendo (y qué no)

Esta es la parte que más confunde. No todo tiene que estar "encendido" a la vez:

| Componente | ¿Debe estar corriendo? | Rol |
|---|---|---|
| **Docker Desktop** | ✅ **Sí, siempre** | Aloja PostgreSQL. Si está apagado, nada funciona |
| **Contenedor `unsa_etl_pg`** | ✅ **Sí, siempre** | Es la BD origen **y** el Data Warehouse |
| **Spoon (Pentaho)** | ⬜ Solo cuando ejecutas o editas el ETL | Herramienta de diseño; se cierra al terminar |
| **Python (.venv)** | ⬜ Solo al generar el dashboard | Script puntual; no es un servidor |
| **Dashboard HTML** | ⬜ No corre nada | Archivo estático; se abre en el navegador |

**La regla simple:** lo único que se mantiene corriendo es **Docker con su contenedor**.
Todo lo demás se ejecuta cuando lo necesitas y se cierra.

### Por qué Docker es imprescindible

El contenedor `unsa_etl_pg` contiene **tres esquemas** dentro de la misma base `unsa_dw`:

```
Contenedor unsa_etl_pg  (PostgreSQL 16, puerto 5433)
│
├── origen    ← FUENTE 3: simula el sistema transaccional del VRI
│              (proyecto_estado, facultad_esquema)
├── staging   ← zona de aterrizaje: Pentaho deja aquí los datos ya limpios
└── dw        ← DATA WAREHOUSE: modelo estrella (4 dimensiones + 2 hechos)
```

Pentaho **lee** de `origen`, **escribe** en `staging` y luego **carga** `dw`. Si el
contenedor está apagado, el job falla en la conexión y el dashboard no tiene de dónde leer.

### Flujo completo de un extremo a otro

```
data/fuentes/f1_proyectos_vri.csv ──┐
data/fuentes/f2_esquemas.xlsx ──────┼──► SPOON ──► staging ──► dw ──► dashboard.html
esquema origen (en el contenedor) ──┘   (Pentaho)            (SQL)     (navegador)
                                                    └── todo dentro de Docker ──┘
```

---

## 2. Requisitos (una sola vez)

| Software | Versión | Cómo se obtiene |
|---|---|---|
| Docker Desktop | 26+ | Instalador oficial |
| Python | 3.10+ | Ya instalado en la máquina |
| Java | 8, 11 o 17 | Ya instalado (Java 17 funciona con PDI 9.4) |
| **Pentaho PDI CE** | 9.4.0.0-343 | ZIP portable — **no se instala** |

**Pentaho ya está en `C:\pentaho\data-integration`.** Si necesitas reinstalarlo en otra
máquina, descarga `pdi-ce-9.4.0.0-343.zip` (368 MB) desde
[legacy-pentaho-ce releases](https://github.com/ambientelivre/legacy-pentaho-ce/releases/download/pdi-ce-9.4.0.0-343/pdi-ce-9.4.0.0-343.zip)
y descomprímelo en `C:\pentaho`.

> ⚠️ **No pongas Pentaho dentro de OneDrive.** Son 1.5 GB descomprimidos que
> OneDrive intentaría sincronizar. Por eso va en `C:\pentaho`.

---

## 3. Preparar el entorno (una sola vez)

```powershell
cd "c:\Users\danie\OneDrive\Documentos\Lab-TI-proyectos\Lab-11-ETL"

# Entorno virtual de Python (aislado, no toca el Python del sistema)
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

Si `pip` falla por certificados (redes con inspección TLS), añade:
```powershell
.\.venv\Scripts\pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org -r requirements.txt
```

---

## 4. Ejecución paso a paso

### Paso 1 — Levantar la base de datos

```powershell
cd "c:\Users\danie\OneDrive\Documentos\Lab-TI-proyectos\Lab-11-ETL"
docker compose up -d
docker compose ps
```

Debe mostrar `unsa_etl_pg ... Up (healthy)`. **Espera a que diga `healthy`**, no solo `Up`.

La primera vez, Docker ejecuta automáticamente los scripts de `sql/init/` y crea los tres
esquemas con la fuente 3 ya cargada (2,570 + 210 filas). No hay que hacer nada más.

### Paso 2 — Abrir Spoon

Doble clic en:
```
C:\pentaho\data-integration\Spoon.bat
```

Tarda ~1 minuto la primera vez. Alternativa: [etl/abrir_spoon.bat](etl/abrir_spoon.bat)
(útil si necesitas forzar un JDK 11 portable).

### Paso 3 — Abrir el Job

**File → Open** →
```
c:\Users\danie\OneDrive\Documentos\Lab-TI-proyectos\Lab-11-ETL\etl\job_etl_unsa.kjb
```

Verás el flujo: `START → T1 Proyectos (CSV) → T2 Esquemas (Excel) → T3 Estados y Facultades (BD) → Integrar y cargar DW → Éxito`

📸 **Captura 1** → diagrama del flujo ETL (Fase 1, actividad 5)

### Paso 4 — Probar la conexión

Panel izquierdo → pestaña **View** → **Database connections** → doble clic en
`dw_postgres` → botón **Test**.

Debe decir *"Connection tested successfully"*.

| Parámetro | Valor |
|---|---|
| Host | `localhost` |
| Puerto | `5433` |
| Base de datos | `unsa_dw` |
| Usuario | `etl` |
| Contraseña | `etl2026` |

📸 **Captura 2** → configuración de conexiones (actividad 6)

> El puerto es **5433**, no el 5432 estándar. Es a propósito, para no chocar si tienes
> un PostgreSQL instalado localmente.

### Paso 5 — Revisar las transformaciones

**File → Open** cada una:

| Archivo | Qué demuestra | Actividades |
|---|---|---|
| `etl/t1_proyectos_csv.ktr` | CSV → limpieza → dedupe → staging | 7, 8, 10 |
| `etl/t2_esquemas_excel.ktr` | Excel → estandarizar → staging | 7, 9 |
| `etl/t3_estados_facultades_bd.ktr` | PostgreSQL → staging | 7, 8 |

📸 **Capturas 3, 4, 5** → extracción, limpieza, estandarización

> **Tip:** doble clic en el paso **"Limpiar y derivar campos"** de `t1` para ver el
> código de limpieza (trim, mayúsculas, cálculo de `num_investigadores`). Es una
> captura muy buena para la sección de calidad de datos del informe.

### Paso 6 — Ejecutar el Job

Vuelve a la pestaña de `job_etl_unsa.kjb` → **F9** (o ▶ Run) → **Run**.

Abajo aparece el log. Al terminar, cada paso debe tener un ✓ verde.

📸 **Captura 6** → job ejecutado con ✓ verdes y log (actividades 11, 12, 13)

### Paso 7 — Verificar la carga

```powershell
docker exec unsa_etl_pg psql -U etl -d unsa_dw -c "SELECT COUNT(*) FROM dw.fact_proyecto;"
```

Resultado esperado: **2550**.

### Paso 8 — Generar el Dashboard

```powershell
cd "c:\Users\danie\OneDrive\Documentos\Lab-TI-proyectos\Lab-11-ETL"
.\.venv\Scripts\python scripts\generar_dashboard.py
start dashboard\dashboard.html
```

📸 **Captura 7** → dashboard completo (Fase 3, actividades 14, 15, 16)
📸 **Captura 8** → dashboard con un filtro de período aplicado (demuestra interactividad)

---

## 5. Resultados esperados

Si todo salió bien, el DW debe contener exactamente:

| Tabla | Filas |
|---|---|
| `dw.fact_proyecto` | 2,550 |
| `dw.fact_facultad_esquema` | 192 |
| `dw.dim_tiempo` | 14 |
| `dw.dim_esquema` | 19 |
| `dw.dim_estado` | 8 |
| `dw.dim_facultad` | 18 |

**Validaciones** (actividad 12) — ejecuta `sql/etl/05_validaciones.sql` desde pgAdmin, o
simplemente `.\.venv\Scripts\python scripts\etl_python.py` que las imprime al final:

| Regla | Esperado |
|---|---|
| V1 Total de proyectos | 2,550 (= 2,576 del portal − 26 duplicados) |
| V2 Duplicados residuales | 0 |
| V3 Hechos huérfanos | 0 |
| V4 Cobertura de esquema | 100.0 % |
| V5 Cobertura de estado | 99.5 % |
| V7 Total por facultad | 2,232 (coincide con el portal ✔) |

---

## 6. Si algo falla

| Síntoma | Causa | Solución |
|---|---|---|
| Spoon se cierra al abrir | Java incompatible | Descarga [JDK 11 portable](https://adoptium.net/temurin/releases/?version=11&os=windows&arch=x64&package=jdk) (ZIP), descomprime como `C:\pentaho\jdk11`, y usa `etl/abrir_spoon.bat` |
| `Connection refused` en el Test | Docker apagado | `docker compose up -d` y espera el `healthy` |
| El job falla en T1 | Ruta del CSV | El `.ktr` usa `${Internal.Entry.Current.Directory}`; abre el job desde su carpeta, no lo muevas |
| `port 5433 already allocated` | Puerto ocupado | Cambia el puerto en `docker-compose.yml` y en la conexión de Spoon |
| El dashboard sale vacío | DW sin cargar | Ejecuta primero el job (Paso 6) |
| Quiero empezar de cero | — | `docker compose down -v` y luego `docker compose up -d` (recrea todo) |

---

## 7. Reproducir en otra máquina

```powershell
# 1. Clonar
git clone <repo> && cd Lab-11-ETL

# 2. Entorno Python
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt

# 3. Base de datos (se auto-inicializa con los datos)
docker compose up -d

# 4. Pentaho: descomprimir pdi-ce-9.4.0.0-343.zip en C:\pentaho
#    y abrir etl/job_etl_unsa.kjb en Spoon → F9

# 5. Dashboard
.\.venv\Scripts\python scripts\generar_dashboard.py
```

**No necesitas conexión a internet ni que el portal del VRI esté disponible:** el
snapshot de datos (`data/raw/`, 47 CSV del 14/07/2026) está versionado en el repositorio.

Para refrescar los datos desde el portal:
```powershell
.\.venv\Scripts\python scripts\descargar_fuentes.py    # baja el snapshot nuevo
.\.venv\Scripts\python scripts\preparar_fuentes.py     # regenera F1, F2 y el seed de F3
docker compose down -v; docker compose up -d           # recarga la BD origen
```

---

## 8. Vía alternativa sin Pentaho

`scripts/etl_python.py` replica **exactamente las mismas reglas** que las
transformaciones de Spoon (misma limpieza, misma deduplicación, mismo SQL de carga).
Sirve para validar el pipeline sin abrir la GUI:

```powershell
.\.venv\Scripts\python scripts\etl_python.py
```

Para la entrega del curso usa **Pentaho** (es lo que exige el enunciado); este script es
respaldo y verificación.
