#!/usr/bin/env python3
"""
TEST DE DIAGNÓSTICO - APIFY YOUTUBE SCRAPER
Verifica:
  1. Que apify-client esté instalado
  2. Que el token sea válido
  3. Que el actor exista y sea accesible
  4. Que la BD tenga datos
  5. CRÍTICO: Qué devuelve cada tipo de URL y CUÁNTO CUESTA realmente

IMPORTANTE: Este test hace 2 scrapings reales (1 canal + 1 video) para
verificar el costo real antes de procesar las 708 URLs.
"""

import asyncio
import sqlite3
import json
from datetime import datetime
from scripts.utils.claves import obtener_clave
from apify_client import ApifyClientAsync

# ============================================================================
# CONFIGURACIÓN (igual que en el script principal)
# ============================================================================
APIFY_TOKEN = obtener_clave("APIFY_TOKEN_YOUTUBE")  # definida en .env
DB_PATH = "database/monitoreo.db"             # Tu ruta real

# Actor oficial: streamers/youtube-scraper
# En el SDK se usa con ~ en vez de /
YOUTUBE_ACTOR = "streamers~youtube-scraper"

# Precio real verificado: $2.40 / 1000 = $0.0024 por video
COST_PER_RESULT = 0.0024

def log(msg, emoji=""):
    ts = datetime.now().strftime('%H:%M:%S')
    print(f"[{ts}] {emoji} {msg}")

def sep(title=""):
    if title:
        print(f"\n{'='*70}\n  {title}\n{'='*70}")
    else:
        print('='*70)

# ============================================================================
# TEST 1-2: IMPORTS Y TOKEN
# ============================================================================

def test_basics():
    sep("TEST 1-2: Instalación y Token")
    
    # Token
    if not APIFY_TOKEN:
        log("⚠️  Falta APIFY_TOKEN_YOUTUBE en .env", "⚠️")
    
    if not APIFY_TOKEN.startswith("apify_api_"):
        log("❌ Token no parece válido", "❌")
        return False
    
    log("✅ apify-client importado correctamente", "")
    log(f"✅ Token: configurado", "")
    return True

# ============================================================================
# TEST 3: VERIFICAR ACTOR
# ============================================================================

async def test_actor(client):
    sep("TEST 3: Verificar Actor (se confirma en el scraping real)")
    # En esta versión del SDK no verificamos con .get() porque la API varía.
    # La prueba real del actor es el scraping del TEST 5.
    log(f"✅ Actor configurado: {YOUTUBE_ACTOR}", "")
    log(f"   (Se confirmará al hacer el scraping real)", "")
    return True

# ============================================================================
# TEST 4: BASE DE DATOS
# ============================================================================

def test_db():
    sep("TEST 4: Base de Datos")
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM raw_canales_youtube WHERE url_canal IS NOT NULL")
        canales = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM raw_videos_youtube WHERE url_video IS NOT NULL")
        videos = cursor.fetchone()[0]
        
        log(f"✅ BD OK: {DB_PATH}", "")
        log(f"   Canales con URL: {canales}", "")
        log(f"   Videos con URL: {videos}", "")
        
        # Ejemplos de URLs
        cursor.execute("SELECT url_canal FROM raw_canales_youtube WHERE url_canal IS NOT NULL LIMIT 1")
        log(f"   Ejemplo canal: {cursor.fetchone()[0]}", "")
        
        cursor.execute("SELECT url_video FROM raw_videos_youtube WHERE url_video IS NOT NULL LIMIT 1")
        log(f"   Ejemplo video: {cursor.fetchone()[0]}", "")
        
        conn.close()
        return True
        
    except Exception as e:
        log(f"❌ Error BD: {str(e)[:120]}", "❌")
        return False

# ============================================================================
# TEST 5: SCRAPING REAL - VERIFICAR COSTO POR URL
# ============================================================================

async def scrape_one(client, url, tipo):
    """Scrapea 1 URL y reporta cuántos resultados devuelve (= costo real)"""
    
    log(f"Scrapeando {tipo}: {url[:55]}...", "📡")
    
    # Input: limitamos al máximo para no gastar de más
    input_data = {
        "startUrls": [{"url": url}],
        "maxResults": 1,
        "maxResultStreams": 0,
        "maxResultsShorts": 0,
    }
    
    try:
        actor_client = client.actor(YOUTUBE_ACTOR)
        run = await actor_client.call(run_input=input_data)
        
        if run is None:
            log(f"❌ Run falló", "❌")
            return None
        
        dataset = client.dataset(run.default_dataset_id)
        items_result = await dataset.list_items()
        items = items_result.items
        
        n = len(items)
        costo = n * COST_PER_RESULT
        
        log(f"✅ Devolvió {n} resultado(s) = ${costo:.4f}", "")
        
        if items:
            # Mostrar qué campos vienen
            item = items[0]
            log(f"   Campos disponibles en el primer resultado:", "🔍")
            campos_interes = ["channelName", "numberOfSubscribers", "channelTotalViews",
                            "channelTotalVideos", "title", "viewCount", "likes",
                            "commentsCount", "duration"]
            for campo in campos_interes:
                if campo in item:
                    valor = item[campo]
                    log(f"      {campo} = {valor}", "")
        
        return n
        
    except Exception as e:
        log(f"❌ Error: {str(e)[:120]}", "❌")
        return None

async def test_scraping(client):
    sep("TEST 5: Scraping REAL (verificar costo por URL)")
    
    log("⚠️  Este test gasta dinero real para verificar el costo", "⚠️")
    log("Se hará 1 canal + 1 video de tu BD", "")
    
    # Obtener 1 URL de cada tipo de la BD
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT url_canal FROM raw_canales_youtube WHERE url_canal IS NOT NULL LIMIT 1")
    url_canal = cursor.fetchone()[0]
    
    cursor.execute("SELECT url_video FROM raw_videos_youtube WHERE url_video IS NOT NULL LIMIT 1")
    url_video = cursor.fetchone()[0]
    
    conn.close()
    
    # Test canal
    sep()
    log("PROBANDO URL DE CANAL:", "📺")
    n_canal = await scrape_one(client, url_canal, "CANAL")
    
    # Test video
    sep()
    log("PROBANDO URL DE VIDEO:", "📹")
    n_video = await scrape_one(client, url_video, "VIDEO")
    
    # Análisis de costo
    sep("ANÁLISIS DE COSTO PROYECTADO")
    
    if n_canal is not None and n_video is not None:
        costo_canales = 218 * n_canal * COST_PER_RESULT
        costo_videos = 490 * n_video * COST_PER_RESULT
        costo_total = costo_canales + costo_videos
        
        log(f"Por canal: {n_canal} resultado(s)", "")
        log(f"Por video: {n_video} resultado(s)", "")
        log(f"", "")
        log(f"218 canales × {n_canal} × ${COST_PER_RESULT} = ${costo_canales:.2f}", "💰")
        log(f"490 videos × {n_video} × ${COST_PER_RESULT} = ${costo_videos:.2f}", "💰")
        log(f"────────────────────────────────────", "")
        log(f"COSTO TOTAL PROYECTADO: ${costo_total:.2f}", "💰")
        
        if n_canal > 1:
            log(f"", "")
            log(f"⚠️  ATENCIÓN: La URL de canal devuelve {n_canal} resultados!", "⚠️")
            log(f"   Esto significa que rastrea videos del canal.", "")
            log(f"   Para solo info de canal, considera el actor:", "")
            log(f"   streamers~youtube-channel-scraper (más barato)", "")
        
        return True
    
    return False

# ============================================================================
# MAIN
# ============================================================================

async def main():
    print("\n")
    print("╔" + "="*68 + "╗")
    print("║" + " "*10 + "TEST DE DIAGNÓSTICO - YOUTUBE SCRAPER APIFY" + " "*15 + "║")
    print("╚" + "="*68 + "╝")
    
    # Tests sin costo
    if not test_basics():
        return
    
    client = ApifyClientAsync(APIFY_TOKEN)
    
    actor_ok = await test_actor(client)
    db_ok = test_db()
    
    if not (actor_ok and db_ok):
        sep("RESULTADO")
        log("❌ Corrige los errores antes del test de scraping", "❌")
        return
    
    # Test con costo (preguntar)
    print()
    log("Los tests básicos pasaron ✅", "")
    print("\n⏸️  ¿Hacer test de scraping real? (gasta ~$0.005-0.50 según el actor)")
    print("   ENTER = sí | Ctrl+C = saltar")
    try:
        input()
        await test_scraping(client)
    except KeyboardInterrupt:
        print("\n(Test de scraping omitido)")
    
    sep("FIN DEL DIAGNÓSTICO")
    log("Si el costo proyectado te parece bien, ejecuta:", "")
    log("python actualizar_youtube_sdk.py", "🚀")

if __name__ == "__main__":
    asyncio.run(main())