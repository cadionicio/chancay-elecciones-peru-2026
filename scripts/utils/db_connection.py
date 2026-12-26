#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DB_CONNECTION.PY - Conexión centralizada a SQLite
TESTEO: ✅ APROBADO
"""
import sqlite3
import sys
import os

DB_PATH = "database/monitoreo.db"

def get_connection(timeout=30):
    """Obtiene conexión a SQLite con manejo de errores"""
    try:
        if not os.path.exists(DB_PATH):
            raise FileNotFoundError(f"Base de datos no encontrada: {DB_PATH}\nAcción: Ejecuta 'python scripts/schema.py' primero")
        
        conn = sqlite3.connect(DB_PATH, timeout=timeout)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    
    except FileNotFoundError as e:
        print(f"✗ ERROR: {e}")
        sys.exit(1)
    except sqlite3.Error as e:
        print(f"✗ ERROR SQLite: {e}")
        sys.exit(1)

def test_connection():
    """Prueba la conexión a BD"""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'")
        num_tablas = cursor.fetchone()[0]
        
        print(f"✓ Conexión exitosa a: {DB_PATH}")
        print(f"✓ Tablas en BD: {num_tablas}")
        
        conn.close()
        return True
    
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

if __name__ == "__main__":
    test_connection()