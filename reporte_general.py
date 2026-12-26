#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REPORTE_GENERAL_DESNORMALIZADO.PY
==================================
Genera reporte COMPLETO: reporte_general_profesional.xlsx
Incluye: RAW + FACT + ANA (DESNORMALIZADO)
TODOS los datos desde la captura hasta análisis final + FIMI
"""

import sqlite3
import sys
import json
from datetime import datetime

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    print("ERROR: openpyxl no instalado")
    print("pip install openpyxl")
    sys.exit(1)


class ReporteGeneralDesnormalizado:
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.wb = openpyxl.Workbook()
        self.wb.remove(self.wb.active)
        
        # Estilos
        self.header_fill = PatternFill(start_color="203864", end_color="203864", fill_type="solid")
        self.header_font = Font(bold=True, color="FFFFFF", size=10)
        self.border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        self.titulo_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        self.titulo_font = Font(bold=True, color="FFFFFF", size=14)
    
    def conectar_bd(self):
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.Error as e:
            print(f"ERROR BD: {e}")
            sys.exit(1)
    
    def crear_hoja_datos_completos(self):
        """Hoja: TODOS los datos desnormalizados (RAW + FACT + ANA)"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        # MEGA QUERY: Desnormaliza TODO
        query = """
        SELECT 
            -- DIMENSIONES
            da.id_actor, da.nombre as actor_nombre, da.tipo as actor_tipo, 
            da.plataforma, da.ubicacion as actor_ubicacion, da.es_oficial,
            da.fecha_deteccion, da.cantidad_seguidores_inicial, da.cantidad_seguidores_actual,
            
            -- FACT INTERACCIONES
            fi.id_interaccion, fi.fecha, fi.tipo_accion,
            fi.texto_procesado, fi.urls, fi.hashtags,
            fi.cantidad_compromiso, fi.marca_tiempo,
            
            -- NARRATIVAS
            dn.nombre_narrativa,
            
            -- ANÁLISIS SENTIMIENTO
            asent.puntuacion_sentimiento, asent.confianza as confianza_sentimiento,
            asent.etiqueta as etiqueta_sentimiento,
            
            -- ANÁLISIS RED
            anr.centralidad_eigenvector, anr.puntuacion_pagerank,
            anr.id_comunidad, anr.grado_conexiones,
            
            -- ANÁLISIS COORDINACIÓN
            aec.delta_tiempo_promedio, aec.puntuacion_similitud,
            aec.hay_coordinacion, aec.confianza_fimi as confianza_coordinacion,
            
            -- ANÁLISIS NARRATIVAS
            anf.volumen_posts, anf.sentimiento_dominante,
            anf.puntuacion_polaridad, anf.confianza_analisis,
            
            -- ANÁLISIS FIMI FINAL
            amf.ratio_coordinacion, amf.antiguedad_dominio_dias,
            amf.autenticidad_cuenta, amf.indice_transparencia,
            amf.puntuacion_fimi_general
        
        FROM fact_interacciones fi
        LEFT JOIN dim_actores da ON fi.id_actor = da.id_actor
        LEFT JOIN dim_narrativas dn ON fi.id_narrativa = dn.id_narrativa
        LEFT JOIN ana_sentimiento asent ON fi.id_interaccion = asent.id_interaccion
        LEFT JOIN ana_nodos_red anr ON da.id_actor = anr.id_actor
        LEFT JOIN ana_eventos_coordinacion aec ON fi.id_interaccion = aec.id_evento
        LEFT JOIN ana_narrativas_fimi anf ON fi.id_narrativa = anf.id_narrativa 
                                          AND da.id_actor = anf.id_actor
        LEFT JOIN ana_metricas_fimi amf ON da.id_actor = amf.id_actor
        
        ORDER BY fi.marca_tiempo DESC
        LIMIT 2000
        """
        
        cursor.execute(query)
        datos = cursor.fetchall()
        conn.close()
        
        ws = self.wb.create_sheet("DATOS COMPLETOS DESNORMALIZADOS", 0)
        
        # Título
        ws.merge_cells('A1:AB1')
        ws['A1'] = 'REPORTE GENERAL COMPLETO - RAW + FACT + ANA + FIMI'
        ws['A1'].font = Font(bold=True, color="FFFFFF", size=12)
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Fecha generación
        ws['A2'] = f"Generado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Total registros: {len(datos)}"
        ws['A2'].font = Font(italic=True, size=9)
        
        # Encabezados
        headers = [
            # DIMENSIONES
            'ID Actor', 'Nombre Actor', 'Tipo Actor', 'Plataforma',
            'Ubicación Actor', 'Es Oficial', 'Fecha Detección',
            'Seguidores Inicial', 'Seguidores Actual',
            
            # FACT INTERACCIONES
            'ID Interacción', 'Fecha', 'Tipo Acción',
            'Texto Procesado', 'URLs', 'Hashtags',
            'Cantidad Compromiso', 'Marca Tiempo',
            
            # NARRATIVAS
            'Narrativa',
            
            # ANÁLISIS SENTIMIENTO
            'Puntuación Sentimiento', 'Confianza Sentimiento', 'Etiqueta Sentimiento',
            
            # ANÁLISIS RED
            'Centralidad Eigenvector', 'PageRank', 'Comunidad', 'Grado Conexiones',
            
            # ANÁLISIS COORDINACIÓN
            'Delta Tiempo (min)', 'Similitud Semántica', 'Hay Coordinación', 'Confianza Coordinación',
            
            # ANÁLISIS NARRATIVAS
            'Volumen Posts', 'Sentimiento Dominante', 'Polaridad', 'Confianza Narrativas',
            
            # ANÁLISIS FIMI FINAL
            'Ratio Coordinación', 'Antigüedad Dominio (días)', 'Autenticidad Cuenta',
            'Índice Transparencia', 'SCORE FIMI ⭐'
        ]
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=4, column=col, value=header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            cell.border = self.border
        
        ws.row_dimensions[4].height = 25
        
        # Datos
        for row_idx, dato in enumerate(datos, 5):
            col = 1
            
            # DIMENSIONES
            ws.cell(row=row_idx, column=col, value=dato['id_actor']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['actor_nombre']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['actor_tipo']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['plataforma']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['actor_ubicacion']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value='Sí' if dato['es_oficial'] else 'No').border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['fecha_deteccion']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['cantidad_seguidores_inicial']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['cantidad_seguidores_actual']).border = self.border
            col += 1
            
            # FACT INTERACCIONES
            ws.cell(row=row_idx, column=col, value=dato['id_interaccion']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['fecha']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['tipo_accion']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['texto_procesado']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['urls']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['hashtags']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['cantidad_compromiso']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['marca_tiempo']).border = self.border
            col += 1
            
            # NARRATIVAS
            ws.cell(row=row_idx, column=col, value=dato['nombre_narrativa']).border = self.border
            col += 1
            
            # ANÁLISIS SENTIMIENTO
            ws.cell(row=row_idx, column=col, value=round(dato['puntuacion_sentimiento'], 3) if dato['puntuacion_sentimiento'] else None).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=round(dato['confianza_sentimiento'], 3) if dato['confianza_sentimiento'] else None).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['etiqueta_sentimiento']).border = self.border
            col += 1
            
            # ANÁLISIS RED
            ws.cell(row=row_idx, column=col, value=round(dato['centralidad_eigenvector'], 3) if dato['centralidad_eigenvector'] else None).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=round(dato['puntuacion_pagerank'], 3) if dato['puntuacion_pagerank'] else None).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['id_comunidad']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['grado_conexiones']).border = self.border
            col += 1
            
            # ANÁLISIS COORDINACIÓN
            ws.cell(row=row_idx, column=col, value=round(dato['delta_tiempo_promedio'], 2) if dato['delta_tiempo_promedio'] else None).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=round(dato['puntuacion_similitud'], 3) if dato['puntuacion_similitud'] else None).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value='Sí' if dato['hay_coordinacion'] else 'No').border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=round(dato['confianza_coordinacion'], 3) if dato['confianza_coordinacion'] else None).border = self.border
            col += 1
            
            # ANÁLISIS NARRATIVAS
            ws.cell(row=row_idx, column=col, value=dato['volumen_posts']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['sentimiento_dominante']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=round(dato['puntuacion_polaridad'], 3) if dato['puntuacion_polaridad'] else None).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=round(dato['confianza_analisis'], 3) if dato['confianza_analisis'] else None).border = self.border
            col += 1
            
            # ANÁLISIS FIMI FINAL
            ws.cell(row=row_idx, column=col, value=round(dato['ratio_coordinacion'], 3) if dato['ratio_coordinacion'] else None).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=dato['antiguedad_dominio_dias']).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=round(dato['autenticidad_cuenta'], 3) if dato['autenticidad_cuenta'] else None).border = self.border
            col += 1
            ws.cell(row=row_idx, column=col, value=round(dato['indice_transparencia'], 3) if dato['indice_transparencia'] else None).border = self.border
            col += 1
            
            # SCORE FIMI (COLOR ROJO SI ES ALTO)
            fimi_score = round(dato['puntuacion_fimi_general'], 2) if dato['puntuacion_fimi_general'] else 0
            cell_fimi = ws.cell(row=row_idx, column=col, value=fimi_score)
            cell_fimi.border = self.border
            cell_fimi.font = Font(bold=True, size=11)
            
            if fimi_score and fimi_score > 70:
                cell_fimi.fill = PatternFill(start_color="FF0000", end_color="FF0000", fill_type="solid")
                cell_fimi.font = Font(bold=True, size=11, color="FFFFFF")
            elif fimi_score and fimi_score > 50:
                cell_fimi.fill = PatternFill(start_color="FFC000", end_color="FFC000", fill_type="solid")
                cell_fimi.font = Font(bold=True, size=11)
        
        # Congelar paneles
        ws.freeze_panes = 'A5'
        
        # Ajustar ancho de columnas
        ws.column_dimensions['A'].width = 8
        for col in range(2, len(headers) + 1):
            ws.column_dimensions[get_column_letter(col)].width = 12
    
    def crear_hoja_resumen_ejecutivo(self):
        """Hoja: Resumen ejecutivo con stats"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        ws = self.wb.create_sheet("Resumen Ejecutivo", 1)
        
        # Título
        ws.merge_cells('A1:D1')
        ws['A1'] = 'RESUMEN EJECUTIVO CONSOLIDADO'
        ws['A1'].font = Font(bold=True, color="FFFFFF", size=14)
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Fecha
        ws['A2'] = f"Generado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        ws['A2'].font = Font(italic=True, size=10)
        
        # SECCIÓN: DATOS CRUDOS
        row = 4
        ws.cell(row=row, column=1, value='📊 DATOS CRUDOS (RAW)').font = Font(bold=True, size=12, color="FFFFFF")
        ws.cell(row=row, column=1).fill = PatternFill(start_color="70AD47", end_color="70AD47", fill_type="solid")
        
        cursor.execute("SELECT COUNT(*) as total FROM raw_usuarios_twitter")
        twitter_usuarios = cursor.fetchone()['total']
        cursor.execute("SELECT COUNT(*) as total FROM raw_tweets")
        twitter_tweets = cursor.fetchone()['total']
        cursor.execute("SELECT COUNT(*) as total FROM raw_canales_youtube")
        youtube_canales = cursor.fetchone()['total']
        cursor.execute("SELECT COUNT(*) as total FROM raw_videos_youtube")
        youtube_videos = cursor.fetchone()['total']
        cursor.execute("SELECT COUNT(*) as total FROM raw_usuarios_tiktok")
        tiktok_usuarios = cursor.fetchone()['total']
        cursor.execute("SELECT COUNT(*) as total FROM raw_videos_tiktok")
        tiktok_videos = cursor.fetchone()['total']
        cursor.execute("SELECT COUNT(*) as total FROM raw_articulos_noticias")
        noticias_articulos = cursor.fetchone()['total']
        
        row += 1
        raw_data = [
            ('🐦 Twitter - Usuarios', twitter_usuarios),
            ('🐦 Twitter - Tweets', twitter_tweets),
            ('▶️  YouTube - Canales', youtube_canales),
            ('▶️  YouTube - Videos', youtube_videos),
            ('🎵 TikTok - Usuarios', tiktok_usuarios),
            ('🎵 TikTok - Videos', tiktok_videos),
            ('📰 Noticias - Artículos', noticias_articulos),
        ]
        
        for label, valor in raw_data:
            ws.cell(row=row, column=1, value=label).font = Font(bold=False, size=11)
            ws.cell(row=row, column=2, value=valor).font = Font(size=12, bold=True)
            row += 1
        
        # SECCIÓN: ANÁLISIS
        row += 1
        ws.cell(row=row, column=1, value='🔬 ANÁLISIS (ANA)').font = Font(bold=True, size=12, color="FFFFFF")
        ws.cell(row=row, column=1).fill = PatternFill(start_color="C00000", end_color="C00000", fill_type="solid")
        
        cursor.execute("SELECT COUNT(*) as total FROM ana_sentimiento")
        ana_sentimiento = cursor.fetchone()['total']
        cursor.execute("SELECT COUNT(*) as total FROM ana_eventos_coordinacion WHERE hay_coordinacion=1")
        ana_coordinacion = cursor.fetchone()['total']
        cursor.execute("SELECT COUNT(*) as total FROM ana_nodos_red")
        ana_nodos = cursor.fetchone()['total']
        cursor.execute("SELECT COUNT(*) as total FROM ana_narrativas_fimi")
        ana_narrativas = cursor.fetchone()['total']
        cursor.execute("SELECT COUNT(*) as total FROM ana_metricas_fimi")
        ana_fimi = cursor.fetchone()['total']
        
        row += 1
        ana_data = [
            ('🎯 Análisis Sentimiento', ana_sentimiento),
            ('🤝 Eventos Coordinación Detectados', ana_coordinacion),
            ('📍 Nodos de Red Analizados', ana_nodos),
            ('📝 Narrativas Analizadas', ana_narrativas),
            ('⭐ Métricas FIMI General', ana_fimi),
        ]
        
        for label, valor in ana_data:
            ws.cell(row=row, column=1, value=label).font = Font(bold=False, size=11)
            ws.cell(row=row, column=2, value=valor).font = Font(size=12, bold=True, color="C00000")
            row += 1
        
        # SECCIÓN: TOP 10 FIMI
        row += 2
        ws.cell(row=row, column=1, value='🚨 TOP 10 ACTORES SOSPECHOSOS (FIMI)').font = Font(bold=True, size=12, color="FFFFFF")
        ws.cell(row=row, column=1).fill = PatternFill(start_color="ED7D31", end_color="ED7D31", fill_type="solid")
        
        cursor.execute("""
            SELECT 
                da.nombre,
                amf.puntuacion_fimi_general,
                amf.ratio_coordinacion
            FROM ana_metricas_fimi amf
            JOIN dim_actores da ON amf.id_actor = da.id_actor
            ORDER BY amf.puntuacion_fimi_general DESC
            LIMIT 10
        """)
        
        top_fimi = cursor.fetchall()
        row += 1
        
        for rank, actor in enumerate(top_fimi, 1):
            score = round(actor['puntuacion_fimi_general'], 2)
            ws.cell(row=row, column=1, value=f"{rank}. {actor['nombre']}")
            cell = ws.cell(row=row, column=2, value=score)
            cell.font = Font(bold=True, size=11)
            
            if score > 70:
                cell.fill = PatternFill(start_color="FF0000", end_color="FF0000", fill_type="solid")
                cell.font = Font(bold=True, size=11, color="FFFFFF")
            elif score > 50:
                cell.fill = PatternFill(start_color="FFC000", end_color="FFC000", fill_type="solid")
            
            row += 1
        
        conn.close()
        
        ws.column_dimensions['A'].width = 40
        ws.column_dimensions['B'].width = 20
    
    def ejecutar(self):
        print("Generando reporte General COMPLETO desnormalizado...")
        self.crear_hoja_datos_completos()
        self.crear_hoja_resumen_ejecutivo()
        
        output_path = "reporte_general_profesional.xlsx"
        self.wb.save(output_path)
        print(f"✓ Reporte guardado: {output_path}")


def main():
    reporte = ReporteGeneralDesnormalizado()
    reporte.ejecutar()


if __name__ == "__main__":
    main()
