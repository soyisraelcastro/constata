"""
loader.py — Carga catálogos SAT desde archivos JSON locales
Los catálogos se descargan del portal SAT y se almacenan en data/catalogos/
"""

import json
import os
from functools import lru_cache
from constata.config import CATALOGOS_DIR


@lru_cache(maxsize=None)
def cargar_catalogo(nombre: str) -> dict:
    """
    Carga un catálogo SAT desde JSON.
    Los catálogos se cachean en memoria para evitar lecturas repetidas.

    Args:
        nombre: Nombre del catálogo sin extensión (ej: "c_RegimenFiscal")

    Returns:
        Dict con los valores del catálogo.
    """
    ruta = os.path.join(CATALOGOS_DIR, f"{nombre}.json")
    if not os.path.exists(ruta):
        return {}
    with open(ruta, "r", encoding="utf-8") as f:
        return json.load(f)


def es_valor_valido(catalogo: str, valor: str) -> bool:
    """Verifica si un valor existe en el catálogo dado."""
    datos = cargar_catalogo(catalogo)
    return valor in datos


def obtener_descripcion(catalogo: str, clave: str) -> str:
    """Retorna la descripción de una clave en el catálogo."""
    datos = cargar_catalogo(catalogo)
    valor = datos.get(clave)
    if isinstance(valor, dict):
        return valor.get("descripcion", clave)
    return str(valor) if valor else clave
