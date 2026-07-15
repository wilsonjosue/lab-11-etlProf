-- DATA WAREHOUSE: modelo dimensional (esquema estrella)
CREATE SCHEMA IF NOT EXISTS dw;

DROP TABLE IF EXISTS dw.fact_proyecto;
DROP TABLE IF EXISTS dw.fact_facultad_esquema;
DROP TABLE IF EXISTS dw.dim_tiempo;
DROP TABLE IF EXISTS dw.dim_esquema;
DROP TABLE IF EXISTS dw.dim_estado;
DROP TABLE IF EXISTS dw.dim_facultad;

CREATE TABLE dw.dim_tiempo (
    id_tiempo  SERIAL PRIMARY KEY,
    anio       INT UNIQUE NOT NULL,
    decada     VARCHAR(10) NOT NULL,          -- '2020s'
    periodo    VARCHAR(20) NOT NULL           -- 'Histórico' | 'Reciente (>=2016)'
);

CREATE TABLE dw.dim_esquema (
    id_esquema INT PRIMARY KEY,               -- id natural del portal VRI
    esquema    TEXT UNIQUE NOT NULL,
    categoria  VARCHAR(30) NOT NULL           -- Investigación / Tesis / Publicación / ...
);

CREATE TABLE dw.dim_estado (
    id_estado  SERIAL PRIMARY KEY,
    estado     VARCHAR(50) UNIQUE NOT NULL,   -- estado normalizado
    grupo      VARCHAR(30) NOT NULL,          -- Activo / Finalizado / No ejecutado / En trámite / Sin información
    es_final   BOOLEAN NOT NULL
);

CREATE TABLE dw.dim_facultad (
    id_facultad  SERIAL PRIMARY KEY,
    cod_facultad VARCHAR(5) UNIQUE NOT NULL,
    facultad     TEXT NOT NULL,
    area         VARCHAR(30) NOT NULL         -- Biomédicas / Ingenierías / Sociales
);

-- Hecho principal: grano = 1 proyecto de investigación
CREATE TABLE dw.fact_proyecto (
    sk_proyecto            SERIAL PRIMARY KEY,
    id_tiempo              INT NOT NULL REFERENCES dw.dim_tiempo,
    id_esquema             INT REFERENCES dw.dim_esquema,
    id_estado              INT NOT NULL REFERENCES dw.dim_estado,
    titulo                 TEXT NOT NULL,
    investigador_principal TEXT,
    num_investigadores     INT NOT NULL DEFAULT 1,
    es_colaborativo        BOOLEAN NOT NULL DEFAULT FALSE
);

-- Hecho agregado: grano = facultad x esquema (el portal solo publica este nivel)
CREATE TABLE dw.fact_facultad_esquema (
    id_facultad    INT NOT NULL REFERENCES dw.dim_facultad,
    id_esquema     INT REFERENCES dw.dim_esquema,
    total_proyectos INT NOT NULL,
    PRIMARY KEY (id_facultad, id_esquema)
);

CREATE INDEX idx_fact_proyecto_tiempo  ON dw.fact_proyecto (id_tiempo);
CREATE INDEX idx_fact_proyecto_esquema ON dw.fact_proyecto (id_esquema);
CREATE INDEX idx_fact_proyecto_estado  ON dw.fact_proyecto (id_estado);
