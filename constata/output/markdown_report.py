"""
markdown_report.py — Genera reporte ejecutivo en Markdown para el contador
"""

from datetime import datetime
from typing import List, Dict
from constata.scoring.semaforo import emoji_semaforo


FUNDAMENTOS = [
    ("Anexo 20 RMF", "estándar técnico del CFDI 4.0"),
    ("Arts. 29 y 29-A CFF", "requisitos y cancelación de los CFDI"),
    ("Art. 69-B CFF", "operaciones inexistentes (EFOS y EDOS)"),
    ("Art. 49-Bis CFF", "visita para verificar CFDI presuntamente falsos (art. 29-A fr. IX)"),
    ("Art. 15-D CFF", "servicios especializados (REPSE)"),
    ("Art. 27 fr. III y V LISR", "pago bancarizado y verificación del REPSE al pagar"),
    ("Art. 15-A LSS y art. 14 LFT", "responsabilidad solidaria en servicios especializados"),
    ("Estándar Ponce", "materialidad fiscal y lógica de negocio"),
]


def recomendaciones(resumen: Dict) -> List[tuple]:
    """Recomendaciones prioritarias del lote como (nivel, texto); nivel CRITICO, ALERTA u OK."""
    rec = []
    if resumen["emisores_en_lista_69b"]:
        rec.append(("CRITICO",
                    "Revisar de inmediato las operaciones con emisores en la lista 69-B: "
                    f"{', '.join(resumen['emisores_en_lista_69b'])}. "
                    "Acreditar la materialidad o corregir dentro de los 30 días siguientes a la publicación "
                    "(art. 69-B CFF)."))
    if resumen.get("emisores_en_lista_69"):
        rec.append(("ALERTA",
                    f"Emisores en la lista del art. 69 CFF: {', '.join(resumen['emisores_en_lista_69'])}. "
                    "Revisar su situación antes de seguir operando con ellos."))
    if resumen["emisores_sin_repse"]:
        rec.append(("CRITICO",
                    f"Obtener el registro REPSE vigente de: {', '.join(resumen['emisores_sin_repse'])}. "
                    "Sin registro, el gasto no es deducible (art. 15-D CFF)."))
    if resumen.get("cfdi_repse_identificados"):
        rec.append(("ALERTA",
                    f"Verificar el REPSE de {resumen['cfdi_repse_identificados']} CFDI con posibles servicios "
                    f"especializados (${resumen['monto_repse_en_riesgo']:,.2f})."))
    if resumen["cfdi_ppd_sin_complemento_pago"] > 0:
        rec.append(("ALERTA",
                    f"Solicitar {resumen['cfdi_ppd_sin_complemento_pago']} complemento(s) de pago pendientes "
                    f"(${resumen['monto_ppd_pendiente_liquidar']:,.2f} en PPD sin liquidar en el lote)."))
    if not rec:
        rec.append(("OK", "No se identificaron incidencias críticas. Mantener el monitoreo periódico de la lista 69-B."))
    return rec


def generar_reporte(resultados: List[Dict], resumen: Dict) -> str:
    """Genera el reporte ejecutivo completo en formato Markdown."""
    ahora = datetime.now().strftime("%d/%m/%Y %H:%M")
    lineas = []

    lineas.append(f"# 📋 Reporte de Validación CFDI")
    lineas.append(f"**Generado:** {ahora}  ")
    lineas.append(f"**Total CFDIs analizados:** {resumen['total_cfdi_analizados']}  ")
    lineas.append(f"**Monto total del lote:** ${resumen['monto_total_lote']:,.2f} MXN\n")

    # ── Distribución semáforo ──
    lineas.append("## Distribución por Semáforo\n")
    dist = resumen["distribucion_semaforo"]
    montos = resumen["monto_por_semaforo"]
    lineas.append("| Semáforo | CFDIs | Monto |")
    lineas.append("|----------|-------|-------|")
    for nivel in ["verde", "amarillo", "rojo", "negro"]:
        emoji = emoji_semaforo(nivel.upper())
        lineas.append(f"| {emoji} {nivel.upper()} | {dist[nivel]} | ${montos[nivel]:,.2f} |")
    lineas.append("")

    # ── Alertas críticas ──
    if resumen["alertas_criticas"]:
        lineas.append("## ⚠️ Alertas Críticas\n")
        for alerta in resumen["alertas_criticas"]:
            lineas.append(f"- {alerta}")
        lineas.append("")

    # ── Errores más frecuentes ──
    if resumen["top_5_errores_frecuentes"]:
        lineas.append("## Errores Más Frecuentes\n")
        for err in resumen["top_5_errores_frecuentes"]:
            lineas.append(f"- `{err}`")
        lineas.append("")

    # ── CFDIs por semáforo ──
    for nivel in ["NEGRO", "ROJO", "AMARILLO", "VERDE"]:
        cfdi_nivel = [r for r in resultados if r.get("semaforo") == nivel]
        if not cfdi_nivel:
            continue
        emoji = emoji_semaforo(nivel)
        lineas.append(f"## {emoji} CFDIs {nivel} ({len(cfdi_nivel)})\n")
        for r in cfdi_nivel:
            lineas.append(f"### UUID: `{r.get('uuid', 'N/D')}`")
            lineas.append(f"- **Emisor:** {r.get('emisor_rfc', 'N/D')} — {r.get('emisor_nombre', 'N/D')}")
            lineas.append(f"- **Receptor:** {r.get('receptor_rfc', 'N/D')}")
            lineas.append(f"- **Total:** ${r.get('total', 0):,.2f} | **Score:** {r.get('score', 0)} pts")
            lineas.append(f"- **Fecha:** {r.get('fecha', 'N/D')}")

            errores = r.get("errores_formales", [])
            if errores:
                lineas.append(f"\n**Errores formales ({len(errores)}):**")
                for e in errores[:5]:  # Máximo 5 errores mostrados
                    lineas.append(f"  - `{e.get('codigo_error_sat', '')}`: {e.get('descripcion', '')[:80]}")

            hallazgos = r.get("hallazgos_materialidad", [])
            if hallazgos:
                lineas.append(f"\n**Hallazgos de materialidad ({len(hallazgos)}):**")
                for h in hallazgos[:3]:
                    lineas.append(f"  - [{h.get('riesgo', '')}] {h.get('criterio', '')}: {h.get('descripcion', '')[:100]}")

            repse = r.get("resultado_repse", {})
            if repse.get("es_servicio_especializado"):
                lineas.append(f"\n**🏭 Servicio Especializado (REPSE)**")
                for alerta in repse.get("alertas", []):
                    lineas.append(f"  - {alerta.get('descripcion', '')[:120]}")

            lineas.append("")

    # ── Recomendaciones ──
    lineas.append("## 📌 Recomendaciones Prioritarias\n")
    icono = {"CRITICO": "⛔", "ALERTA": "⚠️", "OK": "✅"}
    for i, (nivel, texto) in enumerate(recomendaciones(resumen), 1):
        lineas.append(f"{i}. {icono[nivel]} {texto}")
    lineas.append("")

    # ── Fundamentos legales ──
    lineas.append("---")
    lineas.append("## 📚 Fundamentos Legales\n")
    for norma, tema in FUNDAMENTOS:
        lineas.append(f"- **{norma}**: {tema}")
    lineas.append("")
    lineas.append(f"*Reporte generado por Constata, {ahora}*")

    return "\n".join(lineas)
