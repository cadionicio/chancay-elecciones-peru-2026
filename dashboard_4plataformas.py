import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime
import sqlite3

# Conexión a la base de datos
conn = sqlite3.connect('database/monitoreo.bd')

print("\n" + "="*80)
print("DIAGNÓSTICO: Revisando formatos de fecha en raw_tweets")
print("="*80)

# Primero, veamos qué hay en raw_tweets
df_test = pd.read_sql_query("""
    SELECT fecha_creacion, COUNT(*) as total
    FROM raw_tweets
    GROUP BY fecha_creacion
    LIMIT 5
""", conn)

print("\nMuestras de fechas en raw_tweets:")
print(df_test)

# Contar tweets por año
df_years = pd.read_sql_query("""
    SELECT 
        CAST(strftime('%Y', fecha_creacion) AS INTEGER) as año,
        COUNT(*) as total
    FROM raw_tweets
    GROUP BY año
    ORDER BY año
""", conn)

print("\n📊 Tweets por año:")
print(df_years)

# ============================================================================
# CONSULTAR DATOS DE LAS 4 PLATAFORMAS (2026)
# ============================================================================

print(f"\n" + "="*80)
print("EXTRAYENDO DATOS DE LAS 4 PLATAFORMAS (2026)")
print("="*80)

# TWITTER - Usando CAST para convertir fecha
df_twitter = pd.read_sql_query("""
    SELECT 
        DATE(fecha_creacion) as fecha, 
        COUNT(*) as tweets
    FROM raw_tweets
    WHERE CAST(strftime('%Y', fecha_creacion) AS INTEGER) = 2026
    GROUP BY DATE(fecha_creacion)
    ORDER BY fecha ASC
""", conn)

print(f"\n✅ Twitter: {len(df_twitter)} días con tweets, Total: {df_twitter['tweets'].sum() if len(df_twitter) > 0 else 0}")
if len(df_twitter) > 0:
    print(f"   Fechas: {df_twitter['fecha'].min()} a {df_twitter['fecha'].max()}")

# YOUTUBE
df_youtube = pd.read_sql_query("""
    SELECT 
        DATE(fecha_publicacion) as fecha, 
        COUNT(*) as videos
    FROM raw_videos_youtube
    WHERE CAST(strftime('%Y', fecha_publicacion) AS INTEGER) = 2026
    GROUP BY DATE(fecha_publicacion)
    ORDER BY fecha ASC
""", conn)

print(f"✅ YouTube: {len(df_youtube)} días con videos, Total: {df_youtube['videos'].sum() if len(df_youtube) > 0 else 0}")
if len(df_youtube) > 0:
    print(f"   Fechas: {df_youtube['fecha'].min()} a {df_youtube['fecha'].max()}")

# TIKTOK
df_tiktok = pd.read_sql_query("""
    SELECT 
        DATE(fecha_publicacion) as fecha, 
        COUNT(*) as videos
    FROM raw_videos_tiktok
    WHERE CAST(strftime('%Y', fecha_publicacion) AS INTEGER) = 2026
    GROUP BY DATE(fecha_publicacion)
    ORDER BY fecha ASC
""", conn)

print(f"✅ TikTok: {len(df_tiktok)} días con videos, Total: {df_tiktok['videos'].sum() if len(df_tiktok) > 0 else 0}")
if len(df_tiktok) > 0:
    print(f"   Fechas: {df_tiktok['fecha'].min()} a {df_tiktok['fecha'].max()}")

# NEWS
df_news = pd.read_sql_query("""
    SELECT 
        DATE(fecha_publicacion) as fecha, 
        COUNT(*) as articulos
    FROM raw_articulos_noticias
    WHERE CAST(strftime('%Y', fecha_publicacion) AS INTEGER) = 2026
    GROUP BY DATE(fecha_publicacion)
    ORDER BY fecha ASC
""", conn)

print(f"✅ News: {len(df_news)} días con artículos, Total: {df_news['articulos'].sum() if len(df_news) > 0 else 0}")
if len(df_news) > 0:
    print(f"   Fechas: {df_news['fecha'].min()} a {df_news['fecha'].max()}")

# ============================================================================
# CREAR TIMELINE CONSOLIDADO
# ============================================================================

print(f"\n" + "="*80)
print("CREANDO TIMELINE CONSOLIDADO")
print("="*80)

# Obtener todas las fechas únicas
all_dates = sorted(set(
    list(df_twitter['fecha'].dropna()) + 
    list(df_youtube['fecha'].dropna()) + 
    list(df_tiktok['fecha'].dropna()) + 
    list(df_news['fecha'].dropna())
))

if len(all_dates) == 0:
    print("❌ ERROR: No hay fechas válidas en 2026")
    conn.close()
    exit()

df_timeline = pd.DataFrame({'fecha': pd.to_datetime(all_dates)})

# Crear diccionarios
df_twitter_dict = dict(zip(pd.to_datetime(df_twitter['fecha']), df_twitter['tweets'])) if len(df_twitter) > 0 else {}
df_youtube_dict = dict(zip(pd.to_datetime(df_youtube['fecha']), df_youtube['videos'])) if len(df_youtube) > 0 else {}
df_tiktok_dict = dict(zip(pd.to_datetime(df_tiktok['fecha']), df_tiktok['videos'])) if len(df_tiktok) > 0 else {}
df_news_dict = dict(zip(pd.to_datetime(df_news['fecha']), df_news['articulos'])) if len(df_news) > 0 else {}

# Mapear valores
df_timeline['Twitter'] = df_timeline['fecha'].map(df_twitter_dict).fillna(0).astype(int)
df_timeline['YouTube'] = df_timeline['fecha'].map(df_youtube_dict).fillna(0).astype(int)
df_timeline['TikTok'] = df_timeline['fecha'].map(df_tiktok_dict).fillna(0).astype(int)
df_timeline['News'] = df_timeline['fecha'].map(df_news_dict).fillna(0).astype(int)

print(f"\n✅ Timeline consolidado: {len(df_timeline)} días únicos")

# ============================================================================
# CREAR DASHBOARD CON 4 SUBPLOTS
# ============================================================================

fig, axes = plt.subplots(2, 2, figsize=(18, 10))
fig.suptitle('Dashboard Multi-Plataforma 2026 - Timeline por Plataforma', 
             fontsize=16, fontweight='bold', y=0.995)

plataformas = ['Twitter', 'YouTube', 'TikTok', 'News']
colores = {
    'Twitter': '#1f77b4',
    'YouTube': '#d62728',
    'TikTok': '#ff7f0e',
    'News': '#2ca02c'
}

axes_flat = axes.flatten()

for idx, plat in enumerate(plataformas):
    ax = axes_flat[idx]
    
    # Graficar
    ax.plot(df_timeline['fecha'], df_timeline[plat], 
            marker='o', linewidth=2.5, markersize=4, 
            color=colores[plat], label=plat, alpha=0.85)
    
    # Relleno bajo la curva
    ax.fill_between(df_timeline['fecha'], df_timeline[plat], 
                     alpha=0.2, color=colores[plat])
    
    # Línea de promedio
    promedio = df_timeline[plat].mean()
    ax.axhline(y=promedio, color='gray', linestyle='--', 
               linewidth=1.5, alpha=0.5, label=f'Promedio: {promedio:.1f}')
    
    # Configurar ejes
    ax.set_title(f'{plat} - {int(df_timeline[plat].sum())} items totales', 
                fontweight='bold', fontsize=12)
    ax.set_ylabel('Cantidad de items', fontsize=11)
    ax.grid(True, alpha=0.3, linestyle=':')
    ax.set_axisbelow(True)
    ax.legend(fontsize=10, loc='upper left')
    ax.set_facecolor('#f8f9fa')
    
    # Configurar X-axis con MESES
    # Obtener fechas únicas por mes
    df_timeline['mes'] = df_timeline['fecha'].dt.to_period('M')
    meses_unicos = df_timeline['mes'].unique()
    
    # Posiciones de los meses
    positions = []
    labels = []
    for mes in meses_unicos:
        # Encontrar el índice del primer día de cada mes
        mask = df_timeline['mes'] == mes
        pos = np.where(mask)[0][0]
        positions.append(pos)
        # Formato: "Ene 2026", "Feb 2026", etc.
        labels.append(mes.strftime('%b %Y'))
    
    ax.set_xticks(positions)
    ax.set_xticklabels(labels, rotation=45, ha='right', fontsize=10)

plt.tight_layout()
plt.savefig('dashboard_4plataformas.png', dpi=300, bbox_inches='tight')
plt.show()

print(f"\n✅ Dashboard guardado como: dashboard_4plataformas.png")

# ============================================================================
# ESTADÍSTICAS FINALES
# ============================================================================

print(f"\n" + "="*80)
print("📊 ESTADÍSTICAS FINALES (2026)")
print("="*80 + "\n")

for plat in plataformas:
    datos = df_timeline[plat]
    total = int(datos.sum())
    promedio = datos.mean()
    maximo = int(datos.max())
    minimo = int(datos.min())
    
    print(f"{plat:12} │ Total: {total:6,} │ Promedio: {promedio:6.1f}/día │ Máx: {maximo:5,} │ Mín: {minimo:3,}")

# Tabla resumida
print(f"\n" + "="*80)
print("RESUMEN")
print("="*80)

totales = {plat: int(df_timeline[plat].sum()) for plat in plataformas}
suma_total = sum(totales.values())

for plat in plataformas:
    porcentaje = (totales[plat] / suma_total * 100) if suma_total > 0 else 0
    print(f"{plat:12} → {totales[plat]:6,} items ({porcentaje:5.1f}%)")

print(f"{'─'*40}")
print(f"{'TOTAL':12} → {suma_total:6,} items (100.0%)")

# ============================================================================
# INSIGHTS
# ============================================================================

print(f"\n" + "="*80)
print("💡 INSIGHTS")
print("="*80)

plat_dominante = max(totales.items(), key=lambda x: x[1])
print(f"\n🔥 Plataforma dominante: {plat_dominante[0]} ({plat_dominante[1]:,} items)")

print(f"\n📅 Período cubierto:")
print(f"   • Inicio: {df_timeline['fecha'].min().strftime('%d de %B de %Y')}")
print(f"   • Fin: {df_timeline['fecha'].max().strftime('%d de %B de %Y')}")
print(f"   • Días con datos: {len(df_timeline)}")

print(f"\n✅ Análisis completado exitosamente")

conn.close()
