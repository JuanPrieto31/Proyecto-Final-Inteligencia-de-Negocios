"""Pruebas de las reglas de revisión de carga.py (no necesitan la base de datos).

Ejecutar:  python -m pytest test_carga.py   (o  python test_carga.py)
"""
from datetime import datetime

import pytest

from carga import Rechazo, fila_inventario, fila_linea, fila_producto, fila_tienda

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


@pytest.mark.parametrize('campo, valor, rechazo', [
    (0, 'fecha invalida', 'fecha_hora'),
    (0, datetime(2025, 10, 31), 'fecha_hora fuera de'),
    (0, datetime(2026, 12, 1), 'fecha_hora fuera de'),
    (1, None, 'cod_tienda vacío'),
    (1, 'X03', 'cod_tienda mal escrito'),
    (1, 'T99', 'cod_tienda T99 no existe'),
    (2, None, 'num_tiquete vacío'),
    (2, 'X' * 21, 'num_tiquete con más de 20 caracteres'),
    (3, None, 'cod_producto vacío'),
    (3, 'ABC', 'cod_producto no numérico'),
    (4, 1.5, 'unidades con decimales'),
    (4, 0, 'unidades en cero'),
    (5, 0, 'precio_unitario negativo o en cero'),
    (5, 'N/D', 'precio_unitario vacío o no numérico'),
    (6, 'desconocido', 'medio_pago'),
])
def test_rechazos_en_lineas(campo, valor, rechazo):
    fila = BUENA.copy()
    fila[campo] = valor
    assert motivo(fila_linea, fila).startswith(rechazo)


@pytest.mark.parametrize('revisor, fila, rechazo', [
    (fila_tienda, ['T03', None, 'Soledad', 24], 'nombre de tienda vacío'),
    (fila_tienda, ['T03', 'Tienda', 'X' * 51, 24], 'ciudad con más de 50 caracteres'),
    (fila_tienda, ['T03', 'Tienda', 'Soledad', 0], 'metros_cuadrados en cero'),
    (fila_producto, [101, None, 'Abarrotes', 400], 'descripcion vacío'),
    (fila_producto, [101, 'Arroz', None, 400], 'categoria vacío'),
    (fila_producto, [101, 'Arroz', 'Abarrotes', -400], 'costo_unitario negativo o en cero'),
    (fila_inventario, ['202613', 'T03', 7702000803, 0], 'periodo mal escrito'),
    (fila_inventario, ['202612', 'T03', 7702000803, 0], 'periodo fuera de'),
    (fila_inventario, ['202611', 'T99', 7702000803, 0], 'cod_tienda T99 no existe'),
    (fila_inventario, ['202611', 'T03', 101, 0], 'cod_producto 101 no existe'),
    (fila_inventario, ['202611', 'T03', 7702000803, -1], 'existencias_fin_mes negativo'),
])
def test_rechazos_en_catalogos_e_inventario(revisor, fila, rechazo):
    assert motivo(revisor, fila).startswith(rechazo)


def test_noviembre_admite_ventas_e_inventario():
    fila = [datetime(2026, 11, 30, 23, 59, 59)] + BUENA[1:]
    assert motivo(fila_linea, fila) is None
    assert motivo(fila_inventario, ['202611', 'T03', 7702000803, 0]) is None


if __name__ == '__main__':
    raise SystemExit(pytest.main([__file__]))
