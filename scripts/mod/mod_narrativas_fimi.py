#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MOD_NARRATIVAS_FIMI.PY - Narrativas por actor + Actividad Extranjera (v3)
========================================================================
CONSERVA TODO LO DE LA v2 (detección de narrativas por contenido y poblado
de ana_narrativas_fimi / fact_actor_narrativa, que mod_fimi consume tal cual)
y AÑADE la BÚSQUEDA DE ACTIVIDAD EXTRANJERA de mundo abierto.

POR QUÉ AQUÍ:
  Este módulo ya recorre el texto de cada interacción por actor. Es el lugar
  natural para, en la misma pasada conceptual, detectar QUÉ actores
  extranjeros se mencionan -SIN limitarse a China/EE.UU.- y atribuirlos al
  actor local. La capa analítica (dim_narrativas) solo conoce 2 países; esto
  abre el panorama (Rusia, Irán, Venezuela, etc.) y lo deja conectado a la red.

QUÉ AÑADE (no rompe el esquema; CREATE IF NOT EXISTS):
  - ana_actores_extranjeros        : un registro por actor extranjero
  - ana_actor_local_extranjero     : bipartito actor_local <-> actor_extranjero
  - dim_actores.datos_adicionales  : se enriquece con {"foco_extranjero": {...}}
  Distingue medios estatales (CGTN/RT/Xinhua/VOA) de amplificación anónima,
  y marca el "punto ciego": actores extranjeros sin cobertura analítica.

ORDEN: correr DESPUÉS de mod_sentimiento (igual que antes). La parte de
       actividad extranjera usa ana_nodos_red SI existe (de un ciclo previo)
       para la amplificación; si no, esa componente queda en 0 y se recalcula
       en el siguiente ciclo completo.

Usa: fact_interacciones (texto_procesado), dim_narrativas (palabras_clave),
     ana_sentimiento (postura/confianza). Requiere mod_sentimiento ANTES.
"""
import sys, os, sqlite3, json, logging, re
from datetime import datetime
from collections import defaultdict, Counter
from statistics import mean
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


# ============================================================================
# DICCIONARIO DE ACTORES EXTRANJEROS (MUNDO ABIERTO) - editable
#   categoria: potencia | regional
# ============================================================================
ACTORES_EXTRANJEROS = {
    "China": {"categoria": "potencia", "patrones": [
        r"\bchina\b", r"\bchino[s]?\b", r"\bpekin\b", r"\bbeijing\b", r"\bxi jinping\b",
        r"\bcosco\b", r"\bpcch\b", r"partido comunista chino", r"\bcgtn\b", r"\bxinhua\b",
        r"global times", r"franja y la ruta", r"belt and road", r"ruta de la seda",
        r"embajada (de )?china", r"inversion china", r"capital chino"]},
    "Estados Unidos": {"categoria": "potencia", "patrones": [
        # sin "usa" suelto (verbo) ni "america/americas" (continente): ver EXCLUSIONES
        r"estados unidos", r"\beeuu\b", r"\bee\.?\s?uu\.?\b", r"\be\.e\.u\.u\b",
        r"\beuu\b", r"\beua\b", r"washington", r"casa blanca", r"\btrump\b", r"\bbiden\b",
        r"pentagono", r"southcom", r"comando sur", r"voz de america", r"\bvoa\b",
        r"embajada (de )?(los )?estados unidos", r"embajada estadounidense",
        r"\bunited states\b", r"\bu\.s\.\b", r"shield of the americas"]},
    "Rusia": {"categoria": "potencia", "patrones": [
        r"\brusia\b", r"\bruso[s]?\b", r"\brusa[s]?\b", r"\bmoscu\b", r"\bputin\b",
        r"\bkremlin\b", r"russia today", r"\bsputnik\b"]},
    "Irán": {"categoria": "potencia", "patrones": [r"\biran\b", r"\birani\b", r"\bteheran\b"]},
    "Venezuela": {"categoria": "regional", "patrones": [
        r"\bvenezuela\b", r"\bvenezolano[s]?\b", r"\bmaduro\b", r"chavismo"]},
    "Cuba": {"categoria": "regional", "patrones": [r"\bcuba\b", r"\bcubano[s]?\b", r"la habana"]},
    "Brasil": {"categoria": "regional", "patrones": [
        r"\bbrasil\b", r"\bbrasilen[o0]?[s]?\b", r"\blula\b", r"\bbrasilia\b"]},
    "Chile": {"categoria": "regional", "patrones": [r"\bchile\b", r"\bchileno[s]?\b"]},
    "Colombia": {"categoria": "regional", "patrones": [r"\bcolombia\b", r"\bcolombiano[s]?\b", r"\bpetro\b"]},
    "Ecuador": {"categoria": "regional", "patrones": [r"\becuador\b", r"\becuatoriano[s]?\b"]},
    "Bolivia": {"categoria": "regional", "patrones": [r"\bbolivia\b", r"\bboliviano[s]?\b"]},
    "España / UE": {"categoria": "regional", "patrones": [r"\bespana\b", r"\bunion europea\b", r"\bbruselas\b"]},
    "Reino Unido": {"categoria": "regional", "patrones": [r"reino unido", r"gran bretana", r"\blondres\b"]},
}
MEDIOS_AFILIADOS = {"cgtn": "China", "xinhua": "China", "global times": "China",
                    "russia today": "Rusia", "sputnik": "Rusia",
                    "voa": "Estados Unidos", "voz de america": "Estados Unidos",
                    "bbc": "Reino Unido"}
EXCLUSIONES = [r"america latina", r"latinoamerica", r"sudamerica", r"norteamerica",
               r"\blas americas\b", r"\bamericas\b"]
PESO_RELEVANCIA, PESO_ALINEAMIENTO, PESO_AMPLIFICA = 0.45, 0.25, 0.30


class NarrativasLogger:
    def __init__(self):
        os.makedirs('logs', exist_ok=True)
        h = logging.FileHandler('logs/narrativas_audit.log', encoding='utf-8')
        h.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        self.logger = logging.getLogger('NarrativasFIMI')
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


class ModeloNarrativas:
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.logger = NarrativasLogger()
        self.stats = {'actores_con_narrativa': 0, 'pares_actor_narrativa': 0,
                      'posts_con_narrativa': 0, 'posts_sin_narrativa': 0,
                      'por_narrativa': defaultdict(int), 'errores': 0,
                      # nuevas
                      'ext_actores': 0, 'ext_pares_local': 0, 'ext_terceros': 0,
                      'ext_docs_fact': 0}
        # precompilar patrones de actores extranjeros
        self._ext = {a: {"categoria": d["categoria"], "rx": [re.compile(p) for p in d["patrones"]]}
                     for a, d in ACTORES_EXTRANJEROS.items()}
        self._excl = [re.compile(p) for p in EXCLUSIONES]
        self._medios = {re.compile(k): v for k, v in MEDIOS_AFILIADOS.items()}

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

    # ==================== (ORIGINAL) NARRATIVAS POR CONTENIDO ====================
    def _cargar_narrativas(self, cur):
        cur.execute("SELECT id_narrativa, nombre_narrativa, palabras_clave FROM dim_narrativas")
        narrativas = {}
        for n in cur.fetchall():
            try:
                claves = json.loads(n['palabras_clave']) if n['palabras_clave'] else []
            except Exception:
                claves = []
            patrones = []
            for k in claves:
                kn = _normalizar(str(k)).strip()
                if kn:
                    patrones.append(re.compile(r'\b' + re.escape(kn) + r'\b'))
            narrativas[n['id_narrativa']] = {'nombre': n['nombre_narrativa'],
                                             'claves': claves, 'patrones': patrones}
        self.logger.info(f"Narrativas cargadas: {[(i, v['nombre']) for i, v in narrativas.items()]}")
        return narrativas

    def _detectar_narrativas(self, texto_norm, narrativas):
        detectadas = []
        for nid, info in narrativas.items():
            if any(p.search(texto_norm) for p in info['patrones']):
                detectadas.append(nid)
        return detectadas

    def procesar(self):
        conn = self.conectar_bd()
        cur = conn.cursor()
        cur.execute("DELETE FROM ana_narrativas_fimi")     # RE-EJECUTABLE
        cur.execute("DELETE FROM fact_actor_narrativa")
        conn.commit()

        narrativas = self._cargar_narrativas(cur)
        if not narrativas:
            self.logger.warning("dim_narrativas vacía; nada que hacer.")
            conn.close()
            return

        cur.execute("SELECT COUNT(*) AS n FROM ana_sentimiento")
        if cur.fetchone()['n'] == 0:
            self.logger.warning("ana_sentimiento VACÍA. Corre mod_sentimiento ANTES; "
                                "la polaridad quedará en 0.")

        cur.execute("SELECT id_interaccion, puntuacion_sentimiento, confianza, aspecto FROM ana_sentimiento")
        sent = {r['id_interaccion']: (float(r['puntuacion_sentimiento'] or 0.0),
                                      float(r['confianza'] or 0.0),
                                      r['aspecto'] or 'neutral') for r in cur.fetchall()}

        cur.execute("""SELECT id_interaccion, id_actor, texto_procesado, fecha
                       FROM fact_interacciones""")
        filas = cur.fetchall()
        self.logger.info(f"Interacciones a clasificar: {len(filas)}")

        agg = defaultdict(lambda: {'volumen': 0, 'polaridades': [], 'confianzas': [],
                                   'n_china': 0, 'n_usa': 0, 'n_neutral': 0, 'ultima': None})
        total_posts_actor = defaultdict(int)

        for r in filas:
            a = r['id_actor']
            if a is None:
                continue
            total_posts_actor[a] += 1
            texto_norm = _normalizar(r['texto_procesado'] or '')
            if not texto_norm:
                self.stats['posts_sin_narrativa'] += 1
                continue
            detectadas = self._detectar_narrativas(texto_norm, narrativas)
            if not detectadas:
                self.stats['posts_sin_narrativa'] += 1
                continue
            self.stats['posts_con_narrativa'] += 1
            pol, conf, aspecto = sent.get(r['id_interaccion'], (0.0, 0.0, 'neutral'))
            for nid in detectadas:
                d = agg[(a, nid)]
                d['volumen'] += 1
                d['polaridades'].append(pol)
                d['confianzas'].append(conf)
                if aspecto == 'pro_china':
                    d['n_china'] += 1
                elif aspecto == 'pro_usa':
                    d['n_usa'] += 1
                else:
                    d['n_neutral'] += 1
                if r['fecha'] and (d['ultima'] is None or str(r['fecha']) > str(d['ultima'])):
                    d['ultima'] = r['fecha']
                self.stats['por_narrativa'][nid] += 1

        actores_tocados = set()
        for (a, nid), d in agg.items():
            try:
                volumen = d['volumen']
                if volumen == 0:
                    continue
                polaridad = mean(d['polaridades']) if d['polaridades'] else 0.0
                conf_sent = mean(d['confianzas']) if d['confianzas'] else 0.0
                conteos = {'pro_china': d['n_china'], 'pro_usa': d['n_usa'], 'neutral': d['n_neutral']}
                dominante = max(conteos, key=conteos.get) if any(conteos.values()) else 'neutral'
                total_a = max(total_posts_actor.get(a, 1), 1)
                porcentaje = volumen / total_a
                conf_vol = min(volumen / 10.0, 1.0)
                confianza = round(0.5 * conf_vol + 0.5 * conf_sent, 4)

                cur.execute("""INSERT OR REPLACE INTO ana_narrativas_fimi
                    (id_narrativa, id_actor, volumen_posts, sentimiento_dominante,
                     puntuacion_polaridad, confianza_analisis, marca_tiempo_analisis, datos_adicionales)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (nid, a, volumen, dominante, round(polaridad, 4), confianza,
                     datetime.now().isoformat(),
                     json.dumps({'n_china': d['n_china'], 'n_usa': d['n_usa'],
                                 'n_neutral': d['n_neutral'], 'porcentaje_posts': round(porcentaje, 4)})))
                cur.execute("""INSERT OR REPLACE INTO fact_actor_narrativa
                    (id_actor, id_narrativa, frecuencia, ultima_mencion,
                     sentimiento_promedio, porcentaje_posts, datos_adicionales)
                    VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (a, nid, volumen, d['ultima'], round(polaridad, 4), round(porcentaje, 4),
                     json.dumps({'dominante': dominante})))
                actores_tocados.add(a)
                self.stats['pares_actor_narrativa'] += 1
            except Exception as e:
                self.logger.warning(f"Error par ({a},{nid}): {str(e)[:60]}")
                self.stats['errores'] += 1

        self.stats['actores_con_narrativa'] = len(actores_tocados)
        conn.commit()
        conn.close()
        self.logger.info(f"Pares actor-narrativa: {self.stats['pares_actor_narrativa']} | "
                        f"Actores con narrativa: {self.stats['actores_con_narrativa']}")

    # ==================== (NUEVO) BÚSQUEDA DE ACTIVIDAD EXTRANJERA ====================
    def _detecta_ext(self, texto):
        tn = _normalizar(texto)
        if not tn:
            return {}
        enc = {}
        for actor, d in self._ext.items():
            n = sum(len(rx.findall(tn)) for rx in d["rx"])
            if n:
                enc[actor] = n
        if any(rx.search(tn) for rx in self._excl):
            limp = tn
            for rx in self._excl:
                limp = rx.sub(" ", limp)
            if sum(len(rx.findall(limp)) for rx in self._ext["Estados Unidos"]["rx"]) == 0:
                enc.pop("Estados Unidos", None)
        return enc

    def _medio_estatal(self, texto):
        tn = _normalizar(texto)
        for rx, pais in self._medios.items():
            if rx.search(tn):
                return pais
        return None

    def procesar_actividad_extranjera(self):
        conn = self.conectar_bd()
        cur = conn.cursor()
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS ana_actores_extranjeros (
            id INTEGER PRIMARY KEY AUTOINCREMENT, actor_extranjero TEXT, categoria TEXT,
            documentos INTEGER, engagement REAL, es_medio_estatal INTEGER DEFAULT 0,
            n_actores_locales INTEGER DEFAULT 0, pagerank_max REAL DEFAULT 0,
            stance_a_favor INTEGER DEFAULT 0, stance_en_contra INTEGER DEFAULT 0,
            stance_neutral INTEGER DEFAULT 0, cobertura_analitica INTEGER DEFAULT 0,
            score_actividad REAL DEFAULT 0, plataformas TEXT,
            marca_tiempo_analisis TIMESTAMP, datos_adicionales TEXT);
        CREATE TABLE IF NOT EXISTS ana_actor_local_extranjero (
            id INTEGER PRIMARY KEY AUTOINCREMENT, id_actor INTEGER, actor_extranjero TEXT,
            menciones INTEGER, engagement REAL, plataformas TEXT, marca_tiempo_analisis TIMESTAMP);
        """)
        cur.execute("DELETE FROM ana_actores_extranjeros")
        cur.execute("DELETE FROM ana_actor_local_extranjero")
        conn.commit()

        docs = Counter(); eng = Counter(); plat = defaultdict(Counter)
        bip = defaultdict(lambda: {'menciones': 0, 'eng': 0.0, 'plat': Counter()})
        foco_local = defaultdict(Counter)

        # (A) fact_interacciones: atribuible a actor local
        cur.execute("""SELECT id_actor, texto_procesado, plataforma, cantidad_compromiso
                       FROM fact_interacciones""")
        for r in cur.fetchall():
            ext = self._detecta_ext(r['texto_procesado'])
            if not ext:
                continue
            self.stats['ext_docs_fact'] += 1
            e = float(r['cantidad_compromiso'] or 0); p = r['plataforma'] or 'desconocida'
            for actor in ext:
                docs[actor] += 1; eng[actor] += e; plat[actor][p] += 1
                if r['id_actor'] is not None:
                    k = (r['id_actor'], actor)
                    bip[k]['menciones'] += 1; bip[k]['eng'] += e; bip[k]['plat'][p] += 1
                    foco_local[r['id_actor']][actor] += 1

        # (B) tablas raw: panorama total
        fuentes = [("raw_tweets", "texto_tweet", "twitter",
                    "cantidad_likes+cantidad_retweets+cantidad_replies"),
                   ("raw_videos_tiktok", "descripcion_video||' '||COALESCE(musica,'')", "tiktok",
                    "cantidad_likes+cantidad_comentarios+cantidad_compartidos"),
                   ("raw_videos_youtube", "titulo_video||' '||COALESCE(descripcion_video,'')", "youtube",
                    "cantidad_likes+cantidad_comentarios"),
                   ("raw_articulos_noticias",
                    "titulo_noticia||' '||COALESCE(descripcion_articulo,'')||' '||COALESCE(contenido_articulo,'')||' '||COALESCE(medio_origen,'')",
                    "noticias", "0")]
        medios = Counter()
        for tabla, expr, p, expr_eng in fuentes:
            if not self._existe(conn, tabla):
                continue
            try:
                rows = cur.execute(f"SELECT {expr} AS txt, ({expr_eng}) AS eng FROM {tabla}").fetchall()
            except sqlite3.OperationalError:
                rows = cur.execute(f"SELECT {expr} AS txt, 0 AS eng FROM {tabla}").fetchall()
            for r in rows:
                ext = self._detecta_ext(r['txt'])
                m = self._medio_estatal(r['txt'])
                if m:
                    medios[m] += 1
                for actor in ext:
                    docs[actor] += 1; eng[actor] += float(r['eng'] or 0); plat[actor][p] += 1
        if self._existe(conn, "raw_canales_youtube"):
            for r in cur.execute("SELECT nombre_canal, descripcion_canal FROM raw_canales_youtube"):
                m = self._medio_estatal((r['nombre_canal'] or '') + ' ' + (r['descripcion_canal'] or ''))
                if m:
                    medios[m] += 1

        # (C) stance (solo China/EE.UU. cubiertos por la capa)
        stance = {}
        if self._existe(conn, "ana_sentimiento"):
            cnt = {row['aspecto']: row['n'] for row in cur.execute(
                """SELECT s.aspecto, COUNT(*) n FROM ana_sentimiento s
                   JOIN fact_interacciones f ON f.id_interaccion=s.id_interaccion
                   GROUP BY s.aspecto""")}
            pc, pu, ne = cnt.get('pro_china', 0), cnt.get('pro_usa', 0), cnt.get('neutral', 0)
            stance["China"] = {'favor': pc, 'contra': pu, 'neutral': ne}
            stance["Estados Unidos"] = {'favor': pu, 'contra': pc, 'neutral': ne}

        # (D) amplificación: pagerank de actores locales (de ana_nodos_red si existe)
        pr = {}
        if self._existe(conn, "ana_nodos_red"):
            for r in cur.execute("SELECT id_actor, puntuacion_pagerank FROM ana_nodos_red"):
                pr[r['id_actor']] = float(r['puntuacion_pagerank'] or 0)
        pr_max = defaultdict(float); nloc = defaultdict(set)
        for (idl, actor), v in bip.items():
            pr_max[actor] = max(pr_max[actor], pr.get(idl, 0.0)); nloc[actor].add(idl)

        # (E) score + persistencia
        mx_d = max(docs.values()) if docs else 1
        mx_e = max(eng.values()) if eng else 1
        mx_p = max(pr_max.values()) if pr_max else 1
        if mx_p == 0:
            mx_p = 1
        ahora = datetime.now().isoformat()
        ranking = []
        for actor in docs:
            cat = self._ext[actor]["categoria"]
            rel = 0.6 * (docs[actor] / mx_d) + 0.4 * (eng[actor] / mx_e)
            st = stance.get(actor)
            if st and (st['favor'] + st['contra']) > 0:
                ali = st['favor'] / (st['favor'] + st['contra']); cob = 1
            else:
                ali = 0.0; cob = 0
            amp = pr_max.get(actor, 0.0) / mx_p
            score = PESO_RELEVANCIA * rel + PESO_ALINEAMIENTO * ali + PESO_AMPLIFICA * amp
            ranking.append((actor, cat, docs[actor], eng[actor], 1 if actor in medios else 0,
                            len(nloc.get(actor, set())), pr_max.get(actor, 0.0),
                            (st['favor'] if st else 0), (st['contra'] if st else 0),
                            (st['neutral'] if st else 0), cob, score, dict(plat[actor])))
        ranking.sort(key=lambda x: x[11], reverse=True)
        for (actor, cat, d, e, esm, nl, prm, fa, ec, neu, cob, score, plats) in ranking:
            cur.execute("""INSERT INTO ana_actores_extranjeros
                (actor_extranjero,categoria,documentos,engagement,es_medio_estatal,n_actores_locales,
                 pagerank_max,stance_a_favor,stance_en_contra,stance_neutral,cobertura_analitica,
                 score_actividad,plataformas,marca_tiempo_analisis,datos_adicionales)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (actor, cat, d, round(e, 2), esm, nl, round(prm, 6), fa, ec, neu, cob,
                 round(score, 4), json.dumps(plats, ensure_ascii=False), ahora,
                 json.dumps({'medio_estatal_docs': medios.get(actor, 0)}, ensure_ascii=False)))
        self.stats['ext_actores'] = len(ranking)
        self.stats['ext_terceros'] = sum(1 for x in ranking
                                         if x[0] not in ("China", "Estados Unidos") and x[2] > 0)

        for (idl, actor), v in bip.items():
            cur.execute("""INSERT INTO ana_actor_local_extranjero
                (id_actor,actor_extranjero,menciones,engagement,plataformas,marca_tiempo_analisis)
                VALUES (?,?,?,?,?,?)""",
                (idl, actor, v['menciones'], round(v['eng'], 2),
                 json.dumps(dict(v['plat']), ensure_ascii=False), ahora))
            self.stats['ext_pares_local'] += 1

        if self._existe(conn, "dim_actores"):
            for idl, c in foco_local.items():
                row = cur.execute("SELECT datos_adicionales FROM dim_actores WHERE id_actor=?",
                                  (idl,)).fetchone()
                base = {}
                if row and row['datos_adicionales']:
                    try:
                        base = json.loads(row['datos_adicionales'])
                    except Exception:
                        base = {}
                base['foco_extranjero'] = dict(c.most_common())
                cur.execute("UPDATE dim_actores SET datos_adicionales=? WHERE id_actor=?",
                            (json.dumps(base, ensure_ascii=False), idl))

        conn.commit()
        conn.close()

    # ==================== EXPORTS ====================
    def exportar_resultados(self):
        os.makedirs('outputs', exist_ok=True)
        conn = self.conectar_bd()
        cur = conn.cursor()
        cur.execute("""SELECT anf.id_narrativa, dn.nombre_narrativa, anf.id_actor, da.nombre,
                       anf.volumen_posts, anf.sentimiento_dominante, anf.puntuacion_polaridad,
                       anf.confianza_analisis
                       FROM ana_narrativas_fimi anf
                       LEFT JOIN dim_narrativas dn ON dn.id_narrativa = anf.id_narrativa
                       LEFT JOIN dim_actores da ON da.id_actor = anf.id_actor
                       ORDER BY anf.volumen_posts DESC, anf.confianza_analisis DESC LIMIT 100""")
        datos = [{'narrativa': r['nombre_narrativa'], 'id_actor': r['id_actor'], 'actor': r['nombre'],
                  'volumen': r['volumen_posts'], 'dominante': r['sentimiento_dominante'],
                  'polaridad': round(r['puntuacion_polaridad'], 3),
                  'confianza': round(r['confianza_analisis'], 3)} for r in cur.fetchall()]
        cur.execute("""SELECT dn.nombre_narrativa, COUNT(*) actores, SUM(anf.volumen_posts) posts
                       FROM ana_narrativas_fimi anf
                       LEFT JOIN dim_narrativas dn ON dn.id_narrativa = anf.id_narrativa
                       GROUP BY anf.id_narrativa ORDER BY posts DESC""")
        resumen = [{'narrativa': r['nombre_narrativa'], 'actores': r['actores'], 'posts': r['posts']}
                   for r in cur.fetchall()]
        with open('outputs/narrativas_stats.json', 'w', encoding='utf-8') as f:
            json.dump({'timestamp': datetime.now().isoformat(), 'resumen_por_narrativa': resumen,
                       'total_analisis': len(datos), 'top_resultados': datos}, f,
                      ensure_ascii=False, indent=2)
        # export actividad extranjera
        cur.execute("""SELECT actor_extranjero, categoria, documentos, engagement, es_medio_estatal,
                       n_actores_locales, cobertura_analitica, score_actividad, plataformas
                       FROM ana_actores_extranjeros ORDER BY score_actividad DESC""")
        ext = [dict(r) for r in cur.fetchall()]
        with open('outputs/actividad_extranjera.json', 'w', encoding='utf-8') as f:
            json.dump({'timestamp': datetime.now().isoformat(), 'actores_extranjeros': ext},
                      f, ensure_ascii=False, indent=2)
        conn.close()
        self.logger.info("Resultados exportados")

    def ejecutar(self):
        print("\n" + "=" * 70)
        print("[MOD_NARRATIVAS v3] Narrativas por actor + Actividad Extranjera")
        print("=" * 70)
        self.procesar()
        self.procesar_actividad_extranjera()
        self.exportar_resultados()

        print("\n[RESUMEN NARRATIVAS]")
        print(f"  Posts con narrativa:   {self.stats['posts_con_narrativa']}")
        print(f"  Pares actor-narrativa: {self.stats['pares_actor_narrativa']}")
        print(f"  Actores con narrativa: {self.stats['actores_con_narrativa']}")

        print("\n[RESUMEN ACTIVIDAD EXTRANJERA]")
        conn = self.conectar_bd(); cur = conn.cursor()
        cur.execute("""SELECT actor_extranjero, categoria, documentos, n_actores_locales,
                       cobertura_analitica, score_actividad FROM ana_actores_extranjeros
                       ORDER BY score_actividad DESC""")
        filas = cur.fetchall(); conn.close()
        print(f"  {'ACTOR':<16}{'CAT':<10}{'DOCS':>6}{'LOCALES':>9}{'COB':>5}{'SCORE':>8}")
        print("  " + "-" * 54)
        for r in filas:
            print(f"  {r['actor_extranjero']:<16}{r['categoria']:<10}{r['documentos']:>6}"
                  f"{r['n_actores_locales']:>9}{'si' if r['cobertura_analitica'] else 'NO':>5}"
                  f"{r['score_actividad']:>8.3f}")
        terceros = [r['actor_extranjero'] for r in filas
                    if r['actor_extranjero'] not in ("China", "Estados Unidos") and r['documentos'] > 0]
        if filas:
            print(f"\n  Dominante: {filas[0]['actor_extranjero']} ({filas[0]['score_actividad']:.3f})")
        if terceros:
            print(f"  Terceros (punto ciego de la capa analitica): {', '.join(terceros)}")
        print("=" * 70)


def main():
    ModeloNarrativas().ejecutar()


if __name__ == "__main__":
    main()