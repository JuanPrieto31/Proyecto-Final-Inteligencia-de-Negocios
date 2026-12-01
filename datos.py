"""Lectura de la base de datos y armado de lo que muestra el tablero.

Todas las consultas SQL están en CONSULTAS: si esquema.sql usa otros nombres
de columna, solo se cambia aquí.
"""
import threading

import pandas as pd
from sqlalchemy import text

import indicadores as ind
from db import engine

CONSULTAS = {
    "version": "SELECT count(*) AS n, coalesce(max(id_carga), 0) AS m FROM carga_archivo",
    "ventas": """
        SELECT lv.id_linea, lv.fecha_hora, lv.cod_tienda, t.nombre AS tienda, t.ciudad, lv.num_tiquete,
               lv.cod_producto, p.descripcion, c.nombre AS categoria, lv.unidades,
               lv.precio_unitario, p.costo_unitario, lv.medio_pago,
               ca.nombre_archivo AS archivo, ca.fecha_carga
        FROM linea_venta lv
        JOIN tienda t        ON t.cod_tienda = lv.cod_tienda
        JOIN producto p      ON p.cod_producto = lv.cod_producto
        JOIN categoria c     ON c.id_categoria = p.id_categoria
        JOIN carga_archivo ca ON ca.id_carga = lv.id_carga
    """,
    "inventario": """
        SELECT im.periodo, im.cod_tienda, t.nombre AS tienda, t.ciudad, im.cod_producto, p.descripcion,
               c.nombre AS categoria, im.existencias_fin_mes AS existencias,
               ca.nombre_archivo AS archivo
        FROM inventario_mensual im
        JOIN tienda t        ON t.cod_tienda = im.cod_tienda
        JOIN producto p      ON p.cod_producto = im.cod_producto
        JOIN categoria c     ON c.id_categoria = p.id_categoria
        JOIN carga_archivo ca ON ca.id_carga = im.id_carga
    """,
    "ultima_carga": """
        SELECT nombre_archivo, fecha_carga FROM carga_archivo ORDER BY fecha_carga DESC, id_carga DESC LIMIT 1
    """,
}

_cache = {"version": None, "datos": None}
_candado = threading.Lock()


def _leer():
    with engine.connect() as conn:
        v = pd.read_sql(text(CONSULTAS["ventas"]), conn)
        i = pd.read_sql(text(CONSULTAS["inventario"]), conn)
        ultima = conn.execute(text(CONSULTAS["ultima_carga"])).mappings().first()
    for col in ("unidades", "precio_unitario", "costo_unitario"):
        v[col] = pd.to_numeric(v[col], errors="coerce").astype(float)
    v["fecha_hora"] = pd.to_datetime(v["fecha_hora"])
    v["mes"] = v["fecha_hora"].dt.to_period("M")
    v["venta"] = v["unidades"] * v["precio_unitario"]
    v["costo"] = v["unidades"] * v["costo_unitario"]
    v["num_tiquete"] = v["num_tiquete"].astype(str)
    # cod_producto es BIGINT en esquema.sql: se maneja como texto en los filtros.
    v["cod_producto"] = v["cod_producto"].astype(str)
    i["cod_producto"] = i["cod_producto"].astype(str)
    # periodo es CHAR(6) «aaaamm» en esquema.sql.
    i["mes"] = pd.to_datetime(i["periodo"].astype(str).str.strip(), format="%Y%m").dt.to_period("M")
    i["existencias"] = pd.to_numeric(i["existencias"], errors="coerce")
    return {"v": v, "i": i, "ultima": dict(ultima) if ultima else None}


def datos():
    """Datos en memoria; se vuelven a leer solo si hubo una carga nueva."""
    with engine.connect() as conn:
        version = tuple(conn.execute(text(CONSULTAS["version"])).first())
    with _candado:
        if _cache["version"] != version:
            _cache["datos"] = _leer()
            _cache["version"] = version
        return _cache["datos"]


def opciones():
    d = datos()
    v, i = d["v"], d["i"]
    meses = sorted(set(v["mes"].dropna()) | set(i["mes"].dropna()), reverse=True)
    tiendas = (pd.concat([v[["cod_tienda", "tienda", "ciudad"]], i[["cod_tienda", "tienda", "ciudad"]]])
               .drop_duplicates("cod_tienda").sort_values("cod_tienda"))
    productos = (pd.concat([v[["cod_producto", "descripcion", "categoria"]],
                            i[["cod_producto", "descripcion", "categoria"]]])
                 .drop_duplicates("cod_producto").sort_values("descripcion"))
    return {
        "meses": [str(m) for m in meses],
        "tiendas": tiendas.to_dict("records"),
        "ciudades": sorted(tiendas["ciudad"].unique()),
        "categorias": sorted(productos["categoria"].unique()),
        "productos": productos.to_dict("records"),
        "ultima": d["ultima"],
    }


def filtrar(df, tiendas=None, ciudades=None, categorias=None, productos=None):
    m = pd.Series(True, index=df.index)
    if tiendas:
        m &= df["cod_tienda"].isin(tiendas)
    if ciudades:
        m &= df["ciudad"].isin(ciudades)
    if categorias:
        m &= df["categoria"].isin(categorias)
    if productos:
        m &= df["cod_producto"].isin(productos)
    return df[m]


def tablero(mes, **filtros):
    """Todo lo que necesita la pantalla principal para el mes y los filtros."""
    d = datos()
    mes = pd.Period(mes, "M")
    v_all, i_all = d["v"], d["i"]
    v = filtrar(v_all, **filtros)
    i = filtrar(i_all, **filtros)
    # Para la desviación de precio, la cadena son las 6 tiendas (sin filtro de tienda/ciudad).
    v_cadena = filtrar(v_all[v_all["mes"] == mes], categorias=filtros.get("categorias"),
                       productos=filtros.get("productos"))
    kpis = ind.calcular_todos(v, i, v_cadena, mes)

    vm = v[v["mes"] == mes]
    por_tienda = (vm.groupby(["cod_tienda", "tienda"]).agg(venta=("venta", "sum"), costo=("costo", "sum"))
                  .reset_index())
    por_tienda["margen"] = ((por_tienda["venta"] - por_tienda["costo"]) / por_tienda["venta"] * 100).round(1)

    por_mes = v.groupby("mes").agg(venta=("venta", "sum"), costo=("costo", "sum")).reset_index()
    por_mes["margen"] = ((por_mes["venta"] - por_mes["costo"]) / por_mes["venta"] * 100).round(1)
    por_mes["mes"] = por_mes["mes"].astype(str)

    im = i[i["mes"] == mes]
    cob = ind.cobertura_por_referencia(im[["cod_tienda", "cod_producto", "existencias"]], vm, mes)
    cob = cob.merge(im[["cod_tienda", "cod_producto", "tienda", "descripcion", "categoria"]],
                    on=["cod_tienda", "cod_producto"])
    reab = cob[(cob["existencias"] == 0) | (cob["cobertura"] < 15)].copy()
    reab["urgencia"] = reab["cobertura"].where(reab["existencias"] > 0, -1)
    reab = reab.sort_values(["urgencia", "vendidas"], ascending=[True, False])
    reab["cobertura_txt"] = reab.apply(
        lambda r: "Agotado" if r["existencias"] == 0 else f"{r['cobertura']:.0f} días", axis=1)
    reab["estado"] = reab["existencias"].map(lambda e: "🔴" if e == 0 else "🟡")

    return {"kpis": kpis, "por_tienda": por_tienda, "por_mes": por_mes, "reabastecer": reab}


def detalle(mes=None, cod_tienda=None, limite=2000, **filtros):
    """Líneas de venta que forman una barra (tienda + mes) o un punto (mes)."""
    d = datos()
    v = filtrar(d["v"], **filtros)
    if mes:
        mes = pd.Period(mes, "M")
        v = v[v["mes"] == mes]
        cadena = filtrar(d["v"][d["v"]["mes"] == mes], categorias=filtros.get("categorias"),
                         productos=filtros.get("productos"))
        p_cad = (cadena.groupby("cod_producto")["venta"].sum() / cadena.groupby("cod_producto")["unidades"].sum())
        v = v.join(p_cad.rename("precio_cadena"), on="cod_producto")
    if cod_tienda:
        v = v[v["cod_tienda"] == cod_tienda]
    total = len(v)
    venta, costo = v["venta"].sum(), v["costo"].sum()
    v = v.sort_values("fecha_hora", ascending=False).head(limite)
    filas = pd.DataFrame({
        "Fecha y hora": v["fecha_hora"].dt.strftime("%d/%m/%Y %H:%M"),
        "Tienda": v["cod_tienda"],
        "Tiquete": v["num_tiquete"],
        "Producto": v["descripcion"],
        "Categoría": v["categoria"],
        "Und.": v["unidades"].astype(int),
        "Precio": v["precio_unitario"].round(0),
        "Precio cadena": v.get("precio_cadena", pd.Series(dtype=float)).round(0),
        "Costo": v["costo_unitario"].round(0),
        "Margen línea %": ((v["precio_unitario"] - v["costo_unitario"]) / v["precio_unitario"] * 100).round(1),
        "Archivo de origen": v["archivo"],
        "Cargado el": pd.to_datetime(v["fecha_carga"]).dt.strftime("%d/%m/%Y %H:%M"),
    })
    resumen = {"filas": total, "venta": venta,
               "margen": round((venta - costo) / venta * 100, 1) if venta else None}
    return filas, resumen
