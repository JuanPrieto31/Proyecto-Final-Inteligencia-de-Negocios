# Proyecto Final · Inteligencia de Negocios · Grupo 2

Tablero web para el gerente comercial de una cadena de 6 tiendas. Responde dos preguntas:
en qué tiendas se está perdiendo margen y qué productos hay que reabastecer.

## Archivos

| Archivo | Qué hace |
|---|---|
| `esquema.sql` | Crea las tablas en PostgreSQL, con sus llaves y reglas CHECK. |
| `carga.py` | Lee los archivos del cliente y revisa cada fila. Guarda las filas buenas, rechaza las malas con su motivo y registra cada carga. |
| `comprobar.sql` | Verifica que en cada archivo se cumpla: leídas = cargadas + rechazadas. |
| `test_carga.py` | Pruebas automáticas de las reglas de la carga. |
| `.env.ejemplo` | Modelo de los datos de conexión y de la sesión. La contraseña va en `.env`, que no se sube. |
| `app.py` | Arranca el tablero web (Dash): menú, páginas y servidor. |
| `autenticacion.py` | Inicio y cierre de sesión. Protege todas las páginas y callbacks del tablero. |
| `seguridad.py` | Política de contraseñas, cifrado scrypt, bloqueo por intentos fallidos y gestión de usuarios. |
| `pagina_tablero.py` | Pantalla principal: filtros, 6 indicadores con semáforo, gráficas, reabastecer y detalle con un clic. |
| `pagina_admin.py` | Cargar datos (usa `carga.py`), Usuarios (solo administrador) y Mi cuenta. |
| `datos.py` | Consultas a PostgreSQL y armado de lo que muestra el tablero. |
| `indicadores.py` | Fórmulas de los 6 indicadores y rangos del semáforo (los del Momento 1). |
| `formato.py`, `config.py`, `db.py` | Formato de cifras en español, lectura del `.env` y conexión. |
| `assets/estilo.css` | Estilos del tablero (computador y celular). |
| `sql/usuario_seguridad.sql` | Columnas extra de `usuario` para el inicio de sesión (activo, intentos, bloqueo). |
| `crear_admin.py` | Crea el primer administrador desde la consola. |
| `test_seguridad.py`, `test_indicadores.py` | Pruebas del inicio de sesión y de las fórmulas de los indicadores. |
| `demo/generar_archivos_prueba.py` | Genera archivos inventados con la forma de los del cliente, para probar en una base de prueba. |

## Cómo correrlo

1. Instalar PostgreSQL 16 y Python 3.
2. `pip install -r requirements.txt`
3. Copiar `.env.ejemplo` como `.env` y poner la contraseña.
4. Crear las tablas: `psql -f esquema.sql`
5. Poner los archivos del cliente en `datos/` y cargarlos: `python carga.py`
6. Comprobar la carga: `psql -f comprobar.sql`
7. Pruebas: `python -m pytest`
8. Columnas del inicio de sesión: `psql -f sql/usuario_seguridad.sql`
   (otra vez cada vez que se corra `esquema.sql`, porque ese archivo borra y crea las tablas)
9. Primer administrador: `python crear_admin.py`
10. Tablero: `python app.py` y abrir http://127.0.0.1:8050

## Tablero

- **Perfiles:** `admin` carga datos y gestiona usuarios; `consulta` solo mira. El servidor revisa el perfil en cada página y en cada callback, así que escribir la dirección `/carga` no sirve.
- **Contraseñas:** mínimo 10 caracteres, con mayúscula, minúscula, número y carácter especial. Sin espacios, sin el nombre de usuario y sin contraseñas comunes. Mientras se escribe, la pantalla muestra qué reglas se cumplen. Se guardan cifradas con scrypt y sal; nunca en texto plano.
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

**Límites de Vercel:**
- Cada petición acepta máximo 4,5 MB, así que desde la página en línea solo se pueden subir archivos de hasta unos 3 MB. Los archivos grandes, como `lineas_tiquete.xlsx`, se cargan con `python carga.py` apuntando a la base de Supabase.
- Cada petición tiene un máximo de 60 s.
