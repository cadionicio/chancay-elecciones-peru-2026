#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LIMPIAR_NOTEBOOK.PY - Filtro de git que quita las salidas de los notebooks
Lee un .ipynb por la entrada estándar y lo devuelve sin resultados ni datos.
El archivo local conserva sus salidas; solo se limpia la copia que va a git.

Activación (una vez por clon):
    git config filter.nbclean.clean "python scripts/utils/limpiar_notebook.py"
    git config filter.nbclean.required true
"""
import json
import sys

nb = json.loads(sys.stdin.buffer.read().decode("utf-8"))
for celda in nb.get("cells", []):
    celda.pop("attachments", None)
    if celda.get("cell_type") == "code":
        celda["outputs"] = []
        celda["execution_count"] = None
        celda["metadata"] = {}
nb.get("metadata", {}).pop("widgets", None)
salida = json.dumps(nb, ensure_ascii=False, indent=1) + "\n"
sys.stdout.buffer.write(salida.encode("utf-8"))
