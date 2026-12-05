-- Amplía el rango de ventas en la base existente. Ejecutar en el esquema del tablero.
BEGIN;
SET LOCAL lock_timeout = '5s';

ALTER TABLE linea_venta
    DROP CONSTRAINT linea_venta_fecha_hora_check,
    ADD CONSTRAINT linea_venta_fecha_hora_check
        CHECK (fecha_hora >= '2025-11-01' AND fecha_hora < '2026-12-01') NOT VALID;

COMMIT;

ALTER TABLE linea_venta VALIDATE CONSTRAINT linea_venta_fecha_hora_check;
