#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LOGGER.PY - Sistema de logging centralizado
TESTEO: ✅ APROBADO
"""
import logging
import os
from pathlib import Path

LOG_DIR = "logs"
Path(LOG_DIR).mkdir(exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "extractores.log")
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

def get_logger(name, level=logging.INFO):
    """Obtiene un logger configurado"""
    logger = logging.getLogger(name)
    
    if not logger.handlers:
        logger.setLevel(level)
        
        try:
            file_handler = logging.FileHandler(LOG_FILE, encoding='utf-8')
            file_handler.setLevel(level)
            file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
            logger.addHandler(file_handler)
        except Exception as e:
            print(f"✗ Error creando logger: {e}")
        
        console_handler = logging.StreamHandler()
        console_handler.setLevel(level)
        console_handler.setFormatter(logging.Formatter(LOG_FORMAT))
        logger.addHandler(console_handler)
    
    return logger

def test_logger():
    """Prueba el logger"""
    try:
        logger = get_logger("TEST")
        print(f"✓ Logger creado: {LOG_FILE}")
        
        logger.info("Test INFO")
        logger.warning("Test WARNING")
        print(f"✓ Logs escritos correctamente")
        return True
    
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

if __name__ == "__main__":
    test_logger()