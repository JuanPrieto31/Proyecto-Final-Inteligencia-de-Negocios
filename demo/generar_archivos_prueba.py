"""Genera archivos INVENTADOS con la misma forma que los del cliente (incluidos algunos
errores típicos) para probar la carga y el tablero sin los archivos reales.

Uso:  python demo/generar_archivos_prueba.py        → crea demo/datos_prueba/
      python carga.py demo/datos_prueba/tiendas.xlsx demo/datos_prueba/productos.csv \
                      demo/datos_prueba/lineas_tiquete.xlsx demo/datos_prueba/inventario_mensual.xlsx
Usar solo en una base de PRUEBA, nunca en la del proyecto.
"""
import csv
from datetime import datetime
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

SALIDA = Path(__file__).parent / "datos_prueba"
rng = np.random.default_rng(18)

TIENDAS = [("T01", "Centro", "Barranquilla", 820), ("T02", "Norte", "Barranquilla", 950),
           ("T03", "Soledad Plaza", "Soledad", 600), ("T04", "Malambo", "Malambo", 540),
           ("T05", "Riomar", "Barranquilla", 1100), ("T06", "Puerto", "Puerto Colombia", 480)]
DESCUENTO = {"T01": 0.0, "T02": 0.01, "T03": 0.075, "T04": 0.035, "T05": 0.0, "T06": 0.09}
CATEGORIAS = {
    "Granos": ("Arroz", "Fríjol", "Lenteja", "Garbanzo", "Arveja", "Maíz pira", "Avena", "Harina de maíz", "Pasta", "Quinua"),
    "Lácteos": ("Leche entera", "Leche deslactosada", "Yogur", "Queso costeño", "Suero", "Mantequilla", "Kumis", "Queso mozzarella", "Crema de leche", "Arequipe"),
    "Despensa": ("Aceite", "Azúcar", "Sal", "Café", "Chocolate", "Panela", "Atún", "Salsa de tomate", "Mayonesa", "Vinagre"),
    "Aseo": ("Detergente", "Jabón en barra", "Lavaloza", "Cloro", "Suavizante", "Limpiapisos", "Esponja", "Papel higiénico", "Servilletas", "Bolsas de basura"),
    "Bebidas": ("Gaseosa", "Agua", "Jugo de naranja", "Malta", "Té frío", "Bebida energizante", "Agua con gas", "Jugo de mango", "Limonada", "Avena líquida"),
    "Panadería": ("Pan tajado", "Pan de bono", "Galletas de soda", "Tostadas", "Ponqué", "Mantecada", "Pan integral", "Rosquitas", "Galletas dulces", "Bollo limpio"),
    "Carnes": ("Pollo entero", "Carne molida", "Chorizo", "Salchicha", "Pechuga", "Costilla", "Mortadela", "Jamón", "Huevos x30", "Butifarra"),
    "Cuidado personal": ("Champú", "Crema dental", "Desodorante", "Jabón de tocador", "Toallas higiénicas", "Afeitadora", "Crema corporal", "Enjuague bucal", "Pañales", "Cepillo dental"),
}
MARKUP = {"Granos": .30, "Lácteos": .28, "Despensa": .31, "Aseo": .36, "Bebidas": .33,
          "Panadería": .35, "Carnes": .27, "Cuidado personal": .40}
MESES = pd.period_range("2025-11", "2026-10", freq="M")
PAGOS = ["Efectivo", "Tarjeta débito", "Tarjeta crédito", "Billetera digital"]


def excel(ruta, encabezado, filas, titulos=()):
    libro = openpyxl.Workbook()
    hoja = libro.active
    for t in titulos:
        hoja.append([t])
    hoja.append(encabezado)
    for f in filas:
        hoja.append(list(f))
    libro.save(ruta)


def main():
    SALIDA.mkdir(exist_ok=True)
    excel(SALIDA / "tiendas.xlsx", ["cod_tienda", "tienda", "ciudad", "metros_cuadrados"], TIENDAS)

    prods = []
    for k, (cat, nombres) in enumerate(CATEGORIAS.items()):
        for j, nom in enumerate(nombres):
            costo = float(round(rng.uniform(1500, 18000), -1))
            prods.append((7702000000 + (k + 1) * 100 + j, nom, cat, costo, round(costo * (1 + MARKUP[cat]), -1)))
    with open(SALIDA / "productos.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["cod_producto", "descripcion", "categoria", "costo_unitario"])
        for cod, nom, cat, costo, _ in prods:
            w.writerow([f"00{cod}", nom, cat, str(costo).replace(".", ",")])

    pop = rng.dirichlet(np.ones(len(prods)) * 0.8)
    lineas, n_tq = [], 0
    for mes in MESES:
        factor = 1 + 0.08 * np.sin(mes.month / 12 * 2 * np.pi) + (0.15 if mes.month == 12 else 0)
        for cod, *_ in TIENDAS:
            for _ in range(int(rng.normal(1150, 80) * factor)):
                n_tq += 1
                hora = datetime(mes.year, mes.month, int(rng.integers(1, mes.days_in_month + 1)),
                                int(rng.integers(7, 21)), int(rng.integers(0, 60)), int(rng.integers(0, 60)))
                pago = PAGOS[int(rng.choice(4, p=[.45, .25, .15, .15]))]
                deriva = 1 + 0.004 * (mes - MESES[0]).n
                for li in rng.choice(len(prods), size=int(rng.integers(1, 3)), replace=False, p=pop):
                    p = prods[li]
                    precio = round(p[4] * (1 - DESCUENTO[cod] * deriva) * rng.normal(1, .015), -1)
                    lineas.append([hora, cod, f"{cod}-{n_tq:07d}", p[0], int(rng.integers(1, 5)), precio, pago])
    # Algunos errores como los del cliente
    for i in rng.choice(len(lineas), 40, replace=False):
        lineas.append(list(lineas[i]))                                   # filas repetidas
    for i in rng.choice(len(lineas), 25, replace=False):
        lineas[i][0] = None                                              # sin fecha
    for i in rng.choice(len(lineas), 25, replace=False):
        lineas[i][4] = "-"                                               # unidades «-»
    for i in rng.choice(len(lineas), 20, replace=False):
        lineas[i][3] = 7702999999                                        # producto que no existe
    for i in rng.choice(len(lineas), 30, replace=False):
        lineas[i][6] = " " + str(lineas[i][6]).upper() + " "             # medio de pago desordenado
    excel(SALIDA / "lineas_tiquete.xlsx",
          ["fecha_hora", "cod_tienda", "num_tiquete", "cod_producto", "unidades", "precio_unitario", "medio_pago"],
          lineas, titulos=["Supermercados Don Ramón", "Líneas de tiquete", "Archivo de PRUEBA", ""])

    vend = (pd.DataFrame(lineas, columns=["f", "t", "n", "p", "u", "pr", "m"])
            .dropna(subset=["f"]).assign(u=lambda d: pd.to_numeric(d["u"], errors="coerce"))
            .assign(mes=lambda d: pd.to_datetime(d["f"]).dt.to_period("M")).groupby(["mes", "t", "p"])["u"].sum())
    inv = []
    for mes in MESES:
        p_agot = 0.025 + 0.004 * (mes - MESES[0]).n
        for cod, *_ in TIENDAS:
            for p in prods:
                v = vend.get((mes, cod, p[0]), 0)
                agotado = rng.random() < p_agot + (0.05 if cod in ("T03", "T06") else 0)
                e = 0 if agotado else int(max(1, v / mes.days_in_month * rng.uniform(6, 34)))
                inv.append([mes.strftime("%Y%m"), cod, p[0], e])
    inv.append(["SUBTOTAL", None, None, 99999])
    inv[5][1] = " t01"  # tienda con espacio y minúscula (se corrige)
    excel(SALIDA / "inventario_mensual.xlsx", ["periodo", "cod_tienda", "cod_producto", "existencias_fin_mes"], inv)
    print(f"Archivos de prueba en {SALIDA}: {len(lineas):,} líneas de tiquete y {len(inv):,} de inventario.")


if __name__ == "__main__":
    main()
