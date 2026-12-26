#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MOD_FIMI.PY - Scoring consolidado FIMI (v2 - PRECISIÓN + RENDIMIENTO)
====================================================================
MEJORAS RESPECTO A LA VERSIÓN ANTERIOR:

  1) RENDIMIENTO (de ~15.000 queries a ~5):
     Antes, por CADA actor (x2512) se lanzaban ~6 consultas individuales
     (sentimiento, influencia, narrativas, transparencia, url, plataforma).
     AHORA se precalcula TODO en memoria con consultas agregadas
     (GROUP BY id_actor) y el bucle por actor solo hace lookups en dicts.
     Resultado: ~100x más rápido.

  2) SENTIMIENTO PONDERADO POR CONFIANZA:
     Antes promediaba puntuacion_sentimiento a secas. Un stance +1 con
     confianza 0.10 (poca evidencia léxica) pesaba igual que uno con 0.90.
     AHORA: media ponderada por confianza -> el sesgo se sostiene en
     evidencia real, no en ruido.

  SE MANTIENE (ya estaba bien):
   - Sin evidencia => 0 riesgo (no defaults que inflan).
   - Coordinación parseando ids_actores (JSON), sin el bug de LIKE '%id%'.
   - Influencia = percentil RELATIVO del PageRank en la red.
   - Proxies reales: transparencia (fracción de posts con URL externa),
     autenticidad (1 - participación en coordinación).
   - RE-EJECUTABLE: limpia ana_metricas_fimi al inicio.

Pesos:  FIMI = 0.25*sent + 0.35*coord + 0.20*red + 0.20*narr   (0..100)
Entradas: ana_sentimiento, ana_eventos_coordinacion, ana_nodos_red,
          ana_narrativas_fimi, fact_interacciones, dim_actores.
"""
import sys, os, sqlite3, json, logging, re, bisect
from datetime import datetime
from collections import defaultdict, Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


class FIMILogger:
    def __init__(self):
        os.makedirs('logs', exist_ok=True)
        h = logging.FileHandler('logs/fimi_audit.log', encoding='utf-8')
        h.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        self.logger = logging.getLogger('FIMI')
        self.logger.setLevel(logging.INFO)
        if not self.logger.handlers:
            self.logger.addHandler(h)
    def info(self, m):  self.logger.info(m);  print(f"INFO - {m}")
    def warning(self, m): self.logger.warning(m); print(f"WARNING - {m}")
    def error(self, m): self.logger.error(m); print(f"ERROR - {m}")


# Pesos del score (ajustables). Coordinación pesa más: es la señal FIMI más fuerte.
W_SENT, W_COORD, W_RED, W_NARR = 0.25, 0.35, 0.20, 0.20
_URL_RE = re.compile(r'https?://[^\s\)\"\'<>\]\}]+')


class ModeloFIMI:
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.logger = FIMILogger()
        self.stats = {'analizados': 0, 'alto': 0, 'medio': 0, 'bajo': 0, 'errores': 0}
        self.evidencia = []
        # cachés precalculadas
        self._sent = {}                 # id_actor -> media ponderada (-1..+1)
        self._coord = defaultdict(lambda: {'eventos': 0, 'coord': 0, 'conf': []})
        self._pr = {}                   # id_actor -> pagerank
        self._pr_orden = []             # lista ordenada de pageranks
        self._narr = {}                 # id_actor -> {total, china, pol}
        self._act = {}                  # id_actor -> {n_posts, con_url, url_top, plataforma}

    def conectar_bd(self):
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except Exception as e:
            self.logger.error(f"Error BD: {e}"); sys.exit(1)

    # ==================== PRECÁLCULOS (pocas queries agregadas) ====================
    def _pre_sentimiento(self, conn):
        """Media de stance PONDERADA POR CONFIANZA, por actor."""
        cur = conn.cursor()
        cur.execute("""
            SELECT fi.id_actor AS a,
                   SUM(s.puntuacion_sentimiento * s.confianza) AS suma_pond,
                   SUM(s.confianza) AS suma_conf,
                   COUNT(*) AS n
            FROM ana_sentimiento s
            JOIN fact_interacciones fi ON s.id_interaccion = fi.id_interaccion
            GROUP BY fi.id_actor
        """)
        for r in cur.fetchall():
            suma_conf = float(r['suma_conf'] or 0.0)
            if suma_conf > 0:
                self._sent[r['a']] = float(r['suma_pond'] or 0.0) / suma_conf
            else:
                self._sent[r['a']] = 0.0

    def _pre_coordinacion(self, conn):
        """Parsea ids_actores (JSON) y agrega por actor SIN LIKE."""
        cur = conn.cursor()
        cur.execute("SELECT ids_actores, hay_coordinacion, confianza_fimi FROM ana_eventos_coordinacion")
        for r in cur.fetchall():
            try:
                actores = set(int(x) for x in json.loads(r['ids_actores']))
            except Exception:
                continue
            conf = float(r['confianza_fimi'] or 0.0)
            es_coord = bool(r['hay_coordinacion'])
            for a in actores:
                d = self._coord[a]
                d['eventos'] += 1
                d['conf'].append(conf)
                if es_coord:
                    d['coord'] += 1

    def _pre_pagerank(self, conn):
        cur = conn.cursor()
        cur.execute("SELECT id_actor, puntuacion_pagerank FROM ana_nodos_red")
        for r in cur.fetchall():
            pr = float(r['puntuacion_pagerank'] or 0.0)
            self._pr[r['id_actor']] = pr
        self._pr_orden = sorted(self._pr.values())

    def _pre_narrativas(self, conn):
        cur = conn.cursor()
        cur.execute("""
            SELECT id_actor AS a, COUNT(*) AS total,
                   SUM(CASE WHEN sentimiento_dominante='pro_china' THEN 1 ELSE 0 END) AS china,
                   AVG(ABS(puntuacion_polaridad)) AS pol
            FROM ana_narrativas_fimi GROUP BY id_actor
        """)
        for r in cur.fetchall():
            self._narr[r['a']] = {'total': r['total'] or 0,
                                  'china': r['china'] or 0,
                                  'pol': float(r['pol'] or 0.0)}

    def _pre_actividad(self, conn):
        """Una pasada por fact_interacciones: nº posts, posts con URL, URL top, plataforma."""
        cur = conn.cursor()
        # plataforma desde dim_actores
        cur.execute("SELECT id_actor, plataforma FROM dim_actores")
        plat = {r['id_actor']: (r['plataforma'] or 'desconocida') for r in cur.fetchall()}

        tmp = defaultdict(lambda: {'n': 0, 'con_url': 0, 'urls': Counter()})
        cur.execute("SELECT id_actor, urls, texto_procesado FROM fact_interacciones")
        for r in cur.fetchall():
            a = r['id_actor']
            if a is None:
                continue
            d = tmp[a]
            d['n'] += 1
            tiene = False
            urls_post = []
            try:
                arr = json.loads(r['urls']) if r['urls'] else []
                for u in arr:
                    uu = str(u).split('?')[0].split('#')[0].rstrip('/')
                    if len(uu) > 12:
                        urls_post.append(uu)
                if arr:
                    tiene = True
            except Exception:
                pass
            if r['texto_procesado']:
                found = _URL_RE.findall(r['texto_procesado'])
                for u in found:
                    uu = u.split('?')[0].split('#')[0].rstrip('/')
                    if len(uu) > 12:
                        urls_post.append(uu)
                if found:
                    tiene = True
            if tiene:
                d['con_url'] += 1
            for u in urls_post:
                d['urls'][u] += 1

        for a, d in tmp.items():
            url_top = d['urls'].most_common(1)[0][0] if d['urls'] else 'N/A'
            self._act[a] = {'n_posts': d['n'],
                            'con_url': d['con_url'],
                            'url_top': url_top,
                            'plataforma': plat.get(a, 'desconocida')}
        # actores sin interacciones: plataforma al menos
        for a, p in plat.items():
            if a not in self._act:
                self._act[a] = {'n_posts': 0, 'con_url': 0, 'url_top': 'N/A', 'plataforma': p}

    # ==================== COMPONENTES (0..100) ====================
    def score_sentimiento(self, a):
        media = self._sent.get(a, 0.0)              # -1..+1 (pro-USA..pro-China)
        return max(0.0, min(1.0, media)) * 100.0    # solo el lado pro-China aporta riesgo

    def score_coordinacion(self, a):
        d = self._coord.get(a)
        if not d or d['eventos'] == 0:
            return 0.0
        ratio = d['coord'] / d['eventos']
        conf = (sum(d['conf']) / len(d['conf'])) if d['conf'] else 0.0
        return max(0.0, min(1.0, ratio * conf)) * 100.0

    def score_influencia(self, a):
        if not self._pr_orden or self._pr_orden[0] == self._pr_orden[-1]:
            return 0.0   # red sin señal (todos iguales)
        pr = self._pr.get(a, 0.0)
        pos = bisect.bisect_left(self._pr_orden, pr)
        percentil = pos / max(len(self._pr_orden) - 1, 1)
        return max(0.0, min(1.0, percentil)) * 100.0

    def score_narrativas(self, a):
        d = self._narr.get(a)
        if not d or not d['total']:
            return 0.0
        ratio_china = d['china'] / d['total']
        return max(0.0, min(1.0, ratio_china * d['pol'])) * 100.0

    # ==================== PROXIES ====================
    def indice_transparencia(self, a):
        d = self._act.get(a)
        if not d or d['n_posts'] == 0:
            return 0.0
        return round(d['con_url'] / d['n_posts'], 4)

    def autenticidad_cuenta(self, a):
        d = self._coord.get(a)
        if not d or d['eventos'] == 0:
            return 1.0
        ratio = d['coord'] / d['eventos']
        conf = (sum(d['conf']) / len(d['conf'])) if d['conf'] else 0.0
        return round(max(0.0, min(1.0, 1.0 - ratio * conf)), 4)

    def ratio_coordinacion(self, a):
        d = self._coord.get(a)
        return round(d['coord'] / d['eventos'], 4) if (d and d['eventos']) else 0.0

    # ==================== CONSOLIDADO ====================
    def consolidar(self, a):
        s = self.score_sentimiento(a)
        c = self.score_coordinacion(a)
        i = self.score_influencia(a)
        n = self.score_narrativas(a)
        fimi = s * W_SENT + c * W_COORD + i * W_RED + n * W_NARR
        act = self._act.get(a, {})
        return {'fimi': fimi, 'sent': s, 'coord': c, 'infl': i, 'narr': n,
                'plataforma': act.get('plataforma', 'desconocida'),
                'url': act.get('url_top', 'N/A'),
                'transparencia': self.indice_transparencia(a),
                'autenticidad': self.autenticidad_cuenta(a)}

    def procesar(self):
        conn = self.conectar_bd()
        cur = conn.cursor()
        cur.execute("DELETE FROM ana_metricas_fimi")   # RE-EJECUTABLE
        conn.commit()

        self.logger.info("Precalculando componentes en memoria...")
        self._pre_sentimiento(conn)
        self._pre_coordinacion(conn)
        self._pre_pagerank(conn)
        self._pre_narrativas(conn)
        self._pre_actividad(conn)
        self.logger.info(f"Precalculo listo: sent={len(self._sent)}, coord={len(self._coord)}, "
                        f"pr={len(self._pr)}, narr={len(self._narr)}, act={len(self._act)}")

        cur.execute("SELECT id_actor, nombre FROM dim_actores")
        actores = cur.fetchall()
        self.logger.info(f"Actores a evaluar: {len(actores)}")

        filas_insert = []
        for row in actores:
            a = row['id_actor']
            try:
                sc = self.consolidar(a)
                filas_insert.append((
                    a, self.ratio_coordinacion(a), 0, sc['autenticidad'], sc['transparencia'],
                    round(sc['fimi'], 4), datetime.now().isoformat(),
                    json.dumps({'sentimiento': round(sc['sent'], 2),
                                'coordinacion': round(sc['coord'], 2),
                                'influencia': round(sc['infl'], 2),
                                'narrativas': round(sc['narr'], 2),
                                'plataforma': sc['plataforma'], 'url': sc['url']},
                               ensure_ascii=False)))
                f = sc['fimi']
                if f > 70:
                    self.stats['alto'] += 1; cat = 'Alto riesgo FIMI'
                elif f > 40:
                    self.stats['medio'] += 1; cat = 'Medio riesgo FIMI'
                else:
                    self.stats['bajo'] += 1; cat = 'Bajo riesgo FIMI'
                self.evidencia.append({'id_actor': a, 'nombre': row['nombre'],
                                       'puntuacion_fimi': round(f, 1), 'categoria': cat,
                                       'plataforma': sc['plataforma'], 'url': sc['url'],
                                       'detalles': {'sentimiento': round(sc['sent'], 1),
                                                    'coordinacion': round(sc['coord'], 1),
                                                    'influencia': round(sc['infl'], 1),
                                                    'narrativas': round(sc['narr'], 1),
                                                    'transparencia': sc['transparencia'],
                                                    'autenticidad': sc['autenticidad']}})
                self.stats['analizados'] += 1
            except Exception as e:
                self.logger.warning(f"Error actor {a}: {str(e)[:60]}")
                self.stats['errores'] += 1

        # inserción en lote (rápida)
        cur.executemany("""
            INSERT INTO ana_metricas_fimi
            (id_actor, ratio_coordinacion, antiguedad_dominio_dias, autenticidad_cuenta,
             indice_transparencia, puntuacion_fimi_general, marca_tiempo_calculo, datos_adicionales)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, filas_insert)
        conn.commit()
        conn.close()
        self.logger.info(f"Completados {self.stats['analizados']} actores")

    def exportar_resultados(self):
        os.makedirs('outputs', exist_ok=True)
        ev = sorted(self.evidencia, key=lambda x: x['puntuacion_fimi'], reverse=True)
        with open('outputs/evidence_fimi.json', 'w', encoding='utf-8') as f:
            json.dump({'timestamp': datetime.now().isoformat(),
                       'total_actores': len(ev), 'actores': ev[:50]}, f, ensure_ascii=False, indent=2)
        with open('outputs/fimi_stats.json', 'w', encoding='utf-8') as f:
            json.dump({'timestamp': datetime.now().isoformat(),
                       'resumen': {'actores_analizados': self.stats['analizados'],
                                   'alto_riesgo': self.stats['alto'],
                                   'medio_riesgo': self.stats['medio'],
                                   'bajo_riesgo': self.stats['bajo'],
                                   'errores': self.stats['errores']},
                       'top_5_riesgo': ev[:5]}, f, ensure_ascii=False, indent=2)
        self.logger.info("Resultados exportados")

    def ejecutar(self):
        print("\n" + "=" * 70)
        print("[MOD_FIMI v2] Scoring consolidado FIMI (precision + rendimiento)")
        print("=" * 70)
        self.procesar()
        self.exportar_resultados()
        print("\n[RESUMEN FIMI]")
        print(f"  Analizados: {self.stats['analizados']}")
        print(f"  Alto (>70): {self.stats['alto']}   Medio (40-70): {self.stats['medio']}   "
              f"Bajo (<40): {self.stats['bajo']}")
        print(f"  Errores: {self.stats['errores']}")
        # top 5
        ev = sorted(self.evidencia, key=lambda x: x['puntuacion_fimi'], reverse=True)[:5]
        if ev:
            print(f"\n  TOP 5 ACTORES POR FIMI:")
            for i, e in enumerate(ev, 1):
                d = e['detalles']
                print(f"    {i}. {e['nombre'][:30]:<30} FIMI={e['puntuacion_fimi']:>5.1f} "
                      f"(s={d['sentimiento']:.0f} c={d['coordinacion']:.0f} "
                      f"i={d['influencia']:.0f} n={d['narrativas']:.0f})")
        print("=" * 70)


def main():
    ModeloFIMI().ejecutar()


if __name__ == "__main__":
    main()