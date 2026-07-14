"""
json_export.py — Exporta resultados en formato JSON
"""

import json
import os
from typing import List, Dict


def exportar_resultado_cfdi(resultado: Dict, directorio_salida: str) -> str:
    """Exporta el resultado de un CFDI individual a JSON."""
    uuid = resultado.get("uuid", "sin_uuid").replace("-", "")
    nombre = f"{uuid[:8]}.json"
    ruta = os.path.join(directorio_salida, nombre)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2, default=str)
    return ruta


def exportar_resumen(resumen: Dict, directorio_salida: str) -> str:
    """Exporta el resumen ejecutivo del lote a JSON."""
    ruta = os.path.join(directorio_salida, "resumen_lote.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2, default=str)
    return ruta
