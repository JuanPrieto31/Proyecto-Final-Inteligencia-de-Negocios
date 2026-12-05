"""Páginas de cuenta y de administrador: cargar datos, gestionar usuarios y
cambiar la propia contraseña. Cada callback revisa el perfil en el servidor."""
import base64
import os
import tempfile
from datetime import datetime
from pathlib import Path

from dash import Input, Output, State, callback, ctx, dash_table, dcc, html, no_update
from sqlalchemy import text

import formato as f
import seguridad
from autenticacion import es_admin, usuario_actual
from db import engine

# Vercel no acepta peticiones de más de 4,5 MB (el archivo viaja en base64, +33 %).
EN_VERCEL = bool(os.getenv("VERCEL"))
LIMITE_SUBIDA = 3_300_000 if EN_VERCEL else -1

SIN_PERMISO = html.Div([html.H2("Sin permiso"),
                        html.P("Esta página es solo para el perfil administrador.")], className="panel")


# ----------------------------------------------------------- reglas de contraseña

def lista_reglas(contrasena, usuario=""):
    """Lista visual de las reglas: ✔ en verde las que se cumplen."""
    fallas = " ".join(seguridad.errores_contrasena(contrasena or "", usuario))
    reglas = [("Al menos 10 caracteres", "al menos 10"), ("Hasta 72 bytes en UTF-8", "72 bytes"),
              ("Una letra mayúscula", "mayúscula"),
              ("Una letra minúscula", "minúscula"), ("Un número", "número"),
              ("Un carácter especial: ! @ # $ % & * ? …", "especial"), ("Sin espacios", "espacios"),
              ("No contiene el usuario ni es una contraseña común", "usuario|común")]
    items = []
    for texto, clave in reglas:
        ok = bool(contrasena) and not any(k in fallas for k in clave.split("|"))
        items.append(html.Li(("✔ " if ok else "✖ ") + texto, className="ok" if ok else "no"))
    return html.Ul(items, className="reglas")


def _clave(id_, etiqueta, autocompletar="new-password"):
    return html.Div([html.Label(etiqueta, htmlFor=id_),
                     dcc.Input(id=id_, type="password", maxLength=128, autoComplete=autocompletar,
                               className="entrada", debounce=False)], className="campo")


def _mensaje(errores, exito):
    if errores:
        return html.Div([html.B("No se pudo guardar:"), html.Ul([html.Li(e) for e in errores])], className="msg error")
    return html.Div(exito, className="msg exito")


# ------------------------------------------------------------------- mi cuenta

def layout_cuenta():
    u = usuario_actual()
    return html.Div([
        html.H2("Mi cuenta"),
        html.P(f"{u['nombre'] or u['usuario']} · usuario {u['usuario']} · perfil "
               f"{seguridad.NOMBRE_PERFIL.get(u['perfil'], u['perfil'])}", className="gris"),
        html.H3("Cambiar contraseña"),
        _clave("c-actual", "Contraseña actual", "current-password"),
        _clave("c-nueva", "Contraseña nueva"),
        html.Div(lista_reglas(""), id="c-reglas"),
        _clave("c-confirma", "Repita la contraseña nueva"),
        html.Button("Guardar contraseña", id="c-guardar", className="btn-primario", n_clicks=0),
        html.Div(id="c-msg"),
    ], className="panel angosto")


@callback(Output("c-reglas", "children"), Input("c-nueva", "value"))
def reglas_cuenta(v):
    u = usuario_actual()
    return lista_reglas(v, u["usuario"] if u else "")


@callback(Output("c-msg", "children"), Output("c-actual", "value"), Output("c-nueva", "value"),
          Output("c-confirma", "value"), Input("c-guardar", "n_clicks"),
          State("c-actual", "value"), State("c-nueva", "value"), State("c-confirma", "value"),
          prevent_initial_call=True)
def guardar_clave(_, actual, nueva, confirma):
    u = usuario_actual()
    with engine.begin() as c:
        errores = seguridad.cambiar_contrasena(c, u["id_usuario"], actual, nueva, confirma)
    if errores:
        return _mensaje(errores, ""), no_update, no_update, no_update
    return _mensaje([], "Contraseña cambiada."), "", "", ""


# -------------------------------------------------------------------- usuarios

def _usuarios():
    with engine.connect() as c:
        filas = c.execute(text(
            "SELECT id_usuario, nombre_usuario, nombre, perfil, activo, bloqueado_hasta, ultimo_ingreso "
            "FROM usuario ORDER BY nombre_usuario")).mappings().all()
    return [{
        "id": r["id_usuario"], "usuario": r["nombre_usuario"], "nombre": r["nombre"] or "",
        "perfil": seguridad.NOMBRE_PERFIL.get(r["perfil"], r["perfil"]),
        "estado": "Activo" if r["activo"] else "Inactivo",
        "bloqueo": f"Hasta {r['bloqueado_hasta']:%d/%m %H:%M}" if r["bloqueado_hasta"] else "",
        "ultimo": f"{r['ultimo_ingreso']:%d/%m/%Y %H:%M}" if r["ultimo_ingreso"] else "Nunca",
    } for r in filas]


def layout_usuarios():
    if not es_admin():
        return SIN_PERMISO
    return html.Div([
        html.Div([
            html.H2("Usuarios del tablero"),
            dash_table.DataTable(
                id="u-tabla", data=_usuarios(), row_selectable="single", page_size=10,
                columns=[{"name": n, "id": i} for n, i in [("Usuario", "usuario"), ("Nombre", "nombre"),
                         ("Perfil", "perfil"), ("Estado", "estado"), ("Bloqueo", "bloqueo"),
                         ("Último ingreso", "ultimo")]],
                **f.TABLA),
            html.P("Seleccione un usuario para cambiar su perfil, activarlo o restablecer su contraseña.",
                   className="pista gris"),
            html.Div([
                dcc.Dropdown(id="u-perfil", options=[{"label": seguridad.NOMBRE_PERFIL[p], "value": p}
                                                      for p in seguridad.PERFILES], placeholder="Nuevo perfil",
                             clearable=False, className="mini"),
                html.Button("Cambiar perfil", id="u-b-perfil", className="btn", n_clicks=0),
                html.Button("Activar / desactivar", id="u-b-activo", className="btn", n_clicks=0),
                html.Button("Desbloquear", id="u-b-desbloq", className="btn", n_clicks=0),
            ], className="acciones"),
            html.Div([_clave("u-reset", "Contraseña nueva para el usuario seleccionado"),
                      html.Button("Restablecer contraseña", id="u-b-reset", className="btn", n_clicks=0)],
                     className="acciones"),
            html.Div(id="u-msg-accion"),
        ], className="panel"),
        html.Div([
            html.H3("Crear usuario"),
            html.Div([html.Label("Usuario", htmlFor="n-usuario"),
                      dcc.Input(id="n-usuario", maxLength=40, className="entrada", autoComplete="off")], className="campo"),
            html.Div([html.Label("Nombre completo", htmlFor="n-nombre"),
                      dcc.Input(id="n-nombre", maxLength=100, className="entrada")], className="campo"),
            html.Div([html.Label("Perfil"), dcc.Dropdown(id="n-perfil", options=[{"label": seguridad.NOMBRE_PERFIL[p], "value": p}
                                                                       for p in seguridad.PERFILES],
                                                         value="consulta", clearable=False)], className="campo"),
            _clave("n-clave", "Contraseña"),
            html.Div(lista_reglas(""), id="n-reglas"),
            _clave("n-confirma", "Repita la contraseña"),
            html.Button("Crear usuario", id="n-crear", className="btn-primario", n_clicks=0),
            html.Div(id="n-msg"),
        ], className="panel angosto"),
    ], className="fila-2 arriba")


@callback(Output("n-reglas", "children"), Input("n-clave", "value"), Input("n-usuario", "value"))
def reglas_nuevo(v, u):
    return lista_reglas(v, u or "")


@callback(Output("n-msg", "children"), Output("u-tabla", "data"), Output("n-clave", "value"),
          Output("n-confirma", "value"), Input("n-crear", "n_clicks"),
          State("n-usuario", "value"), State("n-nombre", "value"), State("n-perfil", "value"),
          State("n-clave", "value"), State("n-confirma", "value"), prevent_initial_call=True)
def crear(_, usuario, nombre, perfil, clave, confirma):
    if not es_admin():
        return _mensaje(["Sin permiso."], ""), no_update, no_update, no_update
    if clave != confirma:
        return _mensaje(["La contraseña y su confirmación no coinciden."], ""), no_update, no_update, no_update
    with engine.begin() as c:
        errores = seguridad.crear_usuario(c, (usuario or "").strip(), nombre, clave, perfil)
    if errores:
        return _mensaje(errores, ""), no_update, no_update, no_update
    return (_mensaje([], f"Usuario «{usuario}» creado con perfil {seguridad.NOMBRE_PERFIL[perfil]}."),
            _usuarios(), "", "")


def _admins_activos(c):
    return c.execute(text("SELECT count(*) FROM usuario WHERE perfil = 'admin' AND activo")).scalar()


@callback(Output("u-msg-accion", "children"), Output("u-tabla", "data", allow_duplicate=True),
          Output("u-reset", "value"),
          Input("u-b-perfil", "n_clicks"), Input("u-b-activo", "n_clicks"), Input("u-b-desbloq", "n_clicks"),
          Input("u-b-reset", "n_clicks"),
          State("u-tabla", "selected_rows"), State("u-tabla", "data"), State("u-perfil", "value"),
          State("u-reset", "value"), prevent_initial_call=True)
def accion_usuario(_a, _b, _c, _d, sel, filas, perfil, nueva):
    if not es_admin():
        return _mensaje(["Sin permiso."], ""), no_update, no_update
    if not sel:
        return _mensaje(["Primero seleccione un usuario en la tabla."], ""), no_update, no_update
    obj = filas[sel[0]]
    yo = usuario_actual()["id_usuario"]
    with engine.begin() as c:
        actual = c.execute(text("SELECT perfil, activo FROM usuario WHERE id_usuario = :id"),
                           {"id": obj["id"]}).mappings().first()
        if actual is None:
            return _mensaje(["El usuario ya no existe."], ""), _usuarios(), no_update
        quita_admin = actual["perfil"] == "admin" and actual["activo"]
        b = ctx.triggered_id
        if b == "u-b-perfil":
            if perfil not in seguridad.PERFILES:
                return _mensaje(["Elija el nuevo perfil."], ""), no_update, no_update
            if quita_admin and perfil != "admin" and _admins_activos(c) <= 1:
                return _mensaje(["Debe quedar al menos un administrador activo."], ""), no_update, no_update
            c.execute(text("UPDATE usuario SET perfil = :p WHERE id_usuario = :id"), {"p": perfil, "id": obj["id"]})
            msg = f"«{obj['usuario']}» ahora tiene perfil {seguridad.NOMBRE_PERFIL[perfil]}."
        elif b == "u-b-activo":
            if obj["id"] == yo:
                return _mensaje(["No puede desactivar su propia cuenta."], ""), no_update, no_update
            if quita_admin and _admins_activos(c) <= 1:
                return _mensaje(["Debe quedar al menos un administrador activo."], ""), no_update, no_update
            c.execute(text("UPDATE usuario SET activo = NOT activo WHERE id_usuario = :id"), {"id": obj["id"]})
            msg = f"«{obj['usuario']}» quedó {'inactivo' if actual['activo'] else 'activo'}."
        elif b == "u-b-desbloq":
            c.execute(text("UPDATE usuario SET intentos_fallidos = 0, bloqueado_hasta = NULL WHERE id_usuario = :id"),
                      {"id": obj["id"]})
            msg = f"«{obj['usuario']}» desbloqueado."
        else:
            errores = seguridad.restablecer_contrasena(c, obj["id"], nueva)
            if errores:
                return _mensaje(errores, ""), no_update, no_update
            msg = f"Contraseña de «{obj['usuario']}» restablecida. Entréguesela en persona."
    return _mensaje([], msg), _usuarios(), ""


# ----------------------------------------------------------------- cargar datos

def _archivos():
    with engine.connect() as c:
        filas = c.execute(text(
            "SELECT nombre_archivo, fecha_carga, filas_leidas AS leidas, filas_cargadas AS cargadas, "
            "filas_rechazadas AS rechazadas FROM carga_archivo ORDER BY fecha_carga DESC, id_carga DESC")).mappings().all()
    return [{"Archivo": r["nombre_archivo"], "Fecha de carga": f"{r['fecha_carga']:%d/%m/%Y %H:%M}",
             "Leídas": f.num(r["leidas"]), "Cargadas": f.num(r["cargadas"]), "Rechazadas": f.num(r["rechazadas"]),
             "Leídas = cargadas + rechazadas": "✔ cuadra" if r["leidas"] == r["cargadas"] + r["rechazadas"]
             else "✖ no cuadra"} for r in filas]


def _tabla_archivos():
    d = _archivos()
    cols = ["Archivo", "Fecha de carga", "Leídas", "Cargadas", "Rechazadas", "Leídas = cargadas + rechazadas"]
    return dash_table.DataTable(data=d, columns=[{"name": c, "id": c} for c in cols], page_size=10,
**f.TABLA)


def layout_carga():
    if not es_admin():
        return SIN_PERMISO
    return html.Div([
        dcc.Upload(id="subir", multiple=False, accept=".xlsx,.csv", className="subir", max_size=LIMITE_SUBIDA,
                   children=html.Div([html.B("Arrastre aquí un archivo o haga clic para buscarlo"),
                                      html.Div("Excel (.xlsx) o CSV separado por punto y coma"
                                               + (" · máximo 3 MB en la versión en línea" if EN_VERCEL else ""),
                                               className="pista gris")])),
        dcc.Loading(html.Div(id="reporte")),
        html.Div([html.Div("Archivos aplicados", className="titulo"), html.Div(_tabla_archivos(), id="archivos")],
                 className="panel"),
    ])


def _reporte(r):
    cuadra = r["leidas"] == r["cargadas"] + r["rechazadas"]
    maximo = max((c for _, c in r["motivos"]), default=1) or 1
    filas = [html.Tr([html.Td(m), html.Td(html.Div(style={"width": f"{c / maximo * 100:.0f}%"}, className="barra")),
                      html.Td(f.num(c), className="num"),
                      html.Td(f"{f.num(c / r['rechazadas'] * 100, 1)} %" if r["rechazadas"] else "—", className="num")])
             for m, c in r["motivos"]]

    def caja(t, v, cls=""):
        return html.Div([html.Div(t, className="kpi-nombre"), html.Div(v, className=f"kpi-valor {cls}")], className="kpi")
    return html.Div([
        html.Div([html.Span(f"Reporte de carga: {r['archivo']}", className="titulo"),
                  html.Span(f"Cargado el {r['fecha']}", className="pista gris")], className="cabeza"),
        html.Div([caja("Filas leídas", f.num(r["leidas"])), caja("Cargadas", f.num(r["cargadas"]), "verde-t"),
                  caja("Rechazadas", f.num(r["rechazadas"]), "rojo-t"),
                  caja("Comprobación", "✔ Cuadra" if cuadra else "✖ No cuadra", "verde-t" if cuadra else "rojo-t")],
                 className="kpis k4"),
        html.Div("Motivos de rechazo", className="titulo", style={"marginTop": "12px"}),
        html.Table([html.Thead(html.Tr([html.Th("Motivo"), html.Th(""), html.Th("Filas", className="num"),
                                        html.Th("% de rechazadas", className="num")])), html.Tbody(filas)],
                   className="tabla"),
    ], className="panel")


def _conexion_carga():
    """Conexión psycopg2 para carga.py, con los mismos datos del .env (nunca pide contraseña por teclado)."""
    import psycopg2
    from db import engine
    u = engine.url
    conn = psycopg2.connect(host=u.host, port=u.port, dbname=u.database, user=u.username, password=u.password)
    conn.set_client_encoding("UTF8")
    return conn


@callback(Output("reporte", "children"), Output("archivos", "children"),
          Input("subir", "contents"), State("subir", "filename"), prevent_initial_call=True)
def al_subir(contenido, nombre):
    if not es_admin():
        return html.Div("Sin permiso para cargar datos.", className="msg error"), no_update
    if not contenido:
        return None, no_update
    nombre = Path(nombre or "archivo").name
    sufijo = Path(nombre).suffix.lower()
    if sufijo not in (".xlsx", ".csv"):
        return html.Div("Solo se aceptan archivos .xlsx o .csv.", className="msg error"), no_update
    import carga  # carga.py del ingeniero de datos: lee, revisa, guarda y registra
    datos_archivo = base64.b64decode(contenido.split(",", 1)[1])
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / f"subido{sufijo}"
        ruta.write_bytes(datos_archivo)
        conn = None
        try:
            conn = _conexion_carga()
            r = carga.cargar_archivo(conn, ruta, nombre=nombre, id_usuario=usuario_actual()["id_usuario"])
        except Exception as e:  # el reporte debe decir qué pasó, no caerse
            return html.Div(f"No se pudo cargar {nombre}: {e}", className="msg error"), _tabla_archivos()
        finally:
            if conn is not None:
                conn.close()
    r["fecha"] = datetime.now().strftime("%d/%m/%Y %H:%M")
    r["motivos"] = r["motivos"].most_common() if hasattr(r["motivos"], "most_common") else list(r["motivos"])
    return _reporte(r), _tabla_archivos()
