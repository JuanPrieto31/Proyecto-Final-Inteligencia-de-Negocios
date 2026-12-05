"""Prueba de las rutas reales del tablero cuando falta la sesión."""
import pytest


@pytest.fixture
def tablero(monkeypatch):
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setenv("SECRET_KEY", "prueba-local-tablero")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg2://prueba@127.0.0.1/prueba")
    from app import server

    return server


@pytest.mark.parametrize("ruta", ["/", "/carga", "/usuarios", "/cuenta"])
def test_pantalla_sin_sesion_redirige_al_login(tablero, ruta):
    respuesta = tablero.test_client().get(ruta, follow_redirects=True)
    assert respuesta.history[0].status_code == 302
    assert respuesta.request.path == "/login"
    assert b'action="/login"' in respuesta.data


@pytest.mark.parametrize("metodo,ruta", [("GET", "/_dash-layout"), ("POST", "/_dash-update-component")])
def test_dash_no_entrega_datos_sin_sesion(tablero, metodo, ruta):
    assert tablero.test_client().open(ruta, method=metodo).status_code == 401


def test_consulta_no_recibe_la_pantalla_de_carga(tablero):
    from flask import g

    from app import mostrar

    with tablero.test_request_context("/carga"):
        g.usuario = {"usuario": "lector", "perfil": "consulta"}
        menu, pagina = mostrar("/carga")
        assert "Sin permiso" in str(pagina)
        enlaces = menu[1].children
        assert not any(getattr(enlace, "href", None) == "/carga" for enlace in enlaces)
