"""Pantalla principal: filtros, 6 indicadores con semáforo, gráficas,
productos a reabastecer y detalle con un clic."""
import plotly.graph_objects as go
from dash import Input, Output, State, callback, ctx, dash_table, dcc, html, no_update

import datos
import formato as f
import indicadores as ind

FORMULAS = {
    "margen": "(Σ unidades × precio − Σ unidades × costo) / Σ unidades × precio × 100",
    "agotadas": "Referencias (tienda, producto) con existencias = 0 / total de referencias del mes × 100",
    "var_tiquete": "Tiquete promedio = ventas / tiquetes distintos; variación frente al mes anterior",
    "desv_precio": "Precio promedio en la tienda frente al de las 6 tiendas, por producto, ponderado por "
                   "unidades. Con todas las tiendas da 0: filtre por tienda o ciudad para compararla.",
    "cobertura": "Existencias al cierre / (unidades vendidas en el mes / días del mes)",
    "var_ventas": "(Ventas del mes − ventas del mes anterior) / ventas del mes anterior × 100",
}
GRAF_CONFIG = {"displayModeBar": False, "responsive": True}


def _valor(clave, x):
    if x is None:
        return "—"
    if clave == "cobertura":
        return f"{f.num(x, 0)} días"
    if clave in ("var_tiquete", "var_ventas", "desv_precio"):
        return f"{f.signo(x)} %"
    return f"{f.num(x, 1)} %"


def tarjeta(clave, x):
    meta = ind.INDICADORES[clave]
    color = ind.semaforo(clave, x)
    return html.Div([
        html.Div(meta["nombre"], className="kpi-nombre"),
        html.Div(_valor(clave, x), className="kpi-valor"),
        html.Div([html.Span(meta["meta"]),
                  html.Span(className=f"punto {color}", title=color.replace("_", " "))], className="kpi-meta"),
    ], className=f"kpi borde-{color}", title=FORMULAS[clave])


def _drop(id_, etiqueta, multi=True, ph="Todas"):
    return html.Div([html.Label(etiqueta, htmlFor=id_),
                     dcc.Dropdown(id=id_, multi=multi, placeholder=ph, clearable=multi)], className="filtro")


def layout():
    op = datos.opciones()
    ultima = op["ultima"]
    origen = (f"Datos cargados el {ultima['fecha_carga']:%d/%m/%Y %H:%M} · último archivo: {ultima['nombre_archivo']}"
              if ultima else "Todavía no se ha cargado ningún archivo.")
    if not op["meses"]:
        return html.Div([html.H2("Aún no hay datos"),
                         html.P("Un administrador debe cargar los archivos del cliente en «Cargar datos».")],
                        className="panel")
    return html.Div([
        html.Div(origen, className="origen"),
        html.Details([
            html.Summary("Filtros"),
            html.Div([
                html.Div([html.Label("Periodo (mes)", htmlFor="f-mes"),
                          dcc.Dropdown(id="f-mes", clearable=False, value=op["meses"][0],
                                       options=[{"label": f.mes_largo(m), "value": m} for m in op["meses"]])],
                         className="filtro"),
                _drop("f-tienda", "Tienda"), _drop("f-ciudad", "Ciudad"),
                _drop("f-categoria", "Categoría"), _drop("f-producto", "Producto", ph="Buscar referencia…"),
                html.Button("Limpiar filtros", id="b-limpiar", className="btn", n_clicks=0),
            ], className="filtros"),
        ], open=True, className="panel caja-filtros"),
        dcc.Loading(html.Div(id="kpis", className="kpis"), type="dot"),
        html.Div([
            html.Div([html.Div([html.Span("Margen bruto % por tienda", className="titulo"),
                                html.Span("Clic en una barra → detalle", className="pista")], className="cabeza"),
                      dcc.Graph(id="g-tienda", config=GRAF_CONFIG, style={"height": "290px"})], className="panel"),
            html.Div([html.Div([html.Span("Margen bruto % y ventas por mes", className="titulo"),
                                html.Span("Clic en un punto → detalle del mes", className="pista")], className="cabeza"),
                      dcc.Graph(id="g-mes", config=GRAF_CONFIG, style={"height": "290px"})], className="panel"),
        ], className="fila-2"),
        html.Div(id="detalle", className="panel detalle", style={"display": "none"}),
        html.Div([
            html.Div([html.Span("Productos a reabastecer", className="titulo"),
                      html.Span("Agotados o con cobertura menor a 15 días · más urgentes primero", className="pista gris")],
                     className="cabeza"),
            dash_table.DataTable(
                id="t-reabastecer", page_size=10, sort_action="native", filter_action="native",
                export_format="xlsx", export_headers="display",
                columns=[{"name": n, "id": i} for n, i in [("", "estado"), ("Tienda", "cod_tienda"),
                         ("Producto", "descripcion"), ("Categoría", "categoria")]]
                + [f.col_num("Existencias", "existencias"), f.col_num("Vendidas en el mes", "vendidas"),
                   {"name": "Cobertura", "id": "cobertura_txt"}],
                **f.TABLA,
                style_data_conditional=[{"if": {"filter_query": "{existencias} = 0"}, "backgroundColor": "#fdecea"}],
            ),
        ], className="panel"),
        dcc.Store(id="sel"),
    ])


def _filtros(tiendas, ciudades, categorias, productos):
    return dict(tiendas=tiendas or None, ciudades=ciudades or None,
                categorias=categorias or None, productos=productos or None)


@callback(Output("f-tienda", "options"), Output("f-ciudad", "options"), Output("f-categoria", "options"),
          Output("f-producto", "options"), Input("f-ciudad", "value"), Input("f-categoria", "value"))
def opciones_filtros(ciudades, categorias):
    op = datos.opciones()
    tiendas = [t for t in op["tiendas"] if not ciudades or t["ciudad"] in ciudades]
    prods = [p for p in op["productos"] if not categorias or p["categoria"] in categorias]
    return ([{"label": f"{t['cod_tienda']} · {t['tienda']}", "value": t["cod_tienda"]} for t in tiendas],
            op["ciudades"], op["categorias"],
            [{"label": f"{p['descripcion']} ({p['cod_producto']})", "value": p["cod_producto"]} for p in prods])


@callback(Output("f-tienda", "value"), Output("f-ciudad", "value"), Output("f-categoria", "value"),
          Output("f-producto", "value"), Input("b-limpiar", "n_clicks"), prevent_initial_call=True)
def limpiar(_):
    return None, None, None, None


def _graf_tienda(pt):
    colores = [f.COLOR[ind.semaforo("margen", m)] for m in pt["margen"]]
    fig = go.Figure(go.Bar(
        x=pt["cod_tienda"], y=pt["margen"], marker_color=colores, text=[f.num(m, 1) for m in pt["margen"]],
        textposition="outside", customdata=pt[["tienda"]].values,
        hovertemplate="%{x} · %{customdata[0]}<br>Margen %{y:.1f} %<extra></extra>"))
    fig.add_hline(y=22, line_dash="dash", line_color="#1f4e79",
                  annotation_text="Meta 22 %", annotation_position="top right")
    tope = max([25] + list(pt["margen"].fillna(0) + 3))
    fig.update_layout(separators=",.", margin=dict(l=40, r=10, t=10, b=30), yaxis=dict(range=[0, tope], ticksuffix=" %"),
                      plot_bgcolor="#fff", paper_bgcolor="#fff", font=dict(family="Segoe UI, Arial"))
    fig.update_yaxes(gridcolor="#eee")
    return fig


def _graf_mes(pm, mes):
    x = [f.mes_corto(m) for m in pm["mes"]]
    fig = go.Figure()
    # Barras (ventas, eje izquierdo) primero y la línea del margen encima (eje derecho).
    fig.add_bar(x=x, y=pm["venta"] / 1e6, name="Ventas netas (millones)",
                marker_color=["#d4d4d4" if m != mes else "#9a9a9a" for m in pm["mes"]],
                customdata=pm["mes"], hovertemplate="%{x}<br>Ventas $ %{y:,.1f} millones<extra></extra>")
    fig.add_scatter(x=x, y=pm["margen"], name="Margen %", mode="lines+markers", yaxis="y2",
                    line=dict(color="#222", width=3),
                    marker=dict(size=10, color=[f.COLOR[ind.semaforo("margen", m)] for m in pm["margen"]],
                                line=dict(color="#222", width=1)),
                    customdata=pm["mes"], hovertemplate="%{x}<br>Margen %{y:.1f} %<extra></extra>")
    bajo = min([15] + list(pm["margen"].dropna() - 2))
    alto = max([30] + list(pm["margen"].dropna() + 2))
    fig.add_shape(type="line", xref="paper", x0=0, x1=1, yref="y2", y0=22, y1=22,
                  line=dict(color="#1f4e79", dash="dash"))
    fig.update_layout(margin=dict(l=45, r=45, t=10, b=30), plot_bgcolor="#fff", paper_bgcolor="#fff",
                      separators=",.", legend=dict(orientation="h", y=1.12, x=0), font=dict(family="Segoe UI, Arial"),
                      yaxis=dict(ticksuffix=" M", tickprefix="$", gridcolor="#f0f0f0", rangemode="tozero"),
                      yaxis2=dict(overlaying="y", side="right", range=[bajo, alto], dtick=5, ticksuffix=" %", showgrid=False))
    return fig


@callback(Output("kpis", "children"), Output("g-tienda", "figure"), Output("g-mes", "figure"),
          Output("t-reabastecer", "data"),
          Input("f-mes", "value"), Input("f-tienda", "value"), Input("f-ciudad", "value"),
          Input("f-categoria", "value"), Input("f-producto", "value"))
def actualizar(mes, tiendas, ciudades, categorias, productos):
    r = datos.tablero(mes, **_filtros(tiendas, ciudades, categorias, productos))
    kpis = [tarjeta(k, r["kpis"][k]) for k in ind.INDICADORES]
    reab = r["reabastecer"][["estado", "cod_tienda", "descripcion", "categoria", "existencias", "vendidas",
                             "cobertura_txt"]].copy()
    reab["vendidas"] = reab["vendidas"].astype(int)
    return kpis, _graf_tienda(r["por_tienda"]), _graf_mes(r["por_mes"], mes), reab.to_dict("records")


@callback(Output("sel", "data"),
          Input("g-tienda", "clickData"), Input("g-mes", "clickData"), Input("f-mes", "value"),
          prevent_initial_call=True)
def seleccionar(clic_tienda, clic_mes, mes):
    if ctx.triggered_id == "g-tienda" and clic_tienda:
        return {"mes": mes, "tienda": clic_tienda["points"][0]["x"]}
    if ctx.triggered_id == "g-mes" and clic_mes:
        return {"mes": clic_mes["points"][0]["customdata"], "tienda": None}
    return None


@callback(Output("detalle", "children"), Output("detalle", "style"),
          Input("sel", "data"), Input("f-tienda", "value"), Input("f-ciudad", "value"),
          Input("f-categoria", "value"), Input("f-producto", "value"))
def mostrar_detalle(sel, tiendas, ciudades, categorias, productos):
    if not sel:
        return None, {"display": "none"}
    filas, res = datos.detalle(sel["mes"], sel["tienda"], **_filtros(tiendas, ciudades, categorias, productos))
    que = f"{sel['tienda']} · " if sel["tienda"] else ""
    titulo = f"Detalle: {que}{f.mes_largo(sel['mes'])} · margen {f.num(res['margen'], 1)} %"
    nota = (f"{f.num(res['filas'])} líneas de venta · ventas {f.pesos(res['venta'])}"
            + (f" · se muestran las {f.num(len(filas))} más recientes" if res["filas"] > len(filas) else ""))
    return [
        html.Div([html.Span(titulo, className="titulo"),
                  html.Button("✕ Cerrar", id="b-cerrar", className="btn chico", n_clicks=0)], className="cabeza"),
        html.Div(nota, className="pista gris"),
        dash_table.DataTable(
            data=filas.to_dict("records"),
            columns=[f.col_num(c, c, 1 if c == "Margen línea %" else 0)
                     if c in ("Und.", "Precio", "Precio cadena", "Costo", "Margen línea %")
                     else {"name": c, "id": c} for c in filas.columns],
            page_size=12, sort_action="native", filter_action="native",
            export_format="xlsx", export_headers="display", **f.TABLA),
    ], {"display": "block"}


@callback(Output("sel", "data", allow_duplicate=True), Output("g-tienda", "clickData"),
          Output("g-mes", "clickData"), Input("b-cerrar", "n_clicks"), prevent_initial_call=True)
def cerrar(n):
    return (None, None, None) if n else (no_update, no_update, no_update)
