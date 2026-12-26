#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REPORTE_TIKTOK.PY
Genera reporte profesional: reporte_tiktok_profesional.xlsx
Incluye: raw_usuarios_tiktok + raw_videos_tiktok + métricas
"""

import sqlite3
import sys
import os
from datetime import datetime
from pathlib import Path

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    print("ERROR: openpyxl no instalado")
    print("pip install openpyxl")
    sys.exit(1)


class ReporteTikTok:
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.wb = openpyxl.Workbook()
        self.wb.remove(self.wb.active)
        
        # Estilos
        self.header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
        self.header_font = Font(bold=True, color="FFFFFF", size=11)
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
    
    def crear_hoja_usuarios(self):
        """Hoja: Usuarios TikTok"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM raw_usuarios_tiktok ORDER BY cantidad_seguidores DESC")
        usuarios = cursor.fetchall()
        conn.close()
        
        ws = self.wb.create_sheet("Usuarios TikTok", 0)
        
        # Título
        ws.merge_cells('A1:N1')
        ws['A1'] = 'USUARIOS TIKTOK'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Encabezados
        headers = [
            'ID Usuario', 'Nombre Usuario', 'Nombre Completo', 'Descripción',
            'Ubicación', 'Foto Perfil', 'Verificado', 'Privado',
            'Seguidores', 'Siguiendo', 'Likes', 'Videos',
            'Fecha Inserción', 'Última Actualización'
        ]
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            cell.border = self.border
        
        ws.row_dimensions[3].height = 20
        
        # Datos
        for row_idx, usuario in enumerate(usuarios, 4):
            ws.cell(row=row_idx, column=1, value=usuario['id_usuario']).border = self.border
            ws.cell(row=row_idx, column=2, value=usuario['nombre_usuario']).border = self.border
            ws.cell(row=row_idx, column=3, value=usuario['nombre_completo']).border = self.border
            ws.cell(row=row_idx, column=4, value=usuario['descripcion']).border = self.border
            ws.cell(row=row_idx, column=5, value=usuario['ubicacion']).border = self.border
            ws.cell(row=row_idx, column=6, value=usuario['foto_perfil']).border = self.border
            ws.cell(row=row_idx, column=7, value='Sí' if usuario['es_verificado'] else 'No').border = self.border
            ws.cell(row=row_idx, column=8, value='Sí' if usuario['es_privado'] else 'No').border = self.border
            ws.cell(row=row_idx, column=9, value=usuario['cantidad_seguidores']).border = self.border
            ws.cell(row=row_idx, column=10, value=usuario['cantidad_siguiendo']).border = self.border
            ws.cell(row=row_idx, column=11, value=usuario['cantidad_likes']).border = self.border
            ws.cell(row=row_idx, column=12, value=usuario['cantidad_videos']).border = self.border
            ws.cell(row=row_idx, column=13, value=usuario['fecha_insercion']).border = self.border
            ws.cell(row=row_idx, column=14, value=usuario['fecha_actualizacion']).border = self.border
        
        # Ajustar ancho
        ws.column_dimensions['A'].width = 12
        ws.column_dimensions['B'].width = 15
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 25
        ws.column_dimensions['E'].width = 12
        ws.column_dimensions['F'].width = 12
        ws.column_dimensions['G'].width = 10
        ws.column_dimensions['H'].width = 10
        ws.column_dimensions['I'].width = 12
        ws.column_dimensions['J'].width = 12
        ws.column_dimensions['K'].width = 12
        ws.column_dimensions['L'].width = 12
        ws.column_dimensions['M'].width = 18
        ws.column_dimensions['N'].width = 18
        
        # Congelar paneles
        ws.freeze_panes = 'A4'
    
    def crear_hoja_videos(self):
        """Hoja: Videos TikTok"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM raw_videos_tiktok ORDER BY fecha_publicacion DESC LIMIT 1000")
        videos = cursor.fetchall()
        conn.close()
        
        ws = self.wb.create_sheet("Videos TikTok", 1)
        
        # Título
        ws.merge_cells('A1:U1')
        ws['A1'] = 'VIDEOS TIKTOK'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Encabezados
        headers = [
            'ID Video', 'Nombre Autor', 'Descripción', 'Música', 'Hashtags',
            'Vistas', 'Likes', 'Comentarios', 'Compartidos', 'Guardados',
            'Tiene Dueto', 'Tiene Reacción', 'Video Original ID', 'Seguidores Autor',
            'URL Video', 'Fecha Publicación', 'Keyword', 'Datos Crudos',
            'Fecha Inserción'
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
            ws.cell(row=row_idx, column=2, value=video['nombre_autor']).border = self.border
            ws.cell(row=row_idx, column=3, value=video['descripcion_video']).border = self.border
            ws.cell(row=row_idx, column=4, value=video['musica']).border = self.border
            ws.cell(row=row_idx, column=5, value=video['hashtags']).border = self.border
            ws.cell(row=row_idx, column=6, value=video['cantidad_vistas']).border = self.border
            ws.cell(row=row_idx, column=7, value=video['cantidad_likes']).border = self.border
            ws.cell(row=row_idx, column=8, value=video['cantidad_comentarios']).border = self.border
            ws.cell(row=row_idx, column=9, value=video['cantidad_compartidos']).border = self.border
            ws.cell(row=row_idx, column=10, value=video['cantidad_guardados']).border = self.border
            ws.cell(row=row_idx, column=11, value='Sí' if video['tiene_dueto'] else 'No').border = self.border
            ws.cell(row=row_idx, column=12, value='Sí' if video['tiene_reaccion'] else 'No').border = self.border
            ws.cell(row=row_idx, column=13, value=video['video_original_id']).border = self.border
            ws.cell(row=row_idx, column=14, value=video['cantidad_seguidores_autor']).border = self.border
            ws.cell(row=row_idx, column=15, value=video['url_video']).border = self.border
            ws.cell(row=row_idx, column=16, value=video['fecha_publicacion']).border = self.border
            ws.cell(row=row_idx, column=17, value=video['keyword']).border = self.border
            ws.cell(row=row_idx, column=18, value=str(video['datos_crudos'])[:50]).border = self.border
            ws.cell(row=row_idx, column=19, value=video['fecha_insercion']).border = self.border
        
        # Ajustar ancho
        for col in range(1, 20):
            ws.column_dimensions[get_column_letter(col)].width = 12
        
        ws.freeze_panes = 'A4'
    
    def crear_hoja_estadisticas(self):
        """Hoja: Estadísticas"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        ws = self.wb.create_sheet("Estadísticas", 2)
        
        # Título
        ws.merge_cells('A1:D1')
        ws['A1'] = 'ESTADÍSTICAS TIKTOK'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Estadísticas
        cursor.execute("SELECT COUNT(*) as total FROM raw_usuarios_tiktok")
        total_usuarios = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM raw_videos_tiktok")
        total_videos = cursor.fetchone()['total']
        
        cursor.execute("SELECT SUM(cantidad_seguidores) as total FROM raw_usuarios_tiktok")
        total_seguidores = cursor.fetchone()['total'] or 0
        
        cursor.execute("SELECT SUM(cantidad_vistas) as total FROM raw_videos_tiktok")
        total_vistas = cursor.fetchone()['total'] or 0
        
        cursor.execute("SELECT SUM(cantidad_likes) as total FROM raw_videos_tiktok")
        total_likes = cursor.fetchone()['total'] or 0
        
        conn.close()
        
        stats = [
            ('Total Usuarios', total_usuarios),
            ('Total Videos', total_videos),
            ('Total Seguidores', total_seguidores),
            ('Total Vistas Videos', total_vistas),
            ('Total Likes Videos', total_likes),
        ]
        
        for row_idx, (label, valor) in enumerate(stats, 3):
            ws.cell(row=row_idx, column=1, value=label).font = Font(bold=True)
            ws.cell(row=row_idx, column=1).border = self.border
            ws.cell(row=row_idx, column=2, value=valor).border = self.border
            ws.cell(row=row_idx, column=2).font = Font(size=12, color="1F4E78")
        
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 20
    
    def ejecutar(self):
        print("Generando reporte TikTok...")
        self.crear_hoja_usuarios()
        self.crear_hoja_videos()
        self.crear_hoja_estadisticas()
        
        output_path = "reporte_tiktok_profesional.xlsx"
        self.wb.save(output_path)
        print(f"✓ Reporte guardado: {output_path}")


def main():
    reporte = ReporteTikTok()
    reporte.ejecutar()


if __name__ == "__main__":
    main()
