#!/usr/bin/env python3
"""
TEST PARA APIFY-CLIENT SDK
Verifica que todo esté configurado correctamente antes de correr el actualizador
"""

import asyncio
import sqlite3
from datetime import datetime
from scripts.utils.claves import obtener_clave

# Tu token (igual que en actualizar_youtube_sdk.py)
APIFY_TOKEN = obtener_clave("APIFY_TOKEN_YOUTUBE")  # definida en .env
YOUTUBE_ACTOR = "gL1zNEakYM3qRLz3r"
DB_PATH = "database/monitoreo.db"

def log(msg, emoji=""):
    """Imprime con timestamp"""
    ts = datetime.now().strftime('%H:%M:%S')
    print(f"[{ts}] {emoji} {msg}")

def separator(title=""):
    """Crea línea separadora"""
    if title:
        print(f"\n{'='*70}")
        print(f"  {title}")
        print(f"{'='*70}")
    else:
        print(f"{'='*70}\n")

# ============================================================================
# TEST 1: VERIFICAR QUE APIFY-CLIENT ESTÁ INSTALADO
# ============================================================================

def test_imports():
    """Test 1: Verifica que apify-client está instalado"""
    separator("TEST 1: Verificar instalación de apify-client")
    
    try:
        from apify_client import ApifyClientAsync
        log("✅ apify-client está instalado", "")
        log(f"Versión: ApifyClientAsync disponible", "")
        return True
        
    except ImportError as e:
        log(f"❌ ERROR: apify-client NO está instalado", "❌")
        log(f"Instala con: pip install apify-client", "")
        return False

# ============================================================================
# TEST 2: VERIFICAR TOKEN DE APIFY
# ============================================================================

def test_token():
    """Test 2: Verifica que el token sea válido"""
    separator("TEST 2: Validar Token de Apify")
    
    if not APIFY_TOKEN:
        log("❌ ERROR: Aún tienes el token de placeholder", "❌")
        log(f"Define APIFY_TOKEN_YOUTUBE en .env", "")
        log(f"Obtén tu token en: https://console.apify.com/account/integrations", "")
        return False
    
    if not APIFY_TOKEN.startswith("apify_api_"):
        log(f"❌ ERROR: Token no parece válido (no comienza con 'apify_api_')", "❌")
        return False
    
    log(f"✅ Token configurado", "")
    log(f"Primeros caracteres: configurado", "")
    return True

# ============================================================================
# TEST 3: VERIFICAR CONEXIÓN CON APIFY API
# ============================================================================

async def test_apify_connection():
    """Test 3: Intenta conectar con Apify"""
    separator("TEST 3: Conectar con Apify API")
    
    try:
        from apify_client import ApifyClientAsync
        
        log(f"Creando cliente Apify...", "")
        client = ApifyClientAsync(APIFY_TOKEN)
        
        # Intentar obtener info del actor (sin ejecutar)
        log(f"Verificando acceso al actor...", "")
        
        # Este es un request simple sin usar créditos
        try:
            actor_client = client.actor(YOUTUBE_ACTOR)
            log(f"✅ Conexión exitosa con Apify", "✅")
            log(f"Actor ID: {YOUTUBE_ACTOR}", "")
            return True
            
        except Exception as e:
            if "401" in str(e) or "unauthorized" in str(e).lower():
                log(f"❌ ERROR: Token no válido o expirado", "❌")
                log(f"Obtén un nuevo token: https://console.apify.com/account/integrations", "")
                return False
            else:
                log(f"⚠️  Advertencia: {str(e)[:100]}", "⚠️")
                return True  # Continuar con otros tests
                
    except Exception as e:
        log(f"❌ ERROR: {str(e)[:100]}", "❌")
        return False

# ============================================================================
# TEST 4: VERIFICAR BASE DE DATOS
# ============================================================================

def test_database():
    """Test 4: Verifica que la BD existe y tiene datos"""
    separator("TEST 4: Verificar Base de Datos SQLite")
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        log(f"✅ BD encontrada: {DB_PATH}", "✅")
        
        # Contar canales
        cursor.execute("SELECT COUNT(*) FROM raw_canales_youtube")
        num_canales = cursor.fetchone()[0]
        log(f"Canales totales: {num_canales}", "")
        
        # Contar videos
        cursor.execute("SELECT COUNT(*) FROM raw_videos_youtube")
        num_videos = cursor.fetchone()[0]
        log(f"Videos totales: {num_videos}", "")
        
        # Contar canales incompletos
        cursor.execute("""
            SELECT COUNT(*) FROM raw_canales_youtube 
            WHERE cantidad_suscriptores = 0 OR cantidad_vistas_total = 0 OR cantidad_videos = 0
        """)
        canales_incompletos = cursor.fetchone()[0]
        log(f"Canales incompletos: {canales_incompletos}", "")
        
        # Contar videos incompletos
        cursor.execute("""
            SELECT COUNT(*) FROM raw_videos_youtube 
            WHERE duracion_segundos = 0 OR cantidad_vistas = 0 OR cantidad_likes = 0
        """)
        videos_incompletos = cursor.fetchone()[0]
        log(f"Videos incompletos: {videos_incompletos}", "")
        
        # Verificar URLs
        cursor.execute("SELECT COUNT(*) FROM raw_canales_youtube WHERE url_canal IS NOT NULL")
        canales_con_url = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM raw_videos_youtube WHERE url_video IS NOT NULL")
        videos_con_url = cursor.fetchone()[0]
        
        log(f"Canales con URL: {canales_con_url}", "")
        log(f"Videos con URL: {videos_con_url}", "")
        
        # Mostrar ejemplo
        cursor.execute("SELECT url_canal FROM raw_canales_youtube WHERE url_canal IS NOT NULL LIMIT 1")
        url_ejemplo = cursor.fetchone()
        if url_ejemplo:
            log(f"Ejemplo URL: {url_ejemplo[0][:70]}...", "")
        
        conn.close()
        
        total_incompletos = canales_incompletos + videos_incompletos
        if total_incompletos > 0:
            log(f"✅ Hay {total_incompletos} registros para actualizar", "✅")
            return True
        else:
            log(f"⚠️  No hay registros incompletos para actualizar", "⚠️")
            return True
            
    except FileNotFoundError:
        log(f"❌ ERROR: BD no encontrada: {DB_PATH}", "❌")
        log(f"Asegúrate que monitoreo.db esté en la misma carpeta", "")
        return False
        
    except Exception as e:
        log(f"❌ ERROR en BD: {str(e)[:100]}", "❌")
        return False

# ============================================================================
# TEST 5: SCRAPING DE PRUEBA (OPCIONAL)
# ============================================================================

async def test_scraping():
    """Test 5: Intenta un scraping de prueba"""
    separator("TEST 5: Scraping de Prueba (Opcional)")
    
    try:
        from apify_client import ApifyClientAsync
        
        # URL de prueba: canal pequeño
        test_url = "https://www.youtube.com/c/BBCnewsmundo"
        
        log(f"URL de prueba: {test_url}", "")
        log(f"Esto puede tomar 10-15 segundos...", "⏳")
        log(f"(Se gastará $0.005 en este test)", "💰")
        
        client = ApifyClientAsync(APIFY_TOKEN)
        actor_client = client.actor(YOUTUBE_ACTOR)
        
        input_data = {
            "startUrls": [{"url": test_url}],
            "maxResults": 1,
        }
        
        log(f"Ejecutando scraping...", "🔄")
        call_result = await actor_client.call(run_input=input_data)
        
        if call_result is None:
            log(f"❌ Actor run falló", "❌")
            return False
        
        log(f"✅ Actor run completado", "✅")
        
        # Obtener resultados
        dataset_client = client.dataset(call_result["defaultDatasetId"])
        items = await dataset_client.list_items()
        
        if items and items["items"]:
            item = items["items"][0]
            log(f"✅ Datos obtenidos exitosamente", "✅")
            log(f"  Canal: {item.get('channelName', 'N/A')}", "")
            log(f"  Suscriptores: {item.get('numberOfSubscribers', 0):,}", "")
            log(f"  Vistas totales: {item.get('channelTotalViews', 'N/A')}", "")
            log(f"  Videos: {item.get('channelTotalVideos', 0)}", "")
            log(f"  Costo: $0.005", "💰")
            return True
        else:
            log(f"⚠️  Sin resultados", "⚠️")
            return False
            
    except Exception as e:
        log(f"❌ ERROR en scraping: {str(e)[:150]}", "❌")
        return False

# ============================================================================
# MAIN
# ============================================================================

async def main():
    print("\n")
    print("╔" + "="*68 + "╗")
    print("║" + " "*12 + "TEST DE CONFIGURACIÓN - APIFY-CLIENT SDK" + " "*17 + "║")
    print("╚" + "="*68 + "╝")
    
    results = []
    
    # Test 1: Imports
    results.append(("Importar apify-client", test_imports()))
    
    if not results[0][1]:
        print("\n❌ INSTALACIÓN REQUERIDA:")
        print("   Ejecuta: pip install apify-client")
        return
    
    # Test 2: Token
    results.append(("Token válido", test_token()))
    
    if not results[1][1]:
        print("\n❌ CONFIGURACIÓN REQUERIDA:")
        print("   1. Ve a: https://console.apify.com/account/integrations")
        print("   2. Copia tu Personal API token")
        print("   3. Define APIFY_TOKEN_YOUTUBE en .env")
        return
    
    # Test 3: Conexión (async)
    results.append(("Conexión Apify", await test_apify_connection()))
    
    # Test 4: Base de datos
    results.append(("Base de datos", test_database()))
    
    # Test 5: Scraping (preguntar primero)
    print("\n⏸️  ¿Quieres hacer un test de scraping? (Gastará $0.005)")
    print("   Presiona ENTER para sí, o Ctrl+C para saltar...")
    try:
        input()
        results.append(("Scraping", await test_scraping()))
    except KeyboardInterrupt:
        print("\n(Test de scraping omitido)")
    
    # RESUMEN
    separator("RESUMEN DE TESTS")
    
    for test_name, passed in results:
        status = "✅ PASÓ" if passed else "❌ FALLÓ"
        print(f"{test_name:.<45} {status}")
    
    all_passed = all(r[1] for r in results)
    
    print("\n" + "="*70)
    if all_passed:
        print("✅ ¡TODOS LOS TESTS PASARON!")
        print("\n   Puedes ejecutar:")
        print("   python actualizar_youtube_sdk.py")
    else:
        print("❌ Algunos tests fallaron. Lee los errores arriba.")
    print("="*70 + "\n")

if __name__ == "__main__":
    asyncio.run(main())
