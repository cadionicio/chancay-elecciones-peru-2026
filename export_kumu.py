#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
EXPORT KUMU - TOP 100 ACTORES MÁS POTENCIALES (FIMI PERÚ)  ·  v2
================================================================================
Propósito: Exportar los 100 actores con mayor FIMI score para análisis en Kumu.io
Autor: Equipo FIMI

MEJORAS v2 (tras corregir los 5 modelos):
  1) El sentimiento/stance ya NO se saca con un JOIN frágil (que tomaba una
     sola interacción al azar). Ahora los COMPONENTES del score
     (sentimiento, coordinación, influencia, narrativas en 0..100) se leen
     del JSON consolidado en ana_metricas_fimi.datos_adicionales.
  2) Se expone el DESGLOSE FIMI completo en cada nodo de Kumu -> permite ver
     POR QUÉ un actor es de alto riesgo (no solo el número final).
  3) Las conexiones usan el peso_real (0..1) guardado en datos_adicionales
     de ana_aristas_red, no el entero escalado x100.
  4) 'autenticidad' se etiqueta con claridad (1=auténtico, 0=sospechoso).

Salida (en outputs/):
  - kumu_elements.csv      Actores con metadatos + desglose FIMI
  - kumu_connections.csv   Relaciones entre los 100 (peso real)
  - kumu_data.json         Backup JSON completo
  - kumu_map.json          Formato nativo Kumu (RECOMENDADO; colores + tamaños)
================================================================================
"""
import sqlite3
import pandas as pd
import json
from datetime import datetime

# ==================== CONFIGURACIÓN ====================
DB_PATH = 'database/monitoreo.db'
TOP_N_ACTORES = 100
OUTPUT_DIR = 'outputs/'


def _parse_detalles(js):
    """Extrae componentes FIMI del JSON datos_adicionales de ana_metricas_fimi."""
    try:
        d = json.loads(js) if js else {}
    except Exception:
        d = {}
    return {
        'sentimiento': float(d.get('sentimiento', 0) or 0),
        'coordinacion': float(d.get('coordinacion', 0) or 0),
        'influencia': float(d.get('influencia', 0) or 0),
        'narrativas': float(d.get('narrativas', 0) or 0),
        'url': d.get('url', 'N/A'),
    }


def _peso_real(js, peso_int):
    """Obtiene peso_real (0..1) de datos_adicionales; si no, usa el entero/100."""
    try:
        d = json.loads(js) if js else {}
        if 'peso_real' in d:
            return float(d['peso_real'])
    except Exception:
        pass
    return float(peso_int) / 100.0


print("\n" + "=" * 80)
print(f"EXPORT KUMU - TOP {TOP_N_ACTORES} ACTORES MÁS POTENCIALES (FIMI SCORE)  ·  v2")
print("=" * 80)
print(f"Base de datos: {DB_PATH}\n")

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row

# ==================== PASO 1: TOP 20 ACTORES ====================
print("📥 PASO 1: Extrayendo TOP 100 ACTORES por FIMI Score...")
try:
    df = pd.read_sql_query(f"""
        SELECT
            da.id_actor,
            da.nombre AS autor,
            da.tipo,
            da.plataforma AS fuente,
            da.ubicacion,
            da.es_oficial,
            da.fecha_deteccion,
            amf.puntuacion_fimi_general AS fimi_score,
            amf.autenticidad_cuenta,
            amf.ratio_coordinacion,
            amf.indice_transparencia,
            amf.datos_adicionales AS fimi_detalles,
            COALESCE(anr.puntuacion_pagerank, 0) AS pagerank,
            COALESCE(anr.grado_conexiones, 0) AS grado,
            COALESCE(anr.id_comunidad, 0) AS comunidad,
            (SELECT COUNT(*) FROM fact_interacciones WHERE id_actor = da.id_actor) AS num_interacciones
        FROM dim_actores da
        JOIN ana_metricas_fimi amf ON da.id_actor = amf.id_actor
        LEFT JOIN ana_nodos_red anr ON da.id_actor = anr.id_actor
        WHERE amf.puntuacion_fimi_general > 0
        ORDER BY amf.puntuacion_fimi_general DESC
        LIMIT ?
    """, conn, params=(TOP_N_ACTORES,))

    if len(df) == 0:
        print("   ❌ No hay actores con FIMI > 0. ¿Corriste mod_fimi?")
        conn.close()
        exit(1)

    # desglosar componentes FIMI desde el JSON
    detalles = df['fimi_detalles'].apply(_parse_detalles)
    df['c_sentimiento'] = detalles.apply(lambda x: x['sentimiento'])
    df['c_coordinacion'] = detalles.apply(lambda x: x['coordinacion'])
    df['c_influencia'] = detalles.apply(lambda x: x['influencia'])
    df['c_narrativas'] = detalles.apply(lambda x: x['narrativas'])
    df['url_top'] = detalles.apply(lambda x: x['url'])

    print(f"   ✅ {len(df)} actores extraídos")
    print(f"   Plataformas: {', '.join(df['fuente'].unique())}")
    print(f"   Rango FIMI: {df['fimi_score'].min():.2f} - {df['fimi_score'].max():.2f}")
except Exception as e:
    print(f"   ❌ ERROR en PASO 1: {e}")
    conn.close()
    exit(1)

ids_top = set(int(x) for x in df['id_actor'].tolist())

# ==================== PASO 2: CONEXIONES ENTRE LOS 20 ====================
print("\n📥 PASO 2: Extrayendo CONEXIONES (solo entre los 100)...")
try:
    placeholders = ','.join('?' * len(ids_top))
    params = list(ids_top) + list(ids_top)
    df_con = pd.read_sql_query(f"""
        SELECT
            aar.id_actor_origen AS from_actor,
            aar.id_actor_destino AS to_actor,
            aar.peso AS peso_int,
            aar.tipo_conexion AS relationship,
            aar.datos_adicionales AS aristas_detalles,
            da1.nombre AS from_nombre,
            da2.nombre AS to_nombre
        FROM ana_aristas_red aar
        JOIN dim_actores da1 ON aar.id_actor_origen = da1.id_actor
        JOIN dim_actores da2 ON aar.id_actor_destino = da2.id_actor
        WHERE aar.id_actor_origen IN ({placeholders})
          AND aar.id_actor_destino IN ({placeholders})
        ORDER BY aar.peso DESC
    """, conn, params=params)

    if len(df_con) > 0:
        df_con['weight'] = df_con.apply(
            lambda r: round(_peso_real(r['aristas_detalles'], r['peso_int']), 4), axis=1)
        print(f"   ✅ {len(df_con)} conexiones entre los 100")
        print(f"   Peso real promedio: {df_con['weight'].mean():.3f} | máx: {df_con['weight'].max():.3f}")
    else:
        print("   ⚠️  Sin conexiones entre estos 20 (puede pasar si su señal de red es baja)")
except Exception as e:
    print(f"   ⚠️  ADVERTENCIA en PASO 2: {e}")
    df_con = pd.DataFrame()

# ==================== PASO 3: CSV ====================
print("\n📝 PASO 3: Creando CSV...")
csv_el = df[['id_actor', 'autor', 'tipo', 'fuente', 'fimi_score',
             'c_sentimiento', 'c_coordinacion', 'c_influencia', 'c_narrativas',
             'autenticidad_cuenta', 'indice_transparencia', 'ratio_coordinacion',
             'pagerank', 'grado', 'comunidad', 'num_interacciones']].copy()
csv_el.columns = ['id', 'Label', 'Type', 'Plataforma', 'FIMI_Score',
                  'Sentimiento', 'Coordinacion', 'Influencia', 'Narrativas',
                  'Autenticidad', 'Transparencia', 'Ratio_Coord',
                  'PageRank', 'Grado', 'Comunidad', 'Interacciones']
csv_el_path = f'{OUTPUT_DIR}kumu_elements.csv'
csv_el.to_csv(csv_el_path, index=False, encoding='utf-8')
print(f"   ✅ {csv_el_path}")

csv_con_path = None
if len(df_con) > 0:
    csv_con = df_con[['from_actor', 'to_actor', 'relationship', 'weight']].copy()
    csv_con.columns = ['From', 'To', 'Relationship', 'Weight']
    csv_con_path = f'{OUTPUT_DIR}kumu_connections.csv'
    csv_con.to_csv(csv_con_path, index=False, encoding='utf-8')
    print(f"   ✅ {csv_con_path}")

# ==================== PASO 4: JSON COMPLETO ====================
print("\n📝 PASO 4: Creando JSON completo...")
elementos_json = []
for _, r in df.iterrows():
    elementos_json.append({
        "id": f"actor_{r['id_actor']}",
        "label": r['autor'],
        "type": r['tipo'],
        "plataforma": r['fuente'],
        "fimi_score": round(float(r['fimi_score']), 2),
        "componentes": {
            "sentimiento": round(float(r['c_sentimiento']), 1),
            "coordinacion": round(float(r['c_coordinacion']), 1),
            "influencia": round(float(r['c_influencia']), 1),
            "narrativas": round(float(r['c_narrativas']), 1),
        },
        "autenticidad": round(float(r['autenticidad_cuenta']), 2),
        "transparencia": round(float(r['indice_transparencia']), 2),
        "pagerank": round(float(r['pagerank']), 6),
        "grado_conexiones": int(r['grado']),
        "comunidad": int(r['comunidad']),
        "interacciones": int(r['num_interacciones']),
        "url_principal": r['url_top'],
    })

conexiones_json = []
for _, r in df_con.iterrows() if len(df_con) > 0 else []:
    conexiones_json.append({
        "from": f"actor_{int(r['from_actor'])}",
        "to": f"actor_{int(r['to_actor'])}",
        "type": r['relationship'],
        "weight": round(float(r['weight']), 4),
    })

kumu_data = {
    "version": "2.0",
    "project": {
        "title": "FIMI Perú - Top 100 Actores Más Potenciales",
        "description": "Investigación sobre Interferencia Extranjera (FIMI) - Elecciones Perú 2026",
        "created": datetime.now().isoformat(),
        "author": "Equipo FIMI",
    },
    "elements": elementos_json,
    "connections": conexiones_json,
    "metadata": {
        "total_actores": len(df),
        "total_conexiones": len(df_con),
        "fimi_promedio": round(float(df['fimi_score'].mean()), 2),
        "fimi_minimo": round(float(df['fimi_score'].min()), 2),
        "fimi_maximo": round(float(df['fimi_score'].max()), 2),
        "plataformas": df['fuente'].unique().tolist(),
        "riesgo_alto_count": int((df['fimi_score'] > 60).sum()),
        "riesgo_critico_count": int((df['fimi_score'] > 80).sum()),
    }
}
json_path = f'{OUTPUT_DIR}kumu_data.json'
with open(json_path, 'w', encoding='utf-8') as f:
    json.dump(kumu_data, f, ensure_ascii=False, indent=2)
print(f"   ✅ {json_path}")

# ==================== PASO 5: KUMU NATIVO ====================
print("\n📝 PASO 5: Creando Kumu nativo (colores + tamaños + desglose)...")
kumu_native = {"elements": [], "connections": []}
for _, r in df.iterrows():
    fimi = float(r['fimi_score'])
    if fimi < 20:   color = '#2ecc71'
    elif fimi < 40: color = '#f1c40f'
    elif fimi < 60: color = '#e67e22'
    elif fimi < 80: color = '#e74c3c'
    else:           color = '#c0392b'
    auten = float(r['autenticidad_cuenta'])
    kumu_native["elements"].append({
        "id": f"actor_{r['id_actor']}",
        "label": str(r['autor'])[:50],
        "type": r['tipo'],
        "color": color,
        "size": max(12, min(60, 12 + (fimi / 100) * 48)),  # rango menor: 100 nodos no saturan
        "properties": {
            "Autor": r['autor'],
            "Plataforma": str(r['fuente']).upper(),
            "FIMI Score": f"{fimi:.1f}",
            "-- Componentes --": "",
            "Sentimiento (pro-China)": f"{float(r['c_sentimiento']):.0f}/100",
            "Coordinacion": f"{float(r['c_coordinacion']):.0f}/100",
            "Influencia (red)": f"{float(r['c_influencia']):.0f}/100",
            "Narrativas": f"{float(r['c_narrativas']):.0f}/100",
            "-- Conducta --": "",
            "Autenticidad": f"{auten:.2f} ({'sospechoso' if auten < 0.5 else 'normal'})",
            "Transparencia": f"{float(r['indice_transparencia']):.2f}",
            "Conexiones": int(r['grado']),
            "Interacciones": int(r['num_interacciones']),
            "URL principal": r['url_top'],
        }
    })

for _, r in df_con.iterrows() if len(df_con) > 0 else []:
    kumu_native["connections"].append({
        "from": f"actor_{int(r['from_actor'])}",
        "to": f"actor_{int(r['to_actor'])}",
        "type": r['relationship'],
        "strength": round(float(r['weight']), 4),
    })

kumu_native_path = f'{OUTPUT_DIR}kumu_map.json'
with open(kumu_native_path, 'w', encoding='utf-8') as f:
    json.dump(kumu_native, f, ensure_ascii=False, indent=2)
print(f"   ✅ {kumu_native_path} (RECOMENDADO PARA KUMU)")

# ==================== PASO 6: RESUMEN EJECUTIVO ====================
print("\n" + "=" * 80)
print("📊 RESUMEN EJECUTIVO - TOP 100 ACTORES")
print("=" * 80)

print(f"\n👥 DISTRIBUCIÓN POR PLATAFORMA:")
for plat, count in df['fuente'].value_counts().items():
    print(f"   {str(plat).upper():<15} {count:>2} actores ({count/len(df)*100:>5.1f}%)")

print(f"\n⚠️ RIESGO FIMI:")
for lo, hi, label in [(80, 101, "🔴 CRÍTICO (>80)"), (60, 80, "🔴 ROJO (60-80)"),
                      (40, 60, "🟠 NARANJA (40-60)"), (20, 40, "🟡 AMARILLO (20-40)"),
                      (0, 20, "🟢 VERDE (<20)")]:
    n = int(((df['fimi_score'] >= lo) & (df['fimi_score'] < hi)).sum())
    if n > 0:
        print(f"   {label:<22} {n:>2} actores")

print(f"\n🎯 TOP 15 — con desglose de componentes:")
print(f"\n{'#':<3}{'Autor':<28}{'FIMI':>6} | {'Sent':>5}{'Coord':>6}{'Infl':>6}{'Narr':>6}")
print("-" * 70)
for i, (_, r) in enumerate(df.nlargest(15, 'fimi_score').iterrows(), 1):
    print(f"{i:<3}{str(r['autor'])[:27]:<28}{r['fimi_score']:>6.1f} | "
          f"{r['c_sentimiento']:>5.0f}{r['c_coordinacion']:>6.0f}"
          f"{r['c_influencia']:>6.0f}{r['c_narrativas']:>6.0f}")

print(f"\n📈 MÉTRICAS GLOBALES:")
print(f"   FIMI promedio: {df['fimi_score'].mean():.2f} | mediana: {df['fimi_score'].median():.2f}")
print(f"   Actores FIMI > 60: {int((df['fimi_score'] > 60).sum())} | > 80: {int((df['fimi_score'] > 80).sum())}")
print(f"   Conexiones entre los 100: {len(df_con)}")

# ==================== INSTRUCCIONES ====================
print("\n" + "=" * 80)
print("🚀 IMPORTAR EN KUMU.IO")
print("=" * 80)
print(f"""
1. https://kumu.io  ->  nuevo MAPA
2. Menu -> Import -> JSON -> sube  kumu_map.json
3. Espera (procesa {len(df)} actores + {len(df_con)} conexiones)
4. Save Changes

Cada nodo muestra el DESGLOSE FIMI (sentimiento/coordinacion/influencia/
narrativas) -> permite explicar POR QUÉ un actor es de alto riesgo.
""")

print("📂 ARCHIVOS GENERADOS:")
print(f"   ✅ {csv_el_path}")
if csv_con_path:
    print(f"   ✅ {csv_con_path}")
print(f"   ✅ {json_path}")
print(f"   ✅ {kumu_native_path}")
print("\n" + "=" * 80)
print("✅ EXPORT COMPLETADO - v2")
print("=" * 80 + "\n")

conn.close()