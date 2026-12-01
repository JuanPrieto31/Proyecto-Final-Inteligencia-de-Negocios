"""Pruebas de las fórmulas de los seis indicadores con datos pequeños calculados a mano."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import indicadores as ind  # noqa: E402


def lineas(filas):
    v = pd.DataFrame(filas, columns=["mes", "cod_tienda", "num_tiquete", "cod_producto", "unidades",
                                     "precio_unitario", "costo_unitario"])
    v["mes"] = v["mes"].map(lambda m: pd.Period(m, "M"))
    v["venta"] = v["unidades"] * v["precio_unitario"]
    v["costo"] = v["unidades"] * v["costo_unitario"]
    return v


V = lineas([
    ("2026-09", "T01", "1", "A", 2, 1000, 800),   # venta 2000, costo 1600
    ("2026-09", "T01", "2", "B", 1, 3000, 2000),  # venta 3000, costo 2000
    ("2026-10", "T01", "3", "A", 2, 1000, 800),   # venta 2000
    ("2026-10", "T01", "3", "B", 2, 3000, 2000),  # venta 6000  (mismo tiquete)
    ("2026-10", "T02", "3", "A", 4, 900, 800),    # venta 3600  (tiquete 3 de otra tienda)
])
I = pd.DataFrame({"mes": [pd.Period("2026-10", "M")] * 4, "cod_tienda": ["T01", "T01", "T02", "T02"],
                  "cod_producto": ["A", "B", "A", "B"], "existencias": [31, 0, 62, 10]})


def test_margen_bruto():
    oct_ = V[V["mes"] == pd.Period("2026-10", "M")]
    # ventas 11600, costo 1600+4000+3200 = 8800 → (11600-8800)/11600 = 24,14 %
    assert ind.margen_bruto(oct_) == pytest.approx(24.1379, abs=1e-3)


def test_referencias_agotadas():
    assert ind.referencias_agotadas(I) == 25.0  # 1 de 4


def test_tiquete_promedio_cuenta_tiquetes_por_tienda():
    oct_ = V[V["mes"] == pd.Period("2026-10", "M")]
    # 2 tiquetes distintos (T01-3 y T02-3): 11600 / 2 = 5800
    assert ind.tiquete_promedio(oct_) == 5800
    sep = V[V["mes"] == pd.Period("2026-09", "M")]
    assert ind.variacion(ind.tiquete_promedio(oct_), ind.tiquete_promedio(sep)) == pytest.approx(132.0)


def test_desviacion_precio_vs_cadena():
    oct_ = V[V["mes"] == pd.Period("2026-10", "M")]
    # Producto A: cadena = (2000+3600)/(2+4) = 933,33. T02 vende a 900 → −3,57 %
    t02 = ind.desviacion_precio(oct_[oct_["cod_tienda"] == "T02"], oct_)
    assert t02 == pytest.approx((900 - 5600 / 6) / (5600 / 6) * 100, abs=1e-6)
    assert ind.desviacion_precio(oct_, oct_) == pytest.approx(0, abs=1e-9)  # toda la cadena


def test_cobertura():
    oct_ = V[V["mes"] == pd.Period("2026-10", "M")]
    # T01-A: 31 existencias / (2 vendidas / 31 días) = 480,5 días
    t = ind.cobertura_por_referencia(I, oct_, "2026-10").set_index(["cod_tienda", "cod_producto"])
    assert t.loc[("T01", "A"), "cobertura"] == pytest.approx(480.5)
    # Conjunto: 103 / (8 / 31) = 399,1
    assert ind.cobertura(I, oct_, "2026-10") == pytest.approx(103 / (8 / 31))


@pytest.mark.parametrize("clave, valor, color", [
    ("margen", 22, "verde"), ("margen", 18, "amarillo"), ("margen", 17.9, "rojo"),
    ("agotadas", 4.9, "verde"), ("agotadas", 10, "amarillo"), ("agotadas", 10.1, "rojo"),
    ("var_tiquete", 0.1, "verde"), ("var_tiquete", -3, "amarillo"), ("var_tiquete", -3.1, "rojo"),
    ("desv_precio", -2, "verde"), ("desv_precio", -5, "amarillo"), ("desv_precio", -5.1, "rojo"),
    ("cobertura", 20, "verde"), ("cobertura", 10, "amarillo"), ("cobertura", 40, "amarillo"),
    ("cobertura", 5, "rojo"), ("cobertura", 50, "rojo"),
    ("var_ventas", 0, "verde"), ("var_ventas", -4, "amarillo"), ("var_ventas", -6, "rojo"),
    ("margen", None, "sin_dato"),
])
def test_semaforo(clave, valor, color):
    assert ind.semaforo(clave, valor) == color


def test_calcular_todos_sin_mes_anterior_no_falla():
    r = ind.calcular_todos(V[V["mes"] == pd.Period("2026-10", "M")], I, V, "2026-10")
    assert r["var_ventas"] is None and r["margen"] == 24.1
