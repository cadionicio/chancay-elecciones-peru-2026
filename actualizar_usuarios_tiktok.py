#!/usr/bin/env python3
"""
ACTUALIZADOR DE USUARIOS DE TIKTOK CON APIFY (PLAN GRATIS)

Actualiza en raw_usuarios_tiktok:
  - cantidad_seguidores <- followersCount
  - cantidad_siguiendo  <- followingCount
  - cantidad_likes      <- heartsCount
  - cantidad_videos     <- videosCount
  - descripcion (solo si vacía) <- signature
  - ubicacion   (solo si vacía) <- region (puede no venir; TikTok casi no lo expone)

Actor: automation-lab/tiktok-scraper  (modo "profiles", VARIOS por run)

REANUDABLE: usa la columna fecha_actualizacion como marca.
  - Solo procesa usuarios con fecha_actualizacion IS NULL (nunca intentados).
  - Cuando intenta un usuario (exista o no), le pone fecha_actualizacion.
  - Así, al reanudar tras cambiar la API key, NO reprocesa lo ya intentado,
    aunque haya quedado en ceros (cuenta inexistente = no se reintenta).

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
APIFY_TOKEN = obtener_clave("APIFY_TOKEN_TIKTOK")  # definida en .env
DB_PATH = "database/monitoreo.db"          # Ruta a tu base de datos

TIKTOK_ACTOR = "automation-lab~tiktok-scraper"

# Costo: $0.01 por iniciar el run + $0.005 por perfil
COST_START = 0.01
COST_PER_PROFILE = 0.005
MAX_COST_WARNING = 4.50   # avisa al acercarse a $5
MAX_COST_STOP = 5.0       # se detiene aquí para que cambies la key

# Cuántos usuarios por run (este actor acepta varios -> mucho más rápido)
BATCH_SIZE = 50

# MODO PRUEBA: si es True, solo procesa unos pocos para verificar barato.
TEST_MODE = False
TEST_LIMIT = 10

# Contadores
total_cost = 0.0
total_procesados = 0
muestra_guardada = False

# ============================================================================
# HELPERS
# ============================================================================

def log(msg, emoji=""):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {emoji} {msg}")

def connect_db():
    return sqlite3.connect(DB_PATH)

def cobrar(monto):
    global total_cost
    total_cost += monto
    if total_cost >= MAX_COST_WARNING:
        log(f"ALERTA: ${total_cost:.2f}. Al llegar a $5 CAMBIA API KEY", "⚠️")
    return total_cost >= MAX_COST_STOP

def first_value(data, claves, default=None):
    for k in claves:
        if k in data and data[k] is not None:
            return data[k]
    return default

# ============================================================================
# BASE DE DATOS
# ============================================================================

def get_users_to_update(limit=5000):
    """
    Solo usuarios NUNCA intentados (fecha_actualizacion IS NULL).
    Esto hace el proceso reanudable y evita reintentar cuentas muertas.
    """
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id_usuario, nombre_usuario, ubicacion, descripcion
        FROM raw_usuarios_tiktok
        WHERE fecha_actualizacion IS NULL
        LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return rows

def marcar_intentado(id_usuario):
    """Marca un usuario como intentado (aunque no se hayan obtenido datos)."""
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE raw_usuarios_tiktok
        SET fecha_actualizacion = CURRENT_TIMESTAMP
        WHERE id_usuario = ?
    """, (id_usuario,))
    conn.commit()
    conn.close()

def update_user_db(id_usuario, data):
    """Guarda los datos del perfil y marca como intentado."""
    seguidores  = first_value(data, ["followersCount", "followers", "fans"], 0) or 0
    siguiendo   = first_value(data, ["followingCount", "following"], 0) or 0
    likes       = first_value(data, ["heartsCount", "likesCount", "hearts", "diggCount"], 0) or 0
    videos      = first_value(data, ["videosCount", "videoCount", "videos"], 0) or 0
    descripcion = first_value(data, ["signature", "bio", "description"], "") or ""
    ubicacion   = first_value(data, ["region", "location", "country"], "") or ""

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE raw_usuarios_tiktok
        SET cantidad_seguidores = ?,
            cantidad_siguiendo = ?,
            cantidad_likes = ?,
            cantidad_videos = ?,
            descripcion = CASE
                WHEN (descripcion IS NULL OR descripcion = '') THEN ?
                ELSE descripcion END,
            ubicacion = CASE
                WHEN (ubicacion IS NULL OR ubicacion = '') THEN ?
                ELSE ubicacion END,
            fecha_actualizacion = CURRENT_TIMESTAMP
        WHERE id_usuario = ?
    """, (seguidores, siguiendo, likes, videos, descripcion, ubicacion, id_usuario))
    conn.commit()
    conn.close()

    return seguidores, siguiendo, likes, videos

# ============================================================================
# APIFY (varios usuarios por run)
# ============================================================================

async def scrape_batch(client, usernames):
    """Scrapea varios perfiles en un solo run. Devuelve lista de items."""
    global muestra_guardada
    try:
        input_data = {"mode": "profiles", "usernames": usernames}
        actor_client = client.actor(TIKTOK_ACTOR)
        run = await actor_client.call(run_input=input_data)
        if run is None:
            log("Error: el run falló", "❌")
            return []

        dataset = client.dataset(run.default_dataset_id)
        items = (await dataset.list_items()).items

        if items and not muestra_guardada:
            try:
                with open("muestra_tiktok.json", "w", encoding="utf-8") as f:
                    json.dump(items[0], f, ensure_ascii=False, indent=2)
                log("  (Guardé muestra_tiktok.json con el primer resultado)", "📄")
            except Exception:
                pass
            muestra_guardada = True

        return items
    except Exception as e:
        log(f"Error: {str(e)[:140]}", "❌")
        return []

# ============================================================================
# MAIN
# ============================================================================

async def main():
    global total_procesados
    print("\n" + "="*70)
    print("  ACTUALIZADOR DE USUARIOS TIKTOK (PLAN GRATIS)")
    print("="*70 + "\n")

    if not APIFY_TOKEN or APIFY_TOKEN == "apify_api_xxxxxxxxxxxxx":
        log("ERROR: Configura APIFY_TOKEN primero", "❌")
        return

    if TEST_MODE:
        log(f"MODO PRUEBA: solo {TEST_LIMIT} usuarios. Pon TEST_MODE=False para todo.", "🧪")

    client = ApifyClientAsync(APIFY_TOKEN)

    users = get_users_to_update(limit=5000)
    log(f"Pendientes (nunca intentados): {len(users)}", "")
    if not users:
        log("No hay nada pendiente. Todo ya fue intentado.", "✅")
        return

    if TEST_MODE:
        users = users[:TEST_LIMIT]

    # Mapa username_lower -> id_usuario para emparejar la respuesta
    for i in range(0, len(users), BATCH_SIZE):
        if total_cost >= MAX_COST_STOP:
            log("COSTO MÁXIMO ($5.00). CAMBIA TU API KEY Y VUELVE A EJECUTAR.", "🔑")
            log("Al reanudar seguirá desde donde quedó (no reprocesa lo intentado).", "🔑")
            return

        lote = users[i:i+BATCH_SIZE]
        mapa = {}
        usernames = []
        for id_usuario, nombre_usuario, ubic, desc in lote:
            u = (nombre_usuario or "").strip()
            if not u:
                continue
            usernames.append(u)
            mapa[u.lower()] = id_usuario

        if not usernames:
            continue

        log(f"\n--- Lote {i//BATCH_SIZE + 1} ({len(usernames)} usuarios) ---", "")
        log("Enviando lote a Apify...", "📡")

        cobrar(COST_START)  # costo fijo por iniciar el run
        items = await scrape_batch(client, usernames)

        # Procesar resultados: marcar cuáles llegaron
        encontrados = set()
        actualizados = 0
        for item in items:
            uname = str(first_value(item, ["username", "uniqueId", "user"], "")).strip().lower()
            id_usuario = mapa.get(uname)
            if id_usuario is not None:
                seg, sig, lk, vd = update_user_db(id_usuario, item)
                encontrados.add(uname)
                actualizados += 1

        # Los que NO regresaron (cuenta inexistente/privada): marcarlos como
        # intentados para no reprocesarlos en la próxima corrida.
        no_encontrados = 0
        for u_lower, id_usuario in mapa.items():
            if u_lower not in encontrados:
                marcar_intentado(id_usuario)
                no_encontrados += 1

        # Costo: se cobra por perfil devuelto
        if cobrar(len(items) * COST_PER_PROFILE):
            log(f"  Actualizados {actualizados}, sin datos {no_encontrados}", "")
            log(f"  💰 Total: ${total_cost:.2f}", "💰")
            log("COSTO MÁXIMO ($5.00). CAMBIA TU API KEY Y VUELVE A EJECUTAR.", "🔑")
            return

        total_procesados += len(usernames)
        log(f"  ✅ Actualizados {actualizados} | Sin datos {no_encontrados} | 💰 Total: ${total_cost:.2f}", "")

        await asyncio.sleep(0.5)

    print("\n" + "="*70)
    log("PROCESO TERMINADO", "✅")
    if TEST_MODE:
        log("Era MODO PRUEBA. Si los datos se ven bien, pon TEST_MODE=False.", "🧪")
    log(f"Procesados: {total_procesados} | Costo: ${total_cost:.2f}", "📊")
    print("="*70 + "\n")

if __name__ == "__main__":
    asyncio.run(main())
