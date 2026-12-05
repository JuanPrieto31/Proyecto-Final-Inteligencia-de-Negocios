# Decisiones del proyecto — Grupo 2

## Qué debe resolver el tablero

El tablero de Supermercados Don Ramón reúne ventas e inventario para localizar tiendas con pérdidas de margen y referencias que requieren reabastecimiento. Los filtros por periodo y tienda permiten pasar del resultado agregado a las filas relevantes para cada decisión.

## Carga y trazabilidad

- **Validar cada fila al importar.** Se corrigen formatos conocidos, como espacios en códigos de tienda y números escritos con coma decimal. Se registran las filas inválidas con su motivo, para que el cliente pueda explicar el resultado de una carga.
- **Confirmar el cuadre por archivo.** `carga_archivo` registra cuántas filas se leyeron, cargaron y rechazaron. La pantalla y `comprobar.sql` muestran el cuadre. La prueba de carga completa guarda archivos de los cuatro tipos y revisa los rechazos y las filas persistidas en PostgreSQL.
- **Ampliar el rango para el archivo de cierre.** La aplicación acepta hasta el 30 de noviembre de 2026. La migración modifica la restricción de la base existente y conserva las ventas anteriores. El filtro de periodo se alimenta de las ventas y los inventarios cargados.

## Acceso y entrega

- **Separar administración y consulta.** El servidor permite la carga y la gestión de usuarios solo al perfil `admin`. La cuenta `docente` debe tener ese perfil para que pueda comprobar la carga. El cliente asignado usa el perfil `consulta`.
- **Guardar hashes bcrypt con sal.** Las claves anteriores con scrypt conservan el acceso. El inicio de sesión actualiza su hash cuando la clave cabe en bcrypt. Las claves anteriores que exceden el límite se migran al cambiar la contraseña.
- **Publicar en Vercel con PostgreSQL en Supabase.** La dirección pública sirve para que el docente y el cliente asignado prueben el tablero fuera del equipo del grupo. Las credenciales se comparten por un canal privado.

| Decisión | Opción descartada |
|---|---|
| Validar y registrar cada rechazo | Corregir a mano los archivos originales. |
| Confirmar el cuadre y asociar las filas a un archivo | Guardar solamente los datos válidos sin registrar el resultado de la carga. |
| Ampliar el rango con una migración | Recrear las tablas publicadas para aceptar noviembre. |
| Aplicar permisos en el servidor | Depender de que el menú oculte la pantalla de carga. |
| Usar bcrypt y conservar la verificación de scrypt | Invalidar las claves anteriores y exigir un restablecimiento general. |
| Publicar el tablero y su base en la nube | Ejecutar el tablero únicamente en un equipo del grupo. |

## Comprobaciones del Momento 4

- El login público devuelve HTTP 200. Las rutas `/`, `/carga` y `/usuarios` redirigen al login sin sesión. Dash devuelve HTTP 401 cuando se pide su diseño sin autenticar.
- El ensayo automatizado de la carga usa libros de prueba creados para verificar la migración, el cuadre y los duplicados de forma reproducible. El reporte que se entrega al docente debe venir del Excel original cargado desde el sitio publicado.
- Para completar el Word del grupo se requiere la prueba con `docente` en incógnito, el acceso con el perfil `consulta`, la comprobación con datos móviles, el reporte real de noviembre y la respuesta del cliente asignado. En la validación con el cliente se registra la pregunta, la respuesta, el tiempo, las dificultades y el cambio que resulte.
