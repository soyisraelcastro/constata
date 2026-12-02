"""
semaforo.py — Motor de clasificación de riesgo
Clasifica CFDIs por semáforo y determina cuáles requieren revisión manual.
"""

from constata.config import (
    UMBRAL_VERDE, UMBRAL_AMARILLO, UMBRAL_ROJO,
    UMBRAL_REVISION_MANUAL, MONTO_REVISION_MANUAL
)


def clasificar_semaforo(score: int) -> str:
    """
    Clasifica el nivel de riesgo según el score.

    Returns:
        "VERDE"    — 0-20:  Bajo riesgo
        "AMARILLO" — 21-50: Riesgo moderado, monitorear
        "ROJO"     — 51-99: Alto riesgo, revisar
        "NEGRO"    — 100+:  Crítico, posible EFOS
    """
    if score <= UMBRAL_VERDE:
        return "VERDE"
    elif score <= UMBRAL_AMARILLO:
        return "AMARILLO"
    elif score <= UMBRAL_ROJO:
        return "ROJO"
    else:
        return "NEGRO"


def emoji_semaforo(semaforo: str) -> str:
    """Retorna emoji correspondiente al semáforo."""
    return {
        "VERDE": "✅",
        "AMARILLO": "⚠️",
        "ROJO": "🔴",
        "NEGRO": "⛔",
    }.get(semaforo, "❓")


def motivos_revision(resultado: dict, umbral: int | None = None) -> list:
    """
    Motivos por los que un CFDI requiere revisión manual (lista vacía si ninguno).

    Criterios de escalamiento:
    - Score >= umbral de revisión (default 50)
    - CFDI cancelado o no encontrado en el SAT
    - Emisor en lista 69-B o 69
    - Total > $500,000 con score > 30
    - Servicio especializado sin REPSE verificado
    - UUID duplicado en el lote
    - Descripción genérica en monto > $200,000
    """
    motivos = []
    score = resultado.get("score", 0)
    umbral = UMBRAL_REVISION_MANUAL if umbral is None else umbral
    errores = resultado.get("errores_formales", [])
    codigos = {e.get("codigo_error_sat") for e in errores}

    if score >= umbral:
        motivos.append(f"Score de {score} (umbral {umbral})")
    if "SAT_CANCELADO" in codigos:
        motivos.append("Cancelado en el SAT")
    if "SAT_NO_ENCONTRADO" in codigos:
        motivos.append("El SAT no lo encuentra")
    if resultado.get("emisor_en_lista_69b"):
        motivos.append("Emisor en la lista 69-B")
    if resultado.get("emisor_en_lista_69"):
        motivos.append("Emisor en la lista 69")

    total = resultado.get("total", resultado.get("comprobante", {}).get("total", 0.0))
    if total > MONTO_REVISION_MANUAL and 30 < score < umbral:
        motivos.append(f"Monto mayor a ${MONTO_REVISION_MANUAL:,.0f} con score de {score}")

    repse = resultado.get("resultado_repse", {})
    if repse.get("es_servicio_especializado") and (repse.get("consecuencias") or {}).get("deduccion_isr") != "PERMITIDA":
        motivos.append("Servicio especializado sin REPSE verificado")

    if "UUID_DUPLICADO" in codigos:
        motivos.append("UUID repetido en el lote")

    for h in resultado.get("hallazgos_materialidad", []):
        if "Descripción Genérica" in h.get("criterio", "") and h.get("riesgo") == "ALTO":
            motivos.append("Descripción genérica en monto alto")
            break

    return motivos


def requiere_revision_manual(resultado: dict, umbral: int | None = None) -> bool:
    """True si el CFDI requiere revisión manual prioritaria (ver motivos_revision)."""
    return bool(motivos_revision(resultado, umbral))


def resumen_lote(resultados: list) -> dict:
    """
    Genera el resumen ejecutivo del lote de CFDIs analizados.

    Args:
        resultados: Lista de dicts de resultados por CFDI.

    Returns:
        Dict con estadísticas del lote.
    """
    from collections import Counter, defaultdict

    total_cfdi = len(resultados)
    monto_total = sum(r.get("total", 0.0) for r in resultados)

    dist_semaforo = Counter(r.get("semaforo", "VERDE") for r in resultados)
    monto_semaforo = defaultdict(float)
    for r in resultados:
        monto_semaforo[r.get("semaforo", "VERDE")] += r.get("total", 0.0)

    # Contar errores por código
    errores_por_codigo = Counter()
    for r in resultados:
        for e in r.get("errores_formales", []):
            codigo = e.get("codigo_error_sat", "DESCONOCIDO")
            errores_por_codigo[codigo] += 1

    # Emisores en listas negras
    emisores_69b = list({
        r.get("emisor_rfc") for r in resultados
        if r.get("emisor_en_lista_69b")
    })
    emisores_69 = list({
        r.get("emisor_rfc") for r in resultados
        if r.get("emisor_en_lista_69")
    })

    # CFDIs PPD sin complemento
    cfdi_ppd = [r for r in resultados if r.get("metodo_pago") == "PPD"]
    monto_ppd = sum(r.get("total", 0.0) for r in cfdi_ppd)

    # REPSE
    cfdi_repse = [r for r in resultados if r.get("resultado_repse", {}).get("es_servicio_especializado")]
    monto_repse_riesgo = sum(
        r.get("total", 0.0) for r in cfdi_repse
        if r.get("resultado_repse", {}).get("consecuencias", {}).get("deduccion_isr") != "PERMITIDA"
    )
    emisores_sin_repse = list({
        r.get("emisor_rfc") for r in cfdi_repse
        if r.get("resultado_repse", {}).get("consecuencias", {}).get("deduccion_isr") == "NO_PERMITIDA"
    })

    cfdi_revision = [r for r in resultados if r.get("requiere_revision_manual")]
    monto_no_deducible = sum(
        r.get("total", 0.0) for r in resultados
        if r.get("emisor_en_lista_69b") or
           (r.get("resultado_repse") or {}).get("consecuencias", {}) and
           (r.get("resultado_repse") or {}).get("consecuencias", {}).get("deduccion_isr") == "NO_PERMITIDA"
    )

    # Top 5 errores más frecuentes
    top_errores = [f"{codigo}: {conteo} ocurrencias" for codigo, conteo in errores_por_codigo.most_common(5)]

    # Alertas críticas
    alertas_criticas = []
    if emisores_69b:
        alertas_criticas.append(f"⛔ {len(emisores_69b)} emisor(es) en Lista 69-B (EFOS): {', '.join(emisores_69b)}")
    if emisores_sin_repse:
        alertas_criticas.append(f"⛔ {len(emisores_sin_repse)} emisor(es) de servicios especializados SIN registro REPSE")
    if dist_semaforo.get("NEGRO", 0) > 0:
        alertas_criticas.append(f"⛔ {dist_semaforo['NEGRO']} CFDI(s) en semáforo NEGRO (riesgo crítico)")

    return {
        "total_cfdi_analizados": total_cfdi,
        "monto_total_lote": round(monto_total, 2),
        "distribucion_semaforo": {
            "verde": dist_semaforo.get("VERDE", 0),
            "amarillo": dist_semaforo.get("AMARILLO", 0),
            "rojo": dist_semaforo.get("ROJO", 0),
            "negro": dist_semaforo.get("NEGRO", 0),
        },
        "monto_por_semaforo": {
            "verde": round(monto_semaforo.get("VERDE", 0.0), 2),
            "amarillo": round(monto_semaforo.get("AMARILLO", 0.0), 2),
            "rojo": round(monto_semaforo.get("ROJO", 0.0), 2),
            "negro": round(monto_semaforo.get("NEGRO", 0.0), 2),
        },
        "errores_formales_por_codigo": dict(errores_por_codigo.most_common()),
        "top_5_errores_frecuentes": top_errores,
        "emisores_en_lista_69b": emisores_69b,
        "emisores_en_lista_69": emisores_69 ,
        "cfdi_ppd_sin_complemento_pago": len(cfdi_ppd),
        "monto_ppd_pendiente_liquidar": round(monto_ppd, 2),
        "cfdi_repse_identificados": len(cfdi_repse),
        "monto_repse_en_riesgo": round(monto_repse_riesgo, 2),
        "emisores_sin_repse": emisores_sin_repse,
        "cfdi_requieren_revision_manual": len(cfdi_revision),
        "monto_potencialmente_no_deducible": round(monto_no_deducible, 2),
        "alertas_criticas": alertas_criticas,
    }
