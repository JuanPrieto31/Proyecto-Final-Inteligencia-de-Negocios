-- =====================================================================
-- esquema.sql — Supermercados Don Ramón · Proyecto BI · Grupo 2
-- Base de datos PostgreSQL. Crea las 8 tablas del diseño del Momento 1.
-- Se puede ejecutar varias veces: borra y vuelve a crear las tablas.
-- Nota: la tabla de cargas conserva el nombre del Momento 1 (carga_archivo);
-- el Word del Momento 2 la llama archivo_carga.
-- =====================================================================

DROP TABLE IF EXISTS fila_rechazada, linea_venta, inventario_mensual,
                     carga_archivo, usuario, producto, categoria, tienda CASCADE;

-- ---------------------------------------------------------------------
-- Usuarios del tablero (inicio de sesión con dos perfiles)
-- ---------------------------------------------------------------------
CREATE TABLE usuario (
    id_usuario      SERIAL       PRIMARY KEY,
    nombre_usuario  VARCHAR(50)  NOT NULL UNIQUE,
    clave_hash      VARCHAR(200) NOT NULL,          -- nunca la contraseña en texto plano
    perfil          VARCHAR(15)  NOT NULL CHECK (perfil IN ('admin', 'consulta'))
);

-- ---------------------------------------------------------------------
-- Trazabilidad: cada archivo aplicado y sus filas rechazadas
-- ---------------------------------------------------------------------
CREATE TABLE carga_archivo (
    id_carga          SERIAL       PRIMARY KEY,
    nombre_archivo    VARCHAR(100) NOT NULL,
    fecha_carga       TIMESTAMP    NOT NULL DEFAULT now(),
    id_usuario        INT          REFERENCES usuario(id_usuario),
    filas_leidas      INT          NOT NULL CHECK (filas_leidas >= 0),
    filas_cargadas    INT          NOT NULL CHECK (filas_cargadas >= 0),
    filas_rechazadas  INT          NOT NULL CHECK (filas_rechazadas >= 0),
    -- regla del Momento 2: ninguna fila se pierde sin decirlo
    CONSTRAINT ck_cuadre CHECK (filas_leidas = filas_cargadas + filas_rechazadas)
);

CREATE TABLE fila_rechazada (
    id_rechazo   SERIAL       PRIMARY KEY,
    id_carga     INT          NOT NULL REFERENCES carga_archivo(id_carga) ON DELETE CASCADE,
    numero_fila  INT          NOT NULL CHECK (numero_fila > 0),   -- fila en el archivo original
    contenido    TEXT,                                            -- la fila tal como venía
    motivo       VARCHAR(200) NOT NULL
);

-- ---------------------------------------------------------------------
-- Catálogos (con id_carga para saber de qué archivo salieron)
-- ---------------------------------------------------------------------
CREATE TABLE tienda (
    cod_tienda        VARCHAR(5)  PRIMARY KEY CHECK (cod_tienda ~ '^T[0-9]{2}$'),
    nombre            VARCHAR(50) NOT NULL,
    ciudad            VARCHAR(50) NOT NULL,
    metros_cuadrados  INT         NOT NULL CHECK (metros_cuadrados > 0),
    id_carga          INT         REFERENCES carga_archivo(id_carga)
);

CREATE TABLE categoria (
    id_categoria  SERIAL      PRIMARY KEY,
    nombre        VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE producto (
    cod_producto    BIGINT        PRIMARY KEY,   -- '007702000100' del CSV = 7702000100 de los Excel
    descripcion     VARCHAR(100)  NOT NULL,
    id_categoria    INT           NOT NULL REFERENCES categoria(id_categoria),
    costo_unitario  NUMERIC(12,2) NOT NULL CHECK (costo_unitario > 0),
    id_carga        INT           REFERENCES carga_archivo(id_carga)
);

-- ---------------------------------------------------------------------
-- Hechos del negocio
-- ---------------------------------------------------------------------
CREATE TABLE linea_venta (
    id_linea         SERIAL        PRIMARY KEY,
    fecha_hora       TIMESTAMP     NOT NULL
                     CHECK (fecha_hora >= '2025-11-01' AND fecha_hora < '2026-11-01'),
    cod_tienda       VARCHAR(5)    NOT NULL REFERENCES tienda(cod_tienda),
    num_tiquete      VARCHAR(20)   NOT NULL,
    cod_producto     BIGINT        NOT NULL REFERENCES producto(cod_producto),
    unidades         INT           NOT NULL CHECK (unidades > 0),
    precio_unitario  NUMERIC(12,2) NOT NULL CHECK (precio_unitario > 0),
    medio_pago       VARCHAR(30)   NOT NULL
                     -- Unicode escapes keep these values correct with psql on Windows.
                     CHECK (medio_pago IN ('Efectivo', U&'Tarjeta d\00E9bito',
                                           U&'Tarjeta cr\00E9dito', 'Billetera digital')),
    id_carga         INT           NOT NULL REFERENCES carga_archivo(id_carga),
    -- evita la misma línea dos veces (las filas duplicadas del archivo)
    CONSTRAINT uq_linea UNIQUE (num_tiquete, cod_producto, fecha_hora, unidades, precio_unitario)
);

CREATE TABLE inventario_mensual (
    periodo              CHAR(6)    NOT NULL CHECK (periodo ~ '^20[0-9]{2}(0[1-9]|1[0-2])$'),
    cod_tienda           VARCHAR(5) NOT NULL REFERENCES tienda(cod_tienda),
    cod_producto         BIGINT     NOT NULL REFERENCES producto(cod_producto),
    existencias_fin_mes  INT        NOT NULL CHECK (existencias_fin_mes >= 0),
    id_carga             INT        NOT NULL REFERENCES carga_archivo(id_carga),
    PRIMARY KEY (periodo, cod_tienda, cod_producto)
);

-- ---------------------------------------------------------------------
-- Índices para que los filtros del tablero sean rápidos
-- (num_tiquete ya queda indexado por uq_linea)
-- ---------------------------------------------------------------------
CREATE INDEX ix_linea_fecha    ON linea_venta (fecha_hora);
CREATE INDEX ix_linea_tienda   ON linea_venta (cod_tienda);
CREATE INDEX ix_linea_producto ON linea_venta (cod_producto);
CREATE INDEX ix_linea_carga    ON linea_venta (id_carga);
CREATE INDEX ix_inv_carga      ON inventario_mensual (id_carga);
CREATE INDEX ix_rechazo_carga  ON fila_rechazada (id_carga);
