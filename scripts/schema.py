#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCHEMA.PY - CREADOR DE BASE DE DATOS
=====================================
Proyecto: oficial_investigacion_fimi
Descripción: Script que crea la estructura COMPLETA de monitoreo.db
Uso: python scripts/schema.py

Estructura:
  - 5 tablas RAW (datos crudos)
  - 3 tablas DIM (dimensiones)
  - 3 tablas FACT (hechos)
  - 6 tablas ANA (análisis)
  ────────────────────────
  = 17 TABLAS TOTALES

EJECUCIÓN: Una sola vez al inicio del proyecto
"""

import sqlite3
from datetime import datetime, timedelta
import json
import sys
import os

# Ruta de la base de datos (relativa)
DB_PATH = "database/monitoreo.db"


def crear_conexion_db():
    """Crea conexión a SQLite"""
    # Asegurar que la carpeta existe
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    try:
        conexion = sqlite3.connect(DB_PATH)
        conexion.execute("PRAGMA foreign_keys = ON")  # Habilitar llaves foráneas
        print("✓ Conexión a base de datos establecida")
        return conexion
    except sqlite3.Error as e:
        print(f"✗ Error al conectar a BD: {e}")
        sys.exit(1)


# ═══════════════════════════════════════════════════════════════════════════════
# TABLAS RAW (DATOS CRUDOS)
# ═══════════════════════════════════════════════════════════════════════════════

def crear_tabla_raw_tweets(cursor):
    """Crea tabla raw_tweets - Tweets crudos de Twitter API v2"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS raw_tweets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        id_tweet TEXT UNIQUE NOT NULL,
        nombre_autor TEXT NOT NULL,
        cantidad_seguidores INTEGER,
        es_verificado BOOLEAN DEFAULT 0,
        ubicacion_autor TEXT,
        texto_tweet TEXT NOT NULL,
        urls TEXT,
        hashtags TEXT,
        cantidad_likes INTEGER DEFAULT 0,
        cantidad_retweets INTEGER DEFAULT 0,
        cantidad_replies INTEGER DEFAULT 0,
        cantidad_quotes INTEGER DEFAULT 0,
        cantidad_bookmarks INTEGER DEFAULT 0,
        impresiones INTEGER DEFAULT 0,
        fecha_creacion TIMESTAMP NOT NULL,
        datos_crudos TEXT,
        fecha_insercion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # Índices para optimización
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_raw_tweets_id_tweet ON raw_tweets(id_tweet)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_raw_tweets_autor ON raw_tweets(nombre_autor)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_raw_tweets_fecha ON raw_tweets(fecha_creacion)")
    
    print("✓ Tabla raw_tweets creada (15 atributos - optimizada FIMI)")


def crear_tabla_raw_usuarios_twitter(cursor):
    """Crea tabla raw_usuarios_twitter - Perfiles de usuarios Twitter"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS raw_usuarios_twitter (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        id_usuario TEXT UNIQUE NOT NULL,
        nombre_usuario TEXT UNIQUE NOT NULL,
        nombre_completo TEXT,
        descripcion TEXT,
        ubicacion TEXT,
        cantidad_seguidores INTEGER DEFAULT 0,
        cantidad_siguiendo INTEGER DEFAULT 0,
        cantidad_tweets INTEGER DEFAULT 0,
        es_verificado BOOLEAN DEFAULT 0,
        es_protegido BOOLEAN DEFAULT 0,
        fecha_creacion_cuenta DATE,
        datos_crudos TEXT,
        fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_usuarios_tw_nombre ON raw_usuarios_twitter(nombre_usuario)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_usuarios_tw_id ON raw_usuarios_twitter(id_usuario)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_usuarios_tw_fecha_creacion ON raw_usuarios_twitter(fecha_creacion_cuenta)")
    
    print("✓ Tabla raw_usuarios_twitter creada (12 atributos - optimizada FIMI)")


def crear_tabla_raw_videos_youtube(cursor):
    """Crea tabla raw_videos_youtube - Videos de YouTube API v3"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS raw_videos_youtube (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        id_video TEXT UNIQUE NOT NULL,
        nombre_canal TEXT NOT NULL,
        titulo_video TEXT NOT NULL,
        descripcion_video TEXT,
        duracion_segundos INTEGER,
        cantidad_vistas INTEGER DEFAULT 0,
        cantidad_likes INTEGER DEFAULT 0,
        cantidad_comentarios INTEGER DEFAULT 0,
        url_video TEXT,
        fecha_publicacion TIMESTAMP NOT NULL,
        datos_crudos TEXT,
        fecha_insercion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_videos_yt_id ON raw_videos_youtube(id_video)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_videos_yt_canal ON raw_videos_youtube(nombre_canal)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_videos_yt_fecha ON raw_videos_youtube(fecha_publicacion)")
    
    print("✓ Tabla raw_videos_youtube creada (11 atributos - sin transcripción)")


def crear_tabla_raw_canales_youtube(cursor):
    """Crea tabla raw_canales_youtube - Canales de YouTube (NUEVA - CRÍTICA para FIMI)"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS raw_canales_youtube (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        id_canal TEXT UNIQUE NOT NULL,
        nombre_canal TEXT UNIQUE NOT NULL,
        descripcion_canal TEXT,
        url_canal TEXT,
        cantidad_suscriptores INTEGER DEFAULT 0,
        cantidad_vistas_total INTEGER DEFAULT 0,
        cantidad_videos INTEGER DEFAULT 0,
        foto_perfil TEXT,
        fecha_creacion DATE,
        datos_crudos TEXT,
        fecha_insercion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_canales_yt_id ON raw_canales_youtube(id_canal)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_canales_yt_nombre ON raw_canales_youtube(nombre_canal)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_canales_yt_fecha ON raw_canales_youtube(fecha_creacion)")
    
    print("✓ Tabla raw_canales_youtube creada (10 atributos - NUEVA, CRÍTICA)")


def crear_tabla_raw_articulos_noticias(cursor):
    """Crea tabla raw_articulos_noticias - Noticias de NewsAPI"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS raw_articulos_noticias (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        id_articulo TEXT UNIQUE NOT NULL,
        titulo_noticia TEXT NOT NULL,
        contenido_articulo TEXT,
        url_noticia TEXT UNIQUE NOT NULL,
        medio_origen TEXT NOT NULL,
        autor_noticia TEXT,
        descripcion_articulo TEXT,
        url_imagen TEXT,
        fecha_publicacion TIMESTAMP NOT NULL,
        datos_crudos TEXT,
        fecha_insercion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_articulos_id ON raw_articulos_noticias(id_articulo)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_articulos_url ON raw_articulos_noticias(url_noticia)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_articulos_medio ON raw_articulos_noticias(medio_origen)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_articulos_fecha ON raw_articulos_noticias(fecha_publicacion)")
    
    print("✓ Tabla raw_articulos_noticias creada (10 atributos)")


# ═══════════════════════════════════════════════════════════════════════════════
# TABLAS DIM (DIMENSIONES/CATÁLOGOS)
# ═══════════════════════════════════════════════════════════════════════════════

def crear_tabla_dim_actores(cursor):
    """Crea tabla dim_actores - Catálogo de actores únicos"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS dim_actores (
        id_actor INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT UNIQUE NOT NULL,
        tipo TEXT NOT NULL,
        plataforma TEXT NOT NULL,
        ubicacion TEXT,
        es_oficial BOOLEAN DEFAULT 0,
        fecha_deteccion DATE NOT NULL,
        cantidad_seguidores_inicial INTEGER,
        cantidad_seguidores_actual INTEGER,
        datos_adicionales TEXT
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_actores_nombre ON dim_actores(nombre)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_actores_tipo ON dim_actores(tipo)")
    
    print("✓ Tabla dim_actores creada")


def crear_tabla_dim_narrativas(cursor):
    """Crea tabla dim_narrativas - Catálogo de narrativas/temas"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS dim_narrativas (
        id_narrativa INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre_narrativa TEXT UNIQUE NOT NULL,
        palabras_clave TEXT,
        actor_asociado TEXT,
        descripcion TEXT,
        datos_adicionales TEXT
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_narrativas_nombre ON dim_narrativas(nombre_narrativa)")
    
    print("✓ Tabla dim_narrativas creada")


def crear_tabla_dim_tiempos(cursor):
    """Crea tabla dim_tiempos - Calendario"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS dim_tiempos (
        fecha DATE PRIMARY KEY,
        año INTEGER NOT NULL,
        mes INTEGER NOT NULL,
        semana INTEGER NOT NULL,
        dia_semana INTEGER NOT NULL,
        es_fin_semana BOOLEAN NOT NULL,
        nombre_mes TEXT NOT NULL
    )
    """)
    
    print("✓ Tabla dim_tiempos creada")


# ═══════════════════════════════════════════════════════════════════════════════
# TABLAS FACT (HECHOS/EVENTOS NORMALIZADOS)
# ═══════════════════════════════════════════════════════════════════════════════

def crear_tabla_fact_interacciones(cursor):
    """Crea tabla fact_interacciones - Eventos normalizados (tweets, videos, posts)"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS fact_interacciones (
        id_interaccion INTEGER PRIMARY KEY AUTOINCREMENT,
        id_actor INTEGER,
        id_narrativa INTEGER,
        fecha DATE,
        plataforma TEXT NOT NULL,
        tipo_accion TEXT NOT NULL,
        texto_procesado TEXT,
        urls TEXT,
        hashtags TEXT,
        cantidad_compromiso INTEGER DEFAULT 0,
        es_sentimiento_positivo BOOLEAN,
        datos_adicionales TEXT,
        marca_tiempo TIMESTAMP NOT NULL,
        fecha_insercion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (id_actor) REFERENCES dim_actores(id_actor),
        FOREIGN KEY (id_narrativa) REFERENCES dim_narrativas(id_narrativa),
        FOREIGN KEY (fecha) REFERENCES dim_tiempos(fecha)
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_fact_actor ON fact_interacciones(id_actor)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_fact_narrativa ON fact_interacciones(id_narrativa)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_fact_fecha ON fact_interacciones(fecha)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_fact_plataforma ON fact_interacciones(plataforma)")
    
    print("✓ Tabla fact_interacciones creada")


def crear_tabla_fact_actor_narrativa(cursor):
    """Crea tabla fact_actor_narrativa - Relación: quién habla de qué"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS fact_actor_narrativa (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        id_actor INTEGER NOT NULL,
        id_narrativa INTEGER NOT NULL,
        frecuencia INTEGER DEFAULT 0,
        ultima_mencion TIMESTAMP,
        sentimiento_promedio REAL,
        porcentaje_posts REAL,
        datos_adicionales TEXT,
        FOREIGN KEY (id_actor) REFERENCES dim_actores(id_actor),
        FOREIGN KEY (id_narrativa) REFERENCES dim_narrativas(id_narrativa)
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_fact_an_actor ON fact_actor_narrativa(id_actor)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_fact_an_narrativa ON fact_actor_narrativa(id_narrativa)")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_fact_an_unica ON fact_actor_narrativa(id_actor, id_narrativa)")
    
    print("✓ Tabla fact_actor_narrativa creada")


def crear_tabla_fact_retuiteadores(cursor):
    """Crea tabla fact_retuiteadores - Quiénes retuitearon (CRÍTICA para detección FIMI)"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS fact_retuiteadores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        id_tweet TEXT NOT NULL,
        id_usuario_retuiteo TEXT NOT NULL,
        fecha_retuiteo TIMESTAMP NOT NULL,
        datos_adicionales TEXT
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_retuiteos_tweet ON fact_retuiteadores(id_tweet)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_retuiteos_usuario ON fact_retuiteadores(id_usuario_retuiteo)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_retuiteos_fecha ON fact_retuiteadores(fecha_retuiteo)")
    
    print("✓ Tabla fact_retuiteadores creada (CRÍTICA - detección granjas)")


# ═══════════════════════════════════════════════════════════════════════════════
# TABLAS ANA (ANÁLISIS/RESULTADOS DE MODELOS)
# ═══════════════════════════════════════════════════════════════════════════════

def crear_tabla_ana_sentimiento(cursor):
    """Crea tabla ana_sentimiento - Resultados análisis sentimiento (BERT/BETO)"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ana_sentimiento (
        id_sentimiento INTEGER PRIMARY KEY AUTOINCREMENT,
        id_interaccion INTEGER NOT NULL,
        aspecto TEXT,
        puntuacion_sentimiento REAL,
        confianza REAL,
        etiqueta TEXT,
        marca_tiempo_analisis TIMESTAMP,
        datos_adicionales TEXT,
        FOREIGN KEY (id_interaccion) REFERENCES fact_interacciones(id_interaccion)
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_sentimiento_interaccion ON ana_sentimiento(id_interaccion)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_sentimiento_aspecto ON ana_sentimiento(aspecto)")
    
    print("✓ Tabla ana_sentimiento creada")


def crear_tabla_ana_nodos_red(cursor):
    """Crea tabla ana_nodos_red - Análisis de centralidad (NetworkX - Louvain, PageRank)"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ana_nodos_red (
        id_nodo INTEGER PRIMARY KEY AUTOINCREMENT,
        id_actor INTEGER NOT NULL,
        centralidad_eigenvector REAL,
        puntuacion_pagerank REAL,
        id_comunidad INTEGER,
        grado_conexiones INTEGER,
        marca_tiempo_analisis TIMESTAMP,
        datos_adicionales TEXT,
        FOREIGN KEY (id_actor) REFERENCES dim_actores(id_actor)
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_nodos_actor ON ana_nodos_red(id_actor)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_nodos_comunidad ON ana_nodos_red(id_comunidad)")
    
    print("✓ Tabla ana_nodos_red creada")


def crear_tabla_ana_aristas_red(cursor):
    """Crea tabla ana_aristas_red - Conexiones entre actores"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ana_aristas_red (
        id_arista INTEGER PRIMARY KEY AUTOINCREMENT,
        id_actor_origen INTEGER NOT NULL,
        id_actor_destino INTEGER NOT NULL,
        tipo_conexion TEXT,
        peso INTEGER DEFAULT 1,
        marca_tiempo_ultima_conexion TIMESTAMP,
        datos_adicionales TEXT,
        FOREIGN KEY (id_actor_origen) REFERENCES dim_actores(id_actor),
        FOREIGN KEY (id_actor_destino) REFERENCES dim_actores(id_actor)
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_aristas_origen ON ana_aristas_red(id_actor_origen)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_aristas_destino ON ana_aristas_red(id_actor_destino)")
    
    print("✓ Tabla ana_aristas_red creada")


def crear_tabla_ana_eventos_coordinacion(cursor):
    """Crea tabla ana_eventos_coordinacion - Detección de FIMI"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ana_eventos_coordinacion (
        id_evento INTEGER PRIMARY KEY AUTOINCREMENT,
        ids_actores TEXT,
        delta_tiempo_promedio REAL,
        puntuacion_similitud REAL,
        hay_coordinacion BOOLEAN DEFAULT 0,
        confianza_fimi REAL,
        marca_tiempo_evento TIMESTAMP,
        datos_adicionales TEXT
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_coord_fimi ON ana_eventos_coordinacion(hay_coordinacion)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_coord_confianza ON ana_eventos_coordinacion(confianza_fimi)")
    
    print("✓ Tabla ana_eventos_coordinacion creada (detección FIMI)")


def crear_tabla_ana_metricas_fimi(cursor):
    """Crea tabla ana_metricas_fimi - KPIs finales de FIMI por actor"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ana_metricas_fimi (
        id_metrica INTEGER PRIMARY KEY AUTOINCREMENT,
        id_actor INTEGER NOT NULL,
        ratio_coordinacion REAL,
        antiguedad_dominio_dias INTEGER,
        autenticidad_cuenta REAL,
        indice_transparencia REAL,
        puntuacion_fimi_general REAL,
        marca_tiempo_calculo TIMESTAMP,
        datos_adicionales TEXT,
        FOREIGN KEY (id_actor) REFERENCES dim_actores(id_actor)
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_fimi_actor ON ana_metricas_fimi(id_actor)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_fimi_score ON ana_metricas_fimi(puntuacion_fimi_general)")
    
    print("✓ Tabla ana_metricas_fimi creada (KPI FIMI final)")


def crear_tabla_ana_narrativas_fimi(cursor):
    """Crea tabla ana_narrativas_fimi - Análisis de narrativas por actor"""
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ana_narrativas_fimi (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        id_narrativa INTEGER NOT NULL,
        id_actor INTEGER NOT NULL,
        volumen_posts INTEGER,
        sentimiento_dominante TEXT,
        puntuacion_polaridad REAL,
        confianza_analisis REAL,
        datos_adicionales TEXT,
        marca_tiempo_analisis TIMESTAMP,
        FOREIGN KEY (id_narrativa) REFERENCES dim_narrativas(id_narrativa),
        FOREIGN KEY (id_actor) REFERENCES dim_actores(id_actor)
    )
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_narr_fimi_narrativa ON ana_narrativas_fimi(id_narrativa)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_narr_fimi_actor ON ana_narrativas_fimi(id_actor)")
    
    print("✓ Tabla ana_narrativas_fimi creada")


# ═══════════════════════════════════════════════════════════════════════════════
# FUNCIONES DE PRE-LLENADO DE DATOS
# ═══════════════════════════════════════════════════════════════════════════════

def rellenar_dim_tiempos(cursor):
    """Pre-llena tabla dim_tiempos con fechas de los últimos 12 meses"""
    fecha_inicio = datetime.now() - timedelta(days=365)
    fecha_fin = datetime.now() + timedelta(days=30)
    
    fecha_actual = fecha_inicio
    while fecha_actual <= fecha_fin:
        año = fecha_actual.year
        mes = fecha_actual.month
        semana = fecha_actual.isocalendar()[1]
        dia_semana = fecha_actual.weekday() + 1
        es_fin_semana = 1 if dia_semana >= 6 else 0
        nombres_meses = ['', 'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
                         'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
        nombre_mes = nombres_meses[mes]
        
        cursor.execute("""
        INSERT OR IGNORE INTO dim_tiempos 
        (fecha, año, mes, semana, dia_semana, es_fin_semana, nombre_mes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (fecha_actual.date(), año, mes, semana, dia_semana, es_fin_semana, nombre_mes))
        
        fecha_actual += timedelta(days=1)
    
    print("✓ Tabla dim_tiempos pre-llenada (12 meses históricos + 30 días futuros)")


def rellenar_dim_narrativas(cursor):
    """Pre-llena tabla dim_narrativas con narrativas iniciales"""
    narrativas = [
        {
            "nombre": "Chancay",
            "palabras_clave": ["Chancay", "megapuerto", "COSCO", "puerto"],
            "actor_asociado": "China",
            "descripcion": "Narrativa sobre el megapuerto de Chancay operado por COSCO"
        },
        {
            "nombre": "Soberanía",
            "palabras_clave": ["soberanía", "injerencia", "extranjero", "independencia"],
            "actor_asociado": "USA",
            "descripcion": "Narrativa sobre pérdida o amenaza de soberanía peruana"
        },
        {
            "nombre": "Inversión",
            "palabras_clave": ["inversión", "desarrollo", "cooperación", "económico"],
            "actor_asociado": "China",
            "descripcion": "Narrativa sobre inversión extranjera y desarrollo económico"
        },
        {
            "nombre": "Seguridad",
            "palabras_clave": ["seguridad", "estratégico", "defensa", "militar"],
            "actor_asociado": "USA",
            "descripcion": "Narrativa sobre riesgos de seguridad nacional"
        },
        {
            "nombre": "Transparencia",
            "palabras_clave": ["transparencia", "corrupción", "gobiernos", "acuerdos"],
            "actor_asociado": "Neutral",
            "descripcion": "Narrativa sobre falta de transparencia en acuerdos"
        }
    ]
    
    for narrativa in narrativas:
        cursor.execute("""
        INSERT OR IGNORE INTO dim_narrativas 
        (nombre_narrativa, palabras_clave, actor_asociado, descripcion)
        VALUES (?, ?, ?, ?)
        """, (
            narrativa["nombre"],
            json.dumps(narrativa["palabras_clave"]),
            narrativa["actor_asociado"],
            narrativa["descripcion"]
        ))
    
    print("✓ Tabla dim_narrativas pre-llenada con 5 narrativas iniciales")


# ═══════════════════════════════════════════════════════════════════════════════
# FUNCIÓN PRINCIPAL
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    """Función principal - Crea toda la estructura"""
    print("\n" + "="*80)
    print(" CREADOR DE BASE DE DATOS - oficial_investigacion_fimi")
    print("="*80 + "\n")
    
    # Crear conexión
    conexion = crear_conexion_db()
    cursor = conexion.cursor()
    
    try:
        print("[1/4] CREANDO TABLAS RAW (Datos crudos)...\n")
        crear_tabla_raw_tweets(cursor)
        crear_tabla_raw_usuarios_twitter(cursor)
        crear_tabla_raw_videos_youtube(cursor)
        crear_tabla_raw_canales_youtube(cursor)  # NUEVA - CRÍTICA
        crear_tabla_raw_articulos_noticias(cursor)
        
        print("\n[2/4] CREANDO TABLAS DIM (Dimensiones)...\n")
        crear_tabla_dim_actores(cursor)
        crear_tabla_dim_narrativas(cursor)
        crear_tabla_dim_tiempos(cursor)
        
        print("\n[3/4] CREANDO TABLAS FACT (Hechos/Eventos)...\n")
        crear_tabla_fact_interacciones(cursor)
        crear_tabla_fact_actor_narrativa(cursor)
        crear_tabla_fact_retuiteadores(cursor)  # CRÍTICA para FIMI
        
        print("\n[4/4] CREANDO TABLAS ANA (Análisis/Modelos)...\n")
        crear_tabla_ana_sentimiento(cursor)
        crear_tabla_ana_nodos_red(cursor)
        crear_tabla_ana_aristas_red(cursor)
        crear_tabla_ana_eventos_coordinacion(cursor)  # CRÍTICA para FIMI
        crear_tabla_ana_metricas_fimi(cursor)
        crear_tabla_ana_narrativas_fimi(cursor)
        
        print("\n[5/5] PRE-LLENANDO DATOS INICIALES...\n")
        rellenar_dim_tiempos(cursor)
        rellenar_dim_narrativas(cursor)
        
        # Confirmar cambios
        conexion.commit()
        
        print("\n" + "="*80)
        print(" ✓ BASE DE DATOS CREADA EXITOSAMENTE")
        print("="*80)
        print("\nESTRUCTURA:\n")
        print("  📊 TABLAS RAW (5):     raw_tweets, raw_usuarios_twitter, raw_videos_youtube,")
        print("                         raw_canales_youtube, raw_articulos_noticias")
        print("  📁 TABLAS DIM (3):     dim_actores, dim_narrativas, dim_tiempos")
        print("  📈 TABLAS FACT (3):    fact_interacciones, fact_actor_narrativa, fact_retuiteadores")
        print("  🔬 TABLAS ANA (6):     ana_sentimiento, ana_nodos_red, ana_aristas_red,")
        print("                         ana_eventos_coordinacion, ana_metricas_fimi, ana_narrativas_fimi")
        print("  ───────────────────────")
        print("  ✅ TOTAL:              17 TABLAS")
        print("\nDATOS INICIALES:\n")
        print("  • 5 narrativas predefinidas (Chancay, Soberanía, Inversión, Seguridad, Transparencia)")
        print("  • 12 meses históricos + 30 días futuros para análisis temporal")
        print("\nUBICACIÓN:\n")
        print(f"  • Base de datos: {DB_PATH}")

        
    except sqlite3.Error as e:
        print(f"✗ Error al crear tablas: {e}")
        conexion.rollback()
        sys.exit(1)
    
    finally:
        conexion.close()


if __name__ == "__main__":
    main()
