"""carga.py — Carga de los archivos del cliente a PostgreSQL (Momento 2, pasos 3 a 6).

Lee cada archivo (Excel o CSV), revisa fila por fila, guarda las buenas, rechaza las malas
con su motivo y registra la carga en carga_archivo. Cada archivo va en una sola transacción:
o entra completo (cargadas + rechazadas) o no entra nada.

Uso:
    python carga.py                      # carga los 4 archivos de datos/ en el orden correcto
    python carga.py datos/tiendas.xlsx   # carga solo los archivos indicados

La conexión se toma del archivo .env (PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD).
Si .env no trae la contraseña, se pide por teclado.
"""
import csv
import math
import os
import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from decimal import Decimal
from getpass import getpass
from pathlib import Path

import openpyxl
import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import execute_values

CARPETA = Path(__file__).parent

# Encabezado esperado de cada archivo: así se reconoce el archivo aunque cambie de nombre.
COLUMNAS = {
    'tiendas': ['cod_tienda', 'tienda', 'ciudad', 'metros_cuadrados'],
    'productos': ['cod_producto', 'descripcion', 'categoria', 'costo_unitario'],
    'lineas': ['fecha_hora', 'cod_tienda', 'num_tiquete', 'cod_producto',
               'unidades', 'precio_unitario', 'medio_pago'],
    'inventario': ['periodo', 'cod_tienda', 'cod_producto', 'existencias_fin_mes'],
}

# Orden obligatorio: las ventas y el inventario necesitan las tiendas y los productos.
ARCHIVOS = ['datos/tiendas.xlsx', 'datos/productos.csv',
            'datos/lineas_tiquete.xlsx', 'datos/inventario_mensual.xlsx']

MEDIOS_PAGO = {
    'efectivo': 'Efectivo',
    'tarjeta debito': 'Tarjeta débito',
    'tarjeta credito': 'Tarjeta crédito',
    'billetera digital': 'Billetera digital',
}
FECHA_MIN, FECHA_MAX = datetime(2025, 11, 1), datetime(2026, 12, 1)  # límite superior exclusivo
PERIODO_MIN, PERIODO_MAX = '202511', '202611'


class Rechazo(Exception):
    """La fila no pasa la revisión; el mensaje es el motivo que se guarda."""


# ---------------------------------------------------------------------
# Paso 3: leer los archivos
# ---------------------------------------------------------------------
def leer_filas(ruta):
    """Devuelve (tipo, [(número de fila en el archivo, valores)]) de las filas tras el encabezado.

    El encabezado se busca: no siempre está en la fila 1. Las filas totalmente vacías no se cuentan.
    """
    ruta = Path(ruta)
    if ruta.suffix.lower() == '.csv':
        with open(ruta, encoding='utf-8-sig', newline='') as f:
            filas = list(csv.reader(f, delimiter=';'))
    else:
        libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
        filas = [list(fila) for fila in libro.worksheets[0].iter_rows(values_only=True)]
        libro.close()

    for i, fila in enumerate(filas):
        nombres = [texto(v).lower() for v in fila]
        for tipo, columnas in COLUMNAS.items():
            if nombres[:len(columnas)] == columnas:
                datos = []
                for numero, valores in enumerate(filas[i + 1:], start=i + 2):
                    valores = (list(valores) + [None] * len(columnas))[:len(columnas)]
                    if any(texto(v) for v in valores):
                        datos.append((numero, valores))
                return tipo, datos
    raise ValueError(f'{ruta.name}: no tiene el encabezado de ninguno de los 4 archivos del cliente')


# ---------------------------------------------------------------------
# Paso 4: revisar cada fila (reglas decididas por el grupo)
# ---------------------------------------------------------------------
def texto(v):
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return '' if v is None else str(v).strip()


def numero(v, campo):
    """Acepta números y números escritos como texto con coma decimal («3,0» → 3.0)."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        n = v
    else:
        try:
            n = float(texto(v).replace(',', '.'))
        except ValueError:
            n = None
    if n is None or not math.isfinite(n):  # «NaN» o «inf» también son no numéricos
        raise Rechazo(f'{campo} vacío o no numérico ({texto(v) or "vacío"})')
    return n


def entero(v, campo, minimo):
    n = numero(v, campo)
    if n != int(n):
        raise Rechazo(f'{campo} con decimales ({texto(v)})')
    if n < minimo:
        raise Rechazo(f'{campo} {"negativo" if n < 0 else "en cero"} ({texto(v)})')
    return int(n)


def dinero(v, campo):
    n = numero(v, campo)
    if n <= 0:
        raise Rechazo(f'{campo} negativo o en cero ({texto(v)})')
    return Decimal(str(n)).quantize(Decimal('0.01'))


def codigo_tienda(v):
    """Corrige espacios y minúsculas (« T03», «t04 » → T03, T04)."""
    codigo = texto(v).upper()
    if not codigo:
        raise Rechazo('cod_tienda vacío')
    if not re.fullmatch(r'T\d{2}', codigo):
        raise Rechazo(f'cod_tienda mal escrito ({texto(v)})')
    return codigo


def codigo_producto(v):
    """El CSV trae '007702000100' y los Excel 7702000100: los dos quedan como el número 7702000100."""
    codigo = texto(v)
    if not codigo:
        raise Rechazo('cod_producto vacío')
    if not codigo.isdigit():
        raise Rechazo(f'cod_producto no numérico ({codigo})')
    return int(codigo)


def fecha_hora(v):
    if isinstance(v, datetime):
        fecha = v
    elif not texto(v):
        raise Rechazo('fecha_hora vacía')
    elif re.fullmatch(r'\d{1,2}/\d{1,2}/\d{4}', texto(v)):
        raise Rechazo('fecha_hora en texto dd/mm/aaaa sin hora')
    else:
        try:
            fecha = datetime.fromisoformat(texto(v))
        except ValueError:
            raise Rechazo(f'fecha_hora mal escrita ({texto(v)})') from None
    if not FECHA_MIN <= fecha < FECHA_MAX:
        raise Rechazo(f'fecha_hora fuera de nov-2025 a nov-2026 ({fecha:%Y-%m-%d})')
    return fecha


def medio_pago(v):
    """Corrige espacios, mayúsculas y tildes mal puestas («TÁRJETA DÉBITO », «Billeterá» ...)."""
    sin_tildes = ''.join(c for c in unicodedata.normalize('NFKD', texto(v).lower())
                         if not unicodedata.combining(c))
    clave = ' '.join(sin_tildes.split())
    if clave not in MEDIOS_PAGO:
        raise Rechazo(f'medio_pago desconocido ({texto(v) or "vacío"})')
    return MEDIOS_PAGO[clave]


def obligatorio(v, campo, largo):
    """Texto no vacío que cabe en su columna VARCHAR del esquema."""
    valor = texto(v)
    if not valor:
        raise Rechazo(f'{campo} vacío')
    if len(valor) > largo:
        raise Rechazo(f'{campo} con más de {largo} caracteres')
    return valor


def existe(codigo, catalogo, nombre_archivo, campo):
    if codigo not in catalogo:
        raise Rechazo(f'{campo} {codigo} no existe en {nombre_archivo}')
    return codigo


# Cada revisor devuelve (llave para detectar filas repetidas, valores a guardar) o lanza Rechazo.
def fila_tienda(f, _catalogos):
    codigo = codigo_tienda(f[0])
    nombre = obligatorio(f[1], 'nombre de tienda', 50)
    ciudad = obligatorio(f[2], 'ciudad', 50)
    return codigo, (codigo, nombre, ciudad, entero(f[3], 'metros_cuadrados', 1))


def fila_producto(f, _catalogos):
    codigo = codigo_producto(f[0])
    descripcion = obligatorio(f[1], 'descripcion', 100)
    categoria = obligatorio(f[2], 'categoria', 50)
    return codigo, (codigo, descripcion, categoria, dinero(f[3], 'costo_unitario'))


def fila_linea(f, catalogos):
    fecha = fecha_hora(f[0])
    tienda = existe(codigo_tienda(f[1]), catalogos['tiendas'], 'tiendas', 'cod_tienda')
    tiquete = obligatorio(f[2], 'num_tiquete', 20)
    producto = existe(codigo_producto(f[3]), catalogos['productos'], 'productos', 'cod_producto')
    unidades = entero(f[4], 'unidades', 1)
    precio = dinero(f[5], 'precio_unitario')
    medio = medio_pago(f[6])
    return ((tiquete, producto, fecha, unidades, precio),
            (fecha, tienda, tiquete, producto, unidades, precio, medio))


def fila_inventario(f, catalogos):
    periodo = texto(f[0])
    if periodo.upper() == 'SUBTOTAL':
        raise Rechazo('fila de subtotal')
    if not re.fullmatch(r'20\d{2}(0[1-9]|1[0-2])', periodo):
        raise Rechazo(f'periodo mal escrito ({periodo or "vacío"})')
    if not PERIODO_MIN <= periodo <= PERIODO_MAX:
        raise Rechazo(f'periodo fuera de nov-2025 a nov-2026 ({periodo})')
    tienda = existe(codigo_tienda(f[1]), catalogos['tiendas'], 'tiendas', 'cod_tienda')
    producto = existe(codigo_producto(f[2]), catalogos['productos'], 'productos', 'cod_producto')
    existencias = entero(f[3], 'existencias_fin_mes', 0)
    return (periodo, tienda, producto), (periodo, tienda, producto, existencias)


REVISORES = {'tiendas': fila_tienda, 'productos': fila_producto,
             'lineas': fila_linea, 'inventario': fila_inventario}


# ---------------------------------------------------------------------
# Paso 5: guardar y registrar
# ---------------------------------------------------------------------
def catalogos(cur):
    cur.execute('SELECT cod_tienda FROM tienda')
    tiendas = {fila[0] for fila in cur.fetchall()}
    cur.execute('SELECT cod_producto FROM producto')
    productos = {fila[0] for fila in cur.fetchall()}
    return {'tiendas': tiendas, 'productos': productos}


def llaves_cargadas(cur, tipo):
    """Llaves que ya están en la base por una carga anterior (las ventas y el inventario no se repiten).

    Los catálogos sí se pueden volver a cargar: se actualizan.
    """
    if tipo == 'lineas':
        cur.execute('SELECT num_tiquete, cod_producto, fecha_hora, unidades, precio_unitario FROM linea_venta')
    elif tipo == 'inventario':
        cur.execute('SELECT periodo, cod_tienda, cod_producto FROM inventario_mensual')
    else:
        return set()
    return set(cur.fetchall())


def guardar(cur, tipo, filas, id_carga):
    filas = [valores + (id_carga,) for valores in filas]
    if tipo == 'tiendas':
        execute_values(cur, """
            INSERT INTO tienda (cod_tienda, nombre, ciudad, metros_cuadrados, id_carga) VALUES %s
            ON CONFLICT (cod_tienda) DO UPDATE SET nombre = EXCLUDED.nombre, ciudad = EXCLUDED.ciudad,
                metros_cuadrados = EXCLUDED.metros_cuadrados, id_carga = EXCLUDED.id_carga""", filas)
    elif tipo == 'productos':
        execute_values(cur, 'INSERT INTO categoria (nombre) VALUES %s ON CONFLICT (nombre) DO NOTHING',
                       sorted({(f[2],) for f in filas}))
        cur.execute('SELECT nombre, id_categoria FROM categoria')
        id_categoria = dict(cur.fetchall())
        execute_values(cur, """
            INSERT INTO producto (cod_producto, descripcion, id_categoria, costo_unitario, id_carga) VALUES %s
            ON CONFLICT (cod_producto) DO UPDATE SET descripcion = EXCLUDED.descripcion,
                id_categoria = EXCLUDED.id_categoria, costo_unitario = EXCLUDED.costo_unitario,
                id_carga = EXCLUDED.id_carga""",
                       [(f[0], f[1], id_categoria[f[2]], f[3], f[4]) for f in filas])
    elif tipo == 'lineas':
        execute_values(cur, """
            INSERT INTO linea_venta (fecha_hora, cod_tienda, num_tiquete, cod_producto, unidades,
                                     precio_unitario, medio_pago, id_carga) VALUES %s""", filas, page_size=1000)
    else:
        execute_values(cur, """
            INSERT INTO inventario_mensual (periodo, cod_tienda, cod_producto, existencias_fin_mes, id_carga)
            VALUES %s""", filas, page_size=1000)


def cargar_archivo(conn, ruta, nombre=None, id_usuario=None):
    """Carga un archivo y devuelve su reporte. La pantalla de carga de Dash puede llamar a esta función."""
    tipo, filas = leer_filas(ruta)
    revisar = REVISORES[tipo]
    with conn, conn.cursor() as cur:  # una transacción por archivo
        cur.execute("""INSERT INTO carga_archivo (nombre_archivo, id_usuario, filas_leidas, filas_cargadas,
                       filas_rechazadas) VALUES (%s, %s, 0, 0, 0) RETURNING id_carga""",
                    (nombre or Path(ruta).name, id_usuario))
        id_carga = cur.fetchone()[0]
        cats = catalogos(cur)
        ya_cargadas = llaves_cargadas(cur, tipo)
        vistas = {}  # llave -> número de fila donde apareció primero
        buenas, rechazadas = [], []
        for numero_fila, valores in filas:
            try:
                llave, fila = revisar(valores, cats)
                if llave in vistas:
                    raise Rechazo(f'fila repetida (igual a la fila {vistas[llave]})')
                if llave in ya_cargadas:
                    raise Rechazo('ya estaba cargada en una carga anterior')
                vistas[llave] = numero_fila
                buenas.append(fila)
            except Rechazo as motivo:
                rechazadas.append((id_carga, numero_fila, ';'.join(texto(v) for v in valores), str(motivo)[:200]))
        guardar(cur, tipo, buenas, id_carga)
        execute_values(cur, 'INSERT INTO fila_rechazada (id_carga, numero_fila, contenido, motivo) VALUES %s',
                       rechazadas, page_size=1000)
        cur.execute("""UPDATE carga_archivo SET filas_leidas = %s, filas_cargadas = %s, filas_rechazadas = %s
                       WHERE id_carga = %s""", (len(filas), len(buenas), len(rechazadas), id_carga))
    return {
        'archivo': nombre or Path(ruta).name, 'id_carga': id_carga,
        'leidas': len(filas), 'cargadas': len(buenas), 'rechazadas': len(rechazadas),
        # motivo sin el valor entre paréntesis, para agruparlos en el reporte
        'motivos': Counter(r[3].split(' (')[0] for r in rechazadas),
    }


# ---------------------------------------------------------------------
# Paso 6: comprobar (leídas = cargadas + rechazadas)
# ---------------------------------------------------------------------
def comprobar(conn):
    with conn, conn.cursor() as cur:
        cur.execute((CARPETA / 'comprobar.sql').read_text(encoding='utf-8'))
        columnas = [c.name for c in cur.description]
        return [dict(zip(columnas, fila)) for fila in cur.fetchall()]


def conectar():
    load_dotenv(CARPETA / '.env')
    if not os.getenv('PGPASSWORD'):
        os.environ['PGPASSWORD'] = getpass('Contraseña de PostgreSQL: ')
    try:
        conn = psycopg2.connect('')  # libpq toma PGHOST, PGPORT, PGDATABASE, PGUSER y PGPASSWORD
    except UnicodeDecodeError as e:  # en Windows el error de conexión llega en cp1252 y psycopg2 no lo lee
        sys.exit('No se pudo conectar: ' + e.object.decode('cp1252', errors='replace').strip())
    conn.set_client_encoding('UTF8')
    return conn


def main(rutas):
    conn = conectar()
    try:
        for ruta in rutas or [CARPETA / r for r in ARCHIVOS]:
            r = cargar_archivo(conn, ruta)
            print(f"\n{r['archivo']} (carga {r['id_carga']}): leídas {r['leidas']} · "
                  f"cargadas {r['cargadas']} · rechazadas {r['rechazadas']}")
            for motivo, cuantas in r['motivos'].most_common():
                print(f'   {cuantas:>6}  {motivo}')
        print('\nComprobación (paso 6):')
        for c in comprobar(conn):
            print(f"   carga {c['id_carga']} {c['nombre_archivo']}: cuadra={c['cuadra']} "
                  f"rechazos_guardados={c['rechazos_guardados']} filas_en_tablas={c['filas_en_tablas']}")
    finally:
        conn.close()


if __name__ == '__main__':
    main(sys.argv[1:])
