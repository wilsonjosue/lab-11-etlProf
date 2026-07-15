-- VALIDACIONES DE CONSISTENCIA E INTEGRIDAD (Fase 2, actividad 12)
-- Se ejecutan tras la carga; toda consulta debe devolver el resultado esperado.

-- V1. Totales: el DW debe conservar los 2,576 proyectos del portal (sin duplicados)
SELECT 'V1 total_proyectos' AS regla, COUNT(*) AS valor FROM dw.fact_proyecto;

-- V2. Unicidad del grano: no debe haber proyectos repetidos (año + título)
SELECT 'V2 duplicados' AS regla, COUNT(*) AS valor FROM (
  SELECT id_tiempo, titulo FROM dw.fact_proyecto
  GROUP BY id_tiempo, titulo HAVING COUNT(*) > 1
) d;

-- V3. Integridad referencial: hechos sin dimensión de tiempo o estado (debe ser 0)
SELECT 'V3 huerfanos' AS regla, COUNT(*) AS valor
FROM dw.fact_proyecto f
LEFT JOIN dw.dim_tiempo t ON t.id_tiempo = f.id_tiempo
LEFT JOIN dw.dim_estado e ON e.id_estado = f.id_estado
WHERE t.id_tiempo IS NULL OR e.id_estado IS NULL;

-- V4. Cobertura de esquema financiero (esperado ~100%)
SELECT 'V4 pct_con_esquema' AS regla,
       ROUND(100.0 * COUNT(id_esquema) / COUNT(*), 1) AS valor
FROM dw.fact_proyecto;

-- V5. Cobertura de estado informado (esperado >99%: 6 proyectos reales sin estado)
SELECT 'V5 pct_estado_informado' AS regla,
       ROUND(100.0 * SUM(CASE WHEN e.grupo <> 'Sin información' THEN 1 ELSE 0 END) / COUNT(*), 1)
FROM dw.fact_proyecto f JOIN dw.dim_estado e USING (id_estado);

-- V6. Contraste con el agregado real del portal por estado (matriz año x estado)
SELECT e.grupo, COUNT(*) AS proyectos
FROM dw.fact_proyecto f JOIN dw.dim_estado e USING (id_estado)
GROUP BY e.grupo ORDER BY proyectos DESC;

-- V7. El hecho agregado facultad-esquema debe sumar 2,232 (total del portal)
SELECT 'V7 total_facultades' AS regla, SUM(total_proyectos) AS valor
FROM dw.fact_facultad_esquema;
