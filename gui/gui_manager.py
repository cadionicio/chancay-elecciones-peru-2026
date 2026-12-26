#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GUI_MANAGER.PY - Gestor de Interfaz Gráfica FIMI
=================================================
Simple. Solo muestra los prints del script en la consola.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
from datetime import datetime
import pandas as pd
import os
import threading
import subprocess
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# COLORES
COLOR_HEADER = "#1a1a2e"
COLOR_PRIMARY = "#16213e"
COLOR_SECONDARY = "#0f3460"
COLOR_ACCENT = "#e94560"
COLOR_SUCCESS = "#2ecc71"
COLOR_WARNING = "#f39c12"
COLOR_DANGER = "#e74c3c"
COLOR_TEXT = "#ecf0f1"
COLOR_BG = "#0d1117"
COLOR_CONSOLE = "#0a0e27"

FONT_TITLE = ("Segoe UI", 18, "bold")
FONT_HEADER = ("Segoe UI", 14, "bold")
FONT_NORMAL = ("Segoe UI", 11)
FONT_SMALL = ("Segoe UI", 9)
FONT_CONSOLE = ("Courier New", 9)


class GUIManager(tk.Tk):
    """Gestor principal"""
    
    def __init__(self):
        super().__init__()
        
        self.title("📊 FIMI Analysis Suite")
        self.geometry("1400x900")
        self.configure(bg=COLOR_BG)
        
        # Centro en pantalla
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f'{width}x{height}+{x}+{y}')
        
        # BD
        self.db_path = project_root / "database" / "monitoreo.db"
        self.scripts_path = project_root / "scripts"
        self.conn = None
        self.conectar_bd()
        
        # Modo extracción
        self.modo_extraccion = tk.StringVar(value="historico")
        
        self.crear_menu()
        self.crear_marco_principal()
        
        print("✅ Aplicación iniciada")
    
    def conectar_bd(self):
        try:
            self.conn = sqlite3.connect(str(self.db_path))
            self.conn.row_factory = sqlite3.Row
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo conectar a BD:\n{e}")
    
    def crear_menu(self):
        menubar = tk.Menu(self, bg=COLOR_PRIMARY, fg=COLOR_TEXT)
        self.config(menu=menubar)
        
        archivo_menu = tk.Menu(menubar, bg=COLOR_PRIMARY, fg=COLOR_TEXT)
        menubar.add_cascade(label="📁 Archivo", menu=archivo_menu)
        archivo_menu.add_command(label="Salir", command=self.quit)
    
    def crear_marco_principal(self):
        # Header
        frame_header = tk.Frame(self, bg=COLOR_HEADER, height=80)
        frame_header.pack(fill=tk.X, padx=0, pady=0)
        
        titulo = tk.Label(
            frame_header,
            text="🔍 FIMI Analysis Suite",
            font=FONT_TITLE,
            bg=COLOR_HEADER,
            fg=COLOR_ACCENT
        )
        titulo.pack(side=tk.LEFT, padx=20, pady=10)
        
        # Contenido
        frame_content = tk.Frame(self, bg=COLOR_BG)
        frame_content.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TNotebook', background=COLOR_BG, borderwidth=0)
        style.configure('TNotebook.Tab', padding=[20, 10], font=FONT_NORMAL)
        style.map('TNotebook.Tab', background=[('selected', COLOR_PRIMARY)])
        
        notebook = ttk.Notebook(frame_content)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        # Pestañas
        self.tab_extraccion = tk.Frame(notebook, bg=COLOR_PRIMARY)
        self.tab_transformacion = tk.Frame(notebook, bg=COLOR_PRIMARY)
        self.tab_descargar = tk.Frame(notebook, bg=COLOR_PRIMARY)
        
        notebook.add(self.tab_extraccion, text="📥 Módulo Extracción")
        notebook.add(self.tab_transformacion, text="⚙️  Módulo Transformación")
        notebook.add(self.tab_descargar, text="⬇️  Módulo Descargar")
        
        self.crear_tab_extraccion()
        self.crear_tab_transformacion()
        self.crear_tab_descargar()
    
    # ========== PESTAÑA 1: EXTRACCIÓN ==========
    
    def crear_tab_extraccion(self):
        # Frame superior
        frame_superior = tk.Frame(self.tab_extraccion, bg=COLOR_PRIMARY)
        frame_superior.pack(fill=tk.X, padx=20, pady=15)
        
        tk.Label(
            frame_superior,
            text="🔍 Búsqueda de Datos",
            font=FONT_HEADER,
            bg=COLOR_PRIMARY,
            fg=COLOR_ACCENT
        ).pack(anchor=tk.W, pady=5)
        
        # Selector modo
        frame_selector = tk.Frame(frame_superior, bg=COLOR_PRIMARY)
        frame_selector.pack(anchor=tk.W, pady=5)
        
        tk.Label(frame_selector, text="Modo:", font=FONT_NORMAL, bg=COLOR_PRIMARY, fg=COLOR_TEXT).pack(side=tk.LEFT, padx=5)
        tk.Radiobutton(frame_selector, text="📅 Histórico", variable=self.modo_extraccion, value="historico", bg=COLOR_PRIMARY, fg=COLOR_TEXT, selectcolor=COLOR_SECONDARY, font=FONT_NORMAL).pack(side=tk.LEFT, padx=5)
        tk.Radiobutton(frame_selector, text="🔄 Diario", variable=self.modo_extraccion, value="diario", bg=COLOR_PRIMARY, fg=COLOR_TEXT, selectcolor=COLOR_SECONDARY, font=FONT_NORMAL).pack(side=tk.LEFT, padx=5)
        
        # Botones
        frame_botones = tk.Frame(frame_superior, bg=COLOR_PRIMARY)
        frame_botones.pack(anchor=tk.W, pady=10)
        
        tk.Button(frame_botones, text="📰 Noticias", font=FONT_NORMAL, bg=COLOR_ACCENT, fg="white", padx=15, pady=10, relief=tk.FLAT, cursor="hand2", command=self.buscar_noticias).pack(side=tk.LEFT, padx=5)
        tk.Button(frame_botones, text="🎥 YouTube", font=FONT_NORMAL, bg=COLOR_SECONDARY, fg=COLOR_ACCENT, padx=15, pady=10, relief=tk.FLAT, cursor="hand2", command=self.buscar_youtube).pack(side=tk.LEFT, padx=5)
        tk.Button(frame_botones, text="𝕏 Twitter", font=FONT_NORMAL, bg=COLOR_WARNING, fg="white", padx=15, pady=10, relief=tk.FLAT, cursor="hand2", command=self.buscar_twitter).pack(side=tk.LEFT, padx=5)
        
        # Consola
        tk.Label(self.tab_extraccion, text="📟 Consola", font=FONT_NORMAL, bg=COLOR_PRIMARY, fg=COLOR_TEXT).pack(anchor=tk.W, padx=20, pady=(10, 5))
        
        self.console_ext = tk.Text(self.tab_extraccion, height=20, bg=COLOR_CONSOLE, fg="#00ff00", font=FONT_CONSOLE, state=tk.DISABLED, relief=tk.SUNKEN, borderwidth=1)
        self.console_ext.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))
    
    # ========== PESTAÑA 2: TRANSFORMACIÓN ==========
    
    def crear_tab_transformacion(self):
        frame_superior = tk.Frame(self.tab_transformacion, bg=COLOR_PRIMARY)
        frame_superior.pack(fill=tk.X, padx=20, pady=15)
        
        tk.Label(frame_superior, text="⚙️  Transformación", font=FONT_HEADER, bg=COLOR_PRIMARY, fg=COLOR_ACCENT).pack(anchor=tk.W, pady=5)
        tk.Button(frame_superior, text="▶️  INICIAR", font=FONT_HEADER, bg=COLOR_SUCCESS, fg="white", padx=30, pady=15, relief=tk.FLAT, cursor="hand2", command=self.iniciar_transformacion).pack(anchor=tk.W, pady=10)
        
        # Progreso
        frame_progress = tk.Frame(frame_superior, bg=COLOR_PRIMARY)
        frame_progress.pack(fill=tk.X, pady=5)
        tk.Label(frame_progress, text="Progreso:", font=FONT_SMALL, bg=COLOR_PRIMARY, fg=COLOR_TEXT).pack(side=tk.LEFT, padx=5)
        self.progress_trans = ttk.Progressbar(frame_progress, mode='determinate', length=300)
        self.progress_trans.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        # Consola
        tk.Label(self.tab_transformacion, text="📟 Consola", font=FONT_NORMAL, bg=COLOR_PRIMARY, fg=COLOR_TEXT).pack(anchor=tk.W, padx=20, pady=(10, 5))
        
        self.console_trans = tk.Text(self.tab_transformacion, height=20, bg=COLOR_CONSOLE, fg="#00ff00", font=FONT_CONSOLE, state=tk.DISABLED, relief=tk.SUNKEN, borderwidth=1)
        self.console_trans.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))
    
    # ========== PESTAÑA 3: DESCARGAR ==========
    
    def crear_tab_descargar(self):
        frame_superior = tk.Frame(self.tab_descargar, bg=COLOR_PRIMARY)
        frame_superior.pack(fill=tk.X, padx=20, pady=15)
        
        tk.Label(frame_superior, text="⬇️  Descargar Reportes", font=FONT_HEADER, bg=COLOR_PRIMARY, fg=COLOR_ACCENT).pack(anchor=tk.W, pady=5)
        
        frame_botones = tk.Frame(frame_superior, bg=COLOR_PRIMARY)
        frame_botones.pack(anchor=tk.W, pady=10)
        
        tk.Button(frame_botones, text="📰 Noticias", font=FONT_NORMAL, bg=COLOR_ACCENT, fg="white", padx=15, pady=10, relief=tk.FLAT, cursor="hand2", command=self.descargar_noticias).pack(side=tk.LEFT, padx=5)
        tk.Button(frame_botones, text="🎥 YouTube", font=FONT_NORMAL, bg=COLOR_SECONDARY, fg=COLOR_ACCENT, padx=15, pady=10, relief=tk.FLAT, cursor="hand2", command=self.descargar_youtube).pack(side=tk.LEFT, padx=5)
        tk.Button(frame_botones, text="𝕏 Twitter", font=FONT_NORMAL, bg=COLOR_WARNING, fg="white", padx=15, pady=10, relief=tk.FLAT, cursor="hand2", command=self.descargar_twitter).pack(side=tk.LEFT, padx=5)
        
        # Consola
        tk.Label(self.tab_descargar, text="📟 Consola", font=FONT_NORMAL, bg=COLOR_PRIMARY, fg=COLOR_TEXT).pack(anchor=tk.W, padx=20, pady=(10, 5))
        
        self.console_des = tk.Text(self.tab_descargar, height=20, bg=COLOR_CONSOLE, fg="#00ff00", font=FONT_CONSOLE, state=tk.DISABLED, relief=tk.SUNKEN, borderwidth=1)
        self.console_des.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))
    
    # ========== MÉTODOS: UTILIDADES ==========
    
    def agregar_consola(self, console, mensaje):
        console.config(state=tk.NORMAL)
        console.insert(tk.END, mensaje)
        console.see(tk.END)
        console.config(state=tk.DISABLED)
        self.update()
    
    # ========== EXTRACCIÓN ==========
    
    def buscar_noticias(self):
        modo = self.modo_extraccion.get()
        thread = threading.Thread(target=self._ejecutar_script, args=("ext_noticias.py", modo, self.console_ext), daemon=True)
        thread.start()
    
    def buscar_youtube(self):
        modo = self.modo_extraccion.get()
        thread = threading.Thread(target=self._ejecutar_script, args=("ext_youtube.py", modo, self.console_ext), daemon=True)
        thread.start()
    
    def buscar_twitter(self):
        modo = self.modo_extraccion.get()
        thread = threading.Thread(target=self._ejecutar_script, args=("ext_twitter.py", modo, self.console_ext), daemon=True)
        thread.start()
    
    def _ejecutar_script(self, script, modo, console):
        """Ejecuta script y muestra output"""
        self.agregar_consola(console, f"$ python scripts/ext/{script} --mode {modo}\n")
        
        try:
            script_path = self.scripts_path / "ext" / script
            process = subprocess.Popen(
                [sys.executable, str(script_path), "--mode", modo],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            
            for line in process.stdout:
                self.agregar_consola(console, line)
            
            process.wait(timeout=300)
        except Exception as e:
            self.agregar_consola(console, f"Error: {e}\n")
    
    # ========== TRANSFORMACIÓN ==========
    
    def iniciar_transformacion(self):
        thread = threading.Thread(target=self._ejecutar_transformacion, daemon=True)
        thread.start()
    
    def _ejecutar_transformacion(self):
        """Ejecuta secuencia de transformación"""
        self.agregar_consola(self.console_trans, "$ Iniciando transformación...\n\n")
        self.progress_trans['value'] = 0
        
        try:
            pasos = [
                ("etl", "transformador.py"),
                ("mod", "mod_sentimiento.py"),
                ("mod", "mod_red.py"),
                ("mod", "mod_coordinacion.py"),
                ("mod", "mod_narrativas_fimi.py")
            ]
            
            for idx, (carpeta, script) in enumerate(pasos):
                self.agregar_consola(self.console_trans, f"$ python scripts/{carpeta}/{script}\n")
                
                script_path = self.scripts_path / carpeta / script
                process = subprocess.Popen(
                    [sys.executable, str(script_path)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1
                )
                
                for line in process.stdout:
                    self.agregar_consola(self.console_trans, line)
                
                process.wait(timeout=600)
                self.agregar_consola(self.console_trans, "\n")
                self.progress_trans['value'] = ((idx + 1) / len(pasos)) * 100
            
            self.progress_trans['value'] = 100
            messagebox.showinfo("Éxito", "✅ Transformación completada")
        except Exception as e:
            self.agregar_consola(self.console_trans, f"Error: {e}\n")
            messagebox.showerror("Error", str(e))
    
    # ========== DESCARGAR ==========
    
    def descargar_noticias(self):
        thread = threading.Thread(target=self._descargar_excel, args=("Noticias", "SELECT * FROM raw_articulos_noticias", "reporte_noticias.xlsx"), daemon=True)
        thread.start()
    
    def descargar_youtube(self):
        thread = threading.Thread(target=self._descargar_excel, args=("YouTube", "SELECT * FROM raw_videos_youtube", "reporte_youtube.xlsx"), daemon=True)
        thread.start()
    
    def descargar_twitter(self):
        thread = threading.Thread(target=self._descargar_excel, args=("Twitter", "SELECT * FROM raw_tweets", "reporte_twitter.xlsx"), daemon=True)
        thread.start()
    
    def _descargar_excel(self, tipo, query, nombre_archivo):
        """Descarga a Excel"""
        self.agregar_consola(self.console_des, f"Descargando {tipo}...\n")
        
        try:
            carpeta = filedialog.askdirectory(title=f"Seleccionar carpeta para guardar {tipo}")
            if not carpeta:
                return
            
            self.agregar_consola(self.console_des, f"Carpeta: {carpeta}\n")
            self.agregar_consola(self.console_des, f"Query: {query}\n")
            
            df = pd.read_sql_query(query, self.conn)
            self.agregar_consola(self.console_des, f"Registros: {len(df)}\n")
            self.agregar_consola(self.console_des, f"Columnas: {len(df.columns)}\n")
            
            ruta_archivo = os.path.join(carpeta, nombre_archivo)
            self.agregar_consola(self.console_des, f"Guardando: {nombre_archivo}\n")
            
            with pd.ExcelWriter(ruta_archivo, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='Datos', index=False)
                
                worksheet = writer.sheets['Datos']
                for idx, col in enumerate(df.columns, 1):
                    worksheet.column_dimensions[chr(64 + idx)].width = 20
                
                stats = pd.DataFrame({
                    'Métrica': ['Total Registros', 'Campos', 'Fecha'],
                    'Valor': [len(df), len(df.columns), datetime.now().strftime('%Y-%m-%d %H:%M:%S')]
                })
                stats.to_excel(writer, sheet_name='Estadísticas', index=False)
            
            self.agregar_consola(self.console_des, f"✅ Guardado: {ruta_archivo}\n")
            messagebox.showinfo("Éxito", f"Archivo guardado:\n{ruta_archivo}")
        except Exception as e:
            self.agregar_consola(self.console_des, f"Error: {e}\n")
            messagebox.showerror("Error", str(e))


def main():
    app = GUIManager()
    app.mainloop()


if __name__ == "__main__":
    main()
