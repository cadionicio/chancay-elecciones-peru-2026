#!/usr/bin/env python3
"""
LIMPIEZA: revierte a 0 los usuarios que se guardaron por error con los
datos del perfil por defecto (Elon Musk: ~240M seguidores, 1358 siguiendo,
104517 tweets, creada 2009-06-02). Así el actualizador los reprocesa bien.
"""

import sqlite3
import sys

DB_PATH = "database/monitoreo.db"

try:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Ejecutamos el UPDATE directamente
    cur.execute("""
        UPDATE raw_usuarios_twitter
        SET cantidad_seguidores = 0,
            cantidad_siguiendo = 0,
            cantidad_tweets = 0,
            fecha_creacion_cuenta = NULL
        WHERE cantidad_siguiendo = 1358
          AND cantidad_tweets = 104517
          AND fecha_creacion_cuenta LIKE '%Jun 02%2009%'
    """)
    
    # Obtenemos la cantidad de registros que fueron modificados
    n = cur.rowcount

    if n > 0:
        conn.commit()
        print(f"Limpiados {n} registros. Vuelven a 0 para reprocesarse.")
    else:
        # Si n es 0, no hace falta hacer commit
        print("No se encontraron registros basura. Nada que limpiar.")

except sqlite3.Error as e:
    print(f"Error al interactuar con la base de datos: {e}")
    sys.exit(1)

finally:
    # Esto asegura que la conexión se cierre SIEMPRE, haya error o no.
    if 'conn' in locals():
        conn.close()