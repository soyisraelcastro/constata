"""
csv_export.py — Exporta alertas críticas en formato CSV para revisión en Excel
"""

import csv
import os
from typing import List, Dict


def exportar_alertas_csv(resultados: List[Dict], directorio_salida: str) -> str:
    """Exporta los CFDIs con semáforo ROJO/NEGRO a un CSV para revisión."""
    ruta = os.path.join(directorio_salida, "alertas_criticas.csv")
    alertas = [r for r in resultados if r.get("semaforo") in {"ROJO", "NEGRO"}]

    campos = [
        "uuid", "semaforo", "score", "fecha", "emisor_rfc", "emisor_nombre",
        "receptor_rfc", "total", "metodo_pago", "forma_pago",
        "emisor_en_lista_69b", "emisor_en_lista_69", "es_repse",
        "num_errores_formales", "num_hallazgos_materialidad",
        "requiere_revision_manual", "primer_error", "primer_hallazgo"
    ]

    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=campos)
        writer.writeheader()
        for r in alertas:
            errores = r.get("errores_formales", [])
            hallazgos = r.get("hallazgos_materialidad", [])
            writer.writerow({
                "uuid": r.get("uuid", ""),
                "semaforo": r.get("semaforo", ""),
                "score": r.get("score", 0),
                "fecha": r.get("fecha", ""),
                "emisor_rfc": r.get("emisor_rfc", ""),
                "emisor_nombre": r.get("emisor_nombre", ""),
                "receptor_rfc": r.get("receptor_rfc", ""),
                "total": r.get("total", 0.0),
                "metodo_pago": r.get("metodo_pago", ""),
                "forma_pago": r.get("forma_pago", ""),
                "emisor_en_lista_69b": r.get("emisor_en_lista_69b", False),
                "emisor_en_lista_69": r.get("emisor_en_lista_69", False),
                "es_repse": r.get("resultado_repse", {}).get("es_servicio_especializado", False),
                "num_errores_formales": len(errores),
                "num_hallazgos_materialidad": len(hallazgos),
                "requiere_revision_manual": r.get("requiere_revision_manual", False),
                "primer_error": errores[0].get("descripcion", "")[:80] if errores else "",
                "primer_hallazgo": hallazgos[0].get("descripcion", "")[:80] if hallazgos else "",
            })

    return ruta
