"""
capa3_algoritmico.py — Scoring de riesgo algorítmico
Implementa los criterios de la ACMR-SAT: scoring, patrones de red y anomalías temporales.
Fuente: Criterios de fiscalización algorítmica del SAT, Scoring de Riesgo por Proveedor
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
from constata.config import (
    UMBRAL_VERDE, UMBRAL_AMARILLO, UMBRAL_ROJO,
    HORA_NOCTURNA_INICIO, HORA_NOCTURNA_FIN,
    CONCENTRACION_LOTE_PCT, MONTO_EFECTIVO_ALERTA
)

# ── Tabla de Scoring ────────────────────────────────────────────────────────────
# Cada factor → (puntos, descripción, severidad)
TABLA_SCORING: Dict[str, tuple] = {
    "lista_69b":                     (100, "Emisor en la lista del Art. 69-B CFF (operaciones inexistentes)", "CRÍTICO"),
    "lista_69":                      (50,  "Emisor en la lista del Art. 69 CFF", "ALTO"),
    "rfc_invalido":                  (80,  "RFC con formato inválido o inexistente", "CRÍTICO"),
    "sin_nomina_servicio_personal":  (40,  "Servicio intensivo en personal sin nómina timbrada del emisor", "ALTO"),
    "rfc_nuevo":                     (20,  "RFC con antigüedad menor a 6 meses", "MEDIO"),
    "cancelaciones_alto":            (25,  "Emisor con tasa de cancelaciones > 20% de CFDIs emitidos", "MEDIO"),
    "monto_inusual":                 (25,  "Monto inusual en relación al giro declarado del emisor", "MEDIO"),
    "ppd_sin_complemento":           (15,  "CFDI PPD sin complemento de pago correspondiente", "BAJO"),
    "conceptos_incompatibles":       (30,  "Conceptos de naturaleza incompatible en el mismo emisor", "ALTO"),
    "descripcion_generica_alto_monto":(20, "Descripción genérica en operación > $100,000", "MEDIO"),
    "xaxx_monto_alto":               (10,  "RFC genérico XAXX en operación de monto alto", "BAJO"),
    "efectivo_no_bancarizado":       (20,  "Pago en efectivo mayor a $2,000 (LISR art. 27 fr. III)", "MEDIO"),
    "timbrado_nocturno":             (15,  "CFDI timbrado en horario nocturno (22:00–05:00)", "MEDIO"),
    "timbrado_festivo":              (10,  "CFDI timbrado en domingo o día festivo", "BAJO"),
    "concentracion_lote":            (15,  "Emisor representa > 70% del importe total del lote", "BAJO"),
    "emisor_dependencia":            (15,  "Emisor con único receptor en el período (dependencia)", "BAJO"),
    "ciclo_facturacion":             (25,  "RFC aparece como emisor Y receptor en el lote (ciclo)", "ALTO"),
    "patron_montos_redondos":        (10,  "Múltiples CFDIs con importes redondos idénticos", "BAJO"),
}

# ── Días festivos México 2025–2026 ──────────────────────────────────────────────
DIAS_FESTIVOS = {
    # 2025
    (2025, 1, 1), (2025, 2, 3), (2025, 3, 17), (2025, 4, 17), (2025, 4, 18),
    (2025, 5, 1), (2025, 9, 16), (2025, 11, 17), (2025, 12, 25),
    # 2026
    (2026, 1, 1), (2026, 2, 2), (2026, 3, 16), (2026, 4, 2), (2026, 4, 3),
    (2026, 5, 1), (2026, 9, 16), (2026, 11, 16), (2026, 12, 25),
}


def _es_horario_nocturno(fecha_str: str) -> bool:
    """Determina si un timbrado fue en horario nocturno (22:00–05:00)."""
    try:
        dt = datetime.fromisoformat(fecha_str)
        hora = dt.hour
        return hora >= HORA_NOCTURNA_INICIO or hora < HORA_NOCTURNA_FIN
    except (ValueError, TypeError):
        return False


def _es_dia_festivo_o_domingo(fecha_str: str) -> bool:
    """Determina si un timbrado fue en domingo o día festivo oficial."""
    try:
        dt = datetime.fromisoformat(fecha_str)
        if dt.weekday() == 6:  # Domingo
            return True
        if (dt.year, dt.month, dt.day) in DIAS_FESTIVOS:
            return True
        return False
    except (ValueError, TypeError):
        return False


def _uuids_con_complemento(lote: List[Dict]) -> set:
    """UUIDs que algún CFDI de pago del lote liquida (DoctoRelacionado/IdDocumento)."""
    pagados = set()
    for c in lote:
        for pago in c.get("pagos", []):
            for doc in pago.get("documentos", []):
                if doc.get("id_documento"):
                    pagados.add(doc["id_documento"].upper())
    return pagados


def calcular_score(
    cfdi: Dict,
    contexto_emisor: Optional[Dict] = None,
    lote: Optional[List[Dict]] = None
) -> Dict[str, Any]:
    """
    Calcula el score de riesgo para un CFDI.

    Args:
        cfdi: Dict parseado del CFDI.
        contexto_emisor: Dict con información del emisor:
            - en_lista_69b (bool)
            - en_lista_69 (bool)
            - tiene_nomina (bool)
            - porcentaje_cancelaciones (float, 0-100)
            - antiguedad_meses (int)
        lote: Lista completa de CFDIs del lote para análisis de red.

    Returns:
        Dict con score, factores detectados, semáforo y flag de revisión manual.
    """
    score = 0
    factores_detectados = []
    ctx = contexto_emisor or {}

    comp = cfdi.get("comprobante", {})
    emisor = cfdi.get("emisor", {})
    receptor = cfdi.get("receptor", {})
    conceptos = cfdi.get("conceptos", [])
    tfd = cfdi.get("tfd", {})

    rfc_emisor = (emisor.get("rfc") or "").upper()
    total = comp.get("total", 0.0)
    forma_pago = comp.get("forma_pago", "")
    metodo_pago = comp.get("metodo_pago", "")

    # ── 1. Lista 69-B (EFOS) ────────────────────────────────────────────────
    if ctx.get("en_lista_69b"):
        puntos, desc, sev = TABLA_SCORING["lista_69b"]
        score += puntos
        factores_detectados.append({
            "factor": "lista_69b",
            "puntos": puntos,
            "severidad": sev,
            "descripcion": f"{desc}, situación: {ctx.get('situacion_69b') or 'sin dato'}"
        })

    # ── 2. Lista 69 (no localizado) ─────────────────────────────────────────
    if ctx.get("en_lista_69"):
        puntos, desc, sev = TABLA_SCORING["lista_69"]
        score += puntos
        factores_detectados.append({
            "factor": "lista_69",
            "puntos": puntos,
            "severidad": sev,
            "descripcion": f"{desc}: {', '.join(ctx.get('supuestos_69') or []) or 'supuesto sin dato'}"
        })

    # ── 3. RFC inválido ──────────────────────────────────────────────────────
    if ctx.get("rfc_invalido"):
        puntos, desc, sev = TABLA_SCORING["rfc_invalido"]
        score += puntos
        factores_detectados.append({
            "factor": "rfc_invalido",
            "puntos": puntos,
            "severidad": sev,
            "descripcion": desc
        })

    # ── 4. Servicio personal sin nómina ─────────────────────────────────────
    from constata.validaciones.capa4_repse import CLAVES_REPSE
    claves_cfdi = {c.get("clave_prod_serv", "") for c in conceptos}
    tiene_serv_personal = bool(claves_cfdi & set(CLAVES_REPSE.keys()))
    if tiene_serv_personal and ctx.get("tiene_nomina") is False:
        puntos, desc, sev = TABLA_SCORING["sin_nomina_servicio_personal"]
        score += puntos
        factores_detectados.append({
            "factor": "sin_nomina_servicio_personal",
            "puntos": puntos,
            "severidad": sev,
            "descripcion": desc
        })

    # ── 5. RFC nuevo (< 6 meses) ─────────────────────────────────────────────
    if ctx.get("antiguedad_meses") is not None and ctx["antiguedad_meses"] < 6:
        puntos, desc, sev = TABLA_SCORING["rfc_nuevo"]
        score += puntos
        factores_detectados.append({
            "factor": "rfc_nuevo",
            "puntos": puntos,
            "severidad": sev,
            "descripcion": f"{desc} (antigüedad: {ctx['antiguedad_meses']} meses)"
        })

    # ── 6. Alto porcentaje de cancelaciones ─────────────────────────────────
    cancelaciones = ctx.get("porcentaje_cancelaciones")
    if cancelaciones is not None and cancelaciones > 20:
        puntos, desc, sev = TABLA_SCORING["cancelaciones_alto"]
        score += puntos
        factores_detectados.append({
            "factor": "cancelaciones_alto",
            "puntos": puntos,
            "severidad": sev,
            "descripcion": f"{desc} ({cancelaciones:.1f}%)"
        })

    # ── 7. PPD sin complemento de pago en el lote ───────────────────────────
    if metodo_pago == "PPD":
        uuid = (tfd.get("uuid") or "").upper()
        pagados = _uuids_con_complemento(lote or [])
        if uuid not in pagados:
            puntos, desc, sev = TABLA_SCORING["ppd_sin_complemento"]
            score += puntos
            factores_detectados.append({
                "factor": "ppd_sin_complemento",
                "puntos": puntos,
                "severidad": sev,
                "descripcion": f"{desc} (no hay un CFDI de pago en el lote que lo liquide)"
            })

    # ── 8. Descripción genérica en monto alto ────────────────────────────────
    from constata.validaciones.capa2_materialidad import _es_descripcion_generica, MONTO_DESCRIPCION_GENERICA
    for concepto in conceptos:
        desc_c = concepto.get("descripcion", "") or ""
        imp_c = concepto.get("importe", 0.0)
        if _es_descripcion_generica(desc_c) and imp_c > MONTO_DESCRIPCION_GENERICA:
            puntos, desc_f, sev = TABLA_SCORING["descripcion_generica_alto_monto"]
            score += puntos
            factores_detectados.append({
                "factor": "descripcion_generica_alto_monto",
                "puntos": puntos,
                "severidad": sev,
                "descripcion": f"{desc_f} ('{desc_c[:30]}...', ${imp_c:,.0f})"
            })
            break  # Una vez por CFDI es suficiente

    # ── 9. RFC genérico con monto alto ──────────────────────────────────────
    if (receptor.get("rfc") or "").upper() == "XAXX010101000" and total > 50_000:
        puntos, desc, sev = TABLA_SCORING["xaxx_monto_alto"]
        score += puntos
        factores_detectados.append({
            "factor": "xaxx_monto_alto",
            "puntos": puntos,
            "severidad": sev,
            "descripcion": f"{desc} (Total=${total:,.0f})"
        })

    # ── 10. Efectivo no bancarizado (LISR art. 27 fr. III) ──────────────────
    if forma_pago == "01" and total > MONTO_EFECTIVO_ALERTA:
        puntos, desc, sev = TABLA_SCORING["efectivo_no_bancarizado"]
        score += puntos
        factores_detectados.append({
            "factor": "efectivo_no_bancarizado",
            "puntos": puntos,
            "severidad": sev,
            "descripcion": f"{desc} (Total=${total:,.0f})"
        })

    # ── 11. Timbrado nocturno ────────────────────────────────────────────────
    fecha_timbrado = tfd.get("fecha_timbrado", "")
    if fecha_timbrado and _es_horario_nocturno(fecha_timbrado):
        puntos, desc, sev = TABLA_SCORING["timbrado_nocturno"]
        score += puntos
        hora_str = ""
        try:
            hora_str = datetime.fromisoformat(fecha_timbrado).strftime("%H:%M")
        except Exception:
            pass
        factores_detectados.append({
            "factor": "timbrado_nocturno",
            "puntos": puntos,
            "severidad": sev,
            "descripcion": f"{desc} (timbrado a las {hora_str})"
        })

    # ── 12. Timbrado en festivo o domingo ────────────────────────────────────
    if fecha_timbrado and _es_dia_festivo_o_domingo(fecha_timbrado):
        puntos, desc, sev = TABLA_SCORING["timbrado_festivo"]
        score += puntos
        factores_detectados.append({
            "factor": "timbrado_festivo",
            "puntos": puntos,
            "severidad": sev,
            "descripcion": desc
        })

    # ── 13. Análisis de red (si se proporciona el lote) ──────────────────────
    if lote:
        # Concentración del lote
        monto_total_lote = sum(c.get("comprobante", {}).get("total", 0.0) for c in lote)
        if monto_total_lote > 0:
            monto_emisor = sum(
                c.get("comprobante", {}).get("total", 0.0)
                for c in lote
                if (c.get("emisor", {}).get("rfc") or "").upper() == rfc_emisor
            )
            pct_concentracion = monto_emisor / monto_total_lote
            emisores_lote = {(c.get("emisor", {}).get("rfc") or "").upper() for c in lote}
            if pct_concentracion > CONCENTRACION_LOTE_PCT and len(emisores_lote) > 1:
                puntos, desc, sev = TABLA_SCORING["concentracion_lote"]
                score += puntos
                factores_detectados.append({
                    "factor": "concentracion_lote",
                    "puntos": puntos,
                    "severidad": sev,
                    "descripcion": f"{desc} ({pct_concentracion*100:.1f}% del total)"
                })

        # Ciclos de facturación (emisor también es receptor en el lote)
        rfcs_receptores_lote = {
            (c.get("receptor", {}).get("rfc") or "").upper()
            for c in lote
            if (c.get("emisor", {}).get("rfc") or "").upper() != rfc_emisor
        }
        if rfc_emisor in rfcs_receptores_lote:
            puntos, desc, sev = TABLA_SCORING["ciclo_facturacion"]
            score += puntos
            factores_detectados.append({
                "factor": "ciclo_facturacion",
                "puntos": puntos,
                "severidad": sev,
                "descripcion": f"{desc} — RFC {rfc_emisor} aparece como emisor y como receptor"
            })

        # Dependencia (único receptor)
        receptores_de_emisor = {
            (c.get("receptor", {}).get("rfc") or "").upper()
            for c in lote
            if (c.get("emisor", {}).get("rfc") or "").upper() == rfc_emisor
        }
        receptores_lote = {(c.get("receptor", {}).get("rfc") or "").upper() for c in lote}
        # Con un solo receptor en el lote (lo normal al revisar las compras de un
        # cliente) todos los emisores tendrían "único receptor": no aporta nada.
        if len(receptores_de_emisor) == 1 and len(receptores_lote) > 1:
            puntos, desc, sev = TABLA_SCORING["emisor_dependencia"]
            score += puntos
            factores_detectados.append({
                "factor": "emisor_dependencia",
                "puntos": puntos,
                "severidad": sev,
                "descripcion": f"{desc} (único receptor: {list(receptores_de_emisor)[0]})"
            })

    # ── Clasificar semáforo ──────────────────────────────────────────────────
    from constata.scoring.semaforo import clasificar_semaforo, requiere_revision_manual
    semaforo = clasificar_semaforo(score)

    resultado = {
        "score": score,
        "semaforo": semaforo,
        "factores_detectados": factores_detectados,
        "requiere_revision_manual": requiere_revision_manual({
            "score": score,
            "semaforo": semaforo,
            "emisor_en_lista_69b": ctx.get("en_lista_69b", False),
            "emisor_en_lista_69": ctx.get("en_lista_69", False),
            "total": total,
            "es_servicio_especializado_repse": tiene_serv_personal,
            "tfd": tfd,
            "comprobante": comp,
        }),
    }

    return resultado
