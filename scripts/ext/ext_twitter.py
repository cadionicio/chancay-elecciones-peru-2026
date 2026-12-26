#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXT_TWITTER.PY - MEJORADO CON DEBUGGING
Extrae tweets de Twitter/X con manejo robusto de errores
"""
import sys, os, json, sqlite3, asyncio
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from scripts.ext.base_extractor import BaseExtractor
from scripts.utils.claves import aplicar_claves

try:
    from scrapebadger import ScrapeBadger
    from scrapebadger.twitter import QueryType
except ImportError:
    print("ERROR: Instala scrapebadger con: pip install scrapebadger")
    sys.exit(1)

class TwitterExtractor(BaseExtractor):
    """Extractor de Twitter/X - Mejorado con debugging"""
    
    def __init__(self, config_path='config/settings.json', db_path='database/monitoreo.db'):
        super().__init__(db_path=db_path, logger_name="Extractor_Twitter")
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = aplicar_claves(json.load(f))
        
        self.api_key = self.config.get('twitter_api', {}).get('api_key')
        if not self.api_key:
            raise ValueError("SCRAPEBADGER_API_KEY no encontrada en .env")
        
        config_twitter = self.config.get('configuracion', {}).get('twitter', {})
        self.busquedas = config_twitter.get('busquedas_primarias', {})
        
        # Stats de parseo
        self.stats_parse = {
            'tweets_procesados': 0,
            'tweets_validos': 0,
            'tweets_sin_id': 0,
            'tweets_sin_texto': 0,
            'tweets_errores_parse': 0
        }
    
    def extract(self):
        """Extrae tweets usando async/await"""
        print("\n[Extrayendo tweets desde Twitter/X...]")
        
        all_tweets = asyncio.run(self._extract_async())
        
        self.stats['registros_extraidos'] = len(all_tweets)
        print(f"\nStats de parseo:")
        for key, val in self.stats_parse.items():
            print(f"  {key}: {val}")
        
        return all_tweets
    
    async def _extract_async(self):
        """Funcion async para extraer tweets"""
        all_tweets = []
        cantidad = 100 if self.modo == "historico" else 20
        request_count = 0
        
        async with ScrapeBadger(api_key=self.api_key) as client:
            for grupo, terminos in self.busquedas.items():
                if isinstance(terminos, list):
                    for termino in terminos:
                        print(f"\n[{request_count+1}] Buscando: '{termino}'")
                        
                        # Rate limit
                        if request_count > 0 and request_count % 5 == 0:
                            print(f"  Esperando 60 segundos (rate limit)...")
                            await asyncio.sleep(60)
                        elif request_count > 0:
                            await asyncio.sleep(1)
                        
                        try:
                            results = await client.twitter.tweets.search(
                                query=termino,
                                query_type=QueryType.LATEST
                            )
                            
                            tweets = results.data if results.data else []
                            print(f"  API devolvio: {len(tweets)} tweets")
                            
                            # Debuggear estructura del primer tweet
                            if tweets and len(all_tweets) == 0:
                                print(f"\n[DEBUG] Estructura del primer tweet:")
                                primer_tweet = tweets[0]
                                print(f"  Tipo: {type(primer_tweet)}")
                                print(f"  Atributos: {dir(primer_tweet)}")
                                if hasattr(primer_tweet, '__dict__'):
                                    print(f"  __dict__: {primer_tweet.__dict__}")
                                print()
                            
                            for tweet in tweets[:cantidad]:
                                tweet_obj = self._parse_tweet(tweet, termino)
                                if tweet_obj:
                                    all_tweets.append(tweet_obj)
                                    self.stats_parse['tweets_validos'] += 1
                            
                            print(f"  Procesados: {self.stats_parse['tweets_validos']} validos")
                        
                        except Exception as e:
                            print(f"  Error API: {str(e)[:100]}")
                            self.stats['errores_api'].append(str(e)[:50])
                        
                        request_count += 1
        
        return all_tweets
    
    def _parse_tweet(self, tweet, keyword):
        """Parsea un tweet - Defensivo"""
        self.stats_parse['tweets_procesados'] += 1
        
        try:
            # PASO 1: Obtener ID (CRITICO)
            id_tweet = None
            for attr in ['id', 'tweet_id', 'id_tweet']:
                if hasattr(tweet, attr):
                    id_tweet = str(getattr(tweet, attr))
                    break
            
            if not id_tweet:
                self.stats_parse['tweets_sin_id'] += 1
                return None
            
            # PASO 2: Obtener texto (CRITICO)
            texto = None
            for attr in ['text', 'full_text', 'tweet_text']:
                if hasattr(tweet, attr):
                    texto = getattr(tweet, attr)
                    break
            
            if not texto or len(str(texto).strip()) < 5:
                self.stats_parse['tweets_sin_texto'] += 1
                return None
            
            # PASO 3: Datos del usuario (TOLERANTE - usar defaults)
            id_usuario = self._safe_get(tweet, ['user_id', 'author_id', 'creator_id'])
            nombre_usuario = self._safe_get(tweet, ['username', 'user_name', 'author_name']) or 'unknown'
            nombre_completo = self._safe_get(tweet, ['name', 'user_name', 'display_name']) or ''
            descripcion = self._safe_get(tweet, ['description', 'bio', 'user_description']) or ''
            ubicacion = self._safe_get(tweet, ['location', 'user_location']) or ''
            
            # Números (convertir con casting defensivo)
            cantidad_seguidores = self._safe_get_int(tweet, ['followers_count', 'follower_count']) or 0
            cantidad_siguiendo = self._safe_get_int(tweet, ['following_count', 'follows_count']) or 0
            cantidad_tweets = self._safe_get_int(tweet, ['tweet_count', 'statuses_count', 'public_tweets_count']) or 0
            
            # Booleanos
            es_verificado = 1 if self._safe_get_bool(tweet, ['verified', 'is_verified']) else 0
            es_protegido = 1 if self._safe_get_bool(tweet, ['protected', 'is_protected']) else 0
            
            # PASO 4: Datos del tweet
            fecha = self._safe_get(tweet, ['created_at', 'timestamp']) or datetime.now().isoformat()
            
            # Metricas (del tweet)
            likes = self._safe_get_int(tweet, ['favorite_count', 'likes', 'like_count']) or 0
            retweets = self._safe_get_int(tweet, ['retweet_count', 'retweets']) or 0
            replies = self._safe_get_int(tweet, ['reply_count', 'in_reply_to_count']) or 0
            quotes = self._safe_get_int(tweet, ['quote_count', 'quotes']) or 0
            bookmarks = self._safe_get_int(tweet, ['bookmark_count', 'bookmarks']) or 0
            impresiones = self._safe_get_int(tweet, ['view_count', 'views', 'impression_count']) or 0
            
            # URLs y hashtags
            urls = self._extract_urls(tweet)
            hashtags = self._extract_hashtags(tweet)
            
            return {
                'id_usuario': id_usuario,
                'nombre_usuario': nombre_usuario,
                'nombre_completo': nombre_completo,
                'descripcion': descripcion,
                'ubicacion': ubicacion,
                'cantidad_seguidores': cantidad_seguidores,
                'cantidad_siguiendo': cantidad_siguiendo,
                'cantidad_tweets': cantidad_tweets,
                'es_verificado': es_verificado,
                'es_protegido': es_protegido,
                'fecha_creacion_cuenta': fecha,
                
                'id_tweet': id_tweet,
                'nombre_autor': nombre_usuario,
                'texto_tweet': texto,
                'urls': json.dumps(urls),
                'hashtags': json.dumps(hashtags),
                'cantidad_likes': likes,
                'cantidad_retweets': retweets,
                'cantidad_replies': replies,
                'cantidad_quotes': quotes,
                'cantidad_bookmarks': bookmarks,
                'impresiones': impresiones,
                'ubicacion_autor': ubicacion,
                'fecha_creacion': fecha,
                'datos_crudos': json.dumps({
                    'id': id_tweet,
                    'text': str(texto)[:500],
                    'username': nombre_usuario,
                    'user_id': id_usuario,
                    'created_at': str(fecha),
                    'followers_count': cantidad_seguidores
                })
            }
        
        except Exception as e:
            self.stats_parse['tweets_errores_parse'] += 1
            self.logger.warning(f"Error parseando tweet: {str(e)[:80]}")
            return None
    
    def _safe_get(self, obj, attrs):
        """Obtiene primer atributo disponible"""
        for attr in attrs:
            if hasattr(obj, attr):
                return getattr(obj, attr)
        return None
    
    def _safe_get_int(self, obj, attrs):
        """Obtiene primer atributo como int"""
        for attr in attrs:
            if hasattr(obj, attr):
                val = getattr(obj, attr)
                try:
                    return int(val) if val else 0
                except:
                    return 0
        return 0
    
    def _safe_get_bool(self, obj, attrs):
        """Obtiene primer atributo como bool"""
        for attr in attrs:
            if hasattr(obj, attr):
                return bool(getattr(obj, attr))
        return False
    
    def _extract_urls(self, tweet):
        """Extrae URLs del tweet"""
        urls = []
        
        # Buscar en diferentes estructuras
        if hasattr(tweet, 'urls') and tweet.urls:
            for url_obj in tweet.urls:
                if hasattr(url_obj, 'url'):
                    urls.append(url_obj.url)
                elif isinstance(url_obj, str):
                    urls.append(url_obj)
        
        if hasattr(tweet, 'entities') and tweet.entities:
            if isinstance(tweet.entities, dict) and 'urls' in tweet.entities:
                for url_obj in tweet.entities['urls']:
                    if isinstance(url_obj, dict) and 'url' in url_obj:
                        urls.append(url_obj['url'])
        
        return urls
    
    def _extract_hashtags(self, tweet):
        """Extrae hashtags del tweet"""
        hashtags = []
        
        if hasattr(tweet, 'hashtags') and tweet.hashtags:
            for tag_obj in tweet.hashtags:
                if hasattr(tag_obj, 'text'):
                    hashtags.append(tag_obj.text)
                elif isinstance(tag_obj, str):
                    hashtags.append(tag_obj)
        
        if hasattr(tweet, 'entities') and tweet.entities:
            if isinstance(tweet.entities, dict) and 'hashtags' in tweet.entities:
                for tag_obj in tweet.entities['hashtags']:
                    if isinstance(tag_obj, dict) and 'text' in tag_obj:
                        hashtags.append(tag_obj['text'])
        
        return hashtags
    
    def save_to_db(self, tweets):
        """Guarda tweets en BD"""
        if not tweets:
            print("\n[Sin tweets para guardar]")
            return
        
        print(f"\n[Guardando {len(tweets)} tweets en BD...]")
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            usuarios_existentes = set()
            cursor.execute("SELECT id_usuario FROM raw_usuarios_twitter WHERE id_usuario IS NOT NULL")
            usuarios_existentes = {row[0] for row in cursor.fetchall()}
            
            usuarios_nuevos = 0
            
            for tweet in tweets:
                try:
                    id_usuario = tweet.get('id_usuario')
                    if id_usuario and id_usuario not in usuarios_existentes:
                        cursor.execute("""
                            INSERT OR IGNORE INTO raw_usuarios_twitter
                            (id_usuario, nombre_usuario, nombre_completo, descripcion, ubicacion,
                             cantidad_seguidores, cantidad_siguiendo, cantidad_tweets, es_verificado, 
                             es_protegido, fecha_creacion_cuenta, datos_crudos, fecha_actualizacion)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            id_usuario,
                            tweet.get('nombre_usuario', ''),
                            tweet.get('nombre_completo', ''),
                            tweet.get('descripcion', ''),
                            tweet.get('ubicacion', ''),
                            tweet.get('cantidad_seguidores', 0),
                            tweet.get('cantidad_siguiendo', 0),
                            tweet.get('cantidad_tweets', 0),
                            tweet.get('es_verificado', 0),
                            tweet.get('es_protegido', 0),
                            tweet.get('fecha_creacion_cuenta'),
                            tweet.get('datos_crudos', '{}'),
                            datetime.now().isoformat()
                        ))
                        usuarios_existentes.add(id_usuario)
                        usuarios_nuevos += 1
                    
                    cursor.execute("""
                        INSERT OR IGNORE INTO raw_tweets
                        (id_tweet, nombre_autor, cantidad_seguidores, es_verificado, ubicacion_autor,
                         texto_tweet, urls, hashtags, cantidad_likes, cantidad_retweets, 
                         cantidad_replies, cantidad_quotes, cantidad_bookmarks, impresiones,
                         fecha_creacion, datos_crudos, fecha_insercion)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        tweet['id_tweet'],
                        tweet['nombre_autor'],
                        tweet.get('cantidad_seguidores', 0),
                        tweet.get('es_verificado', 0),
                        tweet.get('ubicacion_autor', ''),
                        tweet['texto_tweet'],
                        tweet['urls'],
                        tweet['hashtags'],
                        tweet['cantidad_likes'],
                        tweet['cantidad_retweets'],
                        tweet['cantidad_replies'],
                        tweet['cantidad_quotes'],
                        tweet['cantidad_bookmarks'],
                        tweet['impresiones'],
                        tweet['fecha_creacion'],
                        tweet['datos_crudos'],
                        datetime.now().isoformat()
                    ))
                    self.stats['registros_guardados'] += 1
                
                except sqlite3.IntegrityError:
                    self.stats['duplicados'] += 1
            
            conn.commit()
            conn.close()
            
            print(f"  Tweets guardados: {self.stats['registros_guardados']}")
            print(f"  Usuarios nuevos: {usuarios_nuevos}")
            if self.stats['duplicados']:
                print(f"  Duplicados: {self.stats['duplicados']}")
        
        except Exception as e:
            print(f"  Error BD: {e}")
            self.stats['errores'] += 1

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Extractor Twitter")
    parser.add_argument('--mode', choices=['historico', 'diario'], default='historico')
    args = parser.parse_args()
    
    try:
        extractor = TwitterExtractor()
        resultado = extractor.run(modo=args.mode)
        
        print("\n" + "="*70)
        print(f"Extraidos: {resultado['registros_extraidos']} | Guardados: {resultado['registros_guardados']} | Errores: {resultado['errores']}")
        print("="*70)
        
        sys.exit(0 if resultado.get('exito') else 1)
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()