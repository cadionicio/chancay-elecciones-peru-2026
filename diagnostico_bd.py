#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DIAGNOSTICO_BD.PY - Vuelca esquema + muestras de TODAS las tablas
=================================================================
Sirve para conocer la estructura real antes de mejorar los mod_*.

Uso (desde la raíz del proyecto, con venv activado):
    python diagnostico_bd.py

Genera salida por consola Y un archivo de texto:
    diagnostico_bd.txt   (cópialo/pégalo para compartir)
"""
import os
import sqlite3
from datetime import datetime

DB_PATH = "database/monitoreo.db"
SALIDA = "diagnostico_bd.txt"

# Por cada tabla: cuántas filas de muestra mostrar (0 = solo esquema/conteo)
FILAS_MUESTRA = 2

# Columnas que pueden ser enormes (datos crudos): se truncan en la muestra
COLS_TRUNCAR = {"datos_crudos", "raw_data", "datos_adicionales",
                "contenido_articulo", "descripcion_video", "descripcion_canal",
                "texto_procesado", "texto_tweet", "palabras_clave"}
TRUNCAR_A = 80


def li(f, texto=""):
    """Imprime en consola y escribe al archivo."""
    print(texto)
    f.write(texto + "\n")


def valor_corto(col, val):
    if val is None:
        return "NULL"
    s = str(val)
    if col in COLS_TRUNCAR and len(s) > TRUNCAR_A:
        return s[:TRUNCAR_A] + f"...(+{len(s)-TRUNCAR_A} chars)"
    if len(s) > 120:
        return s[:120] + "..."
    return s


def main():
    if not os.path.exists(DB_PATH):
        print(f"ERROR: no se encuentra la BD en {DB_PATH}")
        print("Ejecuta este script desde la raíz del proyecto.")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    with open(SALIDA, "w", encoding="utf-8") as f:
        li(f, "=" * 78)
        li(f, "DIAGNÓSTICO DE BASE DE DATOS · monitoreo.db")
        li(f, f"Generado: {datetime.now().isoformat(timespec='seconds')}")
        li(f, "=" * 78)

        # Lista de tablas (excluye internas de sqlite)
        cur.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)
        tablas = [r["name"] for r in cur.fetchall()]
        li(f, f"\nTotal de tablas: {len(tablas)}")
        li(f, "Tablas: " + ", ".join(tablas))

        for tabla in tablas:
            li(f, "\n" + "=" * 78)
            li(f, f"TABLA: {tabla}")
            li(f, "=" * 78)

            # --- Conteo de filas ---
            try:
                cur.execute(f"SELECT COUNT(*) AS n FROM {tabla}")
                n = cur.fetchone()["n"]
            except Exception as e:
                n = f"ERROR ({e})"
            li(f, f"Filas: {n}")

            # --- Esquema (PRAGMA table_info) ---
            li(f, "\nCOLUMNAS:")
            li(f, f"  {'#':<3} {'nombre':<28} {'tipo':<12} {'notnull':<8} {'default':<12} pk")
            li(f, "  " + "-" * 74)
            cur.execute(f"PRAGMA table_info({tabla})")
            cols = cur.fetchall()
            for c in cols:
                cid, name, ctype, notnull, dflt, pk = (
                    c["cid"], c["name"], c["type"], c["notnull"], c["dflt_value"], c["pk"]
                )
                dflt_s = "" if dflt is None else str(dflt)
                li(f, f"  {cid:<3} {name:<28} {str(ctype):<12} "
                      f"{notnull:<8} {dflt_s:<12} {pk}")

            # --- Índices ---
            try:
                cur.execute(f"PRAGMA index_list({tabla})")
                idxs = cur.fetchall()
                if idxs:
                    li(f, "\nÍNDICES:")
                    for ix in idxs:
                        li(f, f"  - {ix['name']} (unique={ix['unique']})")
            except Exception:
                pass

            # --- Muestra de filas ---
            if isinstance(n, int) and n > 0 and FILAS_MUESTRA > 0:
                li(f, f"\nMUESTRA (hasta {FILAS_MUESTRA} fila(s)):")
                try:
                    cur.execute(f"SELECT * FROM {tabla} LIMIT {FILAS_MUESTRA}")
                    filas = cur.fetchall()
                    colnames = filas[0].keys() if filas else [c["name"] for c in cols]
                    for idx, fila in enumerate(filas, 1):
                        li(f, f"\n  --- fila {idx} ---")
                        d = dict(fila)
                        for col in colnames:
                            li(f, f"    {col:<28} = {valor_corto(col, d.get(col))}")
                except Exception as e:
                    li(f, f"  (no se pudo leer muestra: {e})")

        # --- Resumen rápido de conteos al final ---
        li(f, "\n" + "=" * 78)
        li(f, "RESUMEN DE CONTEOS")
        li(f, "=" * 78)
        for tabla in tablas:
            try:
                cur.execute(f"SELECT COUNT(*) AS n FROM {tabla}")
                li(f, f"  {tabla:<32} {cur.fetchone()['n']}")
            except Exception:
                li(f, f"  {tabla:<32} ERROR")

    conn.close()
    print(f"\n✓ Listo. Salida guardada también en: {SALIDA}")


if __name__ == "__main__":
    main()
