"""Prueba de los cuatro tipos de XLSX y de la migración del cierre."""
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import psycopg2
import pytest
from openpyxl import Workbook
from psycopg2 import sql
from sqlalchemy.engine import make_url

from carga import COLUMNAS, cargar_archivo, comprobar

RAIZ = Path(__file__).resolve().parent


@pytest.fixture
def base_carga():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Defina TEST_DATABASE_URL para las pruebas con PostgreSQL")
    dsn = make_url(url).set(drivername="postgresql").render_as_string(hide_password=False)
    esquema = sql.Identifier(f"test_carga_{uuid4().hex}")
    conn = psycopg2.connect(dsn)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(sql.SQL("CREATE SCHEMA {}").format(esquema))
            cur.execute(sql.SQL("SET search_path TO {}").format(esquema))
            # Partir del límite publicado antes de la migración.
            estructura = (RAIZ / "esquema.sql").read_text(encoding="utf-8")
            cur.execute(estructura.replace("'2026-12-01'", "'2026-11-01'"))
        yield conn
    finally:
        with conn, conn.cursor() as cur:
            cur.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(esquema))
        conn.close()


def test_carga_completa_de_cada_archivo_y_migracion(base_carga, tmp_path):
    def cargar(tipo, filas, nombre=None):
        ruta = tmp_path / f"{nombre or tipo}.xlsx"
        libro = Workbook()
        hoja = libro.active
        hoja.append(["Supermercados Don Ramón"])
        hoja.append(COLUMNAS[tipo])
        for fila in filas:
            hoja.append(fila)
        libro.save(ruta)
        libro.close()
        return cargar_archivo(base_carga, ruta)

    tienda = ["T03", "Tienda de prueba", "Soledad", 120]
    producto = [7702000803, "Arroz", "Abarrotes", 1000]
    anterior = [datetime(2026, 10, 31, 8), "T03", "PREVIO", 7702000803, 3, 2780, "Efectivo"]
    cierre = [datetime(2026, 11, 30, 23, 59, 59), "T03", "CIERRE", 7702000803, 3, 2780, "Efectivo"]

    resultados = [
        (cargar("tiendas", [tienda, ["X03", *tienda[1:]]]), (2, 1, 1)),
        (cargar("productos", [producto, [7702000804, *producto[1:-1], 0]]), (2, 1, 1)),
        (cargar("lineas", [anterior], nombre="ventas_octubre"), (1, 1, 0)),
    ]
    with base_carga.cursor() as cur:
        cur.execute((RAIZ / "sql" / "mes_cierre_noviembre.sql").read_text(encoding="utf-8"))

    reporte_cierre = cargar("lineas", [cierre, cierre, [None, *cierre[1:]]], nombre="cierre_noviembre")
    resultados.extend([
        (reporte_cierre, (3, 1, 2)),
        (cargar("lineas", [cierre], nombre="cierre_repetido"), (1, 0, 1)),
        (cargar("inventario", [["202611", "T03", 7702000803, 0],
                             ["202612", "T03", 7702000803, 1]]), (2, 1, 1)),
    ])
    for reporte, esperado in resultados:
        assert (reporte["leidas"], reporte["cargadas"], reporte["rechazadas"]) == esperado
    assert reporte_cierre["motivos"]["fila repetida"] == 1

    cuadres = comprobar(base_carga)
    assert len(cuadres) == len(resultados)
    assert all(fila["cuadra"] and fila["rechazos_guardados"] for fila in cuadres)
    assert all(fila["filas_en_tablas"] == fila["filas_cargadas"] for fila in cuadres)
    with base_carga.cursor() as cur:
        cur.execute("SELECT to_char(fecha_hora, 'YYYY-MM') FROM linea_venta ORDER BY fecha_hora")
        assert cur.fetchall() == [("2026-10",), ("2026-11",)]
        with pytest.raises(psycopg2.errors.CheckViolation):
            cur.execute("UPDATE linea_venta SET fecha_hora = '2026-12-01' WHERE num_tiquete = 'CIERRE'")
    base_carga.rollback()
