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
| `.env.ejemplo` | Modelo de los datos de conexión. La contraseña va en `.env`, que no se sube. |

## Cómo correrlo

1. Instalar PostgreSQL 16 y Python 3.
2. `pip install -r requirements.txt`
3. Copiar `.env.ejemplo` como `.env` y poner la contraseña.
4. Crear las tablas: `psql -f esquema.sql`
5. Poner los archivos del cliente en `datos/` y cargarlos: `python carga.py`
6. Comprobar la carga: `psql -f comprobar.sql`
7. Pruebas: `python test_carga.py`
