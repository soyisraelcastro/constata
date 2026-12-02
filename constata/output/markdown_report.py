"""
markdown_report.py — Genera reporte ejecutivo en Markdown para el contador
"""

from datetime import datetime
from typing import List, Dict
from constata.scoring.semaforo import emoji_semaforo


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
    rec = []
    if resumen["emisores_en_lista_69b"]:
        rec.append(f"1. ⛔ Revisar inmediatamente operaciones con emisores en Lista 69-B: "
                   f"{', '.join(resumen['emisores_en_lista_69b'])}. "
                   "Considerar autocorrección (Art. 69-B CFF).")
    if resumen["emisores_sin_repse"]:
        rec.append(f"2. ⛔ Obtener registro REPSE vigente de: "
                   f"{', '.join(resumen['emisores_sin_repse'])}. "
                   "Sin registro: gasto no deducible (Art. 15-D CFF).")
    if resumen["cfdi_ppd_sin_complemento_pago"] > 0:
        rec.append(f"3. ⚠️ Solicitar {resumen['cfdi_ppd_sin_complemento_pago']} complemento(s) "
                   f"de pago pendientes (${resumen['monto_ppd_pendiente_liquidar']:,.2f} en PPDs abiertos).")
    if not rec:
        rec.append("✅ No se identificaron incidencias críticas. Mantener monitoreo periódico de Lista 69-B.")

    for r in rec:
        lineas.append(r)
    lineas.append("")

    # ── Fundamentos legales ──
    lineas.append("---")
    lineas.append("## 📚 Fundamentos Legales\n")
    lineas.append("- **Anexo 20 RMF** — Estándar técnico CFDI 4.0")
    lineas.append("- **Art. 29 y 29-A CFF** — Obligación de expedir CFDI")
    lineas.append("- **Art. 69-B CFF** — Operaciones inexistentes (EFOS y EDOS)")
    lineas.append("- **Art. 49-Bis CFF** — Visita para verificar CFDI presuntamente falsos (art. 29-A fr. IX)")
    lineas.append("- **Art. 15-D CFF** — Servicios especializados (REPSE)")
    lineas.append("- **Art. 27 fr. III y V LISR** — Pago bancarizado y verificación del REPSE al pagar")
    lineas.append("- **Art. 15-A LSS y art. 14 LFT** — Responsabilidad solidaria en servicios especializados")
    lineas.append("- **Doctrina Ponce** — Estándar de Materialidad Fiscal y Lógica de Negocio")
    lineas.append("")
    lineas.append(f"*Reporte generado por Constata, {ahora}*")

    return "\n".join(lineas)
