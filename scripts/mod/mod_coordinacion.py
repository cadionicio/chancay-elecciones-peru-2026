#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MOD_COORDINACION.PY - Detección de campaña coordinada (v3 - PRECISIÓN MEJORADA)
==============================================================================
ENFOQUE NUEVO: agrupar por CONTENIDO primero, luego analizar el tiempo.

PROBLEMAS DE LA VERSIÓN ANTERIOR (corregidos):
  1) BINNING DE BLOQUES FIJOS: agrupaba por bloques de 30 min alineados
     al reloj (13:00-13:30, 13:30-14:00). Dos posts a las 13:29 y 13:31
     caían en bloques distintos -> coordinación perdida en los bordes.
  2) AGRUPABA POR TIEMPO PRIMERO: metía en la misma ventana posts sin
     relación de contenido, solo por caer en el mismo bloque -> ruido.
  3) NO DETECTABA COPY-PASTE: la coordinación FIMI típica es N cuentas
     publicando texto casi idéntico en fechas distintas. El binning
     temporal estrecho se lo perdía.
  4) SIN FALLBACK: si no había sentence-transformers, similitud=0 y no
     detectaba nada.

CÓMO FUNCIONA AHORA:
  PASO 1: precalcular representación de contenido de cada post
          (embeddings en batch, o tokens para Jaccard si no hay modelo).
  PASO 2: CLUSTERING GREEDY por similitud de contenido. Cada cluster es
          cohesivo respecto a una semilla (no encadena A~B~C), lo que evita
          el "todos con todos".
  PASO 3: por cada cluster con >=2 ACTORES DISTINTOS, analizar:
            - dispersión temporal (delta medio entre publicaciones)
            - similitud media de contenido
            - URLs/hashtags compartidos (Jaccard)
  PASO 4: clasificar el tipo de coordinación:
            - 'temporal'  : similar + ventana estrecha (burst)  [MÁS sospechoso]
            - 'mensaje'   : casi idéntico, cualquier fecha (copy-paste)
            - 'none'      : no cumple criterios
  PASO 5: confianza_fimi compuesta y RE-EJECUTABLE (limpia tabla al inicio).

Usa solo campos reales de fact_interacciones:
  id_actor, texto_procesado, fecha (publicación REAL), urls, hashtags.
Escribe en ana_eventos_coordinacion (mismas columnas de siempre).
"""
import sys, os, sqlite3, json, logging, math, re
from datetime import datetime
from collections import defaultdict
from statistics import mean
import unicodedata
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    from sentence_transformers import SentenceTransformer, util
    _HAY_ST = True
except ImportError:
    _HAY_ST = False


# ===================== PARÁMETROS DEL MODELO =====================
UMBRAL_SIMILITUD   = 0.72   # similitud de contenido para considerar "mismo mensaje"
UMBRAL_IDENTICO    = 0.90   # >= esto = copy-paste casi literal
VENTANA_BURST_MIN  = 360    # <= 6h entre posts del cluster = burst temporal
UMBRAL_TIMING_MIN  = 60     # <= 60 min = timing muy apretado (señal fuerte)
MIN_ACTORES        = 2      # coordinación = al menos 2 actores DISTINTOS
MAX_CLUSTER        = 200    # tope de tamaño de cluster (evita degenerados)
MIN_TOKENS_TEXTO   = 4      # textos con < N tokens se ignoran (poco fiables)


class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (np.floating, np.float32, np.float64)): return float(obj)
        if isinstance(obj, (np.integer, np.int32, np.int64)): return int(obj)
        if isinstance(obj, np.ndarray): return obj.tolist()
        return super().default(obj)


class CoordinacionLogger:
    def __init__(self):
        os.makedirs('logs', exist_ok=True)
        h = logging.FileHandler('logs/coordinacion_audit.log', encoding='utf-8')
        h.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        self.logger = logging.getLogger('CoordinacionFIMI')
        self.logger.setLevel(logging.INFO)
        if not self.logger.handlers:
            self.logger.addHandler(h)
    def info(self, m):  self.logger.info(m);  print(f"INFO - {m}")
    def warning(self, m): self.logger.warning(m); print(f"WARNING - {m}")
    def error(self, m): self.logger.error(m); print(f"ERROR - {m}")


def _normalizar(texto):
    if not texto:
        return ""
    t = texto.lower()
    t = ''.join(c for c in unicodedata.normalize('NFD', t)
                if unicodedata.category(c) != 'Mn')
    return t


def _tokens(texto):
    """Tokens alfanuméricos (>=3 chars) para Jaccard / verificación."""
    norm = _normalizar(texto)
    return set(w for w in re.findall(r'\b\w{3,}\b', norm))


class ModeloCoordinacion:
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.logger = CoordinacionLogger()
        self.model_embedding = None
        if _HAY_ST:
            try:
                self.logger.info("Cargando SentenceTransformer (all-MiniLM-L6-v2)...")
                self.model_embedding = SentenceTransformer('all-MiniLM-L6-v2')
                self.logger.info("Embeddings cargados (similitud semantica)")
            except Exception as e:
                self.logger.warning(f"Embeddings no disponibles: {str(e)[:60]}")
        else:
            self.logger.warning("sentence-transformers no instalado; uso Jaccard de tokens (fallback)")
        self.stats = {'posts_validos': 0, 'clusters': 0, 'eventos_analizados': 0,
                      'eventos_coordinados': 0, 'coord_temporal': 0, 'coord_mensaje': 0,
                      'errores': 0}
        self.evidencia = []

    # ---------- utilidades ----------
    def conectar_bd(self):
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except Exception as e:
            self.logger.error(f"Error BD: {e}"); sys.exit(1)

    def _parse_dt(self, fecha_str):
        if not fecha_str:
            return None
        # ISO
        try:
            return datetime.fromisoformat(str(fecha_str).replace('Z', '+00:00')).replace(tzinfo=None)
        except Exception:
            pass
        # Formato Twitter: "Tue Mar 31 13:13:54 +0000 2026"
        try:
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(fecha_str).replace(tzinfo=None)
        except Exception:
            pass
        try:
            return datetime.strptime(str(fecha_str)[:19], '%Y-%m-%d %H:%M:%S')
        except Exception:
            return None

    # ---------- similitud ----------
    def _matriz_similitud(self, textos):
        """
        Devuelve matriz NxN de similitud 0..1.
        Usa embeddings si hay; si no, Jaccard de tokens.
        """
        n = len(textos)
        if self.model_embedding is not None:
            try:
                emb = self.model_embedding.encode(textos, convert_to_tensor=True,
                                                  show_progress_bar=False, batch_size=64)
                sim = util.cos_sim(emb, emb).cpu().numpy().astype(np.float64)
                np.clip(sim, 0.0, 1.0, out=sim)
                return sim
            except Exception as e:
                self.logger.warning(f"Fallo embeddings, uso Jaccard: {str(e)[:50]}")
        # Fallback: Jaccard de tokens
        toks = [_tokens(t) for t in textos]
        sim = np.zeros((n, n), dtype=np.float64)
        for i in range(n):
            sim[i][i] = 1.0
            for j in range(i + 1, n):
                a, b = toks[i], toks[j]
                if not a or not b:
                    s = 0.0
                else:
                    u = a | b
                    s = len(a & b) / len(u) if u else 0.0
                sim[i][j] = sim[j][i] = s
        return sim

    def _jaccard_listas(self, listas):
        conjuntos = [set(x) for x in listas if x]
        if len(conjuntos) < 2:
            return 0.0
        vals = []
        for i in range(len(conjuntos)):
            for j in range(i + 1, len(conjuntos)):
                u = conjuntos[i] | conjuntos[j]
                if u:
                    vals.append(len(conjuntos[i] & conjuntos[j]) / len(u))
        return float(mean(vals)) if vals else 0.0

    # ---------- clustering greedy cohesivo ----------
    def _clusterizar(self, sim, actores):
        """
        Greedy: cada cluster crece desde una semilla agregando posts con
        similitud >= UMBRAL a la SEMILLA (cohesión respecto a semilla, no
        encadenamiento). Prioriza semillas con más vecinos cross-actor.
        Devuelve lista de clusters (listas de índices).
        """
        n = sim.shape[0]
        # nº de vecinos cross-actor por post (para elegir buenas semillas)
        grado = np.zeros(n, dtype=int)
        for i in range(n):
            for j in range(n):
                if i != j and sim[i][j] >= UMBRAL_SIMILITUD and actores[i] != actores[j]:
                    grado[i] += 1
        orden = list(np.argsort(-grado))   # mayor grado primero
        asignado = [False] * n
        clusters = []
        for s in orden:
            if asignado[s] or grado[s] == 0:
                continue
            cluster = [s]
            asignado[s] = True
            cands = [j for j in range(n) if not asignado[j] and j != s
                     and sim[s][j] >= UMBRAL_SIMILITUD]
            cands.sort(key=lambda j: -sim[s][j])
            for j in cands:
                if len(cluster) >= MAX_CLUSTER:
                    break
                cluster.append(j)
                asignado[j] = True
            if len(cluster) >= 2:
                clusters.append(cluster)
        return clusters

    # ---------- análisis de un cluster ----------
    def _score_timing(self, fechas):
        if len(fechas) < 2:
            return 0.0, 0.0
        ts = sorted(fechas)
        difs = [abs((ts[i + 1] - ts[i]).total_seconds()) for i in range(len(ts) - 1)]
        delta_min = mean(difs) / 60.0 if difs else 0.0
        if delta_min <= 1:
            score = 1.0
        elif delta_min <= UMBRAL_TIMING_MIN:
            score = 1.0 - (delta_min / UMBRAL_TIMING_MIN) * 0.6   # 1.0 -> 0.4
        elif delta_min <= VENTANA_BURST_MIN:
            score = 0.4 - ((delta_min - UMBRAL_TIMING_MIN) /
                           (VENTANA_BURST_MIN - UMBRAL_TIMING_MIN)) * 0.4  # 0.4 -> 0.0
        else:
            score = 0.0
        return float(delta_min), float(max(0.0, score))

    def analizar_cluster(self, idxs, datos, sim):
        # actores distintos en el cluster (dedup: 1 post por actor, el de mayor cohesión)
        por_actor = {}
        for k in idxs:
            a = datos[k]['id_actor']
            if a not in por_actor:
                por_actor[a] = k
        actores_distintos = list(por_actor.keys())
        if len(actores_distintos) < MIN_ACTORES:
            return None

        miembros = [por_actor[a] for a in actores_distintos]
        fechas = [datos[k]['fecha_dt'] for k in miembros]
        urls = [datos[k]['urls'] for k in miembros]
        hashtags = [datos[k]['hashtags'] for k in miembros]

        # similitud media entre miembros distintos
        vals = [sim[miembros[i]][miembros[j]]
                for i in range(len(miembros)) for j in range(i + 1, len(miembros))]
        sim_media = float(mean(vals)) if vals else 0.0

        delta_min, s_timing = self._score_timing(fechas)
        s_compartido = max(self._jaccard_listas(urls), self._jaccard_listas(hashtags))
        factor_actores = min(len(actores_distintos) / 5.0, 1.0)

        # clasificación del tipo de coordinación
        es_burst    = (delta_min <= VENTANA_BURST_MIN) and (sim_media >= UMBRAL_SIMILITUD)
        es_mensaje  = (sim_media >= UMBRAL_IDENTICO)   # copy-paste casi literal
        if es_burst:
            tipo = 'temporal'
        elif es_mensaje:
            tipo = 'mensaje'
        else:
            tipo = 'none'

        hay_coord = tipo != 'none'

        # confianza compuesta:
        #   contenido (60%) + timing (25%) + compartidos (15%), escalado por nº actores
        confianza = (0.60 * sim_media + 0.25 * s_timing + 0.15 * s_compartido) * factor_actores
        confianza = float(max(0.0, min(1.0, confianza)))

        return {
            'tipo': tipo,
            'delta_tiempo_promedio': float(delta_min),
            'puntuacion_similitud': float(sim_media),
            'score_timing': float(s_timing),
            'jaccard_compartido': float(s_compartido),
            'hay_coordinacion': bool(hay_coord),
            'confianza': confianza,
            'num_actores': len(actores_distintos),
            'actores': [int(a) for a in actores_distintos],
        }

    # ---------- pipeline ----------
    def procesar(self):
        conn = self.conectar_bd()
        cur = conn.cursor()
        cur.execute("DELETE FROM ana_eventos_coordinacion")   # RE-EJECUTABLE
        conn.commit()

        cur.execute("""
            SELECT fi.id_interaccion, fi.id_actor, fi.texto_procesado, fi.fecha,
                   fi.urls, fi.hashtags
            FROM fact_interacciones fi
        """)
        filas = cur.fetchall()
        self.logger.info(f"Interacciones leidas: {len(filas)}")

        datos = []
        sin_fecha = 0
        for f in filas:
            dt = self._parse_dt(f['fecha'])     # FECHA REAL DE PUBLICACIÓN
            if dt is None:
                sin_fecha += 1
                continue
            texto = f['texto_procesado'] or ''
            if len(_tokens(texto)) < MIN_TOKENS_TEXTO:
                continue   # textos muy cortos no son fiables para similitud
            try:
                urls = json.loads(f['urls']) if f['urls'] else []
            except Exception:
                urls = []
            try:
                hashtags = json.loads(f['hashtags']) if f['hashtags'] else []
            except Exception:
                hashtags = []
            datos.append({'id_interaccion': f['id_interaccion'], 'id_actor': int(f['id_actor']),
                          'texto': texto, 'fecha_dt': dt, 'urls': urls, 'hashtags': hashtags})
        if sin_fecha:
            self.logger.warning(f"{sin_fecha} interacciones sin fecha parseable (ignoradas)")

        self.stats['posts_validos'] = len(datos)
        if len(datos) < MIN_ACTORES:
            self.logger.warning("Muy pocos posts validos; nada que analizar.")
            conn.close()
            return

        # matriz de similitud de contenido
        self.logger.info(f"Calculando similitud de contenido sobre {len(datos)} posts...")
        textos = [d['texto'] for d in datos]
        actores = [d['id_actor'] for d in datos]
        sim = self._matriz_similitud(textos)

        # clustering por contenido
        clusters = self._clusterizar(sim, actores)
        self.stats['clusters'] = len(clusters)
        self.logger.info(f"Clusters de contenido (>=2 posts): {len(clusters)}")

        for cl in clusters:
            try:
                r = self.analizar_cluster(cl, datos, sim)
                if not r:
                    continue
                self.stats['eventos_analizados'] += 1
                marca = min(datos[k]['fecha_dt'] for k in cl).isoformat()
                cur.execute("""
                    INSERT INTO ana_eventos_coordinacion
                    (ids_actores, delta_tiempo_promedio, puntuacion_similitud, hay_coordinacion,
                     confianza_fimi, marca_tiempo_evento, datos_adicionales)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (json.dumps(r['actores']), r['delta_tiempo_promedio'], r['puntuacion_similitud'],
                      1 if r['hay_coordinacion'] else 0, r['confianza'], marca,
                      json.dumps({'tipo': r['tipo'], 'score_timing': r['score_timing'],
                                  'similitud_contenido': r['puntuacion_similitud'],
                                  'jaccard_compartido': r['jaccard_compartido'],
                                  'num_actores': r['num_actores']}, cls=NumpyEncoder)))
                if r['hay_coordinacion']:
                    self.stats['eventos_coordinados'] += 1
                    if r['tipo'] == 'temporal':
                        self.stats['coord_temporal'] += 1
                    elif r['tipo'] == 'mensaje':
                        self.stats['coord_mensaje'] += 1
                    self.evidencia.append({'tipo': r['tipo'], 'actores': r['actores'],
                                           'num_actores': r['num_actores'],
                                           'delta_min': round(r['delta_tiempo_promedio'], 2),
                                           'similitud': round(r['puntuacion_similitud'], 3),
                                           'confianza': round(r['confianza'], 3),
                                           'timestamp': marca})
            except Exception as e:
                self.logger.warning(f"Error cluster: {str(e)[:60]}")
                self.stats['errores'] += 1

        conn.commit()
        conn.close()
        self.logger.info(f"Eventos coordinados: {self.stats['eventos_coordinados']}/"
                        f"{self.stats['eventos_analizados']}")

    def exportar_resultados(self):
        os.makedirs('outputs', exist_ok=True)
        self.evidencia.sort(key=lambda x: x['confianza'], reverse=True)
        with open('outputs/evidence_coordinacion.json', 'w', encoding='utf-8') as f:
            json.dump({'timestamp': datetime.now().isoformat(),
                       'total_eventos': len(self.evidencia),
                       'eventos': self.evidencia[:200]}, f, ensure_ascii=False, indent=2,
                      cls=NumpyEncoder)
        with open('outputs/coordinacion_stats.json', 'w', encoding='utf-8') as f:
            json.dump({'timestamp': datetime.now().isoformat(),
                       'posts_validos': int(self.stats['posts_validos']),
                       'clusters': int(self.stats['clusters']),
                       'eventos_analizados': int(self.stats['eventos_analizados']),
                       'eventos_coordinados': int(self.stats['eventos_coordinados']),
                       'coord_temporal': int(self.stats['coord_temporal']),
                       'coord_mensaje': int(self.stats['coord_mensaje']),
                       'ratio': round(self.stats['eventos_coordinados'] /
                                      max(self.stats['eventos_analizados'], 1), 3)},
                      f, indent=2, cls=NumpyEncoder)
        self.logger.info("Resultados exportados")

    def ejecutar(self):
        print("\n" + "=" * 70)
        print("[MOD_COORDINACION v3] Deteccion de campana coordinada (precision)")
        print("=" * 70)
        self.procesar()
        self.exportar_resultados()
        print("\n[RESUMEN]")
        print(f"  Posts validos:        {self.stats['posts_validos']}")
        print(f"  Clusters de contenido: {self.stats['clusters']}")
        print(f"  Eventos analizados:    {self.stats['eventos_analizados']}")
        print(f"  Eventos coordinados:   {self.stats['eventos_coordinados']}")
        print(f"     - Temporal (burst): {self.stats['coord_temporal']}")
        print(f"     - Mensaje (copy):   {self.stats['coord_mensaje']}")
        print(f"  Errores:               {self.stats['errores']}")
        print("=" * 70)


def main():
    ModeloCoordinacion().ejecutar()


if __name__ == "__main__":
    main()