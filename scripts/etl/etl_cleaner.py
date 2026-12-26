#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ETL_LIMPIADOR_ADAPTATIVO.PY - VERSIÓN ADAPTATIVA AL ESQUEMA REAL
Solo actualiza las columnas que EXISTEN en cada tabla
"""
import sys, os, sqlite3, json, re
from datetime import datetime, timedelta
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

class ETLLimpiadorAdaptativo:
    """Limpieza adaptativa - respeta esquema real de cada tabla"""
    
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.stats = {
            'registros_procesados': 0,
            'registros_limpios': 0,
            'errores': 0
        }
        self.columnas_tabla = {}  # Cache de columnas por tabla
    
    def conectar_bd(self):
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except Exception as e:
            print(f"✗ Error conectando BD: {e}")
            sys.exit(1)
    
    def obtener_columnas(self, conn, tabla):
        """Obtiene columnas de una tabla - CACHE"""
        if tabla in self.columnas_tabla:
            return self.columnas_tabla[tabla]
        
        cursor = conn.cursor()
        columnas = [fila[1] for fila in cursor.execute(f"PRAGMA table_info({tabla})").fetchall()]
        self.columnas_tabla[tabla] = columnas
        return columnas
    
    def _asegurar_bandera_limpio(self, conn, tabla):
        """Agrega la columna 'limpio' si no existe"""
        cursor = conn.cursor()
        columnas = self.obtener_columnas(conn, tabla)
        
        if 'limpio' not in columnas:
            try:
                cursor.execute(f"ALTER TABLE {tabla} ADD COLUMN limpio INTEGER DEFAULT 0")
                conn.commit()
                columnas.append('limpio')
                self.columnas_tabla[tabla] = columnas
                print(f"  ✓ Columna 'limpio' añadida a {tabla}")
                return True
            except Exception as e:
                print(f"  ⚠️  {tabla}: {e}")
                return False
        else:
            print(f"  ✓ Columna 'limpio' existe en {tabla}")
            return True
    
    def normalizar_texto(self, texto):
        if not texto:
            return ""
        texto = texto.lower()
        texto = ''.join(c for c in unicodedata.normalize('NFD', texto)
                       if unicodedata.category(c) != 'Mn')
        texto = re.sub(r'[^a-z0-9\s]', '', texto)
        texto = ' '.join(texto.split())
        return texto
    
    def extraer_hashtags(self, texto):
        if not texto:
            return []
        hashtags = re.findall(r'#(\w+)', texto)
        return list(set(hashtags))
    
    def resetear_tablas(self):
        print("\n[RESET] Vaciando tablas DIM/FACT/ANA...")
        conn = self.conectar_bd()
        cursor = conn.cursor()
        
        tablas_vaciar = [
            'ana_sentimiento', 'ana_nodos_red', 'ana_aristas_red', 
            'ana_eventos_coordinacion', 'ana_metricas_fimi', 'ana_narrativas_fimi',
            'fact_retuiteadores', 'fact_actor_narrativa', 'fact_interacciones',
            'dim_actores', 'dim_tiempos', 'dim_narrativas'
        ]
        
        registros_eliminados = 0
        for tabla in tablas_vaciar:
            try:
                cursor.execute(f"DELETE FROM {tabla}")
                registros_eliminados += cursor.rowcount
            except:
                pass
        
        conn.commit()
        
        print("  ✓ Re-llenando dim_tiempos...")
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
            
            try:
                cursor.execute("""
                INSERT OR IGNORE INTO dim_tiempos 
                (fecha, año, mes, semana, dia_semana, es_fin_semana, nombre_mes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (fecha_actual.date(), año, mes, semana, dia_semana, es_fin_semana, nombre_mes))
            except:
                pass
            
            fecha_actual += timedelta(days=1)
        
        print("  ✓ Re-llenando dim_narrativas...")
        narrativas = [
            ("Chancay", json.dumps(["Chancay", "megapuerto", "COSCO", "puerto"]), "China", "Narrativa sobre Chancay"),
            ("Soberanía", json.dumps(["soberanía", "injerencia", "extranjero", "independencia"]), "USA", "Narrativa sobre soberanía"),
            ("Inversión", json.dumps(["inversión", "desarrollo", "cooperación", "económico"]), "China", "Narrativa sobre inversión"),
            ("Seguridad", json.dumps(["seguridad", "estratégico", "defensa", "militar"]), "USA", "Narrativa sobre seguridad"),
            ("Transparencia", json.dumps(["transparencia", "corrupción", "gobiernos", "acuerdos"]), "Neutral", "Narrativa sobre transparencia")
        ]
        
        for narrativa in narrativas:
            try:
                cursor.execute("""
                INSERT OR IGNORE INTO dim_narrativas 
                (nombre_narrativa, palabras_clave, actor_asociado, descripcion)
                VALUES (?, ?, ?, ?)
                """, narrativa)
            except:
                pass
        
        conn.commit()
        conn.close()
        print(f"  ✓ Tablas vaciadas")
    
    def limpiar_tabla_generica(self, tabla, pk_name, columnas_a_normalizar):
        """Limpia cualquier tabla de forma adaptativa"""
        print(f"\n[LIMPIANDO] {tabla}...")
        
        conn = self.conectar_bd()
        self._asegurar_bandera_limpio(conn, tabla)
        cursor = conn.cursor()
        
        try:
            cursor.execute(f"SELECT * FROM {tabla} WHERE limpio = 0 LIMIT 1000")
            registros = cursor.fetchall()
            
            if len(registros) == 0:
                print(f"  → 0 registros pendientes")
                conn.close()
                return
            
            print(f"  → {len(registros)} registros pendientes de limpiar")
            
            columnas_existentes = self.obtener_columnas(conn, tabla)
            registros_limpios = 0
            
            for registro in registros:
                try:
                    registro_dict = dict(registro)
                    pk_value = registro_dict[pk_name]
                    
                    # Preparar UPDATE dinámico
                    actualizaciones = []
                    params = []
                    
                    # Solo normalizar columnas que EXISTEN
                    for col in columnas_a_normalizar:
                        if col in columnas_existentes and col in registro_dict:
                            texto_limpio = self.normalizar_texto(registro_dict.get(col, ''))
                            actualizaciones.append(f"{col} = ?")
                            params.append(texto_limpio)
                    
                    # Agregar marcas
                    if 'hashtags' in columnas_existentes and 'descripcion_video' in columnas_existentes and tabla == 'raw_videos_youtube':
                        hashtags = self.extraer_hashtags(registro_dict.get('descripcion_video', ''))
                        actualizaciones.append("hashtags = ?")
                        params.append(json.dumps(hashtags))
                    
                    # Marcar limpio
                    actualizaciones.append("limpio = 1")
                    params.append(pk_value)
                    
                    # Ejecutar UPDATE solo si hay actualizaciones
                    if actualizaciones:
                        sql = f"UPDATE {tabla} SET {', '.join(actualizaciones[:-1])}, limpio = 1 WHERE {pk_name} = ?"
                        cursor.execute(sql, params)
                        registros_limpios += 1
                        self.stats['registros_procesados'] += 1
                
                except Exception as e:
                    print(f"  ✗ {tabla} {registro_dict.get(pk_name, '?')}: {str(e)[:60]}")
                    self.stats['errores'] += 1
            
            conn.commit()
            self.stats['registros_limpios'] += registros_limpios
            print(f"  ✓ {registros_limpios} registros limpios")
            conn.close()
        
        except Exception as e:
            print(f"  ✗ Error: {e}")
            self.stats['errores'] += 1
    
    def ejecutar(self):
        """Ejecuta limpieza adaptativa"""
        print("\n" + "="*70)
        print("[ETL LIMPIADOR ADAPTATIVO] Fase 2 - Limpieza adaptativa al esquema")
        print("="*70)
        
        self.resetear_tablas()
        
        # Limpiar cada tabla con su esquema específico
        self.limpiar_tabla_generica('raw_tweets', 'id', ['texto_tweet'])
        self.limpiar_tabla_generica('raw_usuarios_twitter', 'id_usuario', ['nombre_usuario', 'descripcion'])
        self.limpiar_tabla_generica('raw_videos_youtube', 'id_video', ['descripcion_video', 'titulo_video'])
        self.limpiar_tabla_generica('raw_canales_youtube', 'id_canal', ['nombre_canal', 'descripcion_canal'])
        self.limpiar_tabla_generica('raw_articulos_noticias', 'id', ['titulo_noticia', 'contenido_articulo'])
        self.limpiar_tabla_generica('raw_usuarios_tiktok', 'id_usuario', ['nombre_usuario', 'nombre_completo'])
        self.limpiar_tabla_generica('raw_videos_tiktok', 'id_video', ['descripcion_video'])
        
        print("\n" + "="*70)
        print("[RESUMEN]")
        print(f"  ✓ Registros procesados: {self.stats['registros_procesados']}")
        print(f"  ✓ Registros limpios: {self.stats['registros_limpios']}")
        print(f"  ✗ Errores: {self.stats['errores']}")
        print("="*70)

def main():
    limpiador = ETLLimpiadorAdaptativo()
    limpiador.ejecutar()

if __name__ == "__main__":
    main()