#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXT_YOUTUBE.PY - Extractor de YouTube
Hereda de: BaseExtractor
Propósito: Extraer videos y guardar SOLO en BD (sin CSV)
Ejecución: Manual o desde gui_manager.py / GitHub Actions
"""
import sys, os, json, requests, sqlite3, time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from scripts.ext.base_extractor import BaseExtractor
from scripts.utils.claves import aplicar_claves

class YouTubeExtractor(BaseExtractor):
    """Extractor de YouTube - Hereda de BaseExtractor"""
    
    def __init__(self, config_path='config/settings.json', db_path='database/monitoreo.db'):
        """Inicializa con config de settings.json"""
        super().__init__(db_path=db_path, logger_name="Extractor_YouTube")
        
        # Cargar configuración
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = aplicar_claves(json.load(f))
        
        # API credentials
        self.api_key = self.config.get('youtube_api', {}).get('api_key')
        if not self.api_key:
            raise ValueError("YOUTUBE_API_KEY no encontrada en .env")
        
        self.api_url = "https://www.googleapis.com/youtube/v3/search"
        
        # Búsquedas desde config
        config_yt = self.config.get('configuracion', {}).get('youtube', {})
        self.busquedas = config_yt.get('busquedas_primarias', [])
        
        self.logger.info(f"API: YouTube Data API v3")
        self.logger.info(f"Búsquedas: {len(self.busquedas)}")
    
    def extract(self):
        """Extrae videos según modo"""
        print("\n[Extrayendo videos desde YouTube...]")
        
        all_videos = []
        cantidad = 20 if self.modo == "historico" else 5
        
        for termino in self.busquedas:
            self.logger.info(f"Buscando: '{termino}' ({cantidad} máx)")
            
            videos = self._search_videos(termino, cantidad)
            all_videos.extend(videos)
            
            time.sleep(1)
        
        self.logger.info(f"Total videos extraídos: {len(all_videos)}")
        return all_videos
    
    def _search_videos(self, keyword, max_results):
        """Busca videos en YouTube API"""
        try:
            params = {
                'q': keyword,
                'part': 'snippet',
                'type': 'video',
                'maxResults': max_results,
                'key': self.api_key,
                'order': 'relevance',
                'relevanceLanguage': 'es',
                'regionCode': 'PE'
            }
            
            response = requests.get(self.api_url, params=params, timeout=15)
            
            videos = []
            
            if response.status_code == 200:
                data = response.json()
                items = data.get('items', [])
                
                for item in items:
                    snippet = item.get('snippet', {})
                    videos.append({
                        'id_video': item['id'].get('videoId', ''),
                        'canal': snippet.get('channelTitle', ''),
                        'titulo': snippet.get('title', ''),
                        'descripcion': snippet.get('description', ''),
                        'fecha': snippet.get('publishedAt', ''),
                        'id_canal': snippet.get('channelId', ''),
                        'thumbnail': snippet.get('thumbnails', {}).get('default', {}).get('url', ''),
                        'keyword': keyword,
                        'raw_data': json.dumps(item)
                    })
                
                self.logger.info(f"  ✓ {len(videos)} videos obtenidos")
                return videos
            
            elif response.status_code == 401:
                msg = "ERROR 401 - API Key INVÁLIDA"
                self.logger.error(msg)
                self.stats['errores_api'].append(msg)
            elif response.status_code == 403:
                msg = "ERROR 403 - FORBIDDEN (YouTube API no habilitada)"
                self.logger.error(msg)
                self.stats['errores_api'].append(msg)
            else:
                msg = f"ERROR {response.status_code}"
                self.logger.error(msg)
                self.stats['errores_api'].append(msg)
            
            return []
        
        except Exception as e:
            msg = f"ERROR - {str(e)[:80]}"
            self.logger.error(msg)
            self.stats['errores_api'].append(msg)
            return []
    
    def save_to_db(self, videos):
        """Guarda videos en BD"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            canales_guardados = set()
            
            for video in videos:
                try:
                    # Guardar canal (una sola vez)
                    if video['id_canal'] not in canales_guardados:
                        cursor.execute("""
                            INSERT OR IGNORE INTO raw_canales_youtube
                            (id_canal, nombre_canal, descripcion_canal, url_canal,
                             cantidad_suscriptores, cantidad_vistas_total, cantidad_videos,
                             foto_perfil, fecha_creacion, datos_crudos, fecha_insercion)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            video['id_canal'],
                            video['canal'],
                            '',
                            f"https://www.youtube.com/channel/{video['id_canal']}",
                            0, 0, 0, video['thumbnail'],
                            None,
                            json.dumps({'canal': video['canal']}),
                            datetime.now().isoformat()
                        ))
                        canales_guardados.add(video['id_canal'])
                        self.stats['registros_guardados'] += 1
                    
                    # Guardar video
                    cursor.execute("""
                        INSERT OR IGNORE INTO raw_videos_youtube
                        (id_video, nombre_canal, titulo_video, descripcion_video,
                         duracion_segundos, cantidad_vistas, cantidad_likes, cantidad_comentarios,
                         url_video, fecha_publicacion, datos_crudos, fecha_insercion)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        video['id_video'],
                        video['canal'],
                        video['titulo'],
                        video['descripcion'],
                        0, 0, 0, 0,  # Limitación API v3
                        f"https://www.youtube.com/watch?v={video['id_video']}",
                        video['fecha'],
                        video['raw_data'],
                        datetime.now().isoformat()
                    ))
                    self.stats['registros_guardados'] += 1
                
                except sqlite3.IntegrityError:
                    self.stats['duplicados'] += 1
            
            conn.commit()
            conn.close()
        
        except Exception as e:
            self.logger.error(f"Error guardando en BD: {e}")
            self.stats['errores'] += 1

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Extractor YouTube")
    parser.add_argument('--mode', choices=['historico', 'diario'], default='historico')
    args = parser.parse_args()
    
    try:
        extractor = YouTubeExtractor()
        resultado = extractor.run(modo=args.mode)
        sys.exit(0 if resultado.get('exito') else 1)
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
