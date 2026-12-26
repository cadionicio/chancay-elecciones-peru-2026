#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MOD_RED.PY - Red de stakeholders FIMI (v4 - MULTI-RELACIONAL + ROLES)
=====================================================================
MISMO ARCHIVO, MISMA CLASE (ModeloRed), MISMAS TABLAS DE SALIDA
(ana_nodos_red / ana_aristas_red, columnas intactas -> mod_fimi sigue igual).
Cambia el FUNDAMENTO de la red y añade capa de stakeholders.

POR QUÉ CAMBIA EL FUNDAMENTO (v3 -> v4):
  La v3 construía la red con URLs/hashtags (VACÍOS en estos datos) + eventos
  coordinados (hay_coordinacion=0 para los 340, porque la similitud real
  ~0.68 nunca cruza el umbral 0.72 de mod_coordinacion). Resultado: red sin
  sustento real o dominada por cliques.

  AHORA la red se apoya en señales que SÍ existen:
    R1 co-narrativa+co-stance+co-tiempo : mismos tema+postura+ventana (~1 día)
    R2 co-foco-extranjero               : comparten el mismo actor extranjero
                                          (de ana_actor_local_extranjero)
    R3 co-url / co-hashtag              : se conservan por si se repueblan
    R4 co-coordinacion                  : SOLO eventos con hay_coordinacion=1
                                          (hoy aporta poco; queda como soporte)

QUÉ AÑADE PARA "RED DE STAKEHOLDER":
  - ROL por nodo: medio_oficial, medio_estatal_ext, influenciador,
    amplificador, ciudadano (de dim_actores + actividad + posición en red).
  - BETWEENNESS (brokers) con muestreo, para puentes entre comunidades.
  - COMUNIDADES etiquetadas (rol/alineamiento/plataforma/hub/broker/foco_ext)
    en ana_comunidades_stakeholder (CREATE IF NOT EXISTS).
  - Identidad multiplataforma (mismo handle en TW/TikTok/YT).
  - datos_adicionales de nodos y aristas enriquecido.

ORDEN: correr DESPUÉS de mod_sentimiento, mod_narrativas_fimi (que produce
       ana_actor_local_extranjero) y mod_coordinacion. ANTES de mod_fimi.

Usa: fact_interacciones, ana_sentimiento, ana_actor_local_extranjero,
     ana_eventos_coordinacion, dim_actores. Requiere networkx (igual que v3).
"""
import sys, os, sqlite3, json, logging, math
from datetime import datetime
from collections import defaultdict, Counter
import unicodedata
import networkx as nx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


# ===================== PARÁMETROS DEL MODELO =====================
PESO_CO_NARRATIVA  = 1.0
PESO_CO_EXTRANJERO = 0.8
PESO_URL           = 3.0
PESO_HASHTAG       = 1.0
PESO_COORD_BASE    = 2.0    # solo eventos hay_coordinacion=1
UMBRAL_ARISTA_MIN  = 0.25   # peso mínimo para conservar una arista
MAX_GRUPO          = 40     # grupos (narrativa,stance,día) mayores = ruido
ESCALA_PESO        = 100
ITEM_GENERICO_PCT  = 0.5
BETWEENNESS_K      = 250    # muestreo de betweenness en grafos grandes
MAX_ACTORES_EVENTO = 25


def _norm(t):
    if not t:
        return ""
    t = str(t).lower()
    t = ''.join(c for c in unicodedata.normalize('NFD', t)
                if unicodedata.category(c) != 'Mn')
    return t


def _parse_dia(fecha_str):
    if not fecha_str:
        return None
    s = str(fecha_str)
    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00')).strftime('%Y-%m-%d')
    except Exception:
        pass
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(s).strftime('%Y-%m-%d')
    except Exception:
        return None


class RedLogger:
    def __init__(self):
        os.makedirs('logs', exist_ok=True)
        h = logging.FileHandler('logs/red_audit.log', encoding='utf-8')
        h.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        self.logger = logging.getLogger('RedFIMI')
        self.logger.setLevel(logging.INFO)
        if not self.logger.handlers:
            self.logger.addHandler(h)
    def info(self, m):  self.logger.info(m);  print(f"INFO - {m}")
    def warning(self, m): self.logger.warning(m); print(f"WARNING - {m}")
    def error(self, m): self.logger.error(m); print(f"ERROR - {m}")


class ModeloRed:
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.logger = RedLogger()
        self.G = nx.Graph()
        self.attrs = {}
        self.stats = {'nodos': 0, 'aristas_brutas': 0, 'aristas': 0, 'comunidades': 0,
                      'rel_narrativa': 0, 'rel_extranjero': 0, 'rel_url': 0, 'rel_coord': 0,
                      'brokers': 0, 'multiplataforma': 0, 'eventos_usados': 0, 'errores': 0}

    def conectar_bd(self):
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except Exception as e:
            self.logger.error(f"Error BD: {e}"); sys.exit(1)

    def _existe(self, conn, tabla):
        return conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                            (tabla,)).fetchone() is not None

    def _sumar_arista(self, a, b, w, rel):
        if a == b:
            return
        if self.G.has_edge(a, b):
            self.G[a][b]['peso'] += w
            self.G[a][b]['rel'][rel] = self.G[a][b]['rel'].get(rel, 0) + w
        else:
            self.G.add_edge(a, b, peso=w, rel={rel: w})

    # ==================== ATRIBUTOS DE STAKEHOLDER ====================
    def _cargar_actores(self, conn):
        cur = conn.cursor()
        cur.execute("SELECT id_actor, nombre, tipo, plataforma, es_oficial, datos_adicionales FROM dim_actores")
        for r in cur.fetchall():
            foco = {}
            try:
                dd = json.loads(r['datos_adicionales']) if r['datos_adicionales'] else {}
                foco = dd.get('foco_extranjero', {}) or {}
            except Exception:
                pass
            self.attrs[r['id_actor']] = {
                'nombre': r['nombre'], 'tipo': r['tipo'] or '',
                'plataforma': r['plataforma'] or 'desconocida', 'es_oficial': int(r['es_oficial'] or 0),
                'foco_extranjero': foco, 'n_posts': 0, 'engagement': 0.0,
                'stance': Counter(), 'pagerank': 0.0, 'eigen': 0.0, 'betweenness': 0.0,
                'grado': 0, 'comunidad': 0, 'rol': 'ciudadano'}
            self.G.add_node(r['id_actor'], nombre=r['nombre'])

    def _cargar_actividad(self, conn):
        cur = conn.cursor()
        cur.execute("SELECT id_actor, COUNT(*) n, SUM(cantidad_compromiso) eng FROM fact_interacciones GROUP BY id_actor")
        for r in cur.fetchall():
            if r['id_actor'] in self.attrs:
                self.attrs[r['id_actor']]['n_posts'] = r['n'] or 0
                self.attrs[r['id_actor']]['engagement'] = float(r['eng'] or 0)
        if self._existe(conn, "ana_sentimiento"):
            cur.execute("""SELECT f.id_actor, s.aspecto, COUNT(*) n FROM ana_sentimiento s
                           JOIN fact_interacciones f ON f.id_interaccion=s.id_interaccion
                           GROUP BY f.id_actor, s.aspecto""")
            for r in cur.fetchall():
                if r['id_actor'] in self.attrs:
                    self.attrs[r['id_actor']]['stance'][r['aspecto']] += r['n']

    # ==================== RELACIONES ====================
    def _rel_narrativa(self, conn):
        cur = conn.cursor()
        stance_int = {}
        if self._existe(conn, "ana_sentimiento"):
            for r in cur.execute("SELECT id_interaccion, aspecto FROM ana_sentimiento"):
                stance_int[r['id_interaccion']] = r['aspecto'] or 'neutral'
        grupos = defaultdict(set)
        for r in cur.execute("SELECT id_interaccion, id_actor, id_narrativa, fecha FROM fact_interacciones"):
            if r['id_actor'] is None or r['id_narrativa'] is None:
                continue
            dia = _parse_dia(r['fecha'])
            if not dia:
                continue
            st = stance_int.get(r['id_interaccion'], 'neutral')
            grupos[(r['id_narrativa'], st, dia)].add(r['id_actor'])
        for _, actores in grupos.items():
            acts = sorted(actores); k = len(acts)
            if k < 2 or k > MAX_GRUPO:
                continue
            w = PESO_CO_NARRATIVA / math.log2(k + 1)
            for i in range(k):
                for j in range(i + 1, k):
                    self._sumar_arista(acts[i], acts[j], w, 'co-narrativa')
                    self.stats['rel_narrativa'] += 1

    def _rel_extranjero(self, conn):
        if not self._existe(conn, "ana_actor_local_extranjero"):
            self.logger.info("Sin ana_actor_local_extranjero (corre mod_narrativas_fimi antes). "
                            "Continuo sin la relacion co-extranjero.")
            return
        cur = conn.cursor(); por = defaultdict(set)
        for r in cur.execute("SELECT id_actor, actor_extranjero FROM ana_actor_local_extranjero"):
            por[r['actor_extranjero']].add(r['id_actor'])
        total = self.G.number_of_nodes()
        for ext, actores in por.items():
            acts = sorted(actores); k = len(acts)
            if k < 2 or (total and k > max(2, ITEM_GENERICO_PCT * total)):
                continue
            w = PESO_CO_EXTRANJERO / math.log2(k + 1)
            for i in range(k):
                for j in range(i + 1, k):
                    self._sumar_arista(acts[i], acts[j], w, 'co-extranjero')
                    self.stats['rel_extranjero'] += 1

    def _rel_url_hashtag(self, conn):
        cur = conn.cursor(); url_a, tag_a = defaultdict(set), defaultdict(set)
        for r in cur.execute("SELECT id_actor, urls, hashtags FROM fact_interacciones"):
            a = r['id_actor']
            if a is None:
                continue
            try:
                for u in (json.loads(r['urls']) if r['urls'] else []):
                    u = str(u).split('?')[0].rstrip('/').lower()
                    if len(u) > 12:
                        url_a[u].add(a)
            except Exception:
                pass
            try:
                for t in (json.loads(r['hashtags']) if r['hashtags'] else []):
                    t = str(t).lower().lstrip('#')
                    if t:
                        tag_a[t].add(a)
            except Exception:
                pass
        total = self.G.number_of_nodes()
        for cont, peso, rel in [(url_a, PESO_URL, 'url-compartida'), (tag_a, PESO_HASHTAG, 'hashtag-compartido')]:
            for _, actores in cont.items():
                acts = sorted(actores); k = len(acts)
                if k < 2 or (total and k > max(2, ITEM_GENERICO_PCT * total)):
                    continue
                w = peso / math.log2(k + 1)
                for i in range(k):
                    for j in range(i + 1, k):
                        self._sumar_arista(acts[i], acts[j], w, rel)
                        self.stats['rel_url'] += 1

    def _rel_coordinacion(self, conn):
        if not self._existe(conn, "ana_eventos_coordinacion"):
            return
        cur = conn.cursor()
        try:
            rows = cur.execute("""SELECT ids_actores, confianza_fimi FROM ana_eventos_coordinacion
                                  WHERE hay_coordinacion = 1""").fetchall()
        except Exception:
            return
        for r in rows:
            try:
                acts = sorted(set(int(x) for x in json.loads(r['ids_actores'])))
            except Exception:
                continue
            k = len(acts)
            if k < 2 or k > MAX_ACTORES_EVENTO:
                continue
            conf = float(r['confianza_fimi'] or 0)
            if conf <= 0:
                continue
            w = PESO_COORD_BASE * conf / math.log2(k + 1)
            for i in range(k):
                for j in range(i + 1, k):
                    if self.G.has_node(acts[i]) and self.G.has_node(acts[j]):
                        self._sumar_arista(acts[i], acts[j], w, 'coordinacion')
                        self.stats['rel_coord'] += 1
            self.stats['eventos_usados'] += 1

    # ==================== IDENTIDAD MULTIPLATAFORMA ====================
    def _marcar_multiplataforma(self):
        por_nombre = defaultdict(set)
        for a, at in self.attrs.items():
            nn = _norm(at['nombre']).replace('_', '').replace('.', '').replace(' ', '')
            if nn:
                por_nombre[nn].add(a)
        for _, ids in por_nombre.items():
            plats = set(self.attrs[i]['plataforma'] for i in ids)
            if len(ids) >= 2 and len(plats) >= 2:
                for i in ids:
                    self.attrs[i]['multiplataforma'] = True
                self.stats['multiplataforma'] += len(ids)

    # ==================== ROLES ====================
    def _inferir_roles(self):
        engs = sorted([a['engagement'] for a in self.attrs.values() if a['engagement'] > 0])
        posts = sorted([a['n_posts'] for a in self.attrs.values() if a['n_posts'] > 0])
        prs = sorted([a['pagerank'] for a in self.attrs.values()])
        eng_alto = engs[int(0.9 * (len(engs) - 1))] if engs else 0
        post_alto = posts[int(0.9 * (len(posts) - 1))] if posts else 0
        pr_alto = prs[int(0.9 * (len(prs) - 1))] if prs else 0
        MEDIOS = ('news', 'noticias', 'bbc', 'dnews', 'cnn', 'tv', 'diario', 'radio',
                  'rt', 'cgtn', 'xinhua', 'sputnik', 'voa')
        EXT = {'cgtn', 'xinhua', 'rt', 'sputnik', 'voa', 'global'}
        for a, at in self.attrs.items():
            nombre = _norm(at['nombre'])
            es_medio = at['es_oficial'] == 1 or any(m in nombre for m in MEDIOS) \
                or 'canal' in at['tipo'] or 'youtube' in at['tipo']
            if any(x in nombre for x in EXT):
                at['rol'] = 'medio_estatal_ext'
            elif es_medio:
                at['rol'] = 'medio_oficial'
            elif at['pagerank'] >= pr_alto and pr_alto > 0:
                at['rol'] = 'influenciador'
            elif at['n_posts'] >= post_alto and post_alto > 0 and at['engagement'] <= eng_alto:
                at['rol'] = 'amplificador'
            else:
                at['rol'] = 'ciudadano'

    # ==================== MÉTRICAS ====================
    def calcular_metricas(self):
        self.logger.info("Calculando metricas de red...")
        n = self.G.number_of_nodes(); m = self.G.number_of_edges()
        if m > 0:
            try:
                pr = nx.pagerank(self.G, alpha=0.85, weight='peso')
            except Exception:
                pr = {x: 1.0 / max(n, 1) for x in self.G.nodes()}
            try:
                eig = nx.eigenvector_centrality(self.G, max_iter=500, weight='peso')
            except Exception:
                eig = {x: 0.0 for x in self.G.nodes()}
            try:
                bet = nx.betweenness_centrality(self.G, k=min(BETWEENNESS_K, n), weight='peso', seed=42)
            except Exception:
                bet = {x: 0.0 for x in self.G.nodes()}
        else:
            pr = {x: 1.0 / max(n, 1) for x in self.G.nodes()}
            eig = {x: 0.0 for x in self.G.nodes()}; bet = dict(pr)
            bet = {x: 0.0 for x in self.G.nodes()}
        comu = {x: 0 for x in self.G.nodes()}
        if m > 0:
            try:
                from networkx.algorithms.community import greedy_modularity_communities
                for cid, g in enumerate(greedy_modularity_communities(self.G, weight='peso')):
                    for x in g:
                        comu[x] = cid
                self.stats['comunidades'] = len(set(comu.values()))
            except Exception as e:
                self.logger.warning(f"Comunidades no calculadas: {str(e)[:50]}")
        for x in self.G.nodes():
            self.attrs[x]['pagerank'] = float(pr.get(x, 0.0))
            self.attrs[x]['eigen'] = float(eig.get(x, 0.0))
            self.attrs[x]['betweenness'] = float(bet.get(x, 0.0))
            self.attrs[x]['grado'] = int(self.G.degree(x))
            self.attrs[x]['comunidad'] = int(comu.get(x, 0))
        self.stats['brokers'] = sum(1 for x in self.G.nodes() if self.attrs[x]['betweenness'] > 0)

    def _dominante(self, counter):
        return counter.most_common(1)[0][0] if counter else 'neutral'

    # ==================== GUARDAR ====================
    def guardar(self, conn):
        cur = conn.cursor()
        cur.execute("DELETE FROM ana_nodos_red")
        cur.execute("DELETE FROM ana_aristas_red")
        cur.executescript("""CREATE TABLE IF NOT EXISTS ana_comunidades_stakeholder (
            id_comunidad INTEGER PRIMARY KEY, tamano INTEGER, rol_dominante TEXT,
            alineamiento_dominante TEXT, plataforma_dominante TEXT, hub_principal TEXT,
            broker_principal TEXT, foco_extranjero TEXT, marca_tiempo_analisis TIMESTAMP,
            datos_adicionales TEXT);""")
        cur.execute("DELETE FROM ana_comunidades_stakeholder")
        ahora = datetime.now().isoformat()

        for x in self.G.nodes():
            at = self.attrs[x]
            datos = {'rol': at['rol'], 'tipo': at['tipo'], 'plataforma': at['plataforma'],
                     'es_oficial': at['es_oficial'], 'n_posts': at['n_posts'],
                     'engagement': round(at['engagement'], 1),
                     'betweenness': round(at['betweenness'], 6),
                     'alineamiento': self._dominante(at['stance']),
                     'foco_extranjero': at['foco_extranjero'],
                     'multiplataforma': at.get('multiplataforma', False)}
            cur.execute("""INSERT INTO ana_nodos_red
                (id_actor, centralidad_eigenvector, puntuacion_pagerank, id_comunidad,
                 grado_conexiones, marca_tiempo_analisis, datos_adicionales) VALUES (?,?,?,?,?,?,?)""",
                (x, at['eigen'], at['pagerank'], at['comunidad'], at['grado'], ahora,
                 json.dumps(datos, ensure_ascii=False)))

        for o, d, dat in self.G.edges(data=True):
            peso_real = float(dat.get('peso', 0.0)); rel = dat.get('rel', {})
            tipo = max(rel, key=rel.get) if rel else 'co-amplificacion'
            cur.execute("""INSERT INTO ana_aristas_red
                (id_actor_origen, id_actor_destino, tipo_conexion, peso,
                 marca_tiempo_ultima_conexion, datos_adicionales) VALUES (?,?,?,?,?,?)""",
                (o, d, tipo, max(1, int(round(peso_real * ESCALA_PESO))), ahora,
                 json.dumps({'peso_real': round(peso_real, 4), 'escala': ESCALA_PESO,
                             'relaciones': {k: round(v, 4) for k, v in rel.items()}}, ensure_ascii=False)))

        por_com = defaultdict(list)
        for x in self.G.nodes():
            por_com[self.attrs[x]['comunidad']].append(x)
        for cid, miembros in por_com.items():
            roles = Counter(self.attrs[x]['rol'] for x in miembros)
            alin = Counter(self._dominante(self.attrs[x]['stance']) for x in miembros)
            plats = Counter(self.attrs[x]['plataforma'] for x in miembros)
            focos = Counter()
            for x in miembros:
                for f in self.attrs[x]['foco_extranjero']:
                    focos[f] += 1
            hub = max(miembros, key=lambda x: self.attrs[x]['pagerank'])
            broker = max(miembros, key=lambda x: self.attrs[x]['betweenness'])
            cur.execute("""INSERT INTO ana_comunidades_stakeholder
                (id_comunidad, tamano, rol_dominante, alineamiento_dominante, plataforma_dominante,
                 hub_principal, broker_principal, foco_extranjero, marca_tiempo_analisis, datos_adicionales)
                VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (cid, len(miembros), roles.most_common(1)[0][0], alin.most_common(1)[0][0],
                 plats.most_common(1)[0][0], self.attrs[hub]['nombre'], self.attrs[broker]['nombre'],
                 json.dumps(dict(focos.most_common(5)), ensure_ascii=False), ahora,
                 json.dumps({'roles': dict(roles)}, ensure_ascii=False)))
        conn.commit()

    def construir_grafo(self):
        conn = self.conectar_bd()
        self.logger.info("Cargando actores y actividad...")
        self._cargar_actores(conn)
        self._cargar_actividad(conn)
        self.stats['nodos'] = self.G.number_of_nodes()
        self.logger.info("Construyendo relaciones...")
        self._rel_narrativa(conn)
        self._rel_extranjero(conn)
        self._rel_url_hashtag(conn)
        self._rel_coordinacion(conn)
        self.stats['aristas_brutas'] = self.G.number_of_edges()
        debiles = [(a, b) for a, b, d in self.G.edges(data=True) if d.get('peso', 0) < UMBRAL_ARISTA_MIN]
        self.G.remove_edges_from(debiles)
        self.stats['aristas'] = self.G.number_of_edges()
        self.logger.info(f"Aristas: {self.stats['aristas_brutas']} -> {self.stats['aristas']} "
                        f"(filtro >= {UMBRAL_ARISTA_MIN})")
        if self.stats['aristas'] == 0:
            self.logger.warning("0 aristas tras filtro: revisa relaciones disponibles.")
        self._marcar_multiplataforma()
        self.calcular_metricas()
        self._inferir_roles()
        self.guardar(conn)
        conn.close()

    def exportar(self):
        os.makedirs('outputs', exist_ok=True)
        nodos = list(self.attrs.items())
        top_infl = sorted(nodos, key=lambda kv: kv[1]['pagerank'], reverse=True)[:25]
        top_brok = sorted(nodos, key=lambda kv: kv[1]['betweenness'], reverse=True)[:25]
        def fila(a, at):
            return {'id_actor': a, 'nombre': at['nombre'], 'rol': at['rol'],
                    'plataforma': at['plataforma'], 'comunidad': at['comunidad'],
                    'pagerank': round(at['pagerank'], 6), 'betweenness': round(at['betweenness'], 6),
                    'alineamiento': self._dominante(at['stance']),
                    'foco_extranjero': list(at['foco_extranjero'].keys())}
        with open('outputs/red_stats.json', 'w', encoding='utf-8') as f:
            json.dump({'timestamp': datetime.now().isoformat(),
                       'top_influenciadores': [fila(a, at) for a, at in top_infl],
                       'top_brokers': [fila(a, at) for a, at in top_brok],
                       'stats': {k: v for k, v in self.stats.items()}}, f, ensure_ascii=False, indent=2)
        self.logger.info("Resultados exportados")

    def ejecutar(self):
        print("\n" + "=" * 70)
        print("[MOD_RED v4] Red de stakeholders (multi-relacional + roles)")
        print("=" * 70)
        self.construir_grafo()
        self.exportar()
        roles = Counter(at['rol'] for at in self.attrs.values())
        print("\n[RESUMEN]")
        print(f"  Nodos:                {self.stats['nodos']}")
        print(f"  Aristas (brutas):     {self.stats['aristas_brutas']}")
        print(f"  Aristas (filtradas):  {self.stats['aristas']}")
        print(f"    - co-narrativa:     {self.stats['rel_narrativa']}")
        print(f"    - co-extranjero:    {self.stats['rel_extranjero']}")
        print(f"    - co-url/hashtag:   {self.stats['rel_url']}")
        print(f"    - coordinacion:     {self.stats['rel_coord']}")
        print(f"  Comunidades:          {self.stats['comunidades']}")
        print(f"  Brokers (betw>0):     {self.stats['brokers']}")
        print(f"  Nodos multiplataforma:{self.stats['multiplataforma']}")
        print(f"\n  Roles de stakeholder:")
        for rol, n in roles.most_common():
            print(f"    {rol:<22} {n}")
        top = sorted(self.attrs.items(), key=lambda kv: kv[1]['pagerank'], reverse=True)[:5]
        print(f"\n  TOP 5 INFLUENCIADORES (pagerank):")
        for a, at in top:
            foco = ','.join(at['foco_extranjero'].keys()) or '-'
            print(f"    {at['nombre'][:26]:<26} rol={at['rol']:<16} foco_ext={foco}")
        print("=" * 70)


def main():
    ModeloRed().ejecutar()


if __name__ == "__main__":
    main()