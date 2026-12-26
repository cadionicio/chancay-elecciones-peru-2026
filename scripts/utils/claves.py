#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLAVES.PY - Lectura centralizada de credenciales
Las claves viven en variables de entorno o en el archivo .env de la raíz
(ignorado por git). NUNCA se escriben en el código ni en config/settings.json.
Plantilla: .env.example
"""
import os
from pathlib import Path

RUTA_ENV = Path(__file__).resolve().parents[2] / ".env"


def _leer_env():
    valores = {}
    if RUTA_ENV.exists():
        for linea in RUTA_ENV.read_text(encoding="utf-8-sig").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            nombre, valor = linea.split("=", 1)
            valores[nombre.strip()] = valor.strip().strip('"').strip("'")
    return valores


def obtener_clave(nombre):
    """Devuelve la clave (el entorno tiene prioridad sobre .env) o '' si falta."""
    return os.environ.get(nombre) or _leer_env().get(nombre, "")


def aplicar_claves(config):
    """Completa en memoria las credenciales de settings.json."""
    config.setdefault("twitter_api", {})["api_key"] = obtener_clave("SCRAPEBADGER_API_KEY")
    config.setdefault("youtube_api", {})["api_key"] = obtener_clave("YOUTUBE_API_KEY")
    config.setdefault("newsapi", {})["api_key"] = obtener_clave("NEWSAPI_KEY")
    (config.setdefault("configuracion", {}).setdefault("tiktok", {})
           .setdefault("tiktok_api", {}))["ms_token"] = obtener_clave("TIKTOK_MS_TOKEN")
    return config
