# Proyecto Final · Inteligencia de Negocios · Grupo 2

Tablero web para el gerente comercial de una cadena de 6 tiendas. Responde dos preguntas:
en qué tiendas se está perdiendo margen y qué productos hay que reabastecer.

Cliente del Grupo 2: **Supermercados Don Ramón**. El [tablero publicado](https://proyecto-final-inteligencia-de-nego.vercel.app/) requiere inicio de sesión.

## Integrantes

- Jorge Luis Castilla Flórez, líder y analista de negocio.
- Juan Andrés Prieto Aguilar, ingeniero de datos.
- Merly Padilla Zéa, desarrolladora de la lógica.
- Esteban Cogollo, desarrollador de pantallas.

## Archivos

| Archivo | Qué hace |
|---|---|
| `esquema.sql` | Crea las tablas en PostgreSQL, con sus llaves y reglas CHECK. |
| `carga.py` | Lee los archivos del cliente y revisa cada fila. Guarda las filas buenas, rechaza las malas con su motivo y registra cada carga. |
| `comprobar.sql` | Verifica que en cada archivo se cumpla: leídas = cargadas + rechazadas. |
| `test_carga.py`, `test_carga_completa.py` | Pruebas de validación de filas, migración y cuadre de archivos completos. |
| `.env.ejemplo` | Modelo de los datos de conexión y de la sesión. La contraseña va en `.env`, que no se sube. |
| `app.py` | Arranca el tablero web (Dash): menú, páginas y servidor. |
| `autenticacion.py` | Inicio y cierre de sesión. Protege todas las páginas y callbacks del tablero. |
| `seguridad.py` | Política de contraseñas, bcrypt, compatibilidad con scrypt y gestión de usuarios. |
| `pagina_tablero.py` | Pantalla principal: filtros, 6 indicadores con semáforo, gráficas, reabastecer y detalle con un clic. |
| `pagina_admin.py` | Cargar datos (usa `carga.py`), Usuarios (solo administrador) y Mi cuenta. |
| `datos.py` | Consultas a PostgreSQL y armado de lo que muestra el tablero. |
| `indicadores.py` | Fórmulas de los 6 indicadores y rangos del semáforo (los del Momento 1). |
| `formato.py`, `config.py`, `db.py` | Formato de cifras en español, lectura del `.env` y conexión. |
| `assets/estilo.css` | Estilos del tablero (computador y celular). |
| `sql/usuario_seguridad.sql` | Columnas extra de `usuario` para el inicio de sesión (activo, intentos, bloqueo). |
| `crear_admin.py` | Crea el primer administrador desde la consola. |
| `test_seguridad.py`, `test_acceso.py`, `test_indicadores.py` | Pruebas de contraseñas, acceso al tablero y fórmulas de los indicadores. |
| `demo/generar_archivos_prueba.py` | Genera archivos inventados con la forma de los del cliente, para probar en una base de prueba. |
| [`docs/decisiones.md`](docs/decisiones.md) | Decisiones del tablero y preparación del Momento 4. |

## Cómo correrlo

1. Instalar PostgreSQL 16 y Python 3.
2. `pip install -r requirements.txt`
3. Copiar `.env.ejemplo` como `.env` y poner la contraseña.
4. Crear las tablas: `psql -f esquema.sql`
5. Poner los archivos del cliente en `datos/` y cargarlos: `python carga.py`
6. Comprobar la carga: `psql -f comprobar.sql`
7. Pruebas: `python -m pytest`. Para ejecutar también las pruebas de base de datos, configura `TEST_DATABASE_URL` con una base PostgreSQL de prueba donde se puedan crear esquemas y tablas temporales.
8. Columnas del inicio de sesión: `psql -f sql/usuario_seguridad.sql`
   (otra vez cada vez que se corra `esquema.sql`, porque ese archivo borra y crea las tablas)
9. Primer administrador: `python crear_admin.py`
10. Tablero: `python app.py` y abrir http://127.0.0.1:8050

## Tablero

- **Perfiles:** `admin` carga datos y gestiona usuarios; `consulta` solo mira. El servidor revisa el perfil en cada página y en cada callback, así que escribir la dirección `/carga` no sirve.
- **Contraseñas** con mínimo 10 caracteres y máximo 72 bytes en UTF-8 para las claves nuevas. Deben incluir mayúscula, minúscula, número y carácter especial. Se guardan como hashes bcrypt con sal. Las cuentas anteriores con scrypt pueden iniciar sesión y pasan a bcrypt al entrar si la clave cabe en 72 bytes. Una clave anterior más larga sigue funcionando y pasa a bcrypt al cambiarla.
- **Bloqueo:** 5 intentos fallidos bloquean la cuenta 15 minutos. El mensaje de error no dice si el usuario existe.
- **Sesión:** cookie firmada `HttpOnly`, se cierra tras 30 minutos sin uso, y el formulario de entrada lleva token CSRF.
- **Carga desde la pantalla:** llama a `cargar_archivo()` de `carga.py` y guarda qué usuario hizo cada carga (`carga_archivo.id_usuario`).
- **Desviación de precio frente a la cadena:** compara cada tienda con el promedio de las 6, así que con «Todas» da 0 %. Hay que filtrar una tienda o una ciudad para verla.
- **Capturas:** en `docs/capturas/`.

## Publicar en Vercel (base en Supabase)

La base en la nube está en el proyecto Supabase `portal-finanzas`, esquema `don_ramon`, con un usuario propio `tablero_app` que solo puede usar ese esquema.

1. **Contraseña del usuario de la base:** en Supabase → SQL Editor, ejecutar una vez
   `ALTER ROLE tablero_app PASSWORD 'una-contraseña-larga';` (solo letras y números, para no tener que escaparla).
2. **Cadena de conexión:** en Supabase → botón **Connect** → *Transaction pooler*. Copiar el host (`aws-1-sa-east-1.pooler.supabase.com`) y el puerto `6543`.
   El usuario es `tablero_app.msalekzoyzuyynjhbquc`.
3. **Importar en Vercel:** en vercel.com → *Add New → Project* → importar este repositorio. Vercel reconoce Flask y usa `app` de `app.py` (el servidor Flask del tablero); no hay que cambiar nada más.
4. **Variables de entorno en Vercel** (*Settings → Environment Variables*):

   | Variable | Valor |
   |---|---|
   | `DATABASE_URL` | `postgresql+psycopg2://tablero_app.msalekzoyzuyynjhbquc:CONTRASEÑA@HOST:6543/postgres?sslmode=require` |
   | `SECRET_KEY` | salida de `python -c "import secrets; print(secrets.token_hex(32))"` |
   | `COOKIE_SEGURA` | `1` |

5. Hacer *Deploy*. Todo lo que se suba a `main` se vuelve a publicar solo.

### Cierre de noviembre de 2026 y cuenta docente

1. En la base existente, selecciona el esquema con `SET search_path TO don_ramon` y ejecuta [`sql/mes_cierre_noviembre.sql`](sql/mes_cierre_noviembre.sql) con el propietario de las tablas. La migración cambia únicamente la restricción de fechas de `linea_venta` y conserva las filas previas. `esquema.sql` se usa al crear una base desde cero y borra las tablas si ya existen.
2. Habla con quien administre el tablero para crear `docente` con perfil `admin` desde **Usuarios**. Si ya existe, comprueba el perfil e inicia sesión en incógnito. Entrega la contraseña por un canal privado, fuera del repositorio y del Word. En la misma revisión, comprueba que un usuario `consulta` recibe **Sin permiso** al abrir `/carga`.
3. Carga el Excel original del cierre desde **Cargar datos**. Verifica el cuadre del reporte y que **Noviembre 2026** aparezca en el filtro de periodo. El cargador acepta ventas e inventario de noviembre de 2026 y mantiene el rechazo de fechas posteriores.

**Límites de Vercel:**
- Cada petición acepta máximo 4,5 MB, así que desde la página en línea solo se pueden subir archivos de hasta unos 3 MB. Los archivos grandes, como `lineas_tiquete.xlsx`, se cargan con `python carga.py` apuntando a la base de Supabase.
- Cada petición tiene un máximo de 60 s.
