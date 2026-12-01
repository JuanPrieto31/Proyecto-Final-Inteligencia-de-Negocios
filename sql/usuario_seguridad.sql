-- usuario_seguridad.sql — columnas extra que necesita el inicio de sesión del tablero.
-- Ejecutar DESPUÉS de esquema.sql (y otra vez cada vez que se vuelva a correr esquema.sql,
-- porque ese archivo borra y crea las tablas). Se puede ejecutar varias veces.

ALTER TABLE usuario ADD COLUMN IF NOT EXISTS nombre            VARCHAR(100);
ALTER TABLE usuario ADD COLUMN IF NOT EXISTS activo            BOOLEAN   NOT NULL DEFAULT TRUE;
ALTER TABLE usuario ADD COLUMN IF NOT EXISTS intentos_fallidos INTEGER   NOT NULL DEFAULT 0
    CHECK (intentos_fallidos >= 0);
ALTER TABLE usuario ADD COLUMN IF NOT EXISTS bloqueado_hasta   TIMESTAMP NULL;
ALTER TABLE usuario ADD COLUMN IF NOT EXISTS ultimo_ingreso    TIMESTAMP NULL;
ALTER TABLE usuario ADD COLUMN IF NOT EXISTS creado_en         TIMESTAMP NOT NULL DEFAULT now();
