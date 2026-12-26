#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REPORTE_NOTICIAS.PY
Genera reporte profesional: reporte_noticias_profesional.xlsx
Incluye: raw_articulos_noticias + métricas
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


class ReporteNoticias:
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.wb = openpyxl.Workbook()
        self.wb.remove(self.wb.active)
        
        # Estilos
        self.header_fill = PatternFill(start_color="70AD47", end_color="70AD47", fill_type="solid")
        self.header_font = Font(bold=True, color="FFFFFF", size=11)
        self.border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        self.titulo_fill = PatternFill(start_color="92D050", end_color="92D050", fill_type="solid")
        self.titulo_font = Font(bold=True, color="FFFFFF", size=14)
    
    def conectar_bd(self):
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.Error as e:
            print(f"ERROR BD: {e}")
            sys.exit(1)
    
    def crear_hoja_articulos(self):
        """Hoja: Artículos Noticias"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM raw_articulos_noticias ORDER BY fecha_publicacion DESC")
        articulos = cursor.fetchall()
        conn.close()
        
        ws = self.wb.create_sheet("Artículos", 0)
        
        # Título
        ws.merge_cells('A1:L1')
        ws['A1'] = 'ARTÍCULOS DE NOTICIAS'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Encabezados
        headers = [
            'ID Artículo', 'Título Noticia', 'Contenido', 'URL Noticia',
            'Medio Origen', 'Autor', 'Descripción', 'URL Imagen',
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
        for row_idx, articulo in enumerate(articulos, 4):
            ws.cell(row=row_idx, column=1, value=articulo['id_articulo']).border = self.border
            ws.cell(row=row_idx, column=2, value=articulo['titulo_noticia']).border = self.border
            ws.cell(row=row_idx, column=3, value=articulo['contenido_articulo']).border = self.border
            ws.cell(row=row_idx, column=4, value=articulo['url_noticia']).border = self.border
            ws.cell(row=row_idx, column=5, value=articulo['medio_origen']).border = self.border
            ws.cell(row=row_idx, column=6, value=articulo['autor_noticia']).border = self.border
            ws.cell(row=row_idx, column=7, value=articulo['descripcion_articulo']).border = self.border
            ws.cell(row=row_idx, column=8, value=articulo['url_imagen']).border = self.border
            ws.cell(row=row_idx, column=9, value=articulo['fecha_publicacion']).border = self.border
            ws.cell(row=row_idx, column=10, value=str(articulo['datos_crudos'])[:50]).border = self.border
            ws.cell(row=row_idx, column=11, value=articulo['fecha_insercion']).border = self.border
        
        # Ajustar ancho
        ws.column_dimensions['A'].width = 12
        ws.column_dimensions['B'].width = 20
        ws.column_dimensions['C'].width = 30
        ws.column_dimensions['D'].width = 15
        ws.column_dimensions['E'].width = 15
        ws.column_dimensions['F'].width = 12
        ws.column_dimensions['G'].width = 20
        ws.column_dimensions['H'].width = 12
        ws.column_dimensions['I'].width = 15
        ws.column_dimensions['J'].width = 15
        ws.column_dimensions['K'].width = 18
        
        ws.freeze_panes = 'A4'
    
    def crear_hoja_medios(self):
        """Hoja: Análisis por Medio de Origen"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        # Agrupar por medio
        cursor.execute("""
            SELECT 
                medio_origen,
                COUNT(*) as total_articulos,
                MIN(fecha_publicacion) as fecha_primera,
                MAX(fecha_publicacion) as fecha_ultima
            FROM raw_articulos_noticias
            GROUP BY medio_origen
            ORDER BY total_articulos DESC
        """)
        
        medios = cursor.fetchall()
        conn.close()
        
        ws = self.wb.create_sheet("Análisis por Medio", 1)
        
        # Título
        ws.merge_cells('A1:E1')
        ws['A1'] = 'ANÁLISIS POR MEDIO DE ORIGEN'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Encabezados
        headers = ['Medio Origen', 'Total Artículos', 'Primera Publicación', 'Última Publicación']
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = self.border
        
        ws.row_dimensions[3].height = 20
        
        # Datos
        for row_idx, medio in enumerate(medios, 4):
            ws.cell(row=row_idx, column=1, value=medio['medio_origen']).border = self.border
            ws.cell(row=row_idx, column=2, value=medio['total_articulos']).border = self.border
            ws.cell(row=row_idx, column=3, value=medio['fecha_primera']).border = self.border
            ws.cell(row=row_idx, column=4, value=medio['fecha_ultima']).border = self.border
        
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 15
        ws.column_dimensions['C'].width = 20
        ws.column_dimensions['D'].width = 20
    
    def crear_hoja_estadisticas(self):
        """Hoja: Estadísticas"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        ws = self.wb.create_sheet("Estadísticas", 2)
        
        # Título
        ws.merge_cells('A1:D1')
        ws['A1'] = 'ESTADÍSTICAS DE NOTICIAS'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Estadísticas
        cursor.execute("SELECT COUNT(*) as total FROM raw_articulos_noticias")
        total_articulos = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(DISTINCT medio_origen) as total FROM raw_articulos_noticias")
        total_medios = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(DISTINCT autor_noticia) as total FROM raw_articulos_noticias")
        total_autores = cursor.fetchone()['total']
        
        cursor.execute("SELECT MIN(fecha_publicacion) as fecha FROM raw_articulos_noticias")
        fecha_primera = cursor.fetchone()['fecha']
        
        conn.close()
        
        stats = [
            ('Total Artículos', total_articulos),
            ('Total Medios Únicos', total_medios),
            ('Total Autores Únicos', total_autores),
            ('Fecha Primer Artículo', fecha_primera),
        ]
        
        for row_idx, (label, valor) in enumerate(stats, 3):
            ws.cell(row=row_idx, column=1, value=label).font = Font(bold=True)
            ws.cell(row=row_idx, column=1).border = self.border
            ws.cell(row=row_idx, column=2, value=str(valor)).border = self.border
            ws.cell(row=row_idx, column=2).font = Font(size=12, color="70AD47")
        
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 25
    
    def ejecutar(self):
        print("Generando reporte Noticias...")
        self.crear_hoja_articulos()
        self.crear_hoja_medios()
        self.crear_hoja_estadisticas()
        
        output_path = "reporte_noticias_profesional.xlsx"
        self.wb.save(output_path)
        print(f"✓ Reporte guardado: {output_path}")


def main():
    reporte = ReporteNoticias()
    reporte.ejecutar()


if __name__ == "__main__":
    main()
