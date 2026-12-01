"""Inicio y cierre de sesión (rutas Flask) y protección de todas las páginas.

- Ninguna página ni callback de Dash responde sin sesión iniciada.
- Las páginas de administrador revisan el perfil en el servidor, no solo en el menú.
- El formulario de entrada lleva token CSRF.
- Límite por dirección IP además del bloqueo por cuenta.
"""
import secrets
import time
from collections import defaultdict, deque
from html import escape

from flask import abort, g, redirect, request, session
from sqlalchemy import text

import config
import seguridad
from db import engine

RUTAS_LIBRES = ("/login", "/assets/", "/favicon.ico")
_fallos_ip = defaultdict(deque)
MAX_FALLOS_IP, VENTANA_IP = 20, 600  # 20 intentos fallidos por IP cada 10 min


def usuario_actual():
    return getattr(g, "usuario", None)


def es_admin():
    u = usuario_actual()
    return bool(u and u["perfil"] == "admin")


def _ip():
    # No se usa X-Forwarded-For porque el cliente puede falsificarlo.
    return request.remote_addr or ""


def _ip_bloqueada(ip):
    q = _fallos_ip[ip]
    ahora = time.time()
    while q and q[0] < ahora - VENTANA_IP:
        q.popleft()
    return len(q) >= MAX_FALLOS_IP


def _pagina_login(error="", usuario=""):
    token = secrets.token_urlsafe(32)
    session["csrf"] = token
    aviso = f'<div class="login-error" role="alert">{escape(error)}</div>' if error else ""
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Iniciar sesión · Don Ramón</title><link rel="stylesheet" href="/assets/estilo.css"></head>
<body class="login-body">
<main class="login-caja">
  <div class="login-marca">Supermercados Don Ramón</div>
  <h1>Tablero comercial</h1>
  <p class="login-sub">Ingrese con su usuario y contraseña</p>
  {aviso}
  <form method="post" action="/login" autocomplete="on">
    <input type="hidden" name="csrf" value="{token}">
    <label for="usuario">Usuario</label>
    <input id="usuario" name="usuario" value="{escape(usuario)}" autocomplete="username" required maxlength="50" autofocus>
    <label for="contrasena">Contraseña</label>
    <div class="clave">
      <input id="contrasena" name="contrasena" type="password" autocomplete="current-password" required maxlength="128">
      <button type="button" class="ver" aria-label="Mostrar contraseña"
        onclick="const c=document.getElementById('contrasena');c.type=c.type==='password'?'text':'password';this.textContent=c.type==='password'?'Ver':'Ocultar';">Ver</button>
    </div>
    <button type="submit" class="btn-primario">Entrar</button>
  </form>
  <p class="login-nota">Por seguridad, la cuenta se bloquea {config.MINUTOS_BLOQUEO} minutos tras
  {config.MAX_INTENTOS} intentos fallidos. Si olvidó su contraseña, pídale al administrador que la restablezca.</p>
</main></body></html>"""


def registrar(server):
    server.secret_key = config.SECRET_KEY
    server.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=config.COOKIE_SEGURA,
        PERMANENT_SESSION_LIFETIME=config.DURACION_SESION,
        SESSION_REFRESH_EACH_REQUEST=True,
        MAX_CONTENT_LENGTH=60 * 1024 * 1024,  # archivos de carga hasta 60 MB
    )

    @server.before_request
    def proteger():
        if request.path.startswith(RUTAS_LIBRES):
            return None
        uid = session.get("uid")
        fila = None
        if uid:
            with engine.connect() as c:
                fila = c.execute(text("SELECT id_usuario, nombre_usuario AS usuario, nombre, perfil, activo FROM usuario "
                                      "WHERE id_usuario = :id"), {"id": uid}).mappings().first()
        if not fila or not fila["activo"]:
            session.clear()
            if request.path.startswith("/_dash"):
                abort(401)
            return redirect("/login")
        g.usuario = dict(fila)
        return None

    @server.after_request
    def cabeceras(resp):
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "same-origin"
        if request.path == "/login":
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @server.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return _pagina_login()
        usuario = (request.form.get("usuario") or "").strip()[:50]
        if not secrets.compare_digest(request.form.get("csrf", ""), session.get("csrf", "") or "x"):
            return _pagina_login("La página expiró. Intente de nuevo.", usuario), 400
        ip = _ip()
        if _ip_bloqueada(ip):
            return _pagina_login("Demasiados intentos desde este equipo. Espere unos minutos.", usuario), 429
        with engine.begin() as c:
            fila, error = seguridad.autenticar(c, usuario, request.form.get("contrasena", ""),
                                               config.MAX_INTENTOS, config.MINUTOS_BLOQUEO)
        if error:
            _fallos_ip[ip].append(time.time())
            return _pagina_login(error, usuario), 401
        session.clear()  # evita fijación de sesión
        session.permanent = True
        session["uid"] = fila["id_usuario"]
        return redirect("/")

    @server.route("/salir")
    def salir():
        session.clear()
        return redirect("/login")
