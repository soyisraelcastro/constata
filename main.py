"""
main.py — Orquestador principal del validador de CFDIs
Uso: python main.py --directorio ./mis_xmls --modo completo

Proyecto: cfdi-validator
Fundamento: Anexo 20 RMF, Art. 69-B CFF, Art. 15-D CFF, Doctrina Ponce
"""

import argparse
import os
import sys
import json
from datetime import datetime

# Añadir directorio raíz al path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ingestion.xml_parser import parsear_lote
from validaciones.capa1_formal import validar_capa1
from validaciones.capa2_materialidad import validar_materialidad
from validaciones.capa3_algoritmico import calcular_score
from validaciones.capa4_repse import validar_repse
from scoring.semaforo import clasificar_semaforo, requiere_revision_manual, resumen_lote
from output.json_export import exportar_resultado_cfdi, exportar_resumen
from output.csv_export import exportar_alertas_csv
from output.markdown_report import generar_reporte


def analizar_cfdi(cfdi: dict, lote: list, modo: str) -> dict:
    """Ejecuta todas las capas de análisis sobre un CFDI parseado."""
    comp = cfdi.get("comprobante", {})
    emisor = cfdi.get("emisor", {})
    receptor = cfdi.get("receptor", {})
    tfd = cfdi.get("tfd", {})
    rfc_emisor = (emisor.get("rfc") or "").upper()

    # ── Capa 1: Validación formal ─────────────────────────────────────────
    errores_formales = validar_capa1(cfdi, lote)

    hallazgos_materialidad = []
    resultado_repse = {}
    score_info = {"score": 0, "semaforo": "VERDE", "factores_detectados": [], "requiere_revision_manual": False}

    if modo == "completo":
        # ── Capa 2: Materialidad / Doctrina Ponce ─────────────────────────
        cfdi_mismo_emisor = [c for c in lote if (c.get("emisor", {}).get("rfc") or "").upper() == rfc_emisor]
        hallazgos_materialidad = validar_materialidad(cfdi, cfdi_mismo_emisor)

        # ── Capa 3: Scoring algorítmico ───────────────────────────────────
        # Contexto del emisor — en producción se llenaría con datos externos
        # (Lista 69-B, antigüedad RFC, % cancelaciones, etc.)
        contexto_emisor = {
            # Estos valores vendrían de una base de datos externa
            "en_lista_69b": False,    # Verificar en: sat.gob.mx/lista69b
            "en_lista_69": False,     # Verificar en: sat.gob.mx/lista69
            "tiene_nomina": None,     # None = no verificado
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
        "emisor_en_lista_69b": False,
        "emisor_en_lista_69": False,
        "es_servicio_especializado_repse": resultado_repse.get("es_servicio_especializado", False),
        "resultado_repse": resultado_repse,
        "requiere_revision_manual": score_info.get("requiere_revision_manual", False),
        "archivo": cfdi.get("_meta", {}).get("nombre_archivo", ""),
        "fundamento_legal": _fundamentos_aplicables(errores_formales, resultado_repse),
    }

    return resultado


def _fundamentos_aplicables(errores: list, repse: dict) -> list:
    """Genera lista de fundamentos legales aplicables según los hallazgos."""
    fundamentos = set()
    if errores:
        fundamentos.add("Anexo 20 RMF 2025 — Estándar técnico CFDI 4.0")
        fundamentos.add("Art. 29 y 29-A CFF — Requisitos de los CFDI")
    if repse.get("es_servicio_especializado"):
        fundamentos.update(repse.get("marco_legal", []))
    return sorted(fundamentos)


def main():
    parser = argparse.ArgumentParser(
        description="Validador de CFDIs tipo Ingreso — cfdi-validator v1.0",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python main.py --directorio ./mis_xmls
  python main.py -d ./xmls --modo rapido --output ./resultados
  python main.py -d ./xmls --rfc-receptor LOMA850315XY2 --umbral-score 40

Capas de validación (modo completo):
  Capa 1: Validación formal Anexo 20 (códigos error SAT CFDI40101–CFDI140228)
  Capa 2: Lógica de negocio y materialidad (Doctrina Ponce)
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
    parser.add_argument("--sin-json", action="store_true",
                        help="No generar archivos JSON individuales por CFDI")

    args = parser.parse_args()

    # ── Preparar directorio de salida ─────────────────────────────────────
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dir_salida = os.path.join(args.output, timestamp)
    os.makedirs(dir_salida, exist_ok=True)

    print(f"\n🔍 cfdi-validator — Iniciando análisis")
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

    for i, cfdi in enumerate(lote_valido, 1):
        resultado = analizar_cfdi(cfdi, lote_valido, args.modo)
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
    print(f"   {ruta_md}")
    print(f"   {ruta_csv}")
    print(f"   {ruta_resumen}")
    print(f"   {dir_salida}/ (JSONs individuales)")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
