"""Cálculo de los seis indicadores del Momento 1 y de su semáforo.

Funciones puras sobre DataFrames (sin base de datos) para poder probarlas.
`v` = líneas de venta con columnas: mes, cod_tienda, num_tiquete, cod_producto,
      unidades, precio_unitario, costo_unitario, venta, costo.
`i` = inventario con columnas: mes, cod_tienda, cod_producto, existencias.
"""
import math

import numpy as np
import pandas as pd

VERDE, AMARILLO, ROJO, SIN_DATO = "verde", "amarillo", "rojo", "sin_dato"

# Nombre, meta (texto), unidad y regla del semáforo de cada indicador.
INDICADORES = {
    "margen": {"nombre": "Margen bruto %", "meta": "Meta ≥ 22 %", "unidad": "%"},
    "agotadas": {"nombre": "% referencias agotadas", "meta": "Meta < 5 %", "unidad": "%"},
    "var_tiquete": {"nombre": "Var. tiquete promedio", "meta": "Meta > 0 % · vs. mes ant.", "unidad": "%"},
    "desv_precio": {"nombre": "Desv. precio vs. cadena", "meta": "Meta ≥ −2 %", "unidad": "%"},
    "cobertura": {"nombre": "Cobertura de inventario", "meta": "Meta 15 a 30 días", "unidad": "días"},
    "var_ventas": {"nombre": "Var. ventas netas", "meta": "Meta ≥ 0 % · vs. mes ant.", "unidad": "%"},
}


def _vacio(x):
    return x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x)))


def semaforo(clave, valor):
    """Color del semáforo según los rangos de la tabla de indicadores."""
    if _vacio(valor):
        return SIN_DATO
    if clave == "margen":
        return VERDE if valor >= 22 else AMARILLO if valor >= 18 else ROJO
    if clave == "agotadas":
        return VERDE if valor < 5 else AMARILLO if valor <= 10 else ROJO
    if clave == "var_tiquete":
        return VERDE if valor > 0 else AMARILLO if valor >= -3 else ROJO
    if clave == "desv_precio":
        return VERDE if valor >= -2 else AMARILLO if valor >= -5 else ROJO
    if clave == "cobertura":
        if 15 <= valor <= 30:
            return VERDE
        return AMARILLO if (7 <= valor < 15 or 30 < valor <= 45) else ROJO
    if clave == "var_ventas":
        return VERDE if valor >= 0 else AMARILLO if valor >= -5 else ROJO
    raise ValueError(clave)


def _div(a, b):
    return float(a) / float(b) if b else float("nan")


# ------------------------------------------------------------------ fórmulas

def margen_bruto(v):
    """(Σ u·precio − Σ u·costo) / Σ u·precio × 100"""
    venta = v["venta"].sum()
    return _div(venta - v["costo"].sum(), venta) * 100


def referencias_agotadas(i):
    """N.º (tienda, producto) con existencias = 0 / N.º (tienda, producto) × 100"""
    return _div((i["existencias"] == 0).sum(), len(i)) * 100


def tiquete_promedio(v):
    """Σ ventas / N.º de tiquetes distintos (el número se repite entre tiendas)."""
    tiquetes = v[["cod_tienda", "num_tiquete"]].drop_duplicates().shape[0]
    return _div(v["venta"].sum(), tiquetes)


def variacion(actual, anterior):
    return _div(actual - anterior, anterior) * 100


def desviacion_precio(v_filtro, v_cadena):
    """Por producto: (precio prom. en la tienda − precio prom. en las 6 tiendas) /
    precio prom. en las 6 tiendas × 100, ponderado por unidades.
    v_filtro: líneas del mes con los filtros; v_cadena: líneas del mes de TODAS las tiendas."""
    if v_filtro.empty:
        return float("nan")
    cadena = v_cadena.groupby("cod_producto").agg(venta=("venta", "sum"), u=("unidades", "sum"))
    cadena = (cadena["venta"] / cadena["u"]).rename("p_cadena")
    tp = v_filtro.groupby(["cod_tienda", "cod_producto"]).agg(venta=("venta", "sum"), u=("unidades", "sum"))
    tp["p_tienda"] = tp["venta"] / tp["u"]
    tp = tp.join(cadena, on="cod_producto")
    tp["desv"] = (tp["p_tienda"] - tp["p_cadena"]) / tp["p_cadena"] * 100
    return _div((tp["desv"] * tp["u"]).sum(), tp["u"].sum())


def dias_del_mes(mes):
    return pd.Period(mes, "M").days_in_month


def cobertura_por_referencia(i_mes, v_mes, mes):
    """Por (tienda, producto): existencias_fin_mes / (unidades vendidas en el mes / días del mes)."""
    vendidas = v_mes.groupby(["cod_tienda", "cod_producto"])["unidades"].sum().rename("vendidas")
    t = i_mes.set_index(["cod_tienda", "cod_producto"]).join(vendidas).reset_index()
    t["vendidas"] = t["vendidas"].fillna(0)
    diarias = t["vendidas"] / dias_del_mes(mes)
    t["cobertura"] = np.where(diarias > 0, t["existencias"] / diarias.where(diarias > 0, 1), np.inf)
    return t


def cobertura(i_mes, v_mes, mes):
    """Cobertura del conjunto filtrado: Σ existencias / (Σ unidades vendidas / días del mes)."""
    t = cobertura_por_referencia(i_mes, v_mes, mes)
    diarias = t["vendidas"].sum() / dias_del_mes(mes)
    return _div(t["existencias"].sum(), diarias)


def calcular_todos(v, i, v_cadena_mes, mes):
    """Los seis indicadores para el mes elegido. v e i ya vienen filtrados por
    tienda/ciudad/categoría/producto pero traen todos los meses."""
    mes = pd.Period(mes, "M")
    vm, va = v[v["mes"] == mes], v[v["mes"] == mes - 1]
    im = i[i["mes"] == mes]
    res = {
        "margen": margen_bruto(vm),
        "agotadas": referencias_agotadas(im),
        "var_tiquete": variacion(tiquete_promedio(vm), tiquete_promedio(va)),
        "desv_precio": desviacion_precio(vm, v_cadena_mes),
        "cobertura": cobertura(im, vm, mes),
        "var_ventas": variacion(vm["venta"].sum(), va["venta"].sum()),
    }
    return {k: (None if _vacio(x) else round(x, 1)) for k, x in res.items()}
