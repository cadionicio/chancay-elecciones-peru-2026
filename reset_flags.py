#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RESET_FLAGS.PY - Reinicia 'limpio' y 'procesado' a 0 en todas las tablas RAW
============================================================================
Pone limpio=0 y procesado=0 en cada tabla raw_* que tenga esas columnas.
Esto hace que el ETL (etl_cleaner) y el transformador vuelvan a procesar
TODOS los registros en la siguiente corrida.

Uso (desde la raíz del proyecto):
    python reset_flags.py
"""
import sqlite3, os, sys

DB_PATH = "database/monitoreo.db"

# Las 7 tablas RAW del proyecto
TABLAS_RAW = [
    "raw_tweets",
    "raw_usuarios_twitter",
    "raw_videos_youtube",
    "raw_canales_youtube",
    "raw_articulos_noticias",
    "raw_usuarios_tiktok",
    "raw_videos_tiktok",
]


def columnas(cur, tabla):
    return [fila[1] for fila in cur.execute(f"PRAGMA table_info({tabla})").fetchall()]


def main():
    if not os.path.exists(DB_PATH):
        print(f"ERROR: no se encuentra la BD en {DB_PATH}")
        print("Ejecuta este script desde la raíz del proyecto.")
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    print("=" * 60)
    print("RESET de banderas 'limpio' y 'procesado' -> 0")
    print("=" * 60)

    total_tablas = 0
    for tabla in TABLAS_RAW:
        # ¿existe la tabla?
        existe = cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (tabla,)
        ).fetchone()
        if not existe:
            print(f"  ⚠️  {tabla}: no existe, se omite")
            continue

        cols = columnas(cur, tabla)
        sets = []
        if "limpio" in cols:
            sets.append("limpio = 0")
        if "procesado" in cols:
            sets.append("procesado = 0")

        if not sets:
            print(f"  •  {tabla}: sin columnas limpio/procesado, se omite")
            continue

        cur.execute(f"UPDATE {tabla} SET {', '.join(sets)}")
        print(f"  ✓ {tabla}: {cur.rowcount} filas actualizadas ({', '.join(sets)})")
        total_tablas += 1

    conn.commit()
    conn.close()

    print("=" * 60)
    print(f"Listo. Tablas actualizadas: {total_tablas}")
    print("Ahora vuelve a correr:  etl_cleaner.py  y  transformador.py")
    print("=" * 60)


if __name__ == "__main__":
    main()
