-- CARGA DEL DATA WAREHOUSE desde staging (lo ejecuta el job de Pentaho
-- como último paso, o scripts/etl_python.py en la vía sin Pentaho).
BEGIN;

TRUNCATE dw.fact_proyecto, dw.fact_facultad_esquema RESTART IDENTITY;
DELETE FROM dw.dim_tiempo; DELETE FROM dw.dim_esquema;
DELETE FROM dw.dim_estado; DELETE FROM dw.dim_facultad;

-- ── Dimensión tiempo ────────────────────────────────────────────────────────
INSERT INTO dw.dim_tiempo (anio, decada, periodo)
SELECT DISTINCT anio,
       (anio/10*10)::TEXT || 's',
       CASE WHEN anio >= 2016 THEN 'Reciente (>=2016)' ELSE 'Histórico' END
FROM staging.stg_proyecto
WHERE anio IS NOT NULL
ORDER BY 1;

-- ── Dimensión esquema financiero (categoría de negocio derivada) ───────────
INSERT INTO dw.dim_esquema (id_esquema, esquema, categoria)
SELECT DISTINCT id_esquema, esquema,
       CASE
         WHEN id_esquema IN (91, 95, 105, 109, 114, 98, 96) THEN 'Investigación'
         WHEN id_esquema IN (89, 93, 94, 113)               THEN 'Tesis'
         WHEN id_esquema IN (90, 87)                        THEN 'Publicación'
         WHEN id_esquema IN (92, 102, 76)                   THEN 'Movilidad y eventos'
         WHEN id_esquema IN (23, 100)                       THEN 'Equipamiento'
         WHEN id_esquema IN (99)                            THEN 'Innovación'
         ELSE 'Otros'
       END
FROM staging.stg_proyecto_esquema;

-- Esquemas presentes solo en la vista por facultad (inconsistencia real entre
-- vistas del portal): se incorporan a la dimensión con id sintético >= 1000.
INSERT INTO dw.dim_esquema (id_esquema, esquema, categoria)
SELECT 1000 + ROW_NUMBER() OVER (ORDER BY esquema), esquema, 'Otros'
FROM (
    SELECT DISTINCT s.esquema
    FROM staging.stg_facultad_esquema s
    WHERE s.esquema IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM dw.dim_esquema e
                      WHERE UPPER(TRIM(e.esquema)) = UPPER(TRIM(s.esquema)))
) faltantes;

-- ── Dimensión estado (normaliza el código inválido 'I' y los nulos) ────────
INSERT INTO dw.dim_estado (estado, grupo, es_final)
SELECT estado_norm,
       CASE estado_norm
         WHEN 'En ejecución'          THEN 'Activo'
         WHEN 'En proceso de cierre'  THEN 'Activo'
         WHEN 'Cerrado'               THEN 'Finalizado'
         WHEN 'Anulado'               THEN 'No ejecutado'
         WHEN 'Cancelado'             THEN 'No ejecutado'
         WHEN 'Registrado'            THEN 'En trámite'
         WHEN 'Enviado para revisión' THEN 'En trámite'
         WHEN 'Observado'             THEN 'En trámite'
         ELSE 'Sin información'
       END,
       estado_norm IN ('Cerrado', 'Anulado', 'Cancelado')
FROM (
    SELECT DISTINCT CASE WHEN estado IS NULL OR estado = 'I'
                         THEN 'Sin información' ELSE estado END AS estado_norm
    FROM staging.stg_proyecto_estado
    UNION SELECT 'Sin información'
) e;

-- ── Dimensión facultad (área académica UNSA) ───────────────────────────────
INSERT INTO dw.dim_facultad (cod_facultad, facultad, area)
SELECT DISTINCT cod_facultad, facultad,
       CASE
         WHEN cod_facultad IN ('AG','CB','EN','ME')                     THEN 'Biomédicas'
         WHEN cod_facultad IN ('AQ','CN','GG','IC','IP','IS')           THEN 'Ingenierías'
         ELSE 'Sociales'
       END
FROM staging.stg_facultad_esquema;

-- ── Hecho principal: integra las 3 fuentes por (año + título normalizado) ──
INSERT INTO dw.fact_proyecto
      (id_tiempo, id_esquema, id_estado, titulo, investigador_principal,
       num_investigadores, es_colaborativo)
SELECT t.id_tiempo,
       pe.id_esquema,
       est.id_estado,
       p.titulo,
       p.investigador_principal,
       p.num_investigadores,
       p.num_investigadores >= 2
FROM staging.stg_proyecto p
JOIN dw.dim_tiempo t ON t.anio = p.anio
LEFT JOIN LATERAL (             -- 1 esquema por proyecto (el de menor id si hubiera ambigüedad)
    SELECT e.id_esquema FROM staging.stg_proyecto_esquema e
    WHERE e.anio = p.anio AND e.titulo_norm = p.titulo_norm
    ORDER BY e.id_esquema LIMIT 1
) pe ON TRUE
LEFT JOIN LATERAL (             -- 1 estado por proyecto
    SELECT s.estado FROM staging.stg_proyecto_estado s
    WHERE s.anio = p.anio AND s.titulo_norm = p.titulo_norm
    ORDER BY s.estado LIMIT 1
) se ON TRUE
JOIN dw.dim_estado est
  ON est.estado = CASE WHEN se.estado IS NULL OR se.estado = 'I'
                       THEN 'Sin información' ELSE se.estado END;

-- ── Hecho agregado facultad x esquema ───────────────────────────────────────
INSERT INTO dw.fact_facultad_esquema (id_facultad, id_esquema, total_proyectos)
SELECT f.id_facultad, e.id_esquema, SUM(s.total)
FROM staging.stg_facultad_esquema s
JOIN dw.dim_facultad f ON f.cod_facultad = s.cod_facultad
LEFT JOIN dw.dim_esquema e ON UPPER(TRIM(e.esquema)) = UPPER(TRIM(s.esquema))
GROUP BY f.id_facultad, e.id_esquema;

COMMIT;
