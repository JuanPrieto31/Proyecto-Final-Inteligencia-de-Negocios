"""Pruebas de las reglas de revisión de carga.py (no necesitan la base de datos).

Ejecutar:  python -m pytest test_carga.py   (o  python test_carga.py)
"""
from datetime import datetime

from carga import Rechazo, fila_inventario, fila_linea

CATALOGOS = {'tiendas': {'T01', 'T03'}, 'productos': {7702000803}}
BUENA = [datetime(2025, 11, 21, 8, 38, 30), 'T03', 'T03-0001709', 7702000803, 3, 2780, 'Efectivo']


def motivo(revisor, fila):
    try:
        revisor(fila, CATALOGOS)
    except Rechazo as e:
        return str(e)
    return None


def test_fila_buena_se_carga():
    assert motivo(fila_linea, BUENA) is None


def test_fila_sin_fecha_se_rechaza():
    assert motivo(fila_linea, [None] + BUENA[1:]) == 'fecha_hora vacía'


def test_fecha_en_texto_sin_hora_se_rechaza():
    assert motivo(fila_linea, ['22/04/2026'] + BUENA[1:]) == 'fecha_hora en texto dd/mm/aaaa sin hora'


def test_unidades_como_texto_se_corrigen():
    _, fila = fila_linea(BUENA[:4] + ['3,0'] + BUENA[5:], CATALOGOS)
    assert fila[4] == 3


def test_unidades_invalidas_se_rechazan():
    assert motivo(fila_linea, BUENA[:4] + ['-'] + BUENA[5:]).startswith('unidades vacío o no numérico')
    assert motivo(fila_linea, BUENA[:4] + [-2] + BUENA[5:]).startswith('unidades negativo')


def test_producto_que_no_existe_se_rechaza():
    assert motivo(fila_linea, BUENA[:3] + [123] + BUENA[4:]) == 'cod_producto 123 no existe en productos'


def test_medio_de_pago_se_normaliza():
    _, fila = fila_linea(BUENA[:6] + [' TÁRJETA DÉBITO '], CATALOGOS)
    assert fila[6] == 'Tarjeta débito'


def test_inventario_subtotal_y_tienda_con_espacios():
    assert motivo(fila_inventario, ['SUBTOTAL', None, None, 89053]) == 'fila de subtotal'
    llave, _ = fila_inventario(['202608', ' t03', 7702000803, '54,0'], CATALOGOS)
    assert llave == ('202608', 'T03', 7702000803)


if __name__ == '__main__':
    for nombre, prueba in list(globals().items()):
        if nombre.startswith('test_'):
            prueba()
            print('ok', nombre)
