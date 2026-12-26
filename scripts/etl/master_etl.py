#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MASTER_ETL.PY - Ejecuta toda la FASE 2 de ETL con reset automático
Secuencia:
  1. Limpieza de datos (Reset + Normalización)
  2. Transformación (DIM/FACT/ANA)

PLATAFORMAS SOPORTADAS:
  ✓ Twitter
  ✓ YouTube
  ✓ Noticias (NewsAPI)
  ✓ TikTok

IMPORTANTE: NO toca las tablas RAW
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from scripts.etl.etl_cleaner import ETLLimpiador
from scripts.etl.transformador import Transformador


def main():
    print("\n" + "="*80)
    print("MASTER ETL - FASE 2 COMPLETA")
    print("="*80)
    print("\nPlataformas: Twitter, YouTube, Noticias, TikTok")
    print("Tablas RAW: INTACTAS | Tablas DIM/FACT/ANA: RESET AUTOMÁTICO")
    
    # PASO 1: Limpieza (incluye reset automático)
    print("\n[PASO 1/2] LIMPIEZA DE DATOS (con Reset)")
    limpiador = ETLLimpiador()
    limpiador.ejecutar()
    
    # PASO 2: Transformación
    print("\n[PASO 2/2] TRANSFORMACION A DIM/FACT/ANA")
    transformador = Transformador()
    transformador.ejecutar()
    
    print("\n" + "="*80)
    print("✓ FASE 2 ETL COMPLETADA EXITOSAMENTE")
    print("="*80)


if __name__ == "__main__":
    main()