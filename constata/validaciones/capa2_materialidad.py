"""
capa2_materialidad.py — Validaciones de lógica de negocio y materialidad
Implementa criterios del Estándar Ponce: la lógica de negocio que expone Alejandro Ponce Rivera
en sus conferencias (no es el título de una publicación).
"""

from typing import List, Dict, Any, Optional
from constata.config import MONTO_EFECTIVO_ALERTA, PREFIJO_COMBUSTIBLES, DESCRIPCION_MIN_CHARS, MONTO_DESCRIPCION_GENERICA

# ── Palabras clave de descripciones genéricas ──────────────────────────────────
DESCRIPCIONES_GENERICAS = {
    "servicios", "honorarios", "productos", "mercancia", "mercancía",
    "consultoría", "consultoria", "trabajo", "servicio", "honorario",
    "gastos", "varios", "general", "otro", "otros", "miscelaneo",
    "misceláneos", "suministros", "materiales", "insumos", "productos varios",
    "servicios varios", "gastos varios", "honorarios varios", "trabajos",
    "concepto", "factura", "cobro", "pago", "cargo", "servicio profesional",
}

# ── Claves UNSPSC intensivas en mano de obra — requieren verificación de nómina
CLAVES_INTENSIVAS_PERSONAL = {
    "76111500": "Servicios de limpieza de edificios",
    "76111501": "Servicios de limpieza de instalaciones",
    "76111502": "Servicios de limpieza industrial",
    "92101500": "Servicios de seguridad privada",
    "92101501": "Servicios de vigilancia",
    "80100000": "Servicios de recursos humanos",
    "80111700": "Servicios de nómina y administración de personal",
    "81110000": "Servicios de tecnología de información con personal en sitio",
    "81112000": "Servicios de soporte técnico presencial",
    "72100000": "Servicios de construcción",
    "72153200": "Servicios de mantenimiento de instalaciones",
    "78101500": "Servicios de transporte de personal",
    "78101600": "Servicios de logística con personal",
}

# ── Divisiones UNSPSC incompatibles entre sí ─────────────────────────────────
# Si un mismo emisor factura de divisiones muy diferentes = incongruencia
DIVISIONES_DESCRIPCION = {
    "10": "Materiales y productos de origen animal/vegetal",
    "11": "Minerales, textiles y fibras",
    "12": "Materiales especializados",
    "13": "Componentes y suministros para industria",
    "14": "Papel y materiales de oficina",
    "15": "Combustibles, aceites y lubricantes",  # ⚠️ requiere complemento hidrocarburos
    "20": "Alimentos y bebidas",
    "21": "Tabaco y productos derivados",
    "22": "Construcción y estructura",
    "23": "Maquinaria industrial",
    "24": "Materiales y herramientas",
    "25": "Vehículos",
    "26": "Componentes electrónicos",
    "27": "Equipo médico y laboratorio",
    "31": "Fabricación y producción",
    "39": "Equipos eléctricos",
    "40": "Distribución y acondicionamiento de aire",
    "41": "Equipos de laboratorio",
    "43": "Tecnología informática",
    "44": "Equipos de oficina",
    "46": "Defensa y seguridad",
    "47": "Limpieza y mantenimiento",
    "49": "Deportes y recreación",
    "50": "Alimentos y bebidas (servicios)",
    "51": "Medicamentos y productos farmacéuticos",
    "52": "Comercio al por menor",
    "53": "Artículos para el hogar",
    "55": "Publicaciones, impresión y medios",
    "60": "Sistemas musicales e instrumentos",
    "70": "Servicios agrícolas, pesqueros y forestales",
    "71": "Minería, extracción de petróleo y gas",
    "72": "Construcción y mantenimiento de infraestructura",
    "73": "Servicios industriales",
    "76": "Servicios de limpieza, mantenimiento y reparación",
    "77": "Servicios ambientales",
    "78": "Servicios de transporte y logística",
    "79": "Viajes y alojamiento",
    "80": "Servicios de gestión empresarial y profesionales",
    "81": "Servicios de tecnología de la información",
    "82": "Servicios editoriales y publicaciones",
    "83": "Servicios financieros",
    "84": "Servicios de auditoría, contabilidad y finanzas",
    "85": "Servicios de educación y formación",
    "86": "Servicios de salud",
    "90": "Servicios de comunidad y sociales",
    "91": "Servicios de defensa y orden público",
    "92": "Servicios políticos y servicios cívicos",
    "93": "Comercio internacional",
    "94": "Servicios organizacionales",
    "95": "Servicios personales y domésticos",
}


def _hallazgo(criterio: str, descripcion: str, riesgo: str) -> Dict[str, Any]:
    """Construye un dict de hallazgo estándar."""
    return {
        "criterio": criterio,
        "descripcion": descripcion,
        "riesgo": riesgo,  # ALTO, MEDIO, BAJO
    }


def _es_descripcion_generica(texto: str) -> bool:
    """Determina si una descripción es demasiado genérica."""
    if not texto:
        return True
    texto_limpio = texto.lower().strip()
    # Verificar si la descripción completa está en la lista
    if texto_limpio in DESCRIPCIONES_GENERICAS:
        return True
    # Verificar si es muy corta
    palabras_significativas = [p for p in texto_limpio.split() if len(p) > 2]
    if len(palabras_significativas) <= 1:
        return True
    # Verificar si es casi exactamente una de las frases genéricas
    for gen in DESCRIPCIONES_GENERICAS:
        if texto_limpio.startswith(gen) and len(texto_limpio) - len(gen) < 5:
            return True
    return False


def validar_materialidad(cfdi: Dict, cfdi_del_emisor: Optional[List[Dict]] = None) -> List[Dict]:
    """
    Valida lógica de negocio y materialidad según la Estándar Ponce.

    Aplica el principio: "Para el SAT, la verdad no está en lo que dices que hiciste
    (Ingresos/Facturas emitidas), sino en lo que consumiste para poder hacerlo
    (Gastos/Facturas recibidas). Si hay ingresos sin los costos correlativos
    lógicos, la operación es, por definición, inexistente."

    Args:
        cfdi: Dict parseado del CFDI a validar.
        cfdi_del_emisor: Lista de todos los CFDIs del mismo emisor en el lote
                         (para análisis de congruencia insumo-producto).

    Returns:
        Lista de hallazgos de materialidad con criterio, descripción y nivel de riesgo.
    """
    hallazgos = []
    comp = cfdi.get("comprobante", {})
    receptor = cfdi.get("receptor", {})
    conceptos = cfdi.get("conceptos", [])
    total = comp.get("total", 0.0)
    forma_pago = comp.get("forma_pago", "")
    metodo_pago = comp.get("metodo_pago", "")

    # Solo ingresos y egresos amparan una operación. Los CFDI de pago (P) llevan por
    # norma la descripción "Pago" y no tienen forma de pago en el comprobante;
    # nómina (N) y traslado (T) tampoco son compras.
    if comp.get("tipo_de_comprobante") not in {"I", "E"}:
        return hallazgos

    # ── 1. Análisis semántico de descripciones ──────────────────────────────
    for idx, concepto in enumerate(conceptos):
        descripcion = concepto.get("descripcion", "") or ""
        importe = concepto.get("importe", 0.0)

        # Descripción muy corta
        chars_utiles = len(descripcion.strip().replace(" ", ""))
        if chars_utiles < DESCRIPCION_MIN_CHARS:
            riesgo = "ALTO" if importe > MONTO_DESCRIPCION_GENERICA else "MEDIO"
            hallazgos.append(_hallazgo(
                "Descripción Insuficiente",
                f"Concepto {idx+1}: descripción '{descripcion}' tiene solo "
                f"{chars_utiles} caracteres útiles (mínimo {DESCRIPCION_MIN_CHARS}). "
                f"Importe: ${importe:,.2f}",
                riesgo
            ))

        # Descripción genérica
        elif _es_descripcion_generica(descripcion):
            riesgo = "ALTO" if importe > MONTO_DESCRIPCION_GENERICA else "MEDIO"
            hallazgos.append(_hallazgo(
                "Descripción Genérica — Riesgo Materialidad",
                f"Concepto {idx+1}: descripción '{descripcion}' es demasiado genérica "
                f"para un importe de ${importe:,.2f}. "
                "El SAT puede rechazar la deducción por falta de sustancia descriptiva. "
                "Fundamento: Estándar Ponce — materialidad requiere descripción específica del entregable.",
                riesgo
            ))

        # Servicio intensivo en personal → alerta para verificar nómina del emisor
        clave = concepto.get("clave_prod_serv", "")
        if clave in CLAVES_INTENSIVAS_PERSONAL:
            nombre_serv = CLAVES_INTENSIVAS_PERSONAL[clave]
            hallazgos.append(_hallazgo(
                "Servicio Intensivo en Personal — Verificar Nómina Emisor",
                f"Concepto {idx+1}: '{nombre_serv}' (ClaveProdServ={clave}) es un servicio "
                f"que requiere personal para ejecutarse. Verificar que el emisor tenga "
                f"CFDIs de nómina emitidos en el mismo período. "
                "Sin nómina timbrada = operación materialmente imposible (personal: art. 69-B CFF, primer párrafo, y Estándar Ponce).",
                "ALTO"
            ))

    # ── 2. Forma de pago — trazabilidad financiera ──────────────────────────
    if forma_pago == "01":
        es_combustible = any(
            (c.get("clave_prod_serv") or "").startswith(PREFIJO_COMBUSTIBLES) for c in conceptos
        )
        if total > MONTO_EFECTIVO_ALERTA or es_combustible:
            motivo = (
                "es combustible, que se paga bancarizado aunque no exceda de $2,000"
                if es_combustible and total <= MONTO_EFECTIVO_ALERTA
                else f"excede de ${MONTO_EFECTIVO_ALERTA:,.0f}"
            )
            hallazgos.append(_hallazgo(
                "Pago en Efectivo — No Deducible",
                f"FormaPago=Efectivo con Total=${total:,.2f}; {motivo}. "
                "Para deducirlo, el pago debe hacerse por transferencia, cheque nominativo, "
                "tarjeta o monedero electrónico autorizado. "
                "Fundamento: LISR art. 27, fracción III.",
                "ALTO"
            ))

    # PPD con FormaPago 99 es la forma correcta de emitir a crédito; la falta de
    # complemento de pago la revisa la capa 3. Solo es incongruente 99 con PUE.
    if forma_pago == "99" and metodo_pago != "PPD":
        hallazgos.append(_hallazgo(
            "Forma de Pago No Definida",
            f"FormaPago='99 - Por definir' con MetodoPago='{metodo_pago or 'N/D'}'. "
            "Un pago en una sola exhibición (PUE) debe señalar la forma en que se pagó.",
            "MEDIO"
        ))

    # ── 3. Análisis de congruencia entre divisiones UNSPSC ──────────────────
    if cfdi_del_emisor and len(cfdi_del_emisor) > 1:
        divisiones_emisor = set()
        for c_emisor in cfdi_del_emisor:
            for concepto in c_emisor.get("conceptos", []):
                clave = concepto.get("clave_prod_serv", "")
                if clave and len(clave) >= 2:
                    divisiones_emisor.add(clave[:2])

        if len(divisiones_emisor) >= 3:
            divs_descritas = [
                f"{d} ({DIVISIONES_DESCRIPCION.get(d, 'División desconocida')})"
                for d in sorted(divisiones_emisor)
            ]
            hallazgos.append(_hallazgo(
                "Incongruencia Insumo-Producto — Múltiples Divisiones",
                f"El emisor factura en {len(divisiones_emisor)} divisiones UNSPSC distintas: "
                f"{', '.join(divs_descritas)}. "
                "Facturar productos/servicios de naturaleza muy diferente puede indicar "
                "ausencia de especialización real. "
                "Fundamento: Estándar Ponce — Incongruencia de Gastos/Insumos.",
                "MEDIO" if len(divisiones_emisor) < 5 else "ALTO"
            ))

        # Detectar divisiones específicamente incompatibles
        divisiones_incompatibles = [
            ("15", "20"),  # Combustibles + Alimentos (caso clásico Ponce)
            ("15", "50"),  # Combustibles + Servicios de alimentos
            ("22", "80"),  # Construcción + Servicios administrativos
            ("51", "72"),  # Farmacéuticos + Construcción
        ]
        for div_a, div_b in divisiones_incompatibles:
            if div_a in divisiones_emisor and div_b in divisiones_emisor:
                hallazgos.append(_hallazgo(
                    "Incongruencia Crítica — Divisiones Incompatibles",
                    f"El emisor factura simultáneamente en División {div_a} "
                    f"({DIVISIONES_DESCRIPCION.get(div_a, '?')}) y División {div_b} "
                    f"({DIVISIONES_DESCRIPCION.get(div_b, '?')}). "
                    "Esto corresponde al patrón documentado en la Estándar Ponce: "
                    "'Vender lo que no se compró' — caso emblemático pasta de soya vs. abarrotes.",
                    "ALTO"
                ))

    # ── 4. Receptor genérico con monto alto ─────────────────────────────────
    rfc_receptor = receptor.get("rfc", "")
    if rfc_receptor == "XAXX010101000" and total > 2_000:
        hallazgos.append(_hallazgo(
            "RFC Genérico con Monto Elevado",
            f"Receptor XAXX010101000 (público en general) con Total=${total:,.2f}. "
            "Operaciones con público en general normalmente son de bajo monto. "
            "Montos altos con RFC genérico pueden indicar que el receptor debería "
            "identificarse con su RFC real.",
            "MEDIO" if total < 50_000 else "ALTO"
        ))

    return hallazgos
