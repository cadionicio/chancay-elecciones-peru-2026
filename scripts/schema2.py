#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CREAR_TABLAS_TIKTOK.PY
======================
Script para crear tablas raw_usuarios_tiktok y raw_videos_tiktok
en la BD existente (monitoreo.db)

Uso:
    python crear_tablas_tiktok.py

Nota:
    Ejecutar UNA SOLA VEZ después de schema.py
    Si las tablas ya existen, no hace nada (CREATE TABLE IF NOT EXISTS)
"""

import sqlite3
import sys
import os
from pathlib import Path

DB_PATH = "database/monitoreo.db"


def crear_conexion_db():
    """Crea conexión a SQLite"""
    try:
        conexion = sqlite3.connect(DB_PATH)
        conexion.execute("PRAGMA foreign_keys = ON")
        print("✓ Conexión a BD establecida")
        return conexion
    except sqlite3.Error as e:
        print(f"✗ Error conectando BD: {e}")
        sys.exit(1)


def crear_tabla_raw_usuarios_tiktok(cursor):
    """Crea tabla raw_usuarios_tiktok - Perfiles de usuarios TikTok"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS raw_usuarios_tiktok (
        id_usuario TEXT PRIMARY KEY,
        nombre_usuario TEXT UNIQUE NOT NULL,
        nombre_completo TEXT,
        descripcion TEXT,
        ubicacion TEXT,
        foto_perfil TEXT,
        
        -- Verificación
        es_verificado BOOLEAN DEFAULT 0,
        es_privado BOOLEAN DEFAULT 0,
        
        -- Métricas
        cantidad_seguidores INTEGER DEFAULT 0,
        cantidad_siguiendo INTEGER DEFAULT 0,
        cantidad_likes INTEGER DEFAULT 0,
        cantidad_videos INTEGER DEFAULT 0,
        
        -- Sistema
        datos_crudos TEXT,
        fecha_insercion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        fecha_actualizacion TIMESTAMP
    )
    """)
    
    # Índices
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tiktok_usuarios_nombre ON raw_usuarios_tiktok(nombre_usuario)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tiktok_usuarios_id ON raw_usuarios_tiktok(id_usuario)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tiktok_usuarios_seguidores ON raw_usuarios_tiktok(cantidad_seguidores)")
    
    print("✓ Tabla raw_usuarios_tiktok creada (14 atributos)")


def crear_tabla_raw_videos_tiktok(cursor):
    """Crea tabla raw_videos_tiktok - Videos de TikTok"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS raw_videos_tiktok (
        id_video TEXT PRIMARY KEY,
        nombre_autor TEXT NOT NULL,
        
        -- Contenido
        descripcion_video TEXT,
        musica TEXT,
        hashtags TEXT,
        
        -- Métricas de engagement
        cantidad_vistas INTEGER DEFAULT 0,
        cantidad_likes INTEGER DEFAULT 0,
        cantidad_comentarios INTEGER DEFAULT 0,
        cantidad_compartidos INTEGER DEFAULT 0,
        cantidad_guardados INTEGER DEFAULT 0,
        
        -- Coordinación CRÍTICA PARA FIMI
        tiene_dueto BOOLEAN DEFAULT 0,
        tiene_reaccion BOOLEAN DEFAULT 0,
        video_original_id TEXT,
        
        -- Autor info
        cantidad_seguidores_autor INTEGER,
        
        -- URLs
        url_video TEXT,
        
        -- Fechas
        fecha_publicacion TIMESTAMP NOT NULL,
        
        -- Otros
        keyword TEXT,
        datos_crudos TEXT,
        fecha_insercion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # Índices estratégicos
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tiktok_videos_autor ON raw_videos_tiktok(nombre_autor)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tiktok_videos_fecha ON raw_videos_tiktok(fecha_publicacion)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tiktok_videos_dueto ON raw_videos_tiktok(tiene_dueto)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tiktok_videos_id ON raw_videos_tiktok(id_video)")
    
    print("✓ Tabla raw_videos_tiktok creada (20 atributos - FIMI optimizado)")


def main():
    """Función principal"""
    print("\n" + "="*70)
    print(" CREADOR DE TABLAS TIKTOK")
    print("="*70 + "\n")
    
    # Verificar que BD existe
    if not os.path.exists(DB_PATH):
        print(f"✗ BD no encontrada: {DB_PATH}")
        print("  Ejecuta primero: python scripts/schema.py")
        sys.exit(1)
    
    # Conectar
    conexion = crear_conexion_db()
    cursor = conexion.cursor()
    
    try:
        print("[1/2] Creando tablas TikTok...\n")
        crear_tabla_raw_usuarios_tiktok(cursor)
        crear_tabla_raw_videos_tiktok(cursor)
        
        # Confirmar
        conexion.commit()
        
        # Validar
        print("\n[2/2] Validando tablas...\n")
        
        cursor.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='raw_usuarios_tiktok'")
        if cursor.fetchone()[0] == 1:
            print("✓ raw_usuarios_tiktok: OK")
        
        cursor.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='raw_videos_tiktok'")
        if cursor.fetchone()[0] == 1:
            print("✓ raw_videos_tiktok: OK")
        
        # Contar índices
        cursor.execute("SELECT count(*) FROM sqlite_master WHERE type='index' AND name LIKE 'idx_tiktok%'")
        num_indices = cursor.fetchone()[0]
        print(f"✓ Índices creados: {num_indices}")
        
        print("\n" + "="*70)
        print(" ✓ TABLAS TIKTOK CREADAS EXITOSAMENTE")
        print("="*70)
        print("\nESTRUCTURA:")
        print("  • raw_usuarios_tiktok: 14 atributos")
        print("  • raw_videos_tiktok: 20 atributos (FIMI optimizado)")
        print("    ├─ tiene_dueto (coordinación)")
        print("    ├─ tiene_reaccion (coordinación)")
        print("    └─ video_original_id (duetos)")
        print("\nPróximo paso:")
        print("  • Crear: ext_tiktok.py (extractor)")
        print("  • Actualizar: settings.json (configuración)")
        print("="*70 + "\n")
    
    except sqlite3.Error as e:
        print(f"\n✗ Error creando tablas: {e}")
        conexion.rollback()
        sys.exit(1)
    
    finally:
        conexion.close()


if __name__ == "__main__":
    main()