"""
capa4_repse.py — Validación de Servicios Especializados (REPSE)
Verifica cumplimiento del Art. 15-D CFF y obligaciones de registro STPS.
Fundamento: art. 15-D CFF, art. 27 fr. V LISR, arts. 13, 14, 15 y 1004-C LFT, art. 15-A LSS
Reforma: Ley Federal del Trabajo / Reforma Outsourcing (DOF 23/04/2021)
"""

import re
from typing import Dict, List, Any, Optional

# ── Claves UNSPSC que activan revisión REPSE ──────────────────────────────────
CLAVES_REPSE: Dict[str, str] = {
    # Limpieza
    "76111500": "Servicios de limpieza de edificios",
    "76111501": "Servicios de limpieza de instalaciones",
    "76111502": "Servicios de limpieza industrial",
    "76111503": "Servicios de limpieza de exteriores",
    # Seguridad privada
    "92101500": "Servicios de seguridad privada",
    "92101501": "Servicios de vigilancia",
    "92101502": "Servicios de guardias de seguridad",
    # Recursos humanos y nómina
    "80100000": "Servicios de gestión de recursos humanos",
    "80101500": "Servicios de personal temporal",
    "80101501": "Servicios de personal en renta",
    "80111700": "Servicios de administración de nómina",
    "80111701": "Servicios de outsourcing de nómina",
    # TI con personal en sitio del cliente
    "81110000": "Servicios de tecnología de información",
    "81111500": "Servicios de soporte técnico en sitio",
    "81112000": "Servicios de mantenimiento de sistemas en sitio",
    # Construcción y mantenimiento
    "72100000": "Servicios de construcción",
    "72101500": "Servicios de construcción de edificios residenciales",
    "72101600": "Servicios de construcción de edificios comerciales",
    "72120000": "Obras de ingeniería civil",
    "72130000": "Servicios de instalaciones especializadas",
    "72140000": "Servicios de mantenimiento e instalación",
    "72141500": "Servicios de mantenimiento de edificios",
    "72153200": "Servicios de mantenimiento de instalaciones industriales",
    # Logística con personal
    "78101500": "Servicios de transporte de personal",
    "78101600": "Servicios de logística de personal",
    "78111700": "Servicios de mensajería con personal dedicado",
}

# Familias del catálogo (prefijos de ClaveProdServ) que por sí solas son servicios
# u obras especializadas: construcción y mantenimiento de instalaciones (segmento 72),
# limpieza de edificios, personal temporal y guardias.
PREFIJOS_REPSE: Dict[str, str] = {
    "72": "Servicios de edificación, construcción de instalaciones y mantenimiento",
    "7611": "Servicios de limpieza de edificios e instalaciones",
    "801116": "Servicios de personal temporal",
    "921215": "Servicios de guardias",
}


def es_clave_repse(clave: Optional[str]) -> bool:
    """True si la ClaveProdServ corresponde a un servicio u obra especializada."""
    clave = clave or ""
    return clave in CLAVES_REPSE or any(clave.startswith(p) for p in PREFIJOS_REPSE)


def _nombre_clave(clave: str) -> str:
    if clave in CLAVES_REPSE:
        return CLAVES_REPSE[clave]
    return next(v for p, v in PREFIJOS_REPSE.items() if clave.startswith(p))


# ── Frases en la descripción que indican un servicio con personal ──────────────
# Solo frases que describen el servicio en sí. Palabras sueltas como "mantenimiento",
# "reparación", "instalación" o "personal" daban falsos positivos ("mantenimiento
# impresora", "computadora personal"); el mantenimiento de instalaciones ya lo cubre
# la familia 72 del catálogo.
KEYWORDS_REPSE = [
    r"limpieza", r"intendencia",
    r"vigilancia", r"guardias?", r"seguridad privada", r"custodios?", r"escoltas?",
    r"outsourcing", r"subcontrataci[oó]n",
    r"personal temporal", r"(suministro|renta|arrendamiento|prestaci[oó]n) de personal",
    r"mano de obra", r"administraci[oó]n de (personal|n[oó]mina)", r"maquila de n[oó]mina",
    r"(transporte|traslado) de personal",
    r"jardiner[ií]a",
    r"construcci[oó]n", r"edificaci[oó]n", r"obra civil", r"obras? especializadas?",
]
_PATRON_REPSE = re.compile(r"\b(" + "|".join(KEYWORDS_REPSE) + r")\b", re.I)

# Productos que mencionan esas palabras pero no son un servicio
_PATRON_PRODUCTO = re.compile(
    r"\b(art[ií]culos?|productos?|materiale?s?|insumos?|equipos?|herramientas?|kits?|"
    r"toallas?|paños?|cepillos?|botas?|cascos?|chalecos?|uniformes?)\s+(de|para)\s+(la\s+)?"
    r"(limpieza|construcci[oó]n|seguridad|vigilancia|jardiner[ií]a)\b",
    re.I,
)

# ── Consecuencias de incumplimiento ──────────────────────────────────────────────
CONSECUENCIAS_REPSE = {
    "sin_registro": {
        "deduccion_isr": "NO_PERMITIDA",
        "acreditamiento_iva": "NO_PERMITIDO",
        "fundamento": "Art. 15-D CFF, art. 27 fr. V LISR",
        "descripcion": (
            "El gasto NO es deducible para ISR y el IVA NO es acreditable. "
            "El receptor es responsable solidario por las obligaciones de seguridad social "
            "(art. 15-A LSS) y laborales (art. 14 LFT) que incumpla el prestador."
        ),
        # LFT art. 1004-C: también aplica a quien se beneficia de la subcontratación
        "multa_stps_umas": (2_000, 50_000),
    },
    "registro_vencido": {
        "deduccion_isr": "EN_RIESGO",
        "acreditamiento_iva": "EN_RIESGO",
        "fundamento": "Art. 15 LFT: el registro se renueva cada tres años",
        "descripcion": (
            "El registro REPSE se renueva cada tres años (art. 15 LFT). "
            "Si venció, el gasto queda en riesgo de no deducibilidad."
        ),
    },
    "cumple": {
        "deduccion_isr": "PERMITIDA",
        "acreditamiento_iva": "PERMITIDO",
        "fundamento": "Art. 15-D CFF cumplido",
        "descripcion": "El prestador cuenta con registro REPSE vigente.",
    },
}

# ── Puntuación REPSE adicional al scoring general ─────────────────────────────
SCORING_REPSE = {
    "sin_registro_repse": 60,
    "registro_repse_vencido": 40,
    "sin_contrato_escrito": 30,
    "nomina_baja_vs_ingresos": 40,
    "sin_datos_imss_trabajadores": 50,
}


def _es_descripcion_repse(descripcion: str) -> bool:
    """Determina si una descripción sugiere un servicio de personal (REPSE)."""
    if not descripcion:
        return False
    texto = _PATRON_PRODUCTO.sub(" ", descripcion)
    return bool(_PATRON_REPSE.search(texto))


def validar_repse(cfdi: Dict, contexto_repse: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Verifica si el CFDI corresponde a un servicio especializado y valida cumplimiento REPSE.

    Args:
        cfdi: Dict parseado del CFDI.
        contexto_repse: Dict con información de cumplimiento:
            - registro_repse (bool | None): True=tiene, False=no tiene, None=no verificado
            - registro_vigente (bool | None): True=vigente, False=vencido
            - tiene_contrato_escrito (bool | None)
            - tiene_info_imss_trabajadores (bool | None)
            - nomina_pct_vs_ingresos (float | None): % de nómina vs ingresos del emisor

    Returns:
        Dict con:
            - es_servicio_especializado (bool)
            - claves_repse_detectadas (list)
            - descripciones_repse_detectadas (list)
            - alertas (list)
            - consecuencias (dict)
            - score_adicional (int)
            - formalidades_requeridas (list)
    """
    ctx = contexto_repse or {}
    conceptos = cfdi.get("conceptos", [])

    claves_detectadas = []
    descripciones_detectadas = []
    alertas = []
    score_adicional = 0

    # ── Detectar si es servicio especializado ──────────────────────────────
    for idx, concepto in enumerate(conceptos):
        clave = concepto.get("clave_prod_serv", "")
        descripcion = concepto.get("descripcion", "") or ""

        # Por ClaveProdServ
        if es_clave_repse(clave):
            claves_detectadas.append({
                "idx_concepto": idx,
                "clave": clave,
                "descripcion_clave": _nombre_clave(clave),
                "importe": concepto.get("importe", 0.0),
            })

        # Por descripción textual (análisis semántico)
        elif _es_descripcion_repse(descripcion):
            descripciones_detectadas.append({
                "idx_concepto": idx,
                "descripcion": descripcion[:100],
                "importe": concepto.get("importe", 0.0),
            })

    es_repse = bool(claves_detectadas or descripciones_detectadas)

    if not es_repse:
        return {
            "es_servicio_especializado": False,
            "claves_repse_detectadas": [],
            "descripciones_repse_detectadas": [],
            "alertas": [],
            "consecuencias": None,
            "score_adicional": 0,
            "formalidades_requeridas": [],
        }

    # ── Es servicio especializado — validar formalidades ──────────────────

    # 1. Registro REPSE
    registro_repse = ctx.get("registro_repse")
    registro_vigente = ctx.get("registro_vigente")

    if registro_repse is False:
        pts = SCORING_REPSE["sin_registro_repse"]
        score_adicional += pts
        alertas.append({
            "tipo": "CRITICO",
            "codigo": "REPSE_SIN_REGISTRO",
            "descripcion": (
                f"⛔ El emisor NO tiene registro en el padrón REPSE de la STPS. "
                f"Consecuencia: gasto NO deducible para ISR, IVA NO acreditable. "
                f"Verificar en: https://repse.stps.gob.mx "
                f"Multa STPS también para quien se beneficia: "
                f"{CONSECUENCIAS_REPSE['sin_registro']['multa_stps_umas'][0]:,} a "
                f"{CONSECUENCIAS_REPSE['sin_registro']['multa_stps_umas'][1]:,} veces la UMA (art. 1004-C LFT). "
                f"Fundamento: art. 15-D CFF, art. 27 fr. V LISR."
            ),
            "puntos_score": pts,
        })
        consecuencias = CONSECUENCIAS_REPSE["sin_registro"]

    elif registro_repse is True and registro_vigente is False:
        pts = SCORING_REPSE["registro_repse_vencido"]
        score_adicional += pts
        alertas.append({
            "tipo": "ALTO",
            "codigo": "REPSE_REGISTRO_VENCIDO",
            "descripcion": (
                "⚠️ El emisor tiene registro REPSE pero está vencido. "
                "El registro se renueva cada tres años ante la STPS (art. 15 LFT). "
                "Mientras esté vencido, la deducción e IVA están en riesgo. "
                "Solicitar al prestador la renovación de su registro."
            ),
            "puntos_score": pts,
        })
        consecuencias = CONSECUENCIAS_REPSE["registro_vencido"]

    elif registro_repse is None:
        alertas.append({
            "tipo": "PENDIENTE",
            "codigo": "REPSE_NO_VERIFICADO",
            "descripcion": (
                "🔍 No se verificó el registro REPSE del emisor. "
                "Verificar en: https://repse.stps.gob.mx "
                "RFC del emisor: " + (cfdi.get("emisor", {}).get("rfc") or "N/D")
            ),
            "puntos_score": 0,
        })
        consecuencias = {"deduccion_isr": "PENDIENTE_VERIFICACION",
                         "acreditamiento_iva": "PENDIENTE_VERIFICACION"}
    else:
        consecuencias = CONSECUENCIAS_REPSE["cumple"]

    # 2. Contrato escrito
    if ctx.get("tiene_contrato_escrito") is False:
        pts = SCORING_REPSE["sin_contrato_escrito"]
        score_adicional += pts
        alertas.append({
            "tipo": "ALTO",
            "codigo": "REPSE_SIN_CONTRATO",
            "descripcion": (
                "⚠️ No se tiene contrato escrito con el prestador de servicios especializados. "
                "El art. 14 LFT exige contrato escrito con el objeto del servicio "
                "y el número aproximado de trabajadores. "
                "Sin contrato: la deducción puede ser rechazada en una revisión."
            ),
            "puntos_score": pts,
        })

    # 3. Información cuatrimestral de trabajadores
    if ctx.get("tiene_info_imss_trabajadores") is False:
        pts = SCORING_REPSE["sin_datos_imss_trabajadores"]
        score_adicional += pts
        alertas.append({
            "tipo": "CRITICO",
            "codigo": "REPSE_SIN_INFO_IMSS",
            "descripcion": (
                "⛔ El receptor no tiene en su expediente la información cuatrimestral "
                "de los trabajadores asignados al servicio. "
                "El prestador la presenta al IMSS a más tardar el día 17 de enero, mayo y "
                "septiembre (art. 15-A LSS), con nombre, CURP, NSS y salario base de cada trabajador. "
                "Al pagar, el receptor debe obtener copia de los CFDI de nómina, del entero de "
                "retenciones y del pago de cuotas IMSS e INFONAVIT (art. 27 fr. V LISR). "
                "Si el prestador incumple, el receptor es responsable solidario (art. 15-A LSS)."
            ),
            "puntos_score": pts,
        })

    # 4. Nómina del prestador vs. ingresos (señal de empresa sin personal real)
    nomina_pct = ctx.get("nomina_pct_vs_ingresos")
    if nomina_pct is not None and nomina_pct < 10:
        pts = SCORING_REPSE["nomina_baja_vs_ingresos"]
        score_adicional += pts
        alertas.append({
            "tipo": "CRITICO",
            "codigo": "REPSE_NOMINA_INSUFICIENTE",
            "descripcion": (
                f"⛔ La nómina del prestador representa solo {nomina_pct:.1f}% de sus ingresos. "
                "Para un servicio intensivo en mano de obra, esto es materialmente imposible. "
                "Señal de que el prestador no tiene el personal para ejecutar el servicio. "
                "Fundamento: art. 69-B CFF, primer párrafo (personal), y Estándar Ponce. "
                "El SAT puede determinar la inexistencia de la operación."
            ),
            "puntos_score": pts,
        })

    # ── Formalidades que debe conservar el receptor ────────────────────────
    formalidades_requeridas = [
        "1. Copia del registro REPSE vigente del prestador (consultar: repse.stps.gob.mx)",
        "2. Contrato escrito con el objeto del servicio y el número aproximado de trabajadores (art. 14 LFT)",
        "3. En cada pago: verificar el registro REPSE y obtener copia de los CFDI de nómina de los trabajadores asignados (art. 27 fr. V LISR)",
        "4. En cada pago: copia del entero de retenciones y del pago de cuotas IMSS y aportaciones INFONAVIT (art. 27 fr. V LISR)",
        "5. Confirmar que el prestador presentó al IMSS la información cuatrimestral de contratos (día 17 de enero, mayo y septiembre, art. 15-A LSS)",
        "6. CFDI de retenciones e información de pagos (si aplica retención de IVA/ISR)",
    ]

    return {
        "es_servicio_especializado": True,
        "claves_repse_detectadas": claves_detectadas,
        "descripciones_repse_detectadas": descripciones_detectadas,
        "alertas": alertas,
        "consecuencias": consecuencias,
        "score_adicional": score_adicional,
        "formalidades_requeridas": formalidades_requeridas,
        "responsabilidad_solidaria": ctx.get("tiene_info_imss_trabajadores") is False,
        "marco_legal": [
            "Art. 15-D CFF — Deducibilidad de servicios especializados",
            "Art. 27 fr. V LISR — Verificación del REPSE y documentación al pagar",
            "Arts. 13, 14 y 15 LFT — Registro, contrato escrito y responsabilidad solidaria",
            "Art. 15-A LSS — Responsabilidad solidaria en seguridad social",
            "DOF 23/04/2021 — Reforma outsourcing LFT/LSS/LISSSTE",
        ],
    }
