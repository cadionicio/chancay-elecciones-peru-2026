#!/usr/bin/env python3
"""
ACTUALIZADOR DE USUARIOS DE TWITTER CON APIFY (PLAN GRATIS)

Actualiza en raw_usuarios_twitter:
  - cantidad_seguidores  <- sub_count
  - cantidad_siguiendo   <- friends
  - cantidad_tweets      <- statuses_count
  - fecha_creacion_cuenta<- created_at
  - ubicacion   (solo si está vacía) <- location
  - descripcion (solo si está vacía) <- desc

Actor: data-slayer/twitter-user  (BUSCA POR USERNAME, un usuario por run)

IMPORTANTE: este actor SOLO acepta username. NO acepta ID.
Si se le pasa un ID, devuelve un perfil por defecto (Elon Musk) -> datos basura.
Por eso este script:
  - busca por nombre_usuario
  - VERIFICA que el perfil devuelto coincide; si no, NO guarda.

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
APIFY_TOKEN = obtener_clave("APIFY_TOKEN_TWITTER")  # definida en .env
DB_PATH = "database/monitoreo.db"          # Ruta a tu base de datos

TWITTER_ACTOR = "data-slayer~twitter-user"
INPUT_FIELD = "username"                   # este actor solo acepta username

COST_PER_RESULT = 0.0015
MAX_COST_WARNING = 4.50

TEST_MODE = False      # primero prueba con pocos; luego ponlo en False
TEST_LIMIT = 5

total_cost = 0.0
total_results = 0
muestra_guardada = False

# ============================================================================
# HELPERS
# ============================================================================

def log(msg, emoji=""):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {emoji} {msg}")

def connect_db():
    return sqlite3.connect(DB_PATH)

def add_cost(cantidad):
    global total_cost, total_results
    cost = cantidad * COST_PER_RESULT
    total_cost += cost
    total_results += cantidad
    log(f"+${cost:.4f} (Total: ${total_cost:.2f})", "💰")
    if total_cost >= MAX_COST_WARNING:
        log(f"ALERTA: ${total_cost:.2f}. Al llegar a $5 CAMBIA API KEY", "⚠️")
    return total_cost >= 5.0

def first_value(data, claves, default=0):
    for k in claves:
        if k in data and data[k] is not None:
            return data[k]
    return default

# ============================================================================
# BASE DE DATOS
# ============================================================================

def get_users_to_update(limit=5000):
    """Usuarios con los 3 contadores en cero. Trae el nombre_usuario (handle)."""
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, nombre_usuario, ubicacion, descripcion
        FROM raw_usuarios_twitter
        WHERE cantidad_seguidores = 0
          AND cantidad_siguiendo = 0
          AND cantidad_tweets = 0
        LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return rows

def update_user_db(db_id, data):
    seguidores  = first_value(data, ["sub_count", "followers", "followersCount"], 0) or 0
    siguiendo   = first_value(data, ["friends", "following", "followingCount"], 0) or 0
    tweets      = first_value(data, ["statuses_count", "statusesCount", "tweetsCount"], 0) or 0
    creacion    = first_value(data, ["created_at", "createdAt", "joinDate"], None)
    ubicacion   = first_value(data, ["location"], "") or ""
    descripcion = first_value(data, ["desc", "description", "bio"], "") or ""

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE raw_usuarios_twitter
        SET cantidad_seguidores = ?,
            cantidad_siguiendo = ?,
            cantidad_tweets = ?,
            fecha_creacion_cuenta = ?,
            ubicacion = CASE
                WHEN (ubicacion IS NULL OR ubicacion = '') THEN ?
                ELSE ubicacion END,
            descripcion = CASE
                WHEN (descripcion IS NULL OR descripcion = '') THEN ?
                ELSE descripcion END,
            fecha_actualizacion = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (seguidores, siguiendo, tweets, creacion, ubicacion, descripcion, db_id))
    conn.commit()
    conn.close()

    log(f"  Seg: {seguidores:,} | Sig: {siguiendo:,} | Tweets: {tweets:,} | Creada: {creacion}", "📊")

# ============================================================================
# APIFY (un usuario por run)
# ============================================================================

async def scrape_one_user(client, username):
    global muestra_guardada
    try:
        input_data = {INPUT_FIELD: username}
        actor_client = client.actor(TWITTER_ACTOR)
        run = await actor_client.call(run_input=input_data)
        if run is None:
            return None
        dataset = client.dataset(run.default_dataset_id)
        items = (await dataset.list_items()).items

        if items and not muestra_guardada:
            try:
                with open("muestra_twitter.json", "w", encoding="utf-8") as f:
                    json.dump(items[0], f, ensure_ascii=False, indent=2)
                log("  (Guardé muestra_twitter.json)", "📄")
            except Exception:
                pass
            muestra_guardada = True

        return items[0] if items else None
    except Exception as e:
        log(f"Error: {str(e)[:140]}", "❌")
        return None

# ============================================================================
# MAIN
# ============================================================================

async def main():
    print("\n" + "="*70)
    print("  ACTUALIZADOR DE USUARIOS TWITTER (POR USERNAME)")
    print("="*70 + "\n")

    if not APIFY_TOKEN or APIFY_TOKEN == "apify_api_xxxxxxxxxxxxx":
        log("ERROR: Configura APIFY_TOKEN primero", "❌")
        return

    if TEST_MODE:
        log(f"MODO PRUEBA: solo {TEST_LIMIT} usuarios. Pon TEST_MODE=False para todo.", "🧪")

    client = ApifyClientAsync(APIFY_TOKEN)

    users = get_users_to_update(limit=5000)
    log(f"Encontrados {len(users)} usuarios para actualizar", "")
    if not users:
        log("No hay nada que actualizar.", "✅")
        return

    if TEST_MODE:
        users = users[:TEST_LIMIT]

    for idx, (db_id, nombre_usuario, ubic, desc) in enumerate(users, 1):
        if total_cost >= 5.0:
            log("COSTO MÁXIMO ($5.00). CAMBIA API KEY Y VUELVE A EJECUTAR", "🔑")
            return

        username = (nombre_usuario or "").strip()
        if not username:
            continue

        log(f"\n[{idx}/{len(users)}] 📍 {username}", "")

        item = await scrape_one_user(client, username)

        if item:
            # PROTECCIÓN: el perfil devuelto debe coincidir con el pedido.
            devuelto = str(item.get("profile", "")).strip().lower()
            if devuelto and devuelto != username.lower():
                log(f"  ⚠️  Devolvió '{devuelto}' en vez de '{username}'. NO se guarda.", "⚠️")
            else:
                update_user_db(db_id, item)
            if add_cost(1):
                return
        else:
            log("  Sin datos para este usuario", "⚠️")

        await asyncio.sleep(0.5)

    print("\n" + "="*70)
    log("PROCESO TERMINADO", "✅")
    if TEST_MODE:
        log("Era MODO PRUEBA. Si los datos se ven bien y distintos por usuario,", "🧪")
        log("pon TEST_MODE=False y vuelve a ejecutar.", "🧪")
    log(f"Procesados: {total_results} | Costo: ${total_cost:.2f}", "📊")
    print("="*70 + "\n")

if __name__ == "__main__":
    asyncio.run(main())