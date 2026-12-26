#!/usr/bin/env python3
"""
ACTUALIZADOR DE YOUTUBE CON APIFY - VERSIÓN CON SDK
Usa apify-client para una experiencia más simple y robusta

Instalación:
    pip install apify-client
"""

import sqlite3
import asyncio
import json
from datetime import datetime
from scripts.utils.claves import obtener_clave
from apify_client import ApifyClientAsync

# ============================================================================
# CONFIGURACIÓN
# ============================================================================
APIFY_TOKEN = obtener_clave("APIFY_TOKEN_YOUTUBE")  # definida en .env
DB_PATH = "database/monitoreo.db"
YOUTUBE_ACTOR = "streamers~youtube-scraper"  # YouTube Scraper oficial de Apify

# Costo (precio real: $2.40 / 1,000 videos = $0.0024 por resultado)
COST_PER_RESULT = 0.0024
MAX_COST_WARNING = 4.50

# Contadores
total_cost = 0.0
total_results = 0
muestra_guardada = False  # Para guardar el primer resultado crudo y verificar campos

# ============================================================================
# FUNCIONES HELPER
# ============================================================================

def log(msg, emoji=""):
    """Imprime con timestamp"""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {emoji} {msg}")

def connect_db():
    """Conecta a SQLite"""
    return sqlite3.connect(DB_PATH)

def add_cost(cantidad):
    """Suma costo y verifica límite"""
    global total_cost, total_results
    cost = cantidad * COST_PER_RESULT
    total_cost += cost
    total_results += cantidad
    
    log(f"💰 +${cost:.4f} (Total: ${total_cost:.2f})", "")
    
    if total_cost >= MAX_COST_WARNING:
        log(f"⚠️  ALERTA: Costo en ${total_cost:.2f}. Al llegar a $5 CAMBIA API KEY", "⚠️")
    
    return total_cost >= 5.0

# ============================================================================
# BASE DE DATOS - LEER
# ============================================================================

def get_channels_to_update(limit=50):
    """Lee canales con datos incompletos"""
    conn = connect_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, url_canal, nombre_canal 
        FROM raw_canales_youtube 
        WHERE url_canal IS NOT NULL
        AND (cantidad_suscriptores = 0 OR cantidad_vistas_total = 0 OR cantidad_videos = 0)
        LIMIT ?
    """, (limit,))
    
    channels = cursor.fetchall()
    conn.close()
    return channels

def get_videos_to_update(limit=50):
    """Lee videos donde los 4 campos están en cero (todos)"""
    conn = connect_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, url_video, nombre_canal 
        FROM raw_videos_youtube 
        WHERE url_video IS NOT NULL
        AND duracion_segundos = 0 
        AND cantidad_vistas = 0 
        AND cantidad_likes = 0 
        AND cantidad_comentarios = 0
        LIMIT ?
    """, (limit,))
    
    videos = cursor.fetchall()
    conn.close()
    return videos

# ============================================================================
# BASE DE DATOS - ACTUALIZAR
# ============================================================================

def update_channel_db(channel_id, data):
    """Actualiza un canal en la BD con datos de Apify"""
    
    # Extraer datos
    suscriptores = data.get("numberOfSubscribers") or 0
    
    # Vistas total viene como string con comas
    vistas_str = data.get("channelTotalViews", "0")
    try:
        vistas = int(str(vistas_str).replace(",", "").split(".")[0])
    except:
        vistas = 0
    
    videos = data.get("channelTotalVideos") or 0
    
    # Actualizar DB
    conn = connect_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        UPDATE raw_canales_youtube 
        SET cantidad_suscriptores = ?,
            cantidad_vistas_total = ?,
            cantidad_videos = ?
        WHERE id = ?
    """, (suscriptores, vistas, videos, channel_id))
    
    conn.commit()
    conn.close()
    
    log(f"  Suscriptores: {suscriptores:,} | Vistas: {vistas:,} | Videos: {videos}", "📊")

def update_video_db(video_id, data):
    """Actualiza un video en la BD con datos de Apify"""
    
    # Duración: convertir HH:MM:SS a segundos
    duracion = 0
    if "duration" in data and data["duration"]:
        try:
            parts = str(data["duration"]).split(":")
            duracion = int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        except:
            duracion = 0
    
    vistas = data.get("viewCount") or 0
    likes = data.get("likes") or 0
    comentarios = data.get("commentsCount") or 0
    
    # Actualizar DB
    conn = connect_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        UPDATE raw_videos_youtube 
        SET duracion_segundos = ?,
            cantidad_vistas = ?,
            cantidad_likes = ?,
            cantidad_comentarios = ?
        WHERE id = ?
    """, (duracion, vistas, likes, comentarios, video_id))
    
    conn.commit()
    conn.close()
    
    log(f"  Duración: {duracion}s | Vistas: {vistas:,} | Likes: {likes:,} | Comentarios: {comentarios}", "📊")

# ============================================================================
# APIFY - SCRAPING (Async)
# ============================================================================

async def scrape_url(client, url):
    """Scrapeá una URL usando Apify YouTube Scraper"""
    
    try:
        log(f"Enviando a Apify: {url[:60]}...", "📡")
        
        # Crear input para el actor
        input_data = {
            "startUrls": [{"url": url}],
            "maxResults": 1,
            "maxResultStreams": 0,
            "maxResultsShorts": 0,
        }
        
        # Ejecutar el actor y esperar resultado
        actor_client = client.actor(YOUTUBE_ACTOR)
        call_result = await actor_client.call(run_input=input_data)
        
        if call_result is None:
            log("Error: Actor run falló", "❌")
            return None
        
        # Obtener dataset (el SDK async devuelve un ListPage con .items)
        dataset_client = client.dataset(call_result.default_dataset_id)
        items_result = await dataset_client.list_items()
        items = items_result.items
        
        if items and len(items) > 0:
            log(f"✅ Completado!", "")
            # Guardar el primer resultado crudo (solo una vez) para verificar campos
            global muestra_guardada
            if not muestra_guardada:
                try:
                    with open("muestra_apify.json", "w", encoding="utf-8") as f:
                        json.dump(items[0], f, ensure_ascii=False, indent=2)
                    log("  (Guardé muestra_apify.json con el primer resultado)", "📄")
                except Exception:
                    pass
                muestra_guardada = True
            return items[0]
        else:
            log("Sin resultados", "⚠️")
            return None
            
    except Exception as e:
        log(f"Error: {str(e)[:100]}", "❌")
        return None

# ============================================================================
# MAIN - ASYNC
# ============================================================================

async def main():
    print("\n" + "="*70)
    print("  ACTUALIZADOR DE DATOS YOUTUBE CON APIFY (SDK)")
    print("="*70 + "\n")
    
    # Validar token
    if not APIFY_TOKEN or APIFY_TOKEN == "apify_api_xxxxxxxxxxxxx":
        log("ERROR: Configura APIFY_TOKEN_YOUTUBE en .env", "❌")
        return
    
    # Crear cliente Apify
    client = ApifyClientAsync(APIFY_TOKEN)
    
    # ACTUALIZAR VIDEOS (solo los que tienen los 4 campos en cero)
    log("Actualizando VIDEOS de raw_videos_youtube", "📹")
    log("-" * 70, "")
    
    videos = get_videos_to_update(limit=1000)
    log(f"Encontrados {len(videos)} videos para actualizar", "")
    
    for vid_id, vid_url, vid_channel in videos:
        if total_cost >= 5.0:
            log("COSTO MÁXIMO ALCANZADO ($5.00)", "❌")
            log("🔑 CAMBIA TU API KEY Y VUELVE A EJECUTAR", "🔑")
            return
        
        log(f"\n📍 {vid_channel}", "")
        
        result = await scrape_url(client, vid_url)
        
        if result:
            update_video_db(vid_id, result)
            if add_cost(1):
                return
        
        await asyncio.sleep(1)
    
    # RESUMEN
    print("\n" + "="*70)
    log("ACTUALIZACIÓN COMPLETADA", "✅")
    print("="*70)
    log(f"Total resultados procesados: {total_results}", "📊")
    log(f"Costo total: ${total_cost:.2f} / $5.00", "💰")
    log(f"Registros actualizados en: {DB_PATH}", "")
    print("="*70 + "\n")

if __name__ == "__main__":
    asyncio.run(main())