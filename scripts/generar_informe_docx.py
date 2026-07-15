# -*- coding: utf-8 -*-
r"""
Rellena la plantilla oficial "Plantilla de Lab 11-TI.docx" con la resolución del
Ejercicio 2 (caso UNSA), insertando las capturas de img/.

Uso:  .\.venv\Scripts\python scripts\generar_informe_docx.py
Salida: informe/Informe Lab 11 - ETL y Visualizacion (Ejercicio 2).docx
"""
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "img"
PLANTILLA = ROOT / "Plantilla de Lab 11-TI.docx"
SALIDA = ROOT / "informe" / "Informe Lab 11 - ETL y Visualizacion (Ejercicio 2).docx"

FUENTE = "Times New Roman"
GRIS = RGBColor(0x44, 0x44, 0x44)


# ─────────────────────────── utilidades de formato ───────────────────────────
def _fmt(run, size=12, bold=False, italic=False, color=None):
    run.font.name = FUENTE
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color:
        run.font.color.rgb = color
    # asegura la fuente también para caracteres no-latinos
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        rfonts.set(qn(attr), FUENTE)
    return run


def insertar_despues(par, texto="", size=12, bold=False, italic=False,
                     align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=0, space_after=4,
                     color=None, sangria=None):
    """Crea un párrafo nuevo justo después de `par` y devuelve el nuevo párrafo."""
    nuevo = par.insert_paragraph_before(texto)          # se inserta antes...
    par._p.addnext(nuevo._p)                            # ...y se mueve después
    nuevo.style = par.style
    nuevo.alignment = align
    nuevo.paragraph_format.space_before = Pt(space_before)
    nuevo.paragraph_format.space_after = Pt(space_after)
    if sangria:
        nuevo.paragraph_format.left_indent = Inches(sangria)
    if nuevo.runs:
        _fmt(nuevo.runs[0], size, bold, italic, color)
    return nuevo


class Escritor:
    """Escribe secuencialmente después de un párrafo ancla."""

    def __init__(self, ancla):
        self.ancla = ancla

    def p(self, texto="", **kw):
        self.ancla = insertar_despues(self.ancla, texto, **kw)
        return self.ancla

    def h(self, texto, size=12):
        return self.p(texto, size=size, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT,
                      space_before=10, space_after=5)

    def rich(self, partes, **kw):
        """partes = [(texto, bold, italic), ...] en un mismo párrafo."""
        par = self.p("", **kw)
        for texto, bold, italic in partes:
            _fmt(par.add_run(texto), kw.get("size", 12), bold, italic)
        return par

    def bullet(self, texto, bold_hasta=None):
        par = self.p("", align=WD_ALIGN_PARAGRAPH.JUSTIFY, sangria=0.3, space_after=3)
        _fmt(par.add_run("• "), 12)
        if bold_hasta:
            _fmt(par.add_run(bold_hasta), 12, bold=True)
        _fmt(par.add_run(texto), 12)
        return par

    def imagen(self, archivo, ancho, caption):
        par = self.p("", align=WD_ALIGN_PARAGRAPH.CENTER, space_before=6, space_after=2)
        par.add_run().add_picture(str(IMG / archivo), width=Inches(ancho))
        cap = self.p(caption, size=9, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER,
                     space_after=8, color=GRIS)
        return cap

    def tabla(self, cabecera, filas, anchos):
        """Inserta una tabla con bordes después del ancla."""
        tbl = self.ancla._parent.add_table(rows=1 + len(filas), cols=len(cabecera))
        self.ancla._p.addnext(tbl._tbl)

        # bordes
        tblPr = tbl._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{lado}")
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:color"), "999999")
            borders.append(el)
        tblPr.append(borders)

        for ci, texto in enumerate(cabecera):
            celda = tbl.rows[0].cells[ci]
            celda.width = Inches(anchos[ci])
            par = celda.paragraphs[0]
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.space_after = Pt(2)
            _fmt(par.add_run(texto), 10, bold=True)
            sombra = OxmlElement("w:shd")
            sombra.set(qn("w:fill"), "E8E8E8")
            celda._tc.get_or_add_tcPr().append(sombra)

        for ri, fila in enumerate(filas, start=1):
            for ci, texto in enumerate(fila):
                celda = tbl.rows[ri].cells[ci]
                celda.width = Inches(anchos[ci])
                par = celda.paragraphs[0]
                par.alignment = (WD_ALIGN_PARAGRAPH.CENTER if ci and len(texto) < 12
                                 else WD_ALIGN_PARAGRAPH.LEFT)
                par.paragraph_format.space_after = Pt(2)
                _fmt(par.add_run(texto), 10)

        # párrafo de respiro tras la tabla, y el ancla pasa a ser él
        respiro = self.ancla.insert_paragraph_before("")
        tbl._tbl.addnext(respiro._p)
        respiro.paragraph_format.space_after = Pt(4)
        self.ancla = respiro
        return tbl


# ────────────────────────────── contenido ──────────────────────────────
def escribir_ejercicio(cell):
    w = Escritor(cell.paragraphs[-1])

    w.p("Ejercicio 2. Caso empresarial: Dashboard Ejecutivo de Proyectos de "
        "Investigación de la UNSA", size=12, bold=True,
        align=WD_ALIGN_PARAGRAPH.LEFT, space_before=4, space_after=6)

    w.p("La Universidad Nacional de San Agustín requiere consolidar la información de "
        "sus proyectos de investigación —hoy dispersa en distintas vistas y formatos del "
        "portal del Vicerrectorado de Investigación (VRI)— en un repositorio único que "
        "alimente un Dashboard Ejecutivo. Se implementó el proceso ETL con Pentaho Data "
        "Integration (Kettle), cargando un Data Warehouse dimensional en PostgreSQL "
        "desplegado con Docker, sobre el cual se construyó el dashboard. Se trabajó con "
        "datos reales del portal: 2,576 proyectos registrados entre 1964 y 2026 "
        "(snapshot del 14/07/2026).")

    # ── FASE 1 ──
    w.h("FASE 1. ANÁLISIS Y DISEÑO")

    w.h("1. Análisis de las fuentes de datos", size=11)
    w.p("Se identificó que las vistas del portal del VRI exponen endpoints de exportación "
        "en formato CSV, lo que permitió extraer la información real. A partir de ese "
        "snapshot se conformaron tres fuentes heterogéneas, cumpliendo el requisito de "
        "integración de múltiples orígenes:")
    w.tabla(
        ["Fuente", "Formato", "Contenido / Atributos", "Registros"],
        [["F1 – Proyectos", "CSV (delimitado por «;», UTF-8)",
          "Año, título del proyecto, investigadores", "2,576"],
         ["F2 – Esquemas financieros", "Excel (.xlsx, 2 hojas)",
          "Año, título, investigadores, id_esquema, esquema financiero (19 esquemas)", "2,576"],
         ["F3 – Base de datos", "PostgreSQL (esquema «origen»)",
          "proyecto_estado (año, título, estado) y facultad_esquema (facultad, esquema, total)",
          "2,570 + 210"]],
        [1.3, 1.4, 2.6, 0.9])
    w.p("La relación entre las fuentes se establece por la pareja de atributos "
        "(año + título del proyecto), que actúa como clave natural de integración, dado "
        "que el portal no publica un identificador único de proyecto.")

    w.h("2. Problemas de calidad de los datos identificados", size=11)
    w.p("Todos los problemas listados son reales del portal, no simulados:")
    w.tabla(
        ["Problema", "Evidencia detectada", "Tratamiento en el ETL"],
        [["Registros duplicados", "26 proyectos repetidos por (año + título)",
          "Deduplicación con los pasos Sort Rows + Unique Rows"],
         ["Errores de captura", "8 proyectos con estado «I», código sin significado documentado",
          "Normalización a «Sin información» en la carga del DW"],
         ["Valores nulos", "6 proyectos sin estado (el filtro «Enviado para revisión» del "
          "portal está averiado); 344 proyectos sin facultad asignada",
          "Se conservan con estado «Sin información»; se mide su cobertura"],
         ["Formatos inconsistentes", "Títulos con distinta capitalización y espacios múltiples",
          "Estandarización: trim, colapso de espacios y titulo_norm en mayúsculas"],
         ["Campo multivaluado", "Investigadores concatenados con «;» en un solo atributo",
          "Derivación de investigador_principal y num_investigadores"],
         ["Inconsistencia entre vistas", "La vista por esquema totaliza 2,577 y la global "
          "2,576; los CSV por facultad incluyen una fila de totales sin nombre de esquema",
          "Filtrado de filas de totales y conciliación en un único valor auditado"]],
        [1.3, 2.6, 2.3])

    w.h("3. Requerimientos de información e indicadores (KPIs)", size=11)
    w.p("Se definieron los siguientes indicadores para responder a las preguntas de "
        "negocio del Vicerrectorado:")
    w.bullet("volumen total de la actividad científica acumulada.", "Proyectos registrados: ")
    w.bullet("cartera vigente (en ejecución o en proceso de cierre).", "Proyectos activos: ")
    w.bullet("porcentaje de proyectos cerrados sobre el total.", "Tasa de finalización: ")
    w.bullet("porcentaje de proyectos con dos o más investigadores.",
             "Proyectos colaborativos: ")
    w.bullet("tamaño medio de los equipos de investigación.",
             "Investigadores por proyecto: ")
    w.bullet("identificación de tendencias y puntos de quiebre.",
             "Evolución anual de proyectos: ")
    w.bullet("ranking de producción por unidad académica.", "Proyectos por facultad: ")
    w.bullet("distribución de la cartera por tipo de financiamiento.",
             "Proyectos por categoría de esquema financiero: ")

    w.h("4. Arquitectura del proceso ETL", size=11)
    w.p("La arquitectura se organiza en tres capas. Los orígenes (CSV, Excel y la base "
        "de datos transaccional) son extraídos por tres transformaciones de Pentaho que "
        "limpian y estandarizan los datos y los depositan en un área de staging. Un paso "
        "SQL integra las tres fuentes por (año + título normalizado) y carga el modelo "
        "dimensional. Finalmente, la herramienta de visualización consulta el Data "
        "Warehouse. Los tres esquemas (origen, staging y dw) residen en un contenedor "
        "PostgreSQL gestionado con Docker, lo que garantiza la reproducibilidad del "
        "laboratorio en cualquier equipo.")
    w.p("El destino es un modelo dimensional en estrella compuesto por el hecho "
        "fact_proyecto (grano: un proyecto de investigación, con las medidas "
        "num_investigadores y es_colaborativo), el hecho agregado fact_facultad_esquema, "
        "y cuatro dimensiones: dim_tiempo (año, década, período), dim_esquema (19 "
        "esquemas agrupados en 6 categorías), dim_estado (8 estados agrupados en 5 "
        "grupos) y dim_facultad (18 facultades agrupadas en 3 áreas académicas).")

    w.h("5. Diagrama del flujo ETL", size=11)
    w.p("El proceso se orquesta mediante el job job_etl_unsa.kjb, que ejecuta "
        "secuencialmente las tres transformaciones de extracción y el paso de "
        "integración y carga del Data Warehouse:")
    w.imagen("img1.png", 6.0,
             "Figura 1. Diagrama del flujo ETL: job job_etl_unsa en Pentaho Spoon.")

    # ── FASE 2 ──
    w.h("FASE 2. IMPLEMENTACIÓN DEL PROCESO ETL EN PENTAHO")

    w.h("6. Configuración de las conexiones a las fuentes de datos", size=11)
    w.p("Se configuró la conexión dw_postgres de tipo PostgreSQL (Native JDBC) contra el "
        "contenedor Docker: host localhost, puerto 5433, base de datos unsa_dw, usuario "
        "etl. Se emplea el puerto 5433 para evitar conflictos con instalaciones locales "
        "de PostgreSQL. La prueba de conexión resultó satisfactoria:")
    w.imagen("img2.png", 5.0,
             "Figura 2. Conexión dw_postgres verificada («Connection tested successfully»).")

    w.h("7. Extracción de la información desde todas las fuentes", size=11)
    w.p("Se implementó una transformación por cada fuente. La transformación "
        "t1_proyectos_csv extrae la Fuente 1 mediante el paso CSV Input, aplica la "
        "limpieza y estandarización, elimina duplicados y carga el área de staging:")
    w.imagen("img3.png", 6.0,
             "Figura 3. Transformación t1_proyectos_csv (Fuente 1 – archivo CSV).")
    w.p("La transformación t2_esquemas_excel extrae la Fuente 2 con el paso Excel Input "
        "desde la hoja proyectos_esquema y estandariza el título para permitir su "
        "posterior integración con la Fuente 1:")
    w.imagen("img4.png", 6.0,
             "Figura 4. Transformación t2_esquemas_excel (Fuente 2 – libro Excel).")
    w.p("La transformación t3_estados_facultades_bd extrae la Fuente 3 con dos pasos "
        "Table Input contra el esquema origen de la base de datos, alimentando en "
        "paralelo las tablas de estados y del agregado por facultad:")
    w.imagen("img5.png", 5.5,
             "Figura 5. Transformación t3_estados_facultades_bd (Fuente 3 – PostgreSQL).")

    w.h("8, 9 y 10. Limpieza, estandarización y columnas calculadas", size=11)
    w.p("Estas tres actividades se resuelven en el paso Modified JavaScript Value de "
        "cada transformación. La limpieza aplica trim y colapso de espacios múltiples y "
        "descarta los registros inválidos (año o título nulos) mediante "
        "SKIP_TRANSFORMATION. La estandarización convierte el año a entero y genera "
        "titulo_norm en mayúsculas, que actúa como clave de integración entre las tres "
        "fuentes. Finalmente se derivan las columnas calculadas requeridas para el "
        "análisis: investigador_principal y num_investigadores, obtenidas al separar el "
        "campo multivaluado de investigadores por el carácter «;».")
    w.imagen("img8.png", 4.6,
             "Figura 6. Paso «Limpiar y derivar campos»: código de limpieza, "
             "estandarización y generación de atributos calculados.")

    w.h("11. Integración de la información de las diferentes fuentes", size=11)
    w.p("La integración se realiza en el paso SQL del job (script 04_carga_dw.sql), que "
        "une las tres fuentes en staging por la clave (año + titulo_norm) mediante joins "
        "laterales, poblando primero las dimensiones y luego los hechos. Los esquemas "
        "financieros presentes únicamente en la vista por facultad —una inconsistencia "
        "real del portal— se incorporan a la dimensión con identificadores sintéticos "
        "para no perder información.")

    w.h("12. Validación de la consistencia e integridad", size=11)
    w.p("Se definieron siete reglas de validación (script 05_validaciones.sql), "
        "ejecutadas tras cada carga:")
    w.tabla(
        ["Regla", "Descripción", "Resultado obtenido"],
        [["V1", "Total de proyectos cargados en el Data Warehouse", "2,550"],
         ["V2", "Duplicados residuales por (año + título)", "0"],
         ["V3", "Hechos huérfanos sin dimensión asociada", "0"],
         ["V4", "Cobertura de esquema financiero", "100.0 %"],
         ["V5", "Cobertura de estado de seguimiento informado", "99.5 %"],
         ["V7", "Total del hecho agregado por facultad", "2,232 (coincide con el portal)"]],
        [0.6, 3.4, 2.2])
    w.p("El total de 2,550 proyectos corresponde a los 2,576 registros publicados por el "
        "portal menos los 26 duplicados eliminados, y el valor de 2,232 coincide "
        "exactamente con el total por facultad publicado por el VRI, lo que confirma la "
        "integridad del conjunto de datos obtenido.")

    w.h("13. Carga de los datos en el Data Warehouse", size=11)
    w.p("La ejecución del job completa el proceso sin errores. El log confirma el "
        "procesamiento de 2,570 registros de estados y 192 del agregado por facultad "
        "(I=0, E=0), y la finalización correcta de todas las entradas del job "
        "(result=[true]):")
    w.imagen("img6.png", 5.4,
             "Figura 7. Ejecución completa del job con el registro de resultados "
             "(«Job execution finished»).")

    # ── FASE 3 ──
    w.h("FASE 3. VISUALIZACIÓN DE DATOS")

    w.h("14. Conexión de la herramienta de visualización al Data Warehouse", size=11)
    w.p("Atendiendo a la indicación del docente de no emplear Power BI, el Dashboard "
        "Ejecutivo se construyó como una aplicación HTML interactiva y autocontenida. El "
        "script generar_dashboard.py se conecta al Data Warehouse mediante psycopg2, "
        "consulta los hechos y dimensiones, y genera el tablero. Esta solución no "
        "requiere licencias, funciona sin conexión y se visualiza en cualquier navegador.")

    w.h("15. Diseño del Dashboard Ejecutivo", size=11)
    w.p("El dashboard presenta los cinco KPIs definidos en tarjetas de indicador, "
        "acompañados de un gráfico de líneas para la evolución anual y gráficos de "
        "barras para los rankings por estado, categoría de esquema financiero y "
        "facultad. Incluye un filtro de período (todo el histórico, 2016–2026 y últimos "
        "cinco años) que recalcula todos los indicadores, información emergente al pasar "
        "el cursor sobre cada marca y una vista de tabla accesible en cada gráfico. La "
        "paleta de colores fue validada para daltonismo.")
    w.imagen("img7.png", 5.6,
             "Figura 8. Dashboard Ejecutivo de Proyectos de Investigación de la UNSA.")

    w.h("16. Verificación de las visualizaciones", size=11)
    w.p("Se contrastaron las cifras del dashboard contra las publicadas por el portal, "
        "confirmando su correcta representación (el total por facultad coincide en "
        "2,232). Las visualizaciones permiten responder las preguntas de negocio "
        "planteadas:")
    w.bullet("los máximos se registran en 2016 (464 proyectos) y 2019 (393), con una "
             "caída sostenida durante 2020–2022 —mínimo de 105 proyectos— y una "
             "recuperación clara desde 2023 (186, 238 y 215 proyectos).",
             "Evolución de la actividad científica: ")
    w.bullet("la Facultad de Ingeniería de Producción y Servicios lidera con 489 "
             "proyectos, seguida de Ciencias Biológicas (347) y Ciencias Naturales y "
             "Formales (258); el área de Ingenierías concentra la mayor producción.",
             "Concentración por facultad: ")
    w.bullet("predominan las categorías Publicación con afiliación UNSA (999) y Tesis "
             "(648), mientras que la Investigación básica y aplicada suma 450 proyectos.",
             "Distribución del financiamiento: ")
    w.bullet("el 53 % de la cartera está finalizada y el 29 % activa; sin embargo, 332 "
             "proyectos (13 %) fueron anulados o cancelados, concentrados en el período "
             "2016–2021.", "Estado de la cartera: ")
    w.bullet("el 45.5 % de los proyectos son colaborativos, con un promedio de 2.7 "
             "investigadores por proyecto.", "Colaboración: ")


def escribir_cuestionario(cell):
    pars = cell.paragraphs

    # Respuesta 1 (va tras el párrafo de la pregunta 1)
    w1 = Escritor(pars[1])
    w1.p("Un proceso ETL sin mecanismos adecuados de limpieza, validación e integración "
         "expone a la empresa a cuatro riesgos principales. En primer lugar, decisiones "
         "erróneas basadas en cifras infladas o contradictorias, dado que los duplicados "
         "y las inconsistencias entre sistemas heredados se propagan hasta los informes "
         "directivos. En segundo lugar, la pérdida de confianza de la alta gerencia en "
         "el sistema de Inteligencia de Negocios: basta que un indicador no cuadre con "
         "el dato operativo para que todo el tablero quede desacreditado. En tercer "
         "lugar, costos operativos por reprocesos y conciliaciones manuales que anulan "
         "el ahorro esperado de la automatización. Finalmente, riesgos de cumplimiento y "
         "reputación cuando la información errónea se publica o se reporta a entes "
         "reguladores.")
    w1.p("Un ejemplo concreto se presenta en este mismo laboratorio. El portal del VRI "
         "de la UNSA publica el total de proyectos en dos vistas distintas: la vista por "
         "esquema financiero totaliza 2,577 proyectos, mientras que la exportación "
         "global entrega 2,576; adicionalmente, 26 registros están duplicados y 8 "
         "presentan el código de estado «I», que no corresponde a ningún estado "
         "documentado. Si el Vicerrectorado elaborara su memoria anual tomando "
         "directamente cualquiera de esas vistas, reportaría cifras distintas en "
         "documentos oficiales de la misma institución y contabilizaría proyectos "
         "inexistentes. Al incorporar reglas de deduplicación, normalización de estados "
         "y validación de integridad en el ETL, el Data Warehouse entrega una única "
         "cifra auditada y trazable —2,550 proyectos—, verificada además contra el total "
         "por facultad publicado por el portal (2,232).")

    # Respuesta 2 (va tras el párrafo de la pregunta 2)
    w2 = Escritor(cell.paragraphs[6])
    w2.p("El diseño de un tablero ejecutivo determina en gran medida la calidad de las "
         "decisiones que habilita, porque la alta gerencia dispone de poco tiempo y "
         "actúa sobre lo que el tablero hace visible. Un buen diseño influye "
         "positivamente cuando prioriza pocos indicadores accionables en lugar de "
         "saturar la pantalla, selecciona el gráfico adecuado a cada pregunta —líneas "
         "para evolución temporal, barras para comparar rankings, tarjetas para valores "
         "únicos—, aporta el contexto necesario para interpretar la cifra y permite "
         "profundizar mediante filtros para pasar del «qué» al «por qué».")
    w2.p("Por el contrario, un mal diseño induce decisiones incorrectas. Los ejes dobles "
         "o truncados exageran tendencias inexistentes; los gráficos circulares con "
         "categorías de valor similar impiden comparar; el uso arbitrario del color "
         "oculta lo relevante o sugiere alertas donde no las hay; y la ausencia de "
         "contexto lleva a leer un dato parcial como definitivo. En el dashboard "
         "desarrollado se aplicaron estos criterios: se emplea un único eje por gráfico, "
         "una paleta validada para daltonismo, etiquetas directas sobre las marcas, "
         "tablas de datos accesibles como alternativa a la lectura visual, y se advierte "
         "explícitamente que 2026 es un año en curso, evitando que su menor volumen se "
         "interprete como una caída de la actividad científica.")


def escribir_conclusiones(cell):
    w = Escritor(cell.paragraphs[-1])
    conclusiones = [
        "Se diseñó e implementó un proceso ETL completo con Pentaho Data Integration que "
        "integra tres fuentes heterogéneas —un archivo CSV, un libro Excel y una base de "
        "datos PostgreSQL— en un Data Warehouse dimensional único, cumpliendo la "
        "totalidad de las dieciséis actividades planteadas en el enunciado.",
        "El trabajo con datos reales del portal del VRI evidenció que la calidad de los "
        "datos es el principal desafío de un proyecto de Inteligencia de Negocios: se "
        "detectaron y trataron duplicados, códigos de estado inválidos, valores nulos, "
        "campos multivaluados y totales contradictorios entre vistas oficiales, lo que "
        "confirma la afirmación de Kimball sobre el peso del ETL en el esfuerzo total.",
        "El modelado dimensional en estrella permitió responder las preguntas de negocio "
        "con consultas simples y un rendimiento adecuado, y las siete reglas de "
        "validación aportaron una verificación objetiva de la integridad de la carga, "
        "contrastada satisfactoriamente contra las cifras publicadas por la institución.",
        "El Dashboard Ejecutivo demostró que la visualización aporta valor solo cuando se "
        "sustenta en datos limpios: los indicadores obtenidos revelaron patrones "
        "accionables, como la caída de la actividad científica durante 2020–2022 y su "
        "recuperación desde 2023, o la elevada tasa de proyectos anulados en el período "
        "2016–2021.",
        "El uso de Docker para desplegar la base de datos y de un snapshot versionado de "
        "las fuentes garantiza que el laboratorio sea reproducible en cualquier equipo "
        "sin depender de la disponibilidad del portal, lo que constituye una buena "
        "práctica extrapolable a entornos productivos.",
    ]
    for i, texto in enumerate(conclusiones, 1):
        par = w.p("", align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=6)
        _fmt(par.add_run(f"{i}. "), 12, bold=True)
        _fmt(par.add_run(texto), 12)


def escribir_referencias(cell):
    refs = [
        "R. Kimball y M. Ross, The Data Warehouse Toolkit: The Definitive Guide to "
        "Dimensional Modeling, 3.ª ed. Indianápolis, EE. UU.: Wiley, 2013.",
        "W. H. Inmon, Building the Data Warehouse, 4.ª ed. Indianápolis, EE. UU.: Wiley, 2005.",
        "E. R. Tufte, The Visual Display of Quantitative Information, 2.ª ed. Cheshire, "
        "EE. UU.: Graphics Press, 2001.",
        "T. C. Redman, Data Driven: Profiting from Your Most Important Business Asset. "
        "Boston, EE. UU.: Harvard Business Press, 2008.",
        "Universidad Nacional de San Agustín, «Proyectos – Sistema de información de "
        "investigación», Vicerrectorado de Investigación. [En línea]. Disponible en: "
        "https://proyectos-vri.unsa.edu.pe/informacion-investigacion/. [Accedido: 14-jul-2026].",
        "Hitachi Vantara, «Pentaho Data Integration». [En línea]. Disponible en: "
        "https://docs.pentaho.com/. [Accedido: 14-jul-2026].",
        "The PostgreSQL Global Development Group, «PostgreSQL 16 Documentation». [En "
        "línea]. Disponible en: https://www.postgresql.org/docs/. [Accedido: 14-jul-2026].",
    ]
    par0 = cell.paragraphs[0]
    for r in par0.runs:                       # limpia el marcador "[1]"
        r.text = ""
    par0.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    par0.paragraph_format.space_after = Pt(4)
    _fmt(par0.add_run("[1] "), 10, bold=True)
    _fmt(par0.add_run(refs[0]), 10)

    w = Escritor(par0)
    for i, texto in enumerate(refs[1:], start=2):
        par = w.p("", align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=4)
        _fmt(par.add_run(f"[{i}] "), 10, bold=True)
        _fmt(par.add_run(texto), 10)


def main() -> None:
    doc = Document(str(PLANTILLA))
    t = doc.tables[1]

    escribir_ejercicio(t.rows[1].cells[0])
    escribir_cuestionario(t.rows[2].cells[0])
    escribir_conclusiones(t.rows[3].cells[0])
    escribir_referencias(doc.tables[3].rows[1].cells[0])

    SALIDA.parent.mkdir(exist_ok=True)
    doc.save(str(SALIDA))
    print(f"OK -> {SALIDA.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
