"""Pruebas de la política de contraseñas, el cifrado y el bloqueo de cuentas.

Las de bloqueo usan PostgreSQL: defina TEST_DATABASE_URL (una base de prueba).
Todo se hace dentro de una transacción que se deshace al final.
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seguridad  # noqa: E402


@pytest.mark.parametrize("clave", ["Ram0n#Tablero26", "Gerenc!a2026x", "Ñandú$Caribe9"])
def test_contrasenas_validas(clave):
    assert seguridad.errores_contrasena(clave, "gerente") == []


@pytest.mark.parametrize("clave, falla", [
    ("Corta#1a", "al menos 10"),
    ("sinmayuscula#2026", "mayúscula"),
    ("SINMINUSCULA#2026", "minúscula"),
    ("SinNumeros#Tablero", "número"),
    ("SinEspecial2026ab", "especial"),
    ("Con Espacio#2026", "espacios"),
    ("Gerente#2026abc", "nombre de usuario"),
    ("Aaaa#bbbb2026", "4 veces"),
])
def test_contrasenas_invalidas(clave, falla):
    errores = " ".join(seguridad.errores_contrasena(clave, "gerente"))
    assert falla in errores


def test_hash_no_guarda_la_contrasena_y_usa_sal():
    h1, h2 = seguridad.cifrar("Ram0n#Tablero26"), seguridad.cifrar("Ram0n#Tablero26")
    assert "Ram0n#Tablero26" not in h1
    assert h1.startswith("scrypt:")
    assert h1 != h2  # sal distinta cada vez


def test_usuario_valido():
    assert seguridad.usuario_valido("admin.demo")
    assert not seguridad.usuario_valido("a")
    assert not seguridad.usuario_valido("x' OR 1=1 --")


# ------------------------------------------------------------- con base de datos

URL = os.getenv("TEST_DATABASE_URL")
pg = pytest.mark.skipif(not URL, reason="Defina TEST_DATABASE_URL para las pruebas con PostgreSQL")


@pytest.fixture
def conn():
    from sqlalchemy import create_engine
    eng = create_engine(URL)
    c = eng.connect()
    t = c.begin()
    # Misma tabla usuario de esquema.sql + las columnas de sql/usuario_seguridad.sql
    c.exec_driver_sql("CREATE TEMP TABLE usuario (id_usuario SERIAL PRIMARY KEY, "
                      "nombre_usuario VARCHAR(50) NOT NULL UNIQUE, clave_hash VARCHAR(200) NOT NULL, "
                      "perfil VARCHAR(15) NOT NULL CHECK (perfil IN ('admin', 'consulta')))")
    c.exec_driver_sql((Path(__file__).resolve().parent / "sql" / "usuario_seguridad.sql").read_text(encoding="utf8"))
    yield c
    t.rollback()
    c.close()


@pg
def test_entrar_y_mensaje_generico(conn):
    assert seguridad.crear_usuario(conn, "gerente", "Gerente", "Gerenc!a2026x", "consulta") == []
    fila, err = seguridad.autenticar(conn, "GERENTE", "Gerenc!a2026x", 5, 15)
    assert err is None and fila["perfil"] == "consulta"
    assert "Gerenc!a2026x" not in conn.exec_driver_sql("SELECT clave_hash FROM usuario").scalar()
    _, err_clave = seguridad.autenticar(conn, "gerente", "otra", 5, 15)
    _, err_usuario = seguridad.autenticar(conn, "no-existe", "otra", 5, 15)
    assert err_clave == err_usuario == "Usuario o contraseña incorrectos."


@pg
def test_bloqueo_tras_intentos_fallidos(conn):
    seguridad.crear_usuario(conn, "gerente", "Gerente", "Gerenc!a2026x", "consulta")
    ahora = datetime(2026, 12, 1, 10, 0)
    for _ in range(5):
        seguridad.autenticar(conn, "gerente", "mala", 5, 15, ahora)
    # Bloqueada: ni con la contraseña correcta entra.
    fila, err = seguridad.autenticar(conn, "gerente", "Gerenc!a2026x", 5, 15, ahora + timedelta(minutes=1))
    assert fila is None and "bloqueada" in err
    # Pasado el bloqueo, entra.
    fila, err = seguridad.autenticar(conn, "gerente", "Gerenc!a2026x", 5, 15, ahora + timedelta(minutes=16))
    assert err is None


@pg
def test_no_crea_usuario_con_contrasena_debil_ni_repetido(conn):
    assert seguridad.crear_usuario(conn, "nuevo", "Nuevo", "123456", "consulta")
    assert seguridad.crear_usuario(conn, "nuevo", "Nuevo", "Nuev0#Segura26", "consulta") == []
    assert "Ya existe" in " ".join(seguridad.crear_usuario(conn, "NUEVO", "Otro", "Otr0#Segura26", "consulta"))


@pg
def test_cambiar_contrasena_pide_la_actual(conn):
    seguridad.crear_usuario(conn, "gerente", "Gerente", "Gerenc!a2026x", "consulta")
    uid = conn.exec_driver_sql("SELECT id_usuario FROM usuario").scalar()
    assert seguridad.cambiar_contrasena(conn, uid, "mala", "Nuev4#Clave26", "Nuev4#Clave26")
    assert seguridad.cambiar_contrasena(conn, uid, "Gerenc!a2026x", "Nuev4#Clave26", "Nuev4#Clave26") == []
    assert seguridad.autenticar(conn, "gerente", "Nuev4#Clave26", 5, 15)[1] is None
