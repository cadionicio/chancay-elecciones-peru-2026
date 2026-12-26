#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXT_TIKTOK.PY - Extractor de TikTok (MEJORADO)
===============================================
Hereda de: BaseExtractor
Propósito: Extraer videos de TikTok con rate limiting robusto
Ejecución: Manual o desde gui_manager.py

Instalación previa:
    pip install TikTokApi
    python -m playwright install chromium

Uso:
    python scripts/ext/ext_tiktok.py --mode historico
    python scripts/ext/ext_tiktok.py --mode diario

Mejoras:
    - Espera entre búsquedas (evita rate limit)
    - Sleep después de N búsquedas
    - Jitter aleatorio
    - Logging detallado
"""

import sys
import os
import json
import sqlite3
import time
import asyncio
import random
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from scripts.ext.base_extractor import BaseExtractor
from scripts.utils.claves import aplicar_claves

try:
    from TikTokApi import TikTokApi
except ImportError:
    print("ERROR: TikTokApi no está instalada")
    print("Instala con: pip install TikTokApi")
    print("Y Playwright: python -m playwright install chromium")
    sys.exit(1)


class TikTokExtractor(BaseExtractor):
    """Extractor de TikTok - Con rate limiting mejorado"""
    
    # Configuración de rate limiting
    WAIT_BETWEEN_SEARCHES = 5  # segundos entre búsquedas
    WAIT_AFTER_N_SEARCHES = 10  # después de N búsquedas
    WAIT_LONG = 60  # espera larga (segundos)
    JITTER = 2  # variación aleatoria (±segundos)
    
    def __init__(self, config_path='config/settings.json', db_path='database/monitoreo.db'):
        """Inicializa con config de settings.json"""
        super().__init__(db_path=db_path, logger_name="Extractor_TikTok")
        
        # Cargar configuración
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = aplicar_claves(json.load(f))
        
        # Búsquedas desde config
        config_tiktok = self.config.get('configuracion', {}).get('tiktok', {})
        if not config_tiktok.get('enabled'):
            raise ValueError("TikTok no está habilitado en settings.json")
        
        self.busquedas_primarias = config_tiktok.get('busquedas_primarias', [])
        self.busquedas_secundarias = config_tiktok.get('busquedas_secundarias', [])
        self.modo_tiktok = config_tiktok.get('modo', 'hashtag')
        
        # Stats de búsquedas
        self.total_searches = 0
        self.total_wait_time = 0
        
        self.logger.info(f"TikTok API: TikTokApi (open source)")
        self.logger.info(f"Modo: {self.modo_tiktok}")
        self.logger.info(f"Búsquedas primarias: {len(self.busquedas_primarias)}")
        self.logger.info(f"Búsquedas secundarias: {len(self.busquedas_secundarias)}")
        self.logger.info(f"Rate limiting: {self.WAIT_BETWEEN_SEARCHES}s entre búsquedas, {self.WAIT_LONG}s cada {self.WAIT_AFTER_N_SEARCHES}")
    
    def extract(self):
        """Extrae videos de TikTok según modo"""
        print("\n[Extrayendo videos desde TikTok...]")
        
        all_videos = []
        
        # Cantidad según modo
        if self.modo == "historico":
            qty_primarias = 15
            qty_secundarias = 5
        else:  # diario
            qty_primarias = 5
            qty_secundarias = 3
        
        # Ejecutar extracción async
        try:
            all_videos = asyncio.run(self._extract_async(qty_primarias, qty_secundarias))
        except Exception as e:
            self.logger.error(f"Error en extracción async: {e}")
            self.stats['errores'] += 1
            return []
        
        self.logger.info(f"Total videos extraídos: {len(all_videos)}")
        self.logger.info(f"Total búsquedas: {self.total_searches}")
        self.logger.info(f"Tiempo total de espera: {self.total_wait_time:.1f}s")
        return all_videos
    
    async def _sleep_with_logging(self, segundos, razon=""):
        """Duerme con logging y jitter"""
        # Agregar jitter
        jitter = random.uniform(-self.JITTER, self.JITTER)
        tiempo_final = max(0, segundos + jitter)
        
        if razon:
            self.logger.info(f"  Esperando {tiempo_final:.1f}s ({razon})...")
        else:
            self.logger.info(f"  Esperando {tiempo_final:.1f}s...")
        
        self.total_wait_time += tiempo_final
        await asyncio.sleep(tiempo_final)
    
    async def _extract_async(self, qty_primarias, qty_secundarias):
        """Extracción asincrónica de TikTok"""
        videos = []
        
        # Obtener ms_token desde config
        ms_token = self.config.get('configuracion', {}).get('tiktok', {}).get('tiktok_api', {}).get('ms_token')
        if not ms_token or ms_token == "OBTENER_DE_NAVEGADOR":
            self.logger.warning("TIKTOK_MS_TOKEN no configurado en .env")
            self.logger.warning("Obtenerlo de: F12 -> Application -> Cookies -> msToken")
            return []
        
        try:
            async with TikTokApi() as api:
                # Crear sesiones
                self.logger.info("Creando sesión TikTok...")
                await api.create_sessions(
                    ms_tokens=[ms_token],
                    num_sessions=1,
                    sleep_after=3,
                    browser="chromium",
                    headless=False
                )
                
                # Búsquedas primarias
                self.logger.info(f"\nExtrayendo {len(self.busquedas_primarias)} búsquedas primarias...")
                for i, termino in enumerate(self.busquedas_primarias):
                    # Esperar ANTES de cada búsqueda (excepto la primera)
                    if i > 0:
                        # Rate limiting básico
                        await self._sleep_with_logging(
                            self.WAIT_BETWEEN_SEARCHES,
                            f"entre búsquedas ({i}/{len(self.busquedas_primarias)})"
                        )
                    
                    # Espera larga cada N búsquedas
                    if self.total_searches > 0 and self.total_searches % self.WAIT_AFTER_N_SEARCHES == 0:
                        await self._sleep_with_logging(
                            self.WAIT_LONG,
                            f"pausa larga (búsquedas: {self.total_searches})"
                        )
                    
                    try:
                        self.logger.info(f"\n[{i+1}/{len(self.busquedas_primarias)}] Buscando: #{termino}")
                        vids = await self._scrape_hashtag(api, termino, qty_primarias)
                        videos.extend(vids)
                        self.total_searches += 1
                    except Exception as e:
                        self.logger.warning(f"Error en '{termino}': {str(e)[:80]}")
                        self.stats['errores_api'].append(f"Hashtag {termino}: {str(e)[:50]}")
                        self.total_searches += 1
                
                # Búsquedas secundarias
                if self.busquedas_secundarias:
                    self.logger.info(f"\nExtrayendo {len(self.busquedas_secundarias)} búsquedas secundarias...")
                    for i, termino in enumerate(self.busquedas_secundarias):
                        # Esperar ANTES de cada búsqueda
                        await self._sleep_with_logging(
                            self.WAIT_BETWEEN_SEARCHES,
                            f"entre búsquedas secundarias ({i+1}/{len(self.busquedas_secundarias)})"
                        )
                        
                        # Espera larga cada N búsquedas
                        if self.total_searches > 0 and self.total_searches % self.WAIT_AFTER_N_SEARCHES == 0:
                            await self._sleep_with_logging(
                                self.WAIT_LONG,
                                f"pausa larga (búsquedas: {self.total_searches})"
                            )
                        
                        try:
                            self.logger.info(f"\n[SEC-{i+1}/{len(self.busquedas_secundarias)}] Buscando: #{termino}")
                            vids = await self._scrape_hashtag(api, termino, qty_secundarias)
                            videos.extend(vids)
                            self.total_searches += 1
                        except Exception as e:
                            self.logger.warning(f"Error en '{termino}': {str(e)[:80]}")
                            self.stats['errores_api'].append(f"#{termino}: {str(e)[:50]}")
                            self.total_searches += 1
        
        except Exception as e:
            self.logger.error(f"Error creando sesión: {e}")
            self.stats['errores'] += 1
        
        return videos
    
    async def _scrape_hashtag(self, api, hashtag, max_videos=15):
        """Scraping por hashtag (más estable)"""
        videos = []
        self.logger.info(f"  Extrayendo hasta {max_videos} videos...")
        
        try:
            count = 0
            async for video in api.hashtag(name=hashtag).videos(count=max_videos):
                try:
                    video_dict = video.as_dict
                    extracted = self._extract_video(video_dict, hashtag)
                    if extracted:
                        videos.append(extracted)
                        count += 1
                        # NO esperar entre videos del mismo hashtag
                except Exception as e:
                    self.logger.warning(f"    Error extrayendo video: {str(e)[:50]}")
            
            self.logger.info(f"  Obtenidos: {count} videos de #{hashtag}")
            return videos
        
        except Exception as e:
            self.logger.error(f"  Error con hashtag #{hashtag}: {str(e)[:80]}")
            self.stats['errores_api'].append(f"#{hashtag}: {str(e)[:50]}")
            return []
    
    def _extract_video(self, d, hashtag):
        """Normaliza metadata de video TikTok"""
        try:
            author_info = d.get('author', {})
            stats = d.get('stats', {})
            
            # Detectar duetos (tienen referencia a video anterior)
            tiene_dueto = 'duetInfo' in d or d.get('duetEnabled', False)
            tiene_reaccion = 'stickerLibraryEntryId' in d or 'effectIds' in d
            video_original_id = d.get('duetInfo', {}).get('duetFromId') if tiene_dueto else None
            
            # Extraer hashtags de descripción
            hashtags = [hashtag]  # Al menos el hashtag de búsqueda
            desc = d.get('desc', '')
            for palabra in desc.split():
                if palabra.startswith('#'):
                    hashtags.append(palabra.lstrip('#'))
            
            return {
                'id_video': d.get('id', ''),
                'nombre_autor': author_info.get('uniqueId', ''),
                'id_usuario_autor': author_info.get('id', ''),
                'descripcion_video': desc,
                'musica': d.get('music', {}).get('title', ''),
                'hashtags': ','.join(hashtags),
                'cantidad_vistas': stats.get('playCount', 0),
                'cantidad_likes': stats.get('diggCount', 0),
                'cantidad_comentarios': stats.get('commentCount', 0),
                'cantidad_compartidos': stats.get('shareCount', 0),
                'cantidad_guardados': stats.get('collectCount', 0),
                'tiene_dueto': tiene_dueto,
                'tiene_reaccion': tiene_reaccion,
                'video_original_id': video_original_id,
                'cantidad_seguidores_autor': author_info.get('followerCount', 0),
                'url_video': f"https://www.tiktok.com/@{author_info.get('uniqueId')}/video/{d.get('id')}",
                'fecha_publicacion': datetime.fromtimestamp(d.get('createTime', 0)).isoformat() if d.get('createTime') else None,
                'keyword': hashtag,
                'raw_data': json.dumps(d)
            }
        
        except Exception as e:
            self.logger.warning(f"Error normalizando video: {e}")
            return None
    
    def save_to_db(self, videos):
        """Guarda videos en BD"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            usuarios_guardados = set()
            
            for video in videos:
                try:
                    # Guardar usuario (una sola vez)
                    if video['id_usuario_autor'] not in usuarios_guardados:
                        cursor.execute("""
                            INSERT OR IGNORE INTO raw_usuarios_tiktok
                            (id_usuario, nombre_usuario, cantidad_seguidores, 
                             cantidad_videos, fecha_insercion)
                            VALUES (?, ?, ?, ?, ?)
                        """, (
                            video['id_usuario_autor'],
                            video['nombre_autor'],
                            video['cantidad_seguidores_autor'],
                            0,
                            datetime.now().isoformat()
                        ))
                        usuarios_guardados.add(video['id_usuario_autor'])
                        self.stats['registros_guardados'] += 1
                    
                    # Guardar video
                    cursor.execute("""
                        INSERT OR IGNORE INTO raw_videos_tiktok
                        (id_video, nombre_autor, descripcion_video, musica, hashtags,
                         cantidad_vistas, cantidad_likes, cantidad_comentarios,
                         cantidad_compartidos, cantidad_guardados,
                         tiene_dueto, tiene_reaccion, video_original_id,
                         cantidad_seguidores_autor, url_video, fecha_publicacion,
                         keyword, datos_crudos, fecha_insercion)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        video['id_video'],
                        video['nombre_autor'],
                        video['descripcion_video'],
                        video['musica'],
                        video['hashtags'],
                        video['cantidad_vistas'],
                        video['cantidad_likes'],
                        video['cantidad_comentarios'],
                        video['cantidad_compartidos'],
                        video['cantidad_guardados'],
                        int(video['tiene_dueto']),
                        int(video['tiene_reaccion']),
                        video['video_original_id'],
                        video['cantidad_seguidores_autor'],
                        video['url_video'],
                        video['fecha_publicacion'],
                        video['keyword'],
                        video['raw_data'],
                        datetime.now().isoformat()
                    ))
                    self.stats['registros_guardados'] += 1
                
                except sqlite3.IntegrityError:
                    self.stats['duplicados'] += 1
            
            conn.commit()
            conn.close()
            
            self.logger.info(f"Videos guardados en BD: {self.stats['registros_guardados']}")
            if self.stats['duplicados']:
                self.logger.info(f"Duplicados: {self.stats['duplicados']}")
        
        except Exception as e:
            self.logger.error(f"Error guardando en BD: {e}")
            self.stats['errores'] += 1


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Extractor TikTok")
    parser.add_argument('--mode', choices=['historico', 'diario'], default='historico')
    args = parser.parse_args()
    
    try:
        extractor = TikTokExtractor()
        resultado = extractor.run(modo=args.mode)
        sys.exit(0 if resultado.get('exito') else 1)
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()