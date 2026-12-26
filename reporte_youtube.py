#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REPORTE_YOUTUBE.PY
Genera reporte profesional: reporte_youtube_profesional.xlsx
Incluye: raw_canales_youtube + raw_videos_youtube + métricas
"""

import sqlite3
import sys
from datetime import datetime

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    print("ERROR: openpyxl no instalado")
    print("pip install openpyxl")
    sys.exit(1)


class ReporteYouTube:
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.wb = openpyxl.Workbook()
        self.wb.remove(self.wb.active)
        
        # Estilos
        self.header_fill = PatternFill(start_color="C00000", end_color="C00000", fill_type="solid")
        self.header_font = Font(bold=True, color="FFFFFF", size=11)
        self.border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        self.titulo_fill = PatternFill(start_color="ED7D31", end_color="ED7D31", fill_type="solid")
        self.titulo_font = Font(bold=True, color="FFFFFF", size=14)
    
    def conectar_bd(self):
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.Error as e:
            print(f"ERROR BD: {e}")
            sys.exit(1)
    
    def crear_hoja_canales(self):
        """Hoja: Canales YouTube"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM raw_canales_youtube ORDER BY cantidad_suscriptores DESC")
        canales = cursor.fetchall()
        conn.close()
        
        ws = self.wb.create_sheet("Canales YouTube", 0)
        
        # Título
        ws.merge_cells('A1:K1')
        ws['A1'] = 'CANALES YOUTUBE'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Encabezados
        headers = [
            'ID Canal', 'Nombre Canal', 'Descripción', 'URL Canal',
            'Suscriptores', 'Vistas Total', 'Videos Total', 'Foto Perfil',
            'Fecha Creación', 'Datos Crudos', 'Fecha Inserción'
        ]
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            cell.border = self.border
        
        ws.row_dimensions[3].height = 20
        
        # Datos
        for row_idx, canal in enumerate(canales, 4):
            ws.cell(row=row_idx, column=1, value=canal['id_canal']).border = self.border
            ws.cell(row=row_idx, column=2, value=canal['nombre_canal']).border = self.border
            ws.cell(row=row_idx, column=3, value=canal['descripcion_canal']).border = self.border
            ws.cell(row=row_idx, column=4, value=canal['url_canal']).border = self.border
            ws.cell(row=row_idx, column=5, value=canal['cantidad_suscriptores']).border = self.border
            ws.cell(row=row_idx, column=6, value=canal['cantidad_vistas_total']).border = self.border
            ws.cell(row=row_idx, column=7, value=canal['cantidad_videos']).border = self.border
            ws.cell(row=row_idx, column=8, value=canal['foto_perfil']).border = self.border
            ws.cell(row=row_idx, column=9, value=canal['fecha_creacion']).border = self.border
            ws.cell(row=row_idx, column=10, value=str(canal['datos_crudos'])[:50]).border = self.border
            ws.cell(row=row_idx, column=11, value=canal['fecha_insercion']).border = self.border
        
        # Ajustar ancho
        ws.column_dimensions['A'].width = 12
        ws.column_dimensions['B'].width = 18
        ws.column_dimensions['C'].width = 25
        ws.column_dimensions['D'].width = 15
        ws.column_dimensions['E'].width = 12
        ws.column_dimensions['F'].width = 12
        ws.column_dimensions['G'].width = 12
        ws.column_dimensions['H'].width = 12
        ws.column_dimensions['I'].width = 15
        ws.column_dimensions['J'].width = 15
        ws.column_dimensions['K'].width = 18
        
        ws.freeze_panes = 'A4'
    
    def crear_hoja_videos(self):
        """Hoja: Videos YouTube"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM raw_videos_youtube ORDER BY fecha_publicacion DESC LIMIT 1000")
        videos = cursor.fetchall()
        conn.close()
        
        ws = self.wb.create_sheet("Videos YouTube", 1)
        
        # Título
        ws.merge_cells('A1:M1')
        ws['A1'] = 'VIDEOS YOUTUBE'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Encabezados
        headers = [
            'ID Video', 'Nombre Canal', 'Título Video', 'Descripción',
            'Duración (seg)', 'Vistas', 'Likes', 'Comentarios', 'URL Video',
            'Fecha Publicación', 'Datos Crudos', 'Fecha Inserción'
        ]
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            cell.border = self.border
        
        ws.row_dimensions[3].height = 20
        
        # Datos
        for row_idx, video in enumerate(videos, 4):
            ws.cell(row=row_idx, column=1, value=video['id_video']).border = self.border
            ws.cell(row=row_idx, column=2, value=video['nombre_canal']).border = self.border
            ws.cell(row=row_idx, column=3, value=video['titulo_video']).border = self.border
            ws.cell(row=row_idx, column=4, value=video['descripcion_video']).border = self.border
            ws.cell(row=row_idx, column=5, value=video['duracion_segundos']).border = self.border
            ws.cell(row=row_idx, column=6, value=video['cantidad_vistas']).border = self.border
            ws.cell(row=row_idx, column=7, value=video['cantidad_likes']).border = self.border
            ws.cell(row=row_idx, column=8, value=video['cantidad_comentarios']).border = self.border
            ws.cell(row=row_idx, column=9, value=video['url_video']).border = self.border
            ws.cell(row=row_idx, column=10, value=video['fecha_publicacion']).border = self.border
            ws.cell(row=row_idx, column=11, value=str(video['datos_crudos'])[:50]).border = self.border
            ws.cell(row=row_idx, column=12, value=video['fecha_insercion']).border = self.border
        
        # Ajustar ancho
        for col in range(1, 13):
            ws.column_dimensions[get_column_letter(col)].width = 14
        
        ws.freeze_panes = 'A4'
    
    def crear_hoja_estadisticas(self):
        """Hoja: Estadísticas"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        ws = self.wb.create_sheet("Estadísticas", 2)
        
        # Título
        ws.merge_cells('A1:D1')
        ws['A1'] = 'ESTADÍSTICAS YOUTUBE'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Estadísticas
        cursor.execute("SELECT COUNT(*) as total FROM raw_canales_youtube")
        total_canales = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM raw_videos_youtube")
        total_videos = cursor.fetchone()['total']
        
        cursor.execute("SELECT SUM(cantidad_suscriptores) as total FROM raw_canales_youtube")
        total_suscriptores = cursor.fetchone()['total'] or 0
        
        cursor.execute("SELECT SUM(cantidad_vistas) as total FROM raw_videos_youtube")
        total_vistas = cursor.fetchone()['total'] or 0
        
        cursor.execute("SELECT SUM(cantidad_likes) as total FROM raw_videos_youtube")
        total_likes = cursor.fetchone()['total'] or 0
        
        conn.close()
        
        stats = [
            ('Total Canales', total_canales),
            ('Total Videos', total_videos),
            ('Total Suscriptores', total_suscriptores),
            ('Total Vistas Videos', total_vistas),
            ('Total Likes Videos', total_likes),
        ]
        
        for row_idx, (label, valor) in enumerate(stats, 3):
            ws.cell(row=row_idx, column=1, value=label).font = Font(bold=True)
            ws.cell(row=row_idx, column=1).border = self.border
            ws.cell(row=row_idx, column=2, value=valor).border = self.border
            ws.cell(row=row_idx, column=2).font = Font(size=12, color="C00000")
        
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 20
    
    def ejecutar(self):
        print("Generando reporte YouTube...")
        self.crear_hoja_canales()
        self.crear_hoja_videos()
        self.crear_hoja_estadisticas()
        
        output_path = "reporte_youtube_profesional.xlsx"
        self.wb.save(output_path)
        print(f"✓ Reporte guardado: {output_path}")


def main():
    reporte = ReporteYouTube()
    reporte.ejecutar()


if __name__ == "__main__":
    main()
