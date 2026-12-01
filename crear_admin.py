"""Crea el primer administrador desde la consola (la contraseña no queda en el código).

Uso:  python crear_admin.py
"""
from getpass import getpass
from pathlib import Path

from sqlalchemy import text

import seguridad
from db import engine


def main():
    print("Crear usuario administrador del tablero\n")
    with engine.begin() as c:
        c.exec_driver_sql((Path(__file__).parent / "sql" / "usuario_seguridad.sql").read_text(encoding="utf8"))
    usuario = input("Usuario: ").strip()
    nombre = input("Nombre completo: ").strip()
    while True:
        clave = getpass("Contraseña: ")
        errores = seguridad.errores_contrasena(clave, usuario)
        if errores:
            print("  La contraseña no cumple:\n  - " + "\n  - ".join(errores))
            continue
        if getpass("Repita la contraseña: ") != clave:
            print("  No coinciden.")
            continue
        break
    with engine.begin() as c:
        errores = seguridad.crear_usuario(c, usuario, nombre, clave, "admin")
    print("\n".join(errores) if errores else f"Administrador «{usuario}» creado. Ya puede entrar al tablero.")


if __name__ == "__main__":
    main()
