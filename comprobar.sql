-- comprobar.sql — Paso 6 del Momento 2: en cada archivo, leídas = cargadas + rechazadas.
-- También confirma que los rechazos están guardados y cuenta las filas que hay en las tablas por carga
-- (en tiendas y productos puede dar menos si una carga posterior del mismo catálogo las actualizó).
SELECT c.id_carga,
       c.nombre_archivo,
       c.fecha_carga,
       c.filas_leidas,
       c.filas_cargadas,
       c.filas_rechazadas,
       c.filas_leidas = c.filas_cargadas + c.filas_rechazadas AS cuadra,
       (SELECT count(*) FROM fila_rechazada r WHERE r.id_carga = c.id_carga) = c.filas_rechazadas
           AS rechazos_guardados,
       (SELECT count(*) FROM linea_venta l WHERE l.id_carga = c.id_carga)
     + (SELECT count(*) FROM inventario_mensual i WHERE i.id_carga = c.id_carga)
     + (SELECT count(*) FROM tienda t WHERE t.id_carga = c.id_carga)
     + (SELECT count(*) FROM producto p WHERE p.id_carga = c.id_carga) AS filas_en_tablas
FROM carga_archivo c
ORDER BY c.id_carga;
