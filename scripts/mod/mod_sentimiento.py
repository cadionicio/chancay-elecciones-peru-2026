#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MOD_SENTIMIENTO.PY - Análisis de sesgo FIMI (v2 - PRECISIÓN MEJORADA)
=====================================================================
QUÉ CAMBIÓ RESPECTO A LA VERSIÓN ANTERIOR:

  PROBLEMA RAÍZ CORREGIDO:
  El léxico viejo mezclaba palabras TEMÁTICAS (chancay, megapuerto, cosco)
  con palabras de POSTURA (cooperación, injerencia). Como casi todos los
  textos mencionan "chancay" o "megapuerto", TODO salía pro-china con
  stance=1.0, aunque el texto fuera CRÍTICO con China.

  Ejemplo del bug:
    "Chancay es una trampa de deuda que amenaza la soberanía"
    -> Viejo: chancay(+0.95) + megapuerto(+0.95) ganaban -> PRO-CHINA [MAL]
    -> Nuevo: solo cuentan "trampa de deuda"(-) y "soberania"(-) -> PRO-USA [OK]

  CAMBIOS:
  1) LEXICO SEPARADO:
     - TEMATICO: solo detecta relevancia (¿habla de Chancay/China/USA?).
       NO suma al stance.
     - POSTURA: SOLO estas palabras determinan pro-china vs pro-usa.
  2) ENGAGEMENT REAL: usa fact_interacciones.cantidad_compromiso para
     ponderar la confianza (un post con 10k engagement pesa más que uno
     con 0). Antes la confianza era arbitraria (total/5).
  3) RELEVANCIA: si el texto NO menciona el tema (sin palabra tematica),
     se marca neutral con confianza baja -> no contamina.
  4) BERT sigue como metadato (tono emocional), nunca decide la postura.
  5) RE-EJECUTABLE: limpia ana_sentimiento al inicio.

Solo usa datos que YA EXISTEN. Salida: ana_sentimiento.
  aspecto: pro_china | pro_usa | neutral
  puntuacion_sentimiento: -1 (USA) .. +1 (China)
  confianza: 0..1 (combina fuerza lexica + engagement)
"""
import sys, os, sqlite3, json, logging, re, math
from datetime import datetime
from collections import defaultdict
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    from transformers import pipeline
    _HAY_BERT = True
except ImportError:
    _HAY_BERT = False


class SentimentoLogger:
    def __init__(self):
        os.makedirs('logs', exist_ok=True)
        h = logging.FileHandler('logs/sentimiento_audit.log', encoding='utf-8')
        h.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        self.logger = logging.getLogger('SentimentoFIMI')
        self.logger.setLevel(logging.INFO)
        if not self.logger.handlers:
            self.logger.addHandler(h)
    def info(self, m):  self.logger.info(m);  print(f"INFO - {m}")
    def warning(self, m): self.logger.warning(m); print(f"WARNING - {m}")
    def error(self, m): self.logger.error(m); print(f"ERROR - {m}")


def _normalizar(texto):
    """minusculas + sin acentos para matching robusto."""
    if not texto:
        return ""
    t = texto.lower()
    t = ''.join(c for c in unicodedata.normalize('NFD', t)
                if unicodedata.category(c) != 'Mn')
    return t


class LexiconFIMI:
    """
    Lexico en DOS capas:
      - TEMATICO: detecta que el texto trata del tema (Chancay/China/USA/Peru).
        NO afecta la postura. Solo activa el analisis.
      - POSTURA: las UNICAS palabras que mueven el stance.
          * favorable_china: enmarca a China/proyecto como positivo
          * critico_china (favorable_usa): enmarca a China como amenaza/riesgo
    """
    def __init__(self):
        # ---- CAPA 1: TEMATICO (relevancia, NO postura) ----
        self.tematico = {
            'chancay', 'megapuerto', 'cosco', 'puerto', 'belt and road', 'bri',
            'franja y ruta', 'nueva ruta de la seda', 'china', 'chino', 'chinos',
            'eeuu', 'estados unidos', 'usa', 'norteamerica', 'washington',
            'peru', 'callao', 'huaral', 'inversion china', 'capital chino',
        }

        # ---- CAPA 2: POSTURA FAVORABLE A CHINA (enmarcado positivo) ----
        self.favorable_china = {
            'cooperacion': 0.70, 'socio comercial': 0.85, 'socio estrategico': 0.85,
            'beneficio mutuo': 0.90, 'ganar ganar': 0.90, 'ganar-ganar': 0.90,
            'oportunidad': 0.60, 'progreso': 0.55, 'modernizacion': 0.55,
            'generara empleo': 0.70, 'genera empleo': 0.70, 'empleos': 0.50,
            'desarrollo conjunto': 0.80, 'prosperidad': 0.65, 'crecimiento economico': 0.60,
            'hub logistico': 0.70, 'polo de desarrollo': 0.70, 'integracion regional': 0.65,
            'alianza': 0.60, 'amistad': 0.65, 'win win': 0.90, 'transformara': 0.55,
            'orgullo': 0.55, 'liderazgo regional': 0.65,
        }

        # ---- CAPA 2: POSTURA CRITICA A CHINA = FAVORABLE A USA ----
        self.critico_china = {
            'soberania': 0.80, 'injerencia': 0.90, 'interferencia': 0.88,
            'trampa de deuda': 0.95, 'trampa de la deuda': 0.95, 'endeudamiento': 0.70,
            'espionaje': 0.85, 'vigilancia': 0.70, 'control chino': 0.85,
            'amenaza': 0.75, 'riesgo': 0.55, 'dependencia': 0.65, 'colonialismo': 0.80,
            'neocolonialismo': 0.85, 'imperialismo': 0.65, 'hegemonia': 0.65,
            'perdida de soberania': 0.90, 'enclave chino': 0.85, 'militarizacion': 0.75,
            'uso militar': 0.85, 'base militar': 0.80, 'seguridad nacional': 0.75,
            'preocupacion': 0.50, 'advertencia': 0.55, 'alerta': 0.55,
            'entreguismo': 0.80, 'titere': 0.75, 'desestabilizacion': 0.70,
            'falta de transparencia': 0.75, 'opacidad': 0.70, 'corrupcion': 0.60,
        }

        # Precompilar patrones con limite de palabra
        self._pat_tema = {k: re.compile(r'\b' + re.escape(_normalizar(k)) + r'\b')
                          for k in self.tematico}
        self._pat_fav = {k: re.compile(r'\b' + re.escape(_normalizar(k)) + r'\b')
                         for k in self.favorable_china}
        self._pat_cri = {k: re.compile(r'\b' + re.escape(_normalizar(k)) + r'\b')
                         for k in self.critico_china}

    def score_texto(self, texto):
        """
        Devuelve: (stance, fuerza_lexica, es_relevante, palabras_detectadas)
          stance: -1 (pro-usa) .. +1 (pro-china), 0 = neutral
          fuerza_lexica: 0..1 (que tan marcada es la postura)
          es_relevante: bool (¿menciona el tema?)
          palabras: lista de (palabra, categoria, peso, conteo)
        """
        norm = _normalizar(texto)
        if not norm:
            return 0.0, 0.0, False, []

        palabras = []

        # 1) ¿Es relevante? (menciona el tema)
        es_relevante = False
        for k, pat in self._pat_tema.items():
            if pat.search(norm):
                es_relevante = True
                palabras.append((k, 'tema', 0.0, 1))
                break  # con uno basta para marcar relevancia

        # 2) POSTURA: solo favorable_china y critico_china suman
        favor = critico = 0.0

        for k, pat in self._pat_fav.items():
            n = len(pat.findall(norm))
            if n > 0:
                w = self.favorable_china[k] * (1.0 + math.log(n))
                favor += w
                palabras.append((k, 'favorable-china', round(self.favorable_china[k], 2), n))

        for k, pat in self._pat_cri.items():
            n = len(pat.findall(norm))
            if n > 0:
                w = self.critico_china[k] * (1.0 + math.log(n))
                critico += w
                palabras.append((k, 'critico-china', round(self.critico_china[k], 2), n))

        total = favor + critico
        if total == 0:
            # Relevante pero sin postura clara -> neutral informativo
            return 0.0, 0.0, es_relevante, palabras

        stance = (favor - critico) / total
        fuerza = min(total / 4.0, 1.0)   # normaliza la intensidad lexica
        return stance, fuerza, es_relevante, palabras


class ModeloSentimiento:
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.logger = SentimentoLogger()
        self.lexicon = LexiconFIMI()
        self.bert = None
        self.max_engagement = 1.0  # se calcula dinamicamente
        if _HAY_BERT:
            try:
                self.logger.info("Cargando BERT (cardiffnlp/twitter-roberta-base-sentiment)...")
                self.bert = pipeline("sentiment-analysis",
                                     model="cardiffnlp/twitter-roberta-base-sentiment", device=-1)
                self.logger.info("BERT cargado (solo como tono emocional / metadato)")
            except Exception as e:
                self.logger.warning(f"BERT no disponible, sigo con lexico: {str(e)[:60]}")
        else:
            self.logger.warning("transformers no instalado; uso solo lexico")
        self.stats = {'analizados': 0, 'pro_china': 0, 'pro_usa': 0, 'neutral': 0,
                      'no_relevante': 0, 'errores': 0,
                      'por_plataforma': defaultdict(lambda: {'pro_china': 0, 'pro_usa': 0, 'neutral': 0})}
        self.evidencia = []

    def conectar_bd(self):
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except Exception as e:
            self.logger.error(f"Error BD: {e}"); sys.exit(1)

    def tono_emocional_bert(self, texto):
        """Solo metadato. No afecta la postura geopolitica."""
        if not self.bert or not texto:
            return 0.0
        try:
            label = str(self.bert(texto[:512])[0].get('label', '')).lower()
            if 'label_2' in label or 'positive' in label or label == 'pos':
                return 0.5
            if 'label_0' in label or 'negative' in label or label == 'neg':
                return -0.5
            return 0.0
        except Exception:
            return 0.0

    def _calcular_max_engagement(self, conn):
        """Para normalizar la confianza por engagement real."""
        cur = conn.cursor()
        cur.execute("SELECT MAX(cantidad_compromiso) FROM fact_interacciones")
        row = cur.fetchone()
        self.max_engagement = float(row[0]) if row and row[0] else 1.0
        if self.max_engagement <= 0:
            self.max_engagement = 1.0
        self.logger.info(f"Engagement maximo (normalizador): {self.max_engagement:.1f}")

    def procesar_interacciones(self):
        conn = self.conectar_bd()
        cur = conn.cursor()
        cur.execute("DELETE FROM ana_sentimiento")   # RE-EJECUTABLE
        conn.commit()

        self._calcular_max_engagement(conn)

        cur.execute("""
            SELECT fi.id_interaccion, fi.texto_procesado, fi.plataforma, fi.marca_tiempo,
                   fi.cantidad_compromiso, da.nombre AS nombre_actor
            FROM fact_interacciones fi
            LEFT JOIN dim_actores da ON fi.id_actor = da.id_actor
            ORDER BY fi.id_interaccion
        """)
        interacciones = cur.fetchall()
        self.logger.info(f"Interacciones a analizar: {len(interacciones)}")
        if len(interacciones) < 20:
            self.logger.warning("MUY POCAS interacciones; repuebla fact_interacciones "
                                "(re-ejecuta transformador) o no sera representativo.")

        for inter in interacciones:
            try:
                texto = inter['texto_procesado'] or ''
                stance, fuerza, es_relevante, palabras = self.lexicon.score_texto(texto)
                tono = self.tono_emocional_bert(texto)

                # Engagement normalizado (0..1) con amortiguacion log
                eng = float(inter['cantidad_compromiso'] or 0)
                eng_norm = math.log1p(eng) / math.log1p(self.max_engagement) if self.max_engagement > 0 else 0.0
                eng_norm = max(0.0, min(eng_norm, 1.0))

                # Confianza = mezcla de fuerza lexica (70%) + engagement (30%)
                confianza = round(0.7 * fuerza + 0.3 * eng_norm, 4)

                # Clasificacion de postura
                if not es_relevante:
                    clase, etiqueta = 'neutral', 'No relevante'
                    self.stats['no_relevante'] += 1
                elif stance > 0.3:
                    clase, etiqueta = 'pro_china', 'Pro-China'
                elif stance < -0.3:
                    clase, etiqueta = 'pro_usa', 'Pro-USA'
                else:
                    clase, etiqueta = 'neutral', 'Neutral'

                self.stats[clase] += 1
                self.stats['por_plataforma'][inter['plataforma']][clase] += 1

                cur.execute("""
                    INSERT OR IGNORE INTO ana_sentimiento
                    (id_interaccion, aspecto, puntuacion_sentimiento, confianza, etiqueta,
                     marca_tiempo_analisis, datos_adicionales)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (inter['id_interaccion'], clase, round(stance, 4), confianza, etiqueta,
                      datetime.now().isoformat(),
                      json.dumps({'tono_emocional_bert': tono,
                                  'fuerza_lexica': round(fuerza, 3),
                                  'engagement_norm': round(eng_norm, 3),
                                  'es_relevante': es_relevante,
                                  'palabras_fimi': palabras,
                                  'n_palabras': len(palabras)}, ensure_ascii=False)))

                if confianza >= 0.5 and clase != 'neutral':
                    self.evidencia.append({'interaccion': inter['id_interaccion'],
                                           'actor': inter['nombre_actor'],
                                           'plataforma': inter['plataforma'], 'clase': clase,
                                           'stance': round(stance, 3), 'confianza': confianza,
                                           'engagement': eng,
                                           'texto': texto[:200]})
                self.stats['analizados'] += 1
            except Exception as e:
                self.logger.warning(f"Error interaccion: {str(e)[:60]}")
                self.stats['errores'] += 1

        conn.commit()
        conn.close()
        self.logger.info(f"Analizados: {self.stats['analizados']}")

    def exportar_resultados(self):
        os.makedirs('outputs', exist_ok=True)
        # Evidencia ordenada por confianza (las mas fuertes primero)
        self.evidencia.sort(key=lambda x: x['confianza'], reverse=True)
        with open('outputs/evidence_sentimiento.json', 'w', encoding='utf-8') as f:
            json.dump({'timestamp': datetime.now().isoformat(), 'total': len(self.evidencia),
                       'evidencia': self.evidencia[:500]}, f, ensure_ascii=False, indent=2)
        with open('outputs/sentimiento_stats.json', 'w', encoding='utf-8') as f:
            json.dump({'timestamp': datetime.now().isoformat(),
                       'resumen': {'pro_china': self.stats['pro_china'],
                                   'pro_usa': self.stats['pro_usa'],
                                   'neutral': self.stats['neutral'],
                                   'no_relevante': self.stats['no_relevante'],
                                   'total': self.stats['analizados']},
                       'por_plataforma': {k: dict(v) for k, v in self.stats['por_plataforma'].items()},
                       'errores': self.stats['errores']}, f, ensure_ascii=False, indent=2)
        self.logger.info("Resultados exportados")

    def ejecutar(self):
        print("\n" + "=" * 70)
        print("[MOD_SENTIMIENTO v2] Analisis de sesgo FIMI (precision mejorada)")
        print("=" * 70)
        self.procesar_interacciones()
        self.exportar_resultados()
        print("\n[RESUMEN]")
        print(f"  Pro-China: {self.stats['pro_china']}   Pro-USA: {self.stats['pro_usa']}")
        print(f"  Neutral:   {self.stats['neutral']}   (de los cuales no-relevantes: {self.stats['no_relevante']})")
        print(f"  Errores:   {self.stats['errores']}")
        total = max(self.stats['analizados'], 1)
        print(f"\n  Distribucion postura (sobre {total}):")
        print(f"    Pro-China: {100*self.stats['pro_china']/total:.1f}%")
        print(f"    Pro-USA:   {100*self.stats['pro_usa']/total:.1f}%")
        print(f"    Neutral:   {100*self.stats['neutral']/total:.1f}%")
        print("=" * 70)


def main():
    ModeloSentimiento().ejecutar()


if __name__ == "__main__":
    main()