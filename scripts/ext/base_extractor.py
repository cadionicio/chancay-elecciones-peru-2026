#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BASE_EXTRACTOR.PY - Clase base para todos los extractores
Propósito: Interfaz común para extractores (Twitter, YouTube, Noticias)
Características:
  • Ejecución manual desde gui_manager.py
  • Ejecución automática desde GitHub Actions
  • Retorna diccionario con estadísticas
"""
import sqlite3
import logging
from datetime import datetime
from abc import ABC, abstractmethod

class BaseExtractor(ABC):
    """Clase padre para todos los extractores"""
    
    def __init__(self, db_path="database/monitoreo.db", logger_name="BaseExtractor"):
        """
        Args:
            db_path: Ruta a la BD SQLite
            logger_name: Nombre del logger
        """
        self.db_path = db_path
        self.logger = self._setup_logger(logger_name)
        
        # Estadísticas
        self.stats = {
            'registros_extraidos': 0,
            'registros_guardados': 0,
            'duplicados': 0,
            'errores': 0,
            'errores_api': []
        }
        
        self.logger.info(f"✓ {logger_name} inicializado")
        self.logger.info(f"✓ BD: {self.db_path}")
    
    def _setup_logger(self, name):
        """Configura logging para el extractor"""
        logger = logging.getLogger(name)
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter("%(levelname)s - %(message)s")
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        return logger
    
    def get_db_connection(self):
        """Retorna conexión a BD"""
        return sqlite3.connect(self.db_path)
    
    @abstractmethod
    def extract(self):
        """Debe implementarse en cada extractor - Extrae datos de API"""
        pass
    
    @abstractmethod
    def save_to_db(self, data):
        """Debe implementarse en cada extractor - Guarda en BD"""
        pass
    
    def run(self, modo="historico"):
        """
        Ejecuta la extracción
        
        Args:
            modo: "historico" (100+ registros) o "diario" (20-50 registros)
        
        Returns:
            dict: {
                'exito': bool,
                'registros_extraidos': int,
                'registros_guardados': int,
                'duplicados': int,
                'errores': int,
                'errores_api': list,
                'timestamp': str
            }
        """
        print("\n" + "="*70)
        print(f"[{self.__class__.__name__}]")
        print("="*70)
        
        try:
            # Modo determina cantidad
            self.modo = modo
            
            # Extraer datos
            self.logger.info(f"Extrayendo datos (modo: {modo})...")
            datos = self.extract()
            self.stats['registros_extraidos'] = len(datos) if isinstance(datos, list) else 0
            
            # Guardar en BD
            if self.stats['registros_extraidos'] > 0:
                self.logger.info(f"Guardando {self.stats['registros_extraidos']} registros en BD...")
                self.save_to_db(datos)
            
            # Log final
            self.logger.info(f"RESUMEN - Extraídos: {self.stats['registros_extraidos']}, "
                           f"Guardados: {self.stats['registros_guardados']}, "
                           f"Duplicados: {self.stats['duplicados']}")
            
            if self.stats['errores_api']:
                self.logger.warning(f"Errores API: {len(self.stats['errores_api'])}")
            
            print("\n" + "="*70)
            print("[OK] Completado")
            print("="*70)
            
            return {
                'exito': True,
                'registros_extraidos': self.stats['registros_extraidos'],
                'registros_guardados': self.stats['registros_guardados'],
                'duplicados': self.stats['duplicados'],
                'errores': self.stats['errores'],
                'errores_api': self.stats['errores_api'],
                'timestamp': datetime.now().isoformat()
            }
        
        except Exception as e:
            self.logger.error(f"Error: {e}")
            self.stats['errores'] += 1
            import traceback
            traceback.print_exc()
            
            return {
                'exito': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }

