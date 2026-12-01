"""Formato de cifras al estilo colombiano (punto de miles, coma decimal)."""

COLOR = {"verde": "#2e9e5b", "amarillo": "#e0a800", "rojo": "#d64541", "sin_dato": "#9a9a9a"}
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
MESES_LARGO = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
               "septiembre", "octubre", "noviembre", "diciembre"]


def num(x, dec=0):
    if x is None:
        return "—"
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pesos(x):
    return "—" if x is None else "$ " + num(x, 0)


def signo(x, dec=1):
    if x is None:
        return "—"
    return ("+" if x > 0 else "−" if x < 0 else "") + num(abs(x), dec)


def mes_corto(p):
    a, m = str(p).split("-")
    return f"{MESES[int(m) - 1]} {a[2:]}"


def mes_largo(p):
    a, m = str(p).split("-")
    return f"{MESES_LARGO[int(m) - 1].capitalize()} {a}"


# Estilo común de las tablas (DataTable) en español.
from dash.dash_table.Format import Format, Group, Scheme  # noqa: E402

TABLA = dict(
    style_table={"overflowX": "auto"},
    style_cell={"fontFamily": "Segoe UI, Arial, sans-serif", "fontSize": 13, "padding": "6px 8px",
                "textAlign": "left", "whiteSpace": "normal", "height": "auto"},
    style_header={"fontWeight": 700, "backgroundColor": "#f0f0f0"},
    filter_options={"placeholder_text": "Filtrar…", "case": "insensitive"},
)


def col_num(nombre, id_, dec=0):
    return {"name": nombre, "id": id_, "type": "numeric",
            "format": Format(group=Group.yes, precision=dec, scheme=Scheme.fixed,
                             group_delimiter=".", decimal_delimiter=",")}
