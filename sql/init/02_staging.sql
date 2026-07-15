-- ÁREA DE STAGING: aterrizaje de los datos ya limpios/estandarizados por Pentaho
CREATE SCHEMA IF NOT EXISTS staging;

DROP TABLE IF EXISTS staging.stg_proyecto;
CREATE TABLE staging.stg_proyecto (
    anio                    INT,
    titulo                  TEXT,
    titulo_norm             TEXT,          -- título estandarizado (mayúsculas, sin espacios extra)
    investigadores          TEXT,
    investigador_principal  TEXT,
    num_investigadores      INT
);

DROP TABLE IF EXISTS staging.stg_proyecto_esquema;
CREATE TABLE staging.stg_proyecto_esquema (
    anio        INT,
    titulo_norm TEXT,
    id_esquema  INT,
    esquema     TEXT
);

DROP TABLE IF EXISTS staging.stg_proyecto_estado;
CREATE TABLE staging.stg_proyecto_estado (
    anio        INT,
    titulo_norm TEXT,
    estado      TEXT
);

DROP TABLE IF EXISTS staging.stg_facultad_esquema;
CREATE TABLE staging.stg_facultad_esquema (
    cod_facultad VARCHAR(5),
    facultad     TEXT,
    esquema      TEXT,
    total        INT
);
