"""Tablero comercial de Supermercados Don Ramón (Grupo 2).

Ejecutar:  python app.py      (necesita el archivo .env, ver .env.example)
"""
from dash import Dash, Input, Output, dcc, html
from flask import Flask

import autenticacion
import pagina_admin
import pagina_tablero
from autenticacion import es_admin, usuario_actual
from seguridad import NOMBRE_PERFIL

server = Flask(__name__)
autenticacion.registrar(server)

dash_app = Dash(__name__, server=server, title="Tablero · Don Ramón", suppress_callback_exceptions=True,
                update_title=None, meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}])
app = server  # Vercel detecta app:app como aplicación WSGI.

PAGINAS = {
    "/": ("Tablero", pagina_tablero.layout, False),
    "/carga": ("Cargar datos", pagina_admin.layout_carga, True),
    "/usuarios": ("Usuarios", pagina_admin.layout_usuarios, True),
    "/cuenta": ("Mi cuenta", pagina_admin.layout_cuenta, False),
}

dash_app.layout = html.Div([
    dcc.Location(id="url"),
    html.Header(id="encabezado"),
    html.Main(id="contenido"),
])


def encabezado(ruta):
    u = usuario_actual()
    enlaces = [dcc.Link(titulo, href=r, className="nav" + (" activo" if r == ruta else ""))
               for r, (titulo, _, solo_admin) in PAGINAS.items() if not solo_admin or es_admin()]
    return [
        html.Div([html.Div("Supermercados Don Ramón · Tablero comercial", className="marca"),
                  html.Div("Margen y reabastecimiento · revisión semanal y cierre mensual", className="lema")]),
        html.Nav(enlaces + [html.Span(f"👤 {u['usuario']} · {NOMBRE_PERFIL.get(u['perfil'], u['perfil'])}", className="perfil"),
                            html.A("Salir", href="/salir", className="nav salir")], className="menu"),
    ]


@dash_app.callback(Output("encabezado", "children"), Output("contenido", "children"), Input("url", "pathname"))
def mostrar(ruta):
    _, fabrica, solo_admin = PAGINAS.get(ruta, PAGINAS["/"])
    if solo_admin and not es_admin():
        return encabezado(ruta), pagina_admin.SIN_PERMISO
    return encabezado(ruta), fabrica()


if __name__ == "__main__":
    import os
    dash_app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8050")),
                 debug=os.getenv("DEBUG", "0") == "1")
