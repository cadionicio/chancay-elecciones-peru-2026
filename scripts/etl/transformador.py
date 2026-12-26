#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRANSFORMADOR.PY - Transformación RAW → DIM/FACT
FASE 3: Convierte datos limpios en dimensiones y hechos FIMI

COBERTURA COMPLETA - 7 TABLAS RAW:
✅ raw_tweets
✅ raw_usuarios_twitter
✅ raw_videos_youtube
✅ raw_canales_youtube
✅ raw_articulos_noticias
✅ raw_usuarios_tiktok
✅ raw_videos_tiktok
"""
import sys, os, sqlite3, json, re
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

class Transformador:
    """Transforma RAW → DIM/FACT con cobertura COMPLETA"""
    
    def __init__(self, db_path='database/monitoreo.db'):
        self.db_path = db_path
        self.stats = {
            'actores_creados': 0,
            'interacciones_creadas': 0,
            'narrativas_detectadas': 0,
            'errores': 0
        }
        
        self.palabras_narrativas = {
            'Chancay': ['chancay', 'megapuerto', 'cosco', 'puerto', 'china'],
            'Soberanía': ['soberanía', 'injerencia', 'extranjero', 'independencia', 'perú'],
            'Inversión': ['inversión', 'desarrollo', 'cooperación', 'económico', 'comercio'],
            'Seguridad': ['seguridad', 'estratégico', 'defensa', 'militar', 'amenaza'],
            'Transparencia': ['transparencia', 'corrupción', 'gobiernos', 'acuerdos', 'secreto']
        }
    
    def conectar_bd(self):
        """Conecta a la BD"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except Exception as e:
            print(f"✗ Error conectando BD: {e}")
            sys.exit(1)
    
    def _asegurar_bandera_procesado(self, conn, tabla):
        """Agrega columna 'procesado' si no existe"""
        cursor = conn.cursor()
        columnas = [fila[1] for fila in cursor.execute(f"PRAGMA table_info({tabla})").fetchall()]
        
        if 'procesado' not in columnas:
            try:
                cursor.execute(f"ALTER TABLE {tabla} ADD COLUMN procesado INTEGER DEFAULT 0")
                conn.commit()
                print(f"  ✓ Columna 'procesado' añadida a {tabla}")
            except Exception as e:
                print(f"  ⚠️  {tabla}: {e}")
    
    def detectar_narrativa(self, texto):
        """Detecta narrativa FIMI por palabras clave"""
        if not texto:
            return None
        
        texto_lower = texto.lower()
        puntuaciones = {}
        
        for narrativa, palabras in self.palabras_narrativas.items():
            score = sum(1 for palabra in palabras if palabra in texto_lower)
            if score > 0:
                puntuaciones[narrativa] = score
        
        if puntuaciones:
            return max(puntuaciones, key=puntuaciones.get)
        return None
    
    def calcular_compromiso(self, likes, retweets, replies, quotes, bookmarks):
        """Calcula métrica de compromiso total"""
        return likes + (retweets * 2) + (replies * 1.5) + (quotes * 2) + bookmarks
    
    def procesar_tweets(self):
        """Transforma raw_tweets → dim_actores + fact_interacciones"""
        print("\n[TRANSFORMANDO] raw_tweets...")
        
        conn = self.conectar_bd()
        self._asegurar_bandera_procesado(conn, 'raw_tweets')
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT * FROM raw_tweets WHERE procesado = 0 ORDER BY id")
            tweets = cursor.fetchall()
            
            if len(tweets) == 0:
                print(f"  → 0 tweets pendientes")
                conn.close()
                return
            
            print(f"  → {len(tweets)} tweets pendientes de procesar")
            actores_procesados = set()
            interacciones_creadas = 0
            
            for tweet in tweets:
                try:
                    tweet_dict = dict(tweet)
                    id_actor = None
                    nombre_autor = tweet_dict['nombre_autor']
                    
                    if nombre_autor not in actores_procesados:
                        cursor.execute("""
                            INSERT OR IGNORE INTO dim_actores
                            (nombre, tipo, plataforma, ubicacion, es_oficial, fecha_deteccion,
                             cantidad_seguidores_inicial, cantidad_seguidores_actual, datos_adicionales)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            nombre_autor,
                            'usuario_twitter',
                            'twitter',
                            tweet_dict.get('ubicacion_autor', ''),
                            1 if tweet_dict.get('es_verificado') else 0,
                            tweet_dict['fecha_creacion'],
                            tweet_dict.get('cantidad_seguidores', 0),
                            tweet_dict.get('cantidad_seguidores', 0),
                            json.dumps({'id_usuario': tweet_dict.get('id_usuario')})
                        ))
                        self.stats['actores_creados'] += 1
                        actores_procesados.add(nombre_autor)
                    
                    cursor.execute(
                        "SELECT id_actor FROM dim_actores WHERE nombre = ? AND plataforma = ?",
                        (nombre_autor, 'twitter')
                    )
                    result = cursor.fetchone()
                    if result:
                        id_actor = result['id_actor']
                    
                    if not id_actor:
                        continue
                    
                    id_narrativa = None
                    narrativa_detectada = self.detectar_narrativa(tweet_dict['texto_tweet'])
                    
                    if narrativa_detectada:
                        cursor.execute(
                            "SELECT id_narrativa FROM dim_narrativas WHERE nombre_narrativa = ?",
                            (narrativa_detectada,)
                        )
                        result = cursor.fetchone()
                        if result:
                            id_narrativa = result['id_narrativa']
                            self.stats['narrativas_detectadas'] += 1
                    
                    urls = []
                    hashtags = []
                    
                    if tweet_dict.get('urls'):
                        try:
                            urls_json = json.loads(tweet_dict['urls'])
                            urls = urls_json if isinstance(urls_json, list) else []
                        except:
                            pass
                    
                    if tweet_dict.get('hashtags'):
                        try:
                            hashtags_json = json.loads(tweet_dict['hashtags'])
                            hashtags = hashtags_json if isinstance(hashtags_json, list) else []
                        except:
                            pass
                    
                    cantidad_compromiso = self.calcular_compromiso(
                        tweet_dict.get('cantidad_likes', 0),
                        tweet_dict.get('cantidad_retweets', 0),
                        tweet_dict.get('cantidad_replies', 0),
                        tweet_dict.get('cantidad_quotes', 0),
                        tweet_dict.get('cantidad_bookmarks', 0)
                    )
                    
                    cursor.execute("""
                        INSERT INTO fact_interacciones
                        (id_actor, id_narrativa, fecha, plataforma, tipo_accion,
                         texto_procesado, urls, hashtags, cantidad_compromiso,
                         es_sentimiento_positivo, datos_adicionales, marca_tiempo, fecha_insercion)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        id_actor, id_narrativa, tweet_dict['fecha_creacion'],
                        'twitter', 'tweet', tweet_dict['texto_tweet'][:1000],
                        json.dumps(urls), json.dumps(hashtags), cantidad_compromiso,
                        1 if cantidad_compromiso > 100 else 0,
                        json.dumps({'id_tweet': tweet_dict['id_tweet']}),
                        datetime.now().isoformat(), datetime.now().isoformat()
                    ))
                    
                    if id_narrativa:
                        cursor.execute("""
                            INSERT OR IGNORE INTO fact_actor_narrativa
                            (id_actor, id_narrativa, frecuencia, ultima_mencion, sentimiento_promedio)
                            VALUES (?, ?, 1, ?, 0.5)
                        """, (id_actor, id_narrativa, tweet_dict['fecha_creacion']))
                    
                    cursor.execute("UPDATE raw_tweets SET procesado = 1 WHERE id = ?", (tweet_dict['id'],))
                    interacciones_creadas += 1
                
                except Exception as e:
                    print(f"  ✗ Tweet: {str(e)[:60]}")
                    self.stats['errores'] += 1
            
            conn.commit()
            print(f"  ✓ {interacciones_creadas} interacciones creadas")
            conn.close()
        
        except Exception as e:
            print(f"  ✗ Error: {e}")
            self.stats['errores'] += 1
    
    def procesar_usuarios_twitter(self):
        """Transforma raw_usuarios_twitter → dim_actores"""
        print("\n[TRANSFORMANDO] raw_usuarios_twitter...")
        
        conn = self.conectar_bd()
        self._asegurar_bandera_procesado(conn, 'raw_usuarios_twitter')
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT * FROM raw_usuarios_twitter WHERE procesado = 0")
            usuarios = cursor.fetchall()
            
            if len(usuarios) == 0:
                print(f"  → 0 usuarios pendientes")
                conn.close()
                return
            
            print(f"  → {len(usuarios)} usuarios pendientes de procesar")
            actores_creados = 0
            
            for usuario in usuarios:
                try:
                    usuario_dict = dict(usuario)
                    
                    cursor.execute("""
                        INSERT OR IGNORE INTO dim_actores
                        (nombre, tipo, plataforma, es_oficial, fecha_deteccion,
                         cantidad_seguidores_inicial, cantidad_seguidores_actual, datos_adicionales)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        usuario_dict['nombre_usuario'],
                        'usuario_twitter',
                        'twitter',
                        1 if usuario_dict.get('es_verificado') else 0,
                        datetime.now().isoformat(),
                        usuario_dict.get('cantidad_seguidores', 0),
                        usuario_dict.get('cantidad_seguidores', 0),
                        json.dumps({'id_usuario': usuario_dict['id_usuario']})
                    ))
                    
                    cursor.execute("UPDATE raw_usuarios_twitter SET procesado = 1 WHERE id_usuario = ?", 
                                   (usuario_dict['id_usuario'],))
                    actores_creados += 1
                    self.stats['actores_creados'] += 1
                
                except Exception as e:
                    print(f"  ✗ Usuario: {str(e)[:60]}")
                    self.stats['errores'] += 1
            
            conn.commit()
            print(f"  ✓ {actores_creados} actores creados")
            conn.close()
        
        except Exception as e:
            print(f"  ✗ Error: {e}")
            self.stats['errores'] += 1
    
    def procesar_videos_youtube(self):
        """Transforma raw_videos_youtube → fact_interacciones"""
        print("\n[TRANSFORMANDO] raw_videos_youtube...")
        
        conn = self.conectar_bd()
        self._asegurar_bandera_procesado(conn, 'raw_videos_youtube')
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT * FROM raw_videos_youtube WHERE procesado = 0")
            videos = cursor.fetchall()
            
            if len(videos) == 0:
                print(f"  → 0 videos pendientes")
                conn.close()
                return
            
            print(f"  → {len(videos)} videos pendientes de procesar")
            actores_procesados = set()
            interacciones_creadas = 0
            
            for video in videos:
                try:
                    video_dict = dict(video)
                    nombre_canal = video_dict['nombre_canal']
                    
                    if nombre_canal not in actores_procesados:
                        cursor.execute("""
                            INSERT OR IGNORE INTO dim_actores
                            (nombre, tipo, plataforma, es_oficial, fecha_deteccion,
                             cantidad_seguidores_inicial, cantidad_seguidores_actual, datos_adicionales)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            nombre_canal, 'canal_youtube', 'youtube', 0,
                            video_dict['fecha_publicacion'],
                            video_dict.get('cantidad_suscriptores', 0),
                            video_dict.get('cantidad_suscriptores', 0),
                            json.dumps({'id_canal': video_dict.get('id_canal', '')})
                        ))
                        self.stats['actores_creados'] += 1
                        actores_procesados.add(nombre_canal)
                    
                    cursor.execute(
                        "SELECT id_actor FROM dim_actores WHERE nombre = ? AND plataforma = ?",
                        (nombre_canal, 'youtube')
                    )
                    result = cursor.fetchone()
                    if not result:
                        continue
                    
                    id_actor = result['id_actor']
                    id_narrativa = None
                    narrativa = self.detectar_narrativa(
                        f"{video_dict['titulo_video']} {video_dict['descripcion_video']}"
                    )
                    
                    if narrativa:
                        cursor.execute(
                            "SELECT id_narrativa FROM dim_narrativas WHERE nombre_narrativa = ?",
                            (narrativa,)
                        )
                        result = cursor.fetchone()
                        if result:
                            id_narrativa = result['id_narrativa']
                            self.stats['narrativas_detectadas'] += 1
                    
                    cantidad_compromiso = (
                        video_dict.get('cantidad_likes', 0) +
                        (video_dict.get('cantidad_comentarios', 0) * 1.5) +
                        (video_dict.get('cantidad_vistas', 0) * 0.01)
                    )
                    
                    cursor.execute("""
                        INSERT INTO fact_interacciones
                        (id_actor, id_narrativa, fecha, plataforma, tipo_accion,
                         texto_procesado, urls, hashtags, cantidad_compromiso,
                         es_sentimiento_positivo, datos_adicionales, marca_tiempo, fecha_insercion)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        id_actor, id_narrativa, video_dict['fecha_publicacion'],
                        'youtube', 'video',
                        f"{video_dict['titulo_video']} - {video_dict['descripcion_video']}"[:1000],
                        json.dumps([video_dict['url_video']] if video_dict.get('url_video') else []),
                        json.dumps([]), cantidad_compromiso,
                        1 if cantidad_compromiso > 100 else 0,
                        json.dumps({'id_video': video_dict['id_video']}),
                        datetime.now().isoformat(), datetime.now().isoformat()
                    ))
                    
                    cursor.execute("UPDATE raw_videos_youtube SET procesado = 1 WHERE id_video = ?", 
                                   (video_dict['id_video'],))
                    interacciones_creadas += 1
                
                except Exception as e:
                    print(f"  ✗ Video: {str(e)[:60]}")
                    self.stats['errores'] += 1
            
            conn.commit()
            print(f"  ✓ {interacciones_creadas} interacciones creadas")
            conn.close()
        
        except Exception as e:
            print(f"  ✗ Error: {e}")
            self.stats['errores'] += 1
    
    def procesar_canales_youtube(self):
        """Transforma raw_canales_youtube → dim_actores"""
        print("\n[TRANSFORMANDO] raw_canales_youtube...")
        
        conn = self.conectar_bd()
        self._asegurar_bandera_procesado(conn, 'raw_canales_youtube')
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT * FROM raw_canales_youtube WHERE procesado = 0")
            canales = cursor.fetchall()
            
            if len(canales) == 0:
                print(f"  → 0 canales pendientes")
                conn.close()
                return
            
            print(f"  → {len(canales)} canales pendientes de procesar")
            actores_creados = 0
            
            for canal in canales:
                try:
                    canal_dict = dict(canal)
                    
                    cursor.execute("""
                        INSERT OR IGNORE INTO dim_actores
                        (nombre, tipo, plataforma, es_oficial, fecha_deteccion,
                         cantidad_seguidores_inicial, cantidad_seguidores_actual, datos_adicionales)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        canal_dict['nombre_canal'],
                        'canal_youtube',
                        'youtube',
                        0,
                        datetime.now().isoformat(),
                        canal_dict.get('cantidad_suscriptores', 0),
                        canal_dict.get('cantidad_suscriptores', 0),
                        json.dumps({'id_canal': canal_dict['id_canal']})
                    ))
                    
                    cursor.execute("UPDATE raw_canales_youtube SET procesado = 1 WHERE id_canal = ?", 
                                   (canal_dict['id_canal'],))
                    actores_creados += 1
                    self.stats['actores_creados'] += 1
                
                except Exception as e:
                    print(f"  ✗ Canal: {str(e)[:60]}")
                    self.stats['errores'] += 1
            
            conn.commit()
            print(f"  ✓ {actores_creados} actores creados")
            conn.close()
        
        except Exception as e:
            print(f"  ✗ Error: {e}")
            self.stats['errores'] += 1
    
    def procesar_articulos_noticias(self):
        """Transforma raw_articulos_noticias → fact_interacciones"""
        print("\n[TRANSFORMANDO] raw_articulos_noticias...")
        
        conn = self.conectar_bd()
        self._asegurar_bandera_procesado(conn, 'raw_articulos_noticias')
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT * FROM raw_articulos_noticias WHERE procesado = 0")
            articulos = cursor.fetchall()
            
            if len(articulos) == 0:
                print(f"  → 0 artículos pendientes")
                conn.close()
                return
            
            print(f"  → {len(articulos)} artículos pendientes de procesar")
            actores_procesados = set()
            interacciones_creadas = 0
            
            for articulo in articulos:
                try:
                    articulo_dict = dict(articulo)
                    nombre_medio = articulo_dict.get('medio_origen', 'Desconocido')
                    
                    if nombre_medio not in actores_procesados:
                        cursor.execute("""
                            INSERT OR IGNORE INTO dim_actores
                            (nombre, tipo, plataforma, es_oficial, fecha_deteccion, datos_adicionales)
                            VALUES (?, ?, ?, ?, ?, ?)
                        """, (
                            nombre_medio, 'medio_noticias', 'noticias', 0,
                            articulo_dict['fecha_publicacion'],
                            json.dumps({'url': articulo_dict.get('url_noticia', '')})
                        ))
                        self.stats['actores_creados'] += 1
                        actores_procesados.add(nombre_medio)
                    
                    cursor.execute(
                        "SELECT id_actor FROM dim_actores WHERE nombre = ? AND plataforma = ?",
                        (nombre_medio, 'noticias')
                    )
                    result = cursor.fetchone()
                    if not result:
                        continue
                    
                    id_actor = result['id_actor']
                    id_narrativa = None
                    narrativa = self.detectar_narrativa(
                        f"{articulo_dict['titulo_noticia']} {articulo_dict['contenido_articulo']}"
                    )
                    
                    if narrativa:
                        cursor.execute(
                            "SELECT id_narrativa FROM dim_narrativas WHERE nombre_narrativa = ?",
                            (narrativa,)
                        )
                        result = cursor.fetchone()
                        if result:
                            id_narrativa = result['id_narrativa']
                            self.stats['narrativas_detectadas'] += 1
                    
                    urls = [articulo_dict['url_noticia']] if articulo_dict.get('url_noticia') else []
                    
                    cursor.execute("""
                        INSERT INTO fact_interacciones
                        (id_actor, id_narrativa, fecha, plataforma, tipo_accion,
                         texto_procesado, urls, hashtags, cantidad_compromiso,
                         es_sentimiento_positivo, datos_adicionales, marca_tiempo, fecha_insercion)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        id_actor, id_narrativa, articulo_dict['fecha_publicacion'],
                        'noticias', 'articulo',
                        articulo_dict['contenido_articulo'][:1000],
                        json.dumps(urls), json.dumps([]), 10, 1,
                        json.dumps({'titulo': articulo_dict['titulo_noticia']}),
                        datetime.now().isoformat(), datetime.now().isoformat()
                    ))
                    
                    cursor.execute("UPDATE raw_articulos_noticias SET procesado = 1 WHERE id = ?", 
                                   (articulo_dict['id'],))
                    interacciones_creadas += 1
                
                except Exception as e:
                    print(f"  ✗ Artículo: {str(e)[:60]}")
                    self.stats['errores'] += 1
            
            conn.commit()
            print(f"  ✓ {interacciones_creadas} interacciones creadas")
            conn.close()
        
        except Exception as e:
            print(f"  ✗ Error: {e}")
            self.stats['errores'] += 1
    
    def procesar_usuarios_tiktok(self):
        """Transforma raw_usuarios_tiktok → dim_actores"""
        print("\n[TRANSFORMANDO] raw_usuarios_tiktok...")
        
        conn = self.conectar_bd()
        self._asegurar_bandera_procesado(conn, 'raw_usuarios_tiktok')
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT * FROM raw_usuarios_tiktok WHERE procesado = 0")
            usuarios = cursor.fetchall()
            
            if len(usuarios) == 0:
                print(f"  → 0 usuarios pendientes")
                conn.close()
                return
            
            print(f"  → {len(usuarios)} usuarios pendientes de procesar")
            actores_creados = 0
            
            for usuario in usuarios:
                try:
                    usuario_dict = dict(usuario)
                    
                    cursor.execute("""
                        INSERT OR IGNORE INTO dim_actores
                        (nombre, tipo, plataforma, es_oficial, fecha_deteccion,
                         cantidad_seguidores_inicial, cantidad_seguidores_actual, datos_adicionales)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        usuario_dict['nombre_usuario'],
                        'usuario_tiktok',
                        'tiktok',
                        0,
                        datetime.now().isoformat(),
                        usuario_dict.get('cantidad_seguidores', 0),
                        usuario_dict.get('cantidad_seguidores', 0),
                        json.dumps({'id_usuario': usuario_dict['id_usuario']})
                    ))
                    
                    cursor.execute("UPDATE raw_usuarios_tiktok SET procesado = 1 WHERE id_usuario = ?", 
                                   (usuario_dict['id_usuario'],))
                    actores_creados += 1
                    self.stats['actores_creados'] += 1
                
                except Exception as e:
                    print(f"  ✗ Usuario: {str(e)[:60]}")
                    self.stats['errores'] += 1
            
            conn.commit()
            print(f"  ✓ {actores_creados} actores creados")
            conn.close()
        
        except Exception as e:
            print(f"  ✗ Error: {e}")
            self.stats['errores'] += 1
    
    def procesar_videos_tiktok(self):
        """Transforma raw_videos_tiktok → fact_interacciones"""
        print("\n[TRANSFORMANDO] raw_videos_tiktok...")
        
        conn = self.conectar_bd()
        self._asegurar_bandera_procesado(conn, 'raw_videos_tiktok')
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT * FROM raw_videos_tiktok WHERE procesado = 0")
            videos = cursor.fetchall()
            
            if len(videos) == 0:
                print(f"  → 0 videos pendientes")
                conn.close()
                return
            
            print(f"  → {len(videos)} videos pendientes de procesar")
            actores_procesados = set()
            interacciones_creadas = 0
            
            for video in videos:
                try:
                    video_dict = dict(video)
                    nombre_autor = video_dict.get('nombre_autor', '').strip()
                    
                    if not nombre_autor:
                        continue
                    
                    if nombre_autor not in actores_procesados:
                        cursor.execute("""
                            INSERT OR IGNORE INTO dim_actores
                            (nombre, tipo, plataforma, es_oficial, fecha_deteccion, datos_adicionales)
                            VALUES (?, ?, ?, ?, ?, ?)
                        """, (
                            nombre_autor,
                            'usuario_tiktok',
                            'tiktok',
                            0,
                            video_dict['fecha_publicacion'],
                            json.dumps({'id_usuario': video_dict.get('nombre_autor', '')})
                        ))
                        self.stats['actores_creados'] += 1
                        actores_procesados.add(nombre_autor)
                    
                    cursor.execute(
                        "SELECT id_actor FROM dim_actores WHERE nombre = ? AND plataforma = ?",
                        (nombre_autor, 'tiktok')
                    )
                    result = cursor.fetchone()
                    if not result:
                        continue
                    
                    id_actor = result['id_actor']
                    
                    # Detectar narrativa
                    id_narrativa = None
                    descripcion = video_dict.get('descripcion_video', '')
                    narrativa = self.detectar_narrativa(descripcion)
                    
                    if narrativa:
                        cursor.execute(
                            "SELECT id_narrativa FROM dim_narrativas WHERE nombre_narrativa = ?",
                            (narrativa,)
                        )
                        result = cursor.fetchone()
                        if result:
                            id_narrativa = result['id_narrativa']
                            self.stats['narrativas_detectadas'] += 1
                    
                    # Calcular compromiso
                    likes = video_dict.get('cantidad_likes', 0) or 0
                    comentarios = video_dict.get('cantidad_comentarios', 0) or 0
                    compartidos = video_dict.get('cantidad_compartidos', 0) or 0
                    guardados = video_dict.get('cantidad_guardados', 0) or 0
                    
                    cantidad_compromiso = likes + (compartidos * 2) + (comentarios * 1.5) + (guardados * 1.5)
                    
                    # Procesar URLs
                    urls = [video_dict['url_video']] if video_dict.get('url_video') else []
                    
                    # Procesar hashtags (puede ser JSON "[]" o CSV)
                    hashtags = []
                    hashtags_raw = video_dict.get('hashtags', '[]')
                    if hashtags_raw:
                        try:
                            hashtags = json.loads(hashtags_raw)
                            if not isinstance(hashtags, list):
                                hashtags = []
                        except:
                            hashtags = [h.strip() for h in str(hashtags_raw).split(',') if h.strip()]
                    
                    # Insertar en fact_interacciones
                    cursor.execute("""
                        INSERT INTO fact_interacciones
                        (id_actor, id_narrativa, fecha, plataforma, tipo_accion,
                         texto_procesado, urls, hashtags, cantidad_compromiso,
                         es_sentimiento_positivo, datos_adicionales, marca_tiempo, fecha_insercion)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        id_actor, id_narrativa, video_dict['fecha_publicacion'],
                        'tiktok', 'video', descripcion[:1000],
                        json.dumps(urls), json.dumps(hashtags), cantidad_compromiso,
                        1 if cantidad_compromiso > 100 else 0,
                        json.dumps({'id_video': video_dict.get('id_video', '')}),
                        datetime.now().isoformat(), datetime.now().isoformat()
                    ))
                    
                    cursor.execute("UPDATE raw_videos_tiktok SET procesado = 1 WHERE id_video = ?", 
                                   (video_dict['id_video'],))
                    interacciones_creadas += 1
                
                except Exception as e:
                    print(f"  ✗ Video TikTok: {str(e)[:60]}")
                    self.stats['errores'] += 1
            
            conn.commit()
            print(f"  ✓ {interacciones_creadas} interacciones creadas")
            conn.close()
        
        except Exception as e:
            print(f"  ✗ Error: {e}")
            self.stats['errores'] += 1
    
    def ejecutar(self):
        """Ejecuta la transformación COMPLETA"""
        print("\n" + "="*70)
        print("[TRANSFORMADOR] Fase 3 - RAW → DIM/FACT (7 TABLAS RAW)")
        print("="*70)
        
        self.procesar_tweets()
        self.procesar_usuarios_twitter()        
        self.procesar_videos_youtube()
        self.procesar_canales_youtube()         
        self.procesar_articulos_noticias()
        self.procesar_usuarios_tiktok()
        self.procesar_videos_tiktok()
        
        print("\n" + "="*70)
        print("[RESUMEN]")
        print(f"  ✓ Actores creados: {self.stats['actores_creados']}")
        print(f"  ✓ Interacciones creadas: {self.stats['interacciones_creadas']}")
        print(f"  ✓ Narrativas detectadas: {self.stats['narrativas_detectadas']}")
        print(f"  ✗ Errores: {self.stats['errores']}")
        print("\nCOBERTURA COMPLETA:")
        print("  ✓ raw_tweets")
        print("  ✓ raw_usuarios_twitter")
        print("  ✓ raw_videos_youtube")
        print("  ✓ raw_canales_youtube")
        print("  ✓ raw_articulos_noticias")
        print("  ✓ raw_usuarios_tiktok")
        print("  ✓ raw_videos_tiktok")
        print("="*70)

def main():
    transformador = Transformador()
    transformador.ejecutar()

if __name__ == "__main__":
    main()