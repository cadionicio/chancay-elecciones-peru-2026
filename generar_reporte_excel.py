#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GENERAR_REPORTE_EXCEL.PY
========================

Script para generar reporte Excel profesional con datos raw.

Características:
  - Sheet 1: Noticias (raw_articulos_noticias)
  - Sheet 2: YouTube (raw_videos_youtube + raw_canales_youtube)
  - Sheet 3: Twitter (raw_tweets + raw_usuarios_twitter)
  - Datos filtrados y ordenados
  - Celdas ajustadas
  - Formato profesional

Ubicación: Raíz del proyecto
Ejecución: python generar_reporte_excel.py
"""

import sqlite3
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows
from pathlib import Path
from datetime import datetime

# Ruta del proyecto
project_root = Path(__file__).parent
db_path = project_root / "database" / "monitoreo.db"
output_path = project_root / "Reporte_FIMI.xlsx"

print("=" * 80)
print("GENERADOR DE REPORTE EXCEL PROFESIONAL - FIMI")
print("=" * 80)
print(f"📂 Base de datos: {db_path}")
print(f"📄 Archivo de salida: {output_path}\n")

# Conectar a BD
try:
    conn = sqlite3.connect(str(db_path))
    print("✅ Conexión a BD establecida\n")
except Exception as e:
    print(f"❌ Error conectando BD: {e}")
    exit(1)

# ========== FUNCIONES ==========

def ajustar_celdas(worksheet):
    """Ajusta ancho de columnas automáticamente"""
    for column in worksheet.columns:
        max_length = 0
        column_letter = column[0].column_letter
        
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        
        adjusted_width = min(max_length + 2, 50)
        worksheet.column_dimensions[column_letter].width = adjusted_width

def formatear_header(worksheet):
    """Formatea encabezados con estilo profesional"""
    # Estilos
    header_fill = PatternFill(start_color="1a1a2e", end_color="1a1a2e", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    # Aplicar a primera fila
    for cell in worksheet[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment
        cell.border = border
    
    # Altura de encabezado
    worksheet.row_dimensions[1].height = 25

def formatear_datos(worksheet):
    """Formatea celdas de datos"""
    border = Border(
        left=Side(style='thin', color="CCCCCC"),
        right=Side(style='thin', color="CCCCCC"),
        top=Side(style='thin', color="CCCCCC"),
        bottom=Side(style='thin', color="CCCCCC")
    )
    alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    
    for row in worksheet.iter_rows(min_row=2, max_row=worksheet.max_row):
        for cell in row:
            cell.border = border
            cell.alignment = alignment
            cell.font = Font(size=10)

def crear_sheet_noticias(writer, conn):
    """Crea sheet de Noticias"""
    print("📰 Procesando Noticias...")
    
    query = """
    SELECT * FROM raw_articulos_noticias
    ORDER BY fecha_publicacion DESC
    """
    
    df = pd.read_sql_query(query, conn)
    
    if len(df) == 0:
        print("   ⚠️  No hay datos de noticias")
        return
    
    print(f"   ✅ {len(df)} registros encontrados")
    
    # Escribir a Excel
    df.to_excel(writer, sheet_name='Noticias', index=False)
    
    worksheet = writer.sheets['Noticias']
    formatear_header(worksheet)
    formatear_datos(worksheet)
    ajustar_celdas(worksheet)
    
    # Agregar filtros
    worksheet.auto_filter.ref = f"A1:{chr(64 + len(df.columns))}{len(df) + 1}"
    
    print(f"   ✅ Sheet 'Noticias' creado\n")

def crear_sheet_youtube(writer, conn):
    """Crea sheet de YouTube"""
    print("🎥 Procesando YouTube...")
    
    query = """
    SELECT 
        yt.id_video,
        yt.nombre_canal,
        yt.titulo_video,
        yt.descripcion_video,
        yt.duracion_segundos,
        yt.cantidad_vistas,
        yt.cantidad_likes,
        yt.cantidad_comentarios,
        yt.url_video,
        yt.fecha_publicacion,
        yc.cantidad_suscriptores,
        yc.cantidad_vistas_total,
        yc.cantidad_videos
    FROM raw_videos_youtube yt
    LEFT JOIN raw_canales_youtube yc ON yt.nombre_canal = yc.nombre_canal
    ORDER BY yt.fecha_publicacion DESC
    """
    
    df = pd.read_sql_query(query, conn)
    
    if len(df) == 0:
        print("   ⚠️  No hay datos de YouTube")
        return
    
    print(f"   ✅ {len(df)} registros encontrados")
    
    # Escribir a Excel
    df.to_excel(writer, sheet_name='YouTube', index=False)
    
    worksheet = writer.sheets['YouTube']
    formatear_header(worksheet)
    formatear_datos(worksheet)
    ajustar_celdas(worksheet)
    
    # Agregar filtros
    worksheet.auto_filter.ref = f"A1:{chr(64 + len(df.columns))}{len(df) + 1}"
    
    print(f"   ✅ Sheet 'YouTube' creado\n")

def crear_sheet_twitter(writer, conn):
    """Crea sheet de Twitter"""
    print("𝕏 Procesando Twitter...")
    
    query = """
    SELECT 
        t.id_tweet,
        t.nombre_autor,
        t.texto_tweet,
        t.cantidad_seguidores,
        t.es_verificado,
        t.ubicacion_autor,
        t.urls,
        t.hashtags,
        t.cantidad_likes,
        t.cantidad_retweets,
        t.cantidad_replies,
        t.cantidad_quotes,
        t.impresiones,
        t.fecha_creacion,
        ut.nombre_usuario,
        ut.descripcion
    FROM raw_tweets t
    LEFT JOIN raw_usuarios_twitter ut ON t.nombre_autor = ut.nombre_usuario
    ORDER BY t.fecha_creacion DESC
    """
    
    df = pd.read_sql_query(query, conn)
    
    if len(df) == 0:
        print("   ⚠️  No hay datos de Twitter")
        return
    
    print(f"   ✅ {len(df)} registros encontrados")
    
    # Escribir a Excel
    df.to_excel(writer, sheet_name='Twitter', index=False)
    
    worksheet = writer.sheets['Twitter']
    formatear_header(worksheet)
    formatear_datos(worksheet)
    ajustar_celdas(worksheet)
    
    # Agregar filtros
    worksheet.auto_filter.ref = f"A1:{chr(64 + len(df.columns))}{len(df) + 1}"
    
    print(f"   ✅ Sheet 'Twitter' creado\n")

def crear_sheet_estadisticas(writer, conn):
    """Crea sheet de Estadísticas"""
    print("📊 Procesando Estadísticas...")
    
    # Contar registros
    stats = []
    
    for tabla in ['raw_articulos_noticias', 'raw_videos_youtube', 'raw_canales_youtube', 'raw_tweets', 'raw_usuarios_twitter']:
        cursor = conn.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM {tabla}")
        count = cursor.fetchone()[0]
        stats.append({'Tabla': tabla, 'Registros': count})
    
    df_stats = pd.DataFrame(stats)
    df_stats.to_excel(writer, sheet_name='Estadísticas', index=False)
    
    worksheet = writer.sheets['Estadísticas']
    formatear_header(worksheet)
    ajustar_celdas(worksheet)
    
    print(f"   ✅ Sheet 'Estadísticas' creado\n")

def crear_sheet_resumen(writer, conn):
    """Crea sheet de Resumen"""
    print("📋 Procesando Resumen...")
    
    datos_resumen = {
        'Métrica': [
            'Fecha de Generación',
            'Total Noticias',
            'Total Videos YouTube',
            'Total Canales YouTube',
            'Total Tweets',
            'Total Usuarios Twitter'
        ],
        'Valor': [
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            conn.execute("SELECT COUNT(*) FROM raw_articulos_noticias").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM raw_videos_youtube").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM raw_canales_youtube").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM raw_tweets").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM raw_usuarios_twitter").fetchone()[0]
        ]
    }
    
    df_resumen = pd.DataFrame(datos_resumen)
    df_resumen.to_excel(writer, sheet_name='Resumen', index=False)
    
    worksheet = writer.sheets['Resumen']
    formatear_header(worksheet)
    ajustar_celdas(worksheet)
    
    print(f"   ✅ Sheet 'Resumen' creado\n")

# ========== GENERACIÓN ==========

try:
    print("Generando Excel profesional...\n")
    
    # Crear Excel
    with pd.ExcelWriter(str(output_path), engine='openpyxl') as writer:
        # Crear sheets
        crear_sheet_resumen(writer, conn)
        crear_sheet_noticias(writer, conn)
        crear_sheet_youtube(writer, conn)
        crear_sheet_twitter(writer, conn)
        crear_sheet_estadisticas(writer, conn)
    
    print("=" * 80)
    print(f"✅ REPORTE GENERADO EXITOSAMENTE")
    print("=" * 80)
    print(f"📄 Archivo: {output_path}")
    print(f"📊 Sheets: Resumen, Noticias, YouTube, Twitter, Estadísticas")
    print(f"✨ Formato: Profesional con filtros y celdas ajustadas")
    print("=" * 80)
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    conn.close()
