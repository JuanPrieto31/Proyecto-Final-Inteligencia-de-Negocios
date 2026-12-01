"""Contraseñas y usuarios del tablero.

- La contraseña nunca se guarda: se guarda su hash (scrypt, con sal aleatoria).
- Política: mínimo 10 caracteres, con mayúscula, minúscula, número y carácter
  especial; sin espacios; que no contenga el nombre de usuario ni sea una
  contraseña común.
- Tras MAX_INTENTOS fallidos la cuenta se bloquea MINUTOS_BLOQUEO minutos.
- El mensaje de error al entrar es siempre el mismo, para no revelar si el
  usuario existe.
"""
import re
from datetime import datetime, timedelta

from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash

PERFILES = ("admin", "consulta")  # valores del CHECK de esquema.sql
NOMBRE_PERFIL = {"admin": "administrador", "consulta": "consulta"}
LARGO_MINIMO = 10
ESPECIALES = "!@#$%^&*()_+-=[]{};:'\",.<>/?\\|`~¡¿°¬"

COMUNES = {
    "password", "contraseña", "contrasena", "123456789", "1234567890", "qwerty123",
    "admin12345", "administrador", "donramon", "supermercado", "barranquilla",
    "colombia123", "password123", "123456789a", "abc1234567",
}

# Hash de relleno: se usa cuando el usuario no existe, para que la respuesta
# tarde lo mismo y no se pueda adivinar qué usuarios existen.
_HASH_FALSO = generate_password_hash("relleno-que-nunca-coincide!A1", method="scrypt")


def errores_contrasena(contrasena, usuario=""):
    """Devuelve la lista de reglas que la contraseña NO cumple (vacía = válida)."""
    c = contrasena or ""
    errores = []
    if len(c) < LARGO_MINIMO:
        errores.append(f"Debe tener al menos {LARGO_MINIMO} caracteres.")
    if len(c) > 128:
        errores.append("No puede tener más de 128 caracteres.")
    if not re.search(r"[A-ZÁÉÍÓÚÑ]", c):
        errores.append("Debe tener al menos una letra mayúscula.")
    if not re.search(r"[a-záéíóúñ]", c):
        errores.append("Debe tener al menos una letra minúscula.")
    if not re.search(r"\d", c):
        errores.append("Debe tener al menos un número.")
    if not any(ch in ESPECIALES for ch in c):
        errores.append("Debe tener al menos un carácter especial (por ejemplo ! @ # $ % & * ?).")
    if re.search(r"\s", c):
        errores.append("No puede tener espacios.")
    if usuario and len(usuario) >= 3 and usuario.lower() in c.lower():
        errores.append("No puede contener el nombre de usuario.")
    if c.lower() in COMUNES or re.sub(r"[^a-z0-9]", "", c.lower()) in COMUNES:
        errores.append("Es una contraseña demasiado común.")
    if re.search(r"(.)\1\1\1", c):
        errores.append("No puede repetir el mismo carácter 4 veces seguidas.")
    return errores


def cifrar(contrasena):
    return generate_password_hash(contrasena, method="scrypt")


def usuario_valido(usuario):
    return bool(re.fullmatch(r"[A-Za-z0-9._-]{3,50}", usuario or ""))


# ---------------------------------------------------------------- base de datos

def autenticar(conn, usuario, contrasena, max_intentos, minutos_bloqueo, ahora=None):
    """Devuelve (fila_usuario, mensaje_error). Si entra, mensaje_error es None."""
    ahora = ahora or datetime.now()
    generico = "Usuario o contraseña incorrectos."
    fila = conn.execute(
        text("SELECT id_usuario, nombre_usuario, nombre, clave_hash, perfil, activo, "
             "intentos_fallidos, bloqueado_hasta FROM usuario WHERE lower(nombre_usuario) = lower(:u)"),
        {"u": (usuario or "").strip()},
    ).mappings().first()

    if fila is None:
        check_password_hash(_HASH_FALSO, contrasena or "")
        return None, generico
    if fila["bloqueado_hasta"] and fila["bloqueado_hasta"] > ahora:
        minutos = int((fila["bloqueado_hasta"] - ahora).total_seconds() // 60) + 1
        return None, f"Cuenta bloqueada por intentos fallidos. Intente de nuevo en {minutos} min."
    if not check_password_hash(fila["clave_hash"], contrasena or ""):
        intentos = (fila["intentos_fallidos"] or 0) + 1
        bloqueo = ahora + timedelta(minutes=minutos_bloqueo) if intentos >= max_intentos else None
        conn.execute(
            text("UPDATE usuario SET intentos_fallidos = :i, bloqueado_hasta = :b WHERE id_usuario = :id"),
            {"i": 0 if bloqueo else intentos, "b": bloqueo, "id": fila["id_usuario"]},
        )
        if bloqueo:
            return None, f"Demasiados intentos fallidos. La cuenta quedó bloqueada {minutos_bloqueo} min."
        return None, generico
    if not fila["activo"]:
        return None, generico
    conn.execute(
        text("UPDATE usuario SET intentos_fallidos = 0, bloqueado_hasta = NULL, ultimo_ingreso = :a "
             "WHERE id_usuario = :id"),
        {"a": ahora, "id": fila["id_usuario"]},
    )
    return fila, None


def crear_usuario(conn, usuario, nombre, contrasena, perfil):
    """Crea un usuario. Devuelve lista de errores (vacía = creado)."""
    errores = []
    if not usuario_valido(usuario):
        errores.append("El usuario debe tener de 3 a 50 caracteres: letras, números, punto, guion o guion bajo.")
    if perfil not in PERFILES:
        errores.append("Perfil no válido.")
    if not (nombre or "").strip():
        errores.append("Escriba el nombre de la persona.")
    errores += errores_contrasena(contrasena, usuario)
    if not errores and conn.execute(text("SELECT 1 FROM usuario WHERE lower(nombre_usuario) = lower(:u)"),
                                    {"u": usuario}).first():
        errores.append("Ya existe un usuario con ese nombre.")
    if errores:
        return errores
    conn.execute(
        text("INSERT INTO usuario (nombre_usuario, nombre, clave_hash, perfil, activo, intentos_fallidos) "
             "VALUES (:u, :n, :h, :p, TRUE, 0)"),
        {"u": usuario, "n": nombre.strip(), "h": cifrar(contrasena), "p": perfil},
    )
    return []


def cambiar_contrasena(conn, id_usuario, actual, nueva, confirmacion):
    fila = conn.execute(text("SELECT nombre_usuario, clave_hash FROM usuario WHERE id_usuario = :id"),
                        {"id": id_usuario}).mappings().first()
    if fila is None or not check_password_hash(fila["clave_hash"], actual or ""):
        return ["La contraseña actual no es correcta."]
    if nueva != confirmacion:
        return ["La nueva contraseña y su confirmación no coinciden."]
    if nueva == actual:
        return ["La nueva contraseña debe ser distinta de la actual."]
    errores = errores_contrasena(nueva, fila["nombre_usuario"])
    if errores:
        return errores
    conn.execute(text("UPDATE usuario SET clave_hash = :h WHERE id_usuario = :id"),
                 {"h": cifrar(nueva), "id": id_usuario})
    return []


def restablecer_contrasena(conn, id_usuario, nueva):
    """El administrador asigna una contraseña nueva y desbloquea la cuenta."""
    fila = conn.execute(text("SELECT nombre_usuario FROM usuario WHERE id_usuario = :id"),
                        {"id": id_usuario}).first()
    if fila is None:
        return ["El usuario no existe."]
    errores = errores_contrasena(nueva, fila[0])
    if errores:
        return errores
    conn.execute(text("UPDATE usuario SET clave_hash = :h, intentos_fallidos = 0, bloqueado_hasta = NULL "
                      "WHERE id_usuario = :id"), {"h": cifrar(nueva), "id": id_usuario})
    return []
