#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REPORTE_TWITTER.PY
Genera reporte profesional: reporte_twitter_profesional.xlsx
Incluye: raw_usuarios_twitter + raw_tweets + métricas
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


class ReporteTwitter:
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.wb = openpyxl.Workbook()
        self.wb.remove(self.wb.active)
        
        # Estilos
        self.header_fill = PatternFill(start_color="1DA1F2", end_color="1DA1F2", fill_type="solid")
        self.header_font = Font(bold=True, color="FFFFFF", size=11)
        self.border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        self.titulo_fill = PatternFill(start_color="1DA1F2", end_color="1DA1F2", fill_type="solid")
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
        """Hoja: Usuarios Twitter"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM raw_usuarios_twitter ORDER BY cantidad_seguidores DESC")
        usuarios = cursor.fetchall()
        conn.close()
        
        ws = self.wb.create_sheet("Usuarios Twitter", 0)
        
        # Título
        ws.merge_cells('A1:M1')
        ws['A1'] = 'USUARIOS TWITTER'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Encabezados
        headers = [
            'ID Usuario', 'Nombre Usuario', 'Nombre Completo', 'Descripción',
            'Ubicación', 'Seguidores', 'Siguiendo', 'Tweets', 'Verificado',
            'Protegido', 'Fecha Creación Cuenta', 'Datos Crudos',
            'Fecha Actualización'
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
            ws.cell(row=row_idx, column=6, value=usuario['cantidad_seguidores']).border = self.border
            ws.cell(row=row_idx, column=7, value=usuario['cantidad_siguiendo']).border = self.border
            ws.cell(row=row_idx, column=8, value=usuario['cantidad_tweets']).border = self.border
            ws.cell(row=row_idx, column=9, value='Sí' if usuario['es_verificado'] else 'No').border = self.border
            ws.cell(row=row_idx, column=10, value='Sí' if usuario['es_protegido'] else 'No').border = self.border
            ws.cell(row=row_idx, column=11, value=usuario['fecha_creacion_cuenta']).border = self.border
            ws.cell(row=row_idx, column=12, value=str(usuario['datos_crudos'])[:50]).border = self.border
            ws.cell(row=row_idx, column=13, value=usuario['fecha_actualizacion']).border = self.border
        
        # Ajustar ancho
        ws.column_dimensions['A'].width = 12
        ws.column_dimensions['B'].width = 15
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 25
        ws.column_dimensions['E'].width = 12
        ws.column_dimensions['F'].width = 12
        ws.column_dimensions['G'].width = 12
        ws.column_dimensions['H'].width = 12
        ws.column_dimensions['I'].width = 10
        ws.column_dimensions['J'].width = 10
        ws.column_dimensions['K'].width = 15
        ws.column_dimensions['L'].width = 15
        ws.column_dimensions['M'].width = 18
        
        ws.freeze_panes = 'A4'
    
    def crear_hoja_tweets(self):
        """Hoja: Tweets"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM raw_tweets ORDER BY fecha_creacion DESC LIMIT 1000")
        tweets = cursor.fetchall()
        conn.close()
        
        ws = self.wb.create_sheet("Tweets", 1)
        
        # Título
        ws.merge_cells('A1:O1')
        ws['A1'] = 'TWEETS'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Encabezados
        headers = [
            'ID Tweet', 'Nombre Autor', 'Seguidores', 'Verificado', 'Ubicación',
            'Texto', 'URLs', 'Hashtags', 'Likes', 'Retweets', 'Replies',
            'Quotes', 'Bookmarks', 'Impresiones', 'Fecha Creación', 'Fecha Inserción'
        ]
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            cell.border = self.border
        
        ws.row_dimensions[3].height = 20
        
        # Datos
        for row_idx, tweet in enumerate(tweets, 4):
            ws.cell(row=row_idx, column=1, value=tweet['id_tweet']).border = self.border
            ws.cell(row=row_idx, column=2, value=tweet['nombre_autor']).border = self.border
            ws.cell(row=row_idx, column=3, value=tweet['cantidad_seguidores']).border = self.border
            ws.cell(row=row_idx, column=4, value='Sí' if tweet['es_verificado'] else 'No').border = self.border
            ws.cell(row=row_idx, column=5, value=tweet['ubicacion_autor']).border = self.border
            ws.cell(row=row_idx, column=6, value=tweet['texto_tweet']).border = self.border
            ws.cell(row=row_idx, column=7, value=tweet['urls']).border = self.border
            ws.cell(row=row_idx, column=8, value=tweet['hashtags']).border = self.border
            ws.cell(row=row_idx, column=9, value=tweet['cantidad_likes']).border = self.border
            ws.cell(row=row_idx, column=10, value=tweet['cantidad_retweets']).border = self.border
            ws.cell(row=row_idx, column=11, value=tweet['cantidad_replies']).border = self.border
            ws.cell(row=row_idx, column=12, value=tweet['cantidad_quotes']).border = self.border
            ws.cell(row=row_idx, column=13, value=tweet['cantidad_bookmarks']).border = self.border
            ws.cell(row=row_idx, column=14, value=tweet['impresiones']).border = self.border
            ws.cell(row=row_idx, column=15, value=tweet['fecha_creacion']).border = self.border
            ws.cell(row=row_idx, column=16, value=tweet['fecha_insercion']).border = self.border
        
        # Ajustar ancho
        for col in range(1, 17):
            ws.column_dimensions[get_column_letter(col)].width = 12
        
        ws.freeze_panes = 'A4'
    
    def crear_hoja_estadisticas(self):
        """Hoja: Estadísticas"""
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        ws = self.wb.create_sheet("Estadísticas", 2)
        
        # Título
        ws.merge_cells('A1:D1')
        ws['A1'] = 'ESTADÍSTICAS TWITTER'
        ws['A1'].font = self.titulo_font
        ws['A1'].fill = self.titulo_fill
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Estadísticas
        cursor.execute("SELECT COUNT(*) as total FROM raw_usuarios_twitter")
        total_usuarios = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM raw_tweets")
        total_tweets = cursor.fetchone()['total']
        
        cursor.execute("SELECT SUM(cantidad_seguidores) as total FROM raw_usuarios_twitter")
        total_seguidores = cursor.fetchone()['total'] or 0
        
        cursor.execute("SELECT SUM(cantidad_likes) as total FROM raw_tweets")
        total_likes = cursor.fetchone()['total'] or 0
        
        cursor.execute("SELECT SUM(cantidad_retweets) as total FROM raw_tweets")
        total_retweets = cursor.fetchone()['total'] or 0
        
        conn.close()
        
        stats = [
            ('Total Usuarios', total_usuarios),
            ('Total Tweets', total_tweets),
            ('Total Seguidores', total_seguidores),
            ('Total Likes', total_likes),
            ('Total Retweets', total_retweets),
        ]
        
        for row_idx, (label, valor) in enumerate(stats, 3):
            ws.cell(row=row_idx, column=1, value=label).font = Font(bold=True)
            ws.cell(row=row_idx, column=1).border = self.border
            ws.cell(row=row_idx, column=2, value=valor).border = self.border
            ws.cell(row=row_idx, column=2).font = Font(size=12, color="1DA1F2")
        
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 20
    
    def ejecutar(self):
        print("Generando reporte Twitter...")
        self.crear_hoja_usuarios()
        self.crear_hoja_tweets()
        self.crear_hoja_estadisticas()
        
        output_path = "reporte_twitter_profesional.xlsx"
        self.wb.save(output_path)
        print(f"✓ Reporte guardado: {output_path}")


def main():
    reporte = ReporteTwitter()
    reporte.ejecutar()


if __name__ == "__main__":
    main()
