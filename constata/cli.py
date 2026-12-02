"""
cli.py — Orquestador de Constata
Uso: constata --directorio ./mis_xmls --modo completo

Fundamento: Anexo 20 RMF, Art. 69-B CFF, Art. 15-D CFF, Estándar Ponce
"""

import argparse
import os
import sys
import json
from datetime import datetime

# Añadir directorio raíz al path

from constata.ingestion.xml_parser import parsear_lote
from constata.validaciones.capa1_formal import validar_capa1, validar_estatus_sat
from constata.validaciones.capa2_materialidad import validar_materialidad
from constata.validaciones.capa3_algoritmico import calcular_score
from constata.validaciones.capa4_repse import validar_repse
from constata.scoring.semaforo import clasificar_semaforo, requiere_revision_manual, resumen_lote
from constata.output.json_export import exportar_resultado_cfdi, exportar_resumen
from constata.output.csv_export import exportar_alertas_csv
from constata.output.markdown_report import generar_reporte
from constata.output.pdf_report import generar_pdf
from constata import fuentes_sat
from constata import __version__


def analizar_cfdi(
    cfdi: dict,
    lote: list,
    modo: str,
    listas: "fuentes_sat.ConsultaListas | None" = None,
    estatus: "fuentes_sat.ConsultaEstatus | None" = None,
    umbral_revision: int | None = None,
) -> dict:
    """
    Ejecuta todas las capas de análisis sobre un CFDI parseado.

    Args:
        listas: Resultado de `fuentes_sat.consultar_listas` para el lote (o None).
        estatus: Resultado de `fuentes_sat.consultar_estatus` para el lote (o None).
        umbral_revision: Score a partir del cual se pide revisión manual.
    """
    comp = cfdi.get("comprobante", {})
    emisor = cfdi.get("emisor", {})
    receptor = cfdi.get("receptor", {})
    tfd = cfdi.get("tfd", {})
    rfc_emisor = (emisor.get("rfc") or "").upper()

    # ── Capa 1: Validación formal ─────────────────────────────────────────
    errores_formales = validar_capa1(cfdi, lote)
    estatus_sat = None
    if estatus is not None:
        uuid = (tfd.get("uuid") or "").upper()
        if estatus.verificado:
            estatus_sat = estatus.por_uuid.get(uuid)
        else:
            estatus_sat = {"estado": "Error", "error": estatus.error}
        errores_formales += validar_estatus_sat(estatus_sat)

    datos_listas = None
    if listas is not None and listas.verificado:
        datos_listas = listas.por_rfc.get(rfc_emisor)

    hallazgos_materialidad = []
    resultado_repse = {}
    score_info = {"score": 0, "semaforo": "VERDE", "factores_detectados": [], "requiere_revision_manual": False}

    if modo == "completo":
        # ── Capa 2: Materialidad / Estándar Ponce ─────────────────────────
        cfdi_mismo_emisor = [c for c in lote if (c.get("emisor", {}).get("rfc") or "").upper() == rfc_emisor]
        hallazgos_materialidad = validar_materialidad(cfdi, cfdi_mismo_emisor)

        # ── Capa 3: Scoring algorítmico ───────────────────────────────────
        # Datos del emisor que salen de fuentes públicas. Lo que no se pudo
        # consultar queda en None ("no verificado"), nunca en False.
        contexto_emisor = {
            "en_lista_69b": datos_listas["en_lista_69b"] if datos_listas else None,
            "situacion_69b": datos_listas["situacion_69b"] if datos_listas else None,
            "en_lista_69": datos_listas["en_lista_69"] if datos_listas else None,
            "supuestos_69": datos_listas["supuestos_69"] if datos_listas else [],
            # Siendo receptor no se ven la nómina ni las cancelaciones del
            # proveedor, ni su antigüedad en el RFC.
            "tiene_nomina": None,
            "porcentaje_cancelaciones": None,
            "antiguedad_meses": None,
        }
        score_info = calcular_score(cfdi, contexto_emisor, lote)

        # ── Capa 4: REPSE ─────────────────────────────────────────────────
        resultado_repse = validar_repse(cfdi)
        if resultado_repse.get("score_adicional", 0) > 0:
            score_info["score"] += resultado_repse["score_adicional"]
            score_info["semaforo"] = clasificar_semaforo(score_info["score"])

    # ── Resultado consolidado ─────────────────────────────────────────────
    resultado = {
        "uuid": tfd.get("uuid", "sin_uuid"),
        "fecha": comp.get("fecha", ""),
        "fecha_timbrado": tfd.get("fecha_timbrado", ""),
        "emisor_rfc": emisor.get("rfc", ""),
        "emisor_nombre": emisor.get("nombre", ""),
        "emisor_regimen": emisor.get("regimen_fiscal", ""),
        "receptor_rfc": receptor.get("rfc", ""),
        "receptor_uso_cfdi": receptor.get("uso_cfdi", ""),
        "metodo_pago": comp.get("metodo_pago", ""),
        "forma_pago": comp.get("forma_pago", ""),
        "moneda": comp.get("moneda", ""),
        "subtotal": comp.get("sub_total", 0.0),
        "iva_trasladado": cfdi.get("impuestos_globales", {}).get("total_impuestos_trasladados") or 0.0,
        "isr_retenido": cfdi.get("impuestos_globales", {}).get("total_impuestos_retenidos") or 0.0,
        "total": comp.get("total", 0.0),
        "errores_formales": errores_formales,
        "hallazgos_materialidad": hallazgos_materialidad,
        "score": score_info.get("score", 0),
        "semaforo": score_info.get("semaforo", "VERDE"),
        "factores_score": score_info.get("factores_detectados", []),
        "emisor_en_lista_69b": bool(datos_listas and datos_listas["en_lista_69b"]),
        "emisor_en_lista_69": bool(datos_listas and datos_listas["en_lista_69"]),
        "listas_sat": datos_listas if datos_listas else "no verificado",
        "estatus_sat": (estatus_sat or {}).get("estado", "no verificado"),
        "es_servicio_especializado_repse": resultado_repse.get("es_servicio_especializado", False),
        "resultado_repse": resultado_repse,
        "archivo": cfdi.get("_meta", {}).get("nombre_archivo", ""),
        "fundamento_legal": _fundamentos_aplicables(errores_formales, resultado_repse),
    }
    # Con el resultado completo (errores, REPSE, listas) se decide la revisión manual.
    resultado["requiere_revision_manual"] = requiere_revision_manual(resultado, umbral_revision)
    return resultado


def _fundamentos_aplicables(errores: list, repse: dict) -> list:
    """Genera lista de fundamentos legales aplicables según los hallazgos."""
    fundamentos = set()
    if errores:
        fundamentos.add("Anexo 20 RMF — Estándar técnico CFDI 4.0")
        fundamentos.add("Art. 29 y 29-A CFF — Requisitos de los CFDI")
    if any(e.get("codigo_error_sat") in ("SAT_CANCELADO", "SAT_NO_ENCONTRADO") for e in errores):
        fundamentos.add("Art. 29 CFF (verificación en el portal del SAT) y LISR art. 27 fr. III — deducción amparada con CFDI")
    if repse.get("es_servicio_especializado"):
        fundamentos.update(repse.get("marco_legal", []))
    return sorted(fundamentos)


def main():
    parser = argparse.ArgumentParser(
        description=f"Constata {__version__}: revisa la materialidad de tus CFDIs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  constata --directorio ./mis_xmls
  constata -d ./xmls --modo rapido --output ./resultados
  constata -d ./xmls --rfc-receptor LOMA850315XY2 --umbral-score 40

Capas de validación (modo completo):
  Capa 1: Validación formal Anexo 20 (códigos error SAT CFDI40101–CFDI140228)
  Capa 2: Lógica de negocio y materialidad (Estándar Ponce)
  Capa 3: Scoring algorítmico y detección de patrones de red
  Capa 4: Servicios especializados REPSE (Art. 15-D CFF)
        """
    )
    parser.add_argument("--directorio", "-d", required=True,
                        help="Ruta al directorio con archivos XML")
    parser.add_argument("--modo", choices=["rapido", "completo"], default="completo",
                        help="rapido=solo Capa 1 formal | completo=4 capas (default: completo)")
    parser.add_argument("--rfc-receptor",
                        help="Filtrar CFDIs por RFC del receptor")
    parser.add_argument("--umbral-score", type=int, default=50,
                        help="Score mínimo para marcar revisión manual (default: 50)")
    parser.add_argument("--output", "-o", default="./resultados",
                        help="Directorio de salida (default: ./resultados)")
    parser.add_argument("--sin-pdf", action="store_true",
                        help="No generar el reporte ejecutivo en PDF")
    parser.add_argument("--sin-json", action="store_true",
                        help="No generar archivos JSON individuales por CFDI")
    parser.add_argument("--sin-listas", action="store_true",
                        help="No cruzar emisores contra las listas 69 y 69-B del SAT")
    parser.add_argument("--sin-estatus", action="store_true",
                        help="No consultar el estatus (vigente/cancelado) de cada CFDI en el SAT")

    args = parser.parse_args()

    # ── Preparar directorio de salida ─────────────────────────────────────
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dir_salida = os.path.join(args.output, timestamp)
    os.makedirs(dir_salida, exist_ok=True)

    print(f"\n🔍 Constata {__version__} — Iniciando análisis")
    print(f"   Directorio: {args.directorio}")
    print(f"   Modo: {args.modo}")
    print(f"   Salida: {dir_salida}\n")

    # ── Parsear lote ──────────────────────────────────────────────────────
    print("📂 Parseando XMLs...")
    try:
        lote_raw = parsear_lote(args.directorio, args.rfc_receptor)
    except NotADirectoryError as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

    if not lote_raw:
        print("⚠️  No se encontraron CFDIs para analizar.")
        sys.exit(0)

    # Filtrar solo los parseados exitosamente
    lote_valido = [c for c in lote_raw if not c.get("_meta", {}).get("error")]
    lote_error = [c for c in lote_raw if c.get("_meta", {}).get("error")]

    print(f"   ✅ {len(lote_valido)} CFDIs parseados | ❌ {len(lote_error)} con error de parseo\n")

    # ── Analizar cada CFDI ────────────────────────────────────────────────
    resultados = []
    print(f"⚙️  Analizando {len(lote_valido)} CFDIs ({args.modo})...")

    listas = None
    if args.modo == "completo" and not args.sin_listas:
        print("🗂️  Cruzando emisores contra las listas 69 y 69-B del SAT...")
        rfcs = {(c.get("emisor", {}).get("rfc") or "").upper() for c in lote_valido}
        listas = fuentes_sat.consultar_listas(sorted(r for r in rfcs if r))
        if listas.verificado:
            print(f"   ✅ Listas al {listas.fecha_69b or 'sin fecha'}")
        else:
            print(f"   ⚠️  {listas.error}. Las listas quedan como no verificadas.")

    estatus = None
    if not args.sin_estatus:
        print("🔎 Consultando el estatus de cada CFDI en el SAT...")
        estatus = fuentes_sat.consultar_estatus(lote_valido)
        if not estatus.verificado:
            print(f"   ⚠️  {estatus.error}. El estatus queda como no verificado.")
    print()

    for i, cfdi in enumerate(lote_valido, 1):
        resultado = analizar_cfdi(cfdi, lote_valido, args.modo, listas, estatus, args.umbral_score)
        resultados.append(resultado)

        # Indicador de progreso
        semaforo_icon = {"VERDE": "✅", "AMARILLO": "⚠️", "ROJO": "🔴", "NEGRO": "⛔"}.get(resultado["semaforo"], "❓")
        print(f"   [{i:3d}/{len(lote_valido)}] {semaforo_icon} {resultado['uuid'][:18]}... "
              f"Score:{resultado['score']:3d} | ${resultado['total']:>14,.2f}")

        if not args.sin_json:
            exportar_resultado_cfdi(resultado, dir_salida)

    # ── Generar resumen ───────────────────────────────────────────────────
    print(f"\n📊 Generando resumen del lote...")
    resumen = resumen_lote(resultados)

    # Exportar
    ruta_resumen = exportar_resumen(resumen, dir_salida)
    ruta_csv = exportar_alertas_csv(resultados, dir_salida)
    reporte_md = generar_reporte(resultados, resumen)
    ruta_md = os.path.join(dir_salida, "reporte_ejecutivo.md")
    with open(ruta_md, "w", encoding="utf-8") as f:
        f.write(reporte_md)
    ruta_pdf = None
    if not args.sin_pdf:
        ruta_pdf = generar_pdf(resultados, resumen, os.path.join(dir_salida, "reporte_ejecutivo.pdf"),
                               listas=listas, estatus=estatus, umbral=args.umbral_score)

    # ── Mostrar resumen en consola ────────────────────────────────────────
    print(f"\n{'='*60}")
    print(f"📋 RESUMEN DEL LOTE")
    print(f"{'='*60}")
    print(f"   Total CFDIs analizados:    {resumen['total_cfdi_analizados']}")
    print(f"   Monto total del lote:      ${resumen['monto_total_lote']:>14,.2f}")
    print(f"\n   DISTRIBUCIÓN SEMÁFORO:")
    dist = resumen["distribucion_semaforo"]
    montos = resumen["monto_por_semaforo"]
    for nivel, emoji in [("verde","✅"),("amarillo","⚠️"),("rojo","🔴"),("negro","⛔")]:
        if dist[nivel] > 0:
            print(f"   {emoji} {nivel.upper():10} {dist[nivel]:4d} CFDIs  ${montos[nivel]:>14,.2f}")

    if resumen["alertas_criticas"]:
        print(f"\n   ALERTAS CRÍTICAS:")
        for alerta in resumen["alertas_criticas"]:
            print(f"   {alerta}")

    print(f"\n   CFDIs para revisión manual: {resumen['cfdi_requieren_revision_manual']}")
    print(f"   Monto potencialmente no deducible: ${resumen['monto_potencialmente_no_deducible']:,.2f}")

    print(f"\n📁 ARCHIVOS GENERADOS:")
    if ruta_pdf:
        print(f"   {ruta_pdf}")
    print(f"   {ruta_md}")
    print(f"   {ruta_csv}")
    print(f"   {ruta_resumen}")
    print(f"   {dir_salida}/ (JSONs individuales)")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
