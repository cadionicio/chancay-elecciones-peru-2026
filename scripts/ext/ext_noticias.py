#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXT_NOTICIAS.PY - Extractor de Noticias (NewsAPI)
REHECHO: Simple, limpio y funcional
"""
import sys, os, json, requests, sqlite3, time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from scripts.ext.base_extractor import BaseExtractor
from scripts.utils.claves import aplicar_claves

class NoticiasExtractor(BaseExtractor):
    """Extractor de Noticias - NewsAPI"""
    
    def __init__(self, config_path='config/settings.json', db_path='database/monitoreo.db'):
        super().__init__(db_path=db_path, logger_name="Extractor_Noticias")
        
        # Cargar config
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = aplicar_claves(json.load(f))
        
        # API key
        self.api_key = self.config.get('newsapi', {}).get('api_key')
        if not self.api_key:
            raise ValueError("NEWSAPI_KEY no encontrada en .env")
        
        self.api_url = "https://newsapi.org/v2/everything"
        
        # Búsquedas
        config_noticias = self.config.get('configuracion', {}).get('noticias', {})
        self.busquedas = config_noticias.get('busquedas_primarias', [])
    
    def extract(self):
        """Extrae artículos de NewsAPI"""
        print("\n[Extrayendo artículos desde NewsAPI...]")
        
        all_articles = []
        cantidad = 50 if self.modo == "historico" else 10
        
        for i, termino in enumerate(self.busquedas, 1):
            print(f"\n[{i}] Buscando: '{termino}'")
            
            articles = self._search_articles(termino, cantidad)
            print(f"  → Artículos obtenidos: {len(articles)}")
            
            all_articles.extend(articles)
            
            # Rate limit
            if i < len(self.busquedas):
                time.sleep(1)
        
        print(f"\n✓ Total artículos extraídos: {len(all_articles)}")
        return all_articles
    
    def _search_articles(self, keyword, max_results):
        """Busca artículos en NewsAPI"""
        try:
            since_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
            
            params = {
                'q': keyword,
                'language': 'es',
                'sortBy': 'publishedAt',
                'from': since_date,
                'pageSize': max_results,
                'apiKey': self.api_key
            }
            
            response = requests.get(self.api_url, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                items = data.get('articles', [])
                
                articles = []
                for item in items:
                    articles.append({
                        'titulo': item.get('title', ''),
                        'contenido': item.get('content', ''),
                        'url': item.get('url', ''),
                        'medio': item.get('source', {}).get('name', ''),
                        'autor': item.get('author', ''),
                        'descripcion': item.get('description', ''),
                        'imagen': item.get('urlToImage', ''),
                        'fecha': item.get('publishedAt', ''),
                        'raw_data': json.dumps(item)
                    })
                
                return articles
            
            elif response.status_code == 401:
                print(f"  ✗ ERROR 401 - API Key INVÁLIDA")
                self.stats['errores_api'].append("401 - Invalid API Key")
            elif response.status_code == 429:
                print(f"  ✗ ERROR 429 - RATE LIMIT")
                self.stats['errores_api'].append("429 - Rate limit")
            else:
                print(f"  ✗ ERROR {response.status_code}")
                self.stats['errores_api'].append(f"{response.status_code}")
            
            return []
        
        except Exception as e:
            print(f"  ✗ ERROR: {str(e)[:80]}")
            self.stats['errores_api'].append(str(e)[:50])
            return []
    
    def save_to_db(self, articles):
        """Guarda artículos en BD"""
        if not articles:
            print("\n[Sin artículos para guardar]")
            return
        
        print(f"\n[Guardando {len(articles)} artículos en BD...]")
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            for article in articles:
                try:
                    # Usar URL como ID único (garantizado)
                    id_articulo = article['url']
                    
                    # Insertar
                    cursor.execute("""
                        INSERT OR IGNORE INTO raw_articulos_noticias
                        (id_articulo, titulo_noticia, contenido_articulo, url_noticia,
                         medio_origen, autor_noticia, descripcion_articulo, url_imagen,
                         fecha_publicacion, datos_crudos, fecha_insercion)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        id_articulo,
                        article['titulo'],
                        article['contenido'],
                        article['url'],
                        article['medio'],
                        article['autor'],
                        article['descripcion'],
                        article['imagen'],
                        article['fecha'],
                        article['raw_data'],
                        datetime.now().isoformat()
                    ))
                    
                    self.stats['registros_guardados'] += 1
                
                except sqlite3.IntegrityError:
                    self.stats['duplicados'] += 1
                except Exception as e:
                    print(f"  ✗ Error insertando: {e}")
                    self.stats['errores'] += 1
            
            # COMMIT es CRÍTICO
            conn.commit()
            conn.close()
            
            print(f"  ✓ Artículos guardados: {self.stats['registros_guardados']}")
            if self.stats['duplicados']:
                print(f"  ⚠️ Duplicados: {self.stats['duplicados']}")
        
        except Exception as e:
            print(f"  ✗ Error en save_to_db: {e}")
            self.stats['errores'] += 1
            import traceback
            traceback.print_exc()

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Extractor Noticias")
    parser.add_argument('--mode', choices=['historico', 'diario'], default='historico')
    args = parser.parse_args()
    
    try:
        extractor = NoticiasExtractor()
        resultado = extractor.run(modo=args.mode)
        sys.exit(0 if resultado.get('exito') else 1)
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()