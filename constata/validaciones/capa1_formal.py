"""
capa1_formal.py — Validaciones formales del Anexo 20 CFDI 4.0
Implementa las reglas de validación con los códigos de error oficiales del SAT.
Fuente: Matriz de Errores CFDI v4.0 (25/03/2026), Anexo 20 RMF
"""

import re
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from collections import Counter
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

# ── Códigos de Error Oficiales SAT ─────────────────────────────────────────
# Formato: código → (elemento, atributo, descripción, severidad)
CODIGOS_ERROR: Dict[str, tuple] = {
    "CFDI40101": ("Comprobante", "Fecha", "El campo Fecha no cumple con el patrón requerido.", "ERROR"),
    "CFDI40103": ("Comprobante", "FormaPago", "Si TipoDeComprobante es T, N o P el campo FormaPago no debe existir.", "ERROR"),
    "CFDI40104": ("Comprobante", "FormaPago", "El campo FormaPago no contiene un valor del catálogo c_FormaPago.", "ERROR"),
    "CFDI40105": ("Comprobante", "FormaPago", "El campo FormaPago no contiene el valor 99 cuando MetodoPago es PPD.", "ERROR"),
    "CFDI40107": ("Comprobante", "SubTotal", "El valor del campo SubTotal excede la cantidad de decimales que soporta la moneda.", "ERROR"),
    "CFDI40108": ("Comprobante", "SubTotal", "SubTotal no es igual al redondeo de la suma de los importes de los conceptos.", "ERROR"),
    "CFDI40109": ("Comprobante", "SubTotal", "TipoDeComprobante es T o P y el importe no es igual a 0.", "ERROR"),
    "CFDI40110": ("Comprobante", "Descuento", "El valor registrado en Descuento no es menor o igual que SubTotal.", "ERROR"),
    "CFDI40113": ("Comprobante", "Moneda", "El campo Moneda no contiene un valor del catálogo c_Moneda.", "ERROR"),
    "CFDI40114": ("Comprobante", "TipoCambio", "El campo TipoCambio no tiene el valor 1 y la moneda indicada es MXN.", "ERROR"),
    "CFDI40115": ("Comprobante", "TipoCambio", "TipoCambio es requerido cuando Moneda es distinta de MXN y XXX.", "ERROR"),
    "CFDI40116": ("Comprobante", "TipoCambio", "TipoCambio no se debe registrar cuando Moneda es XXX.", "ERROR"),
    "CFDI40119": ("Comprobante", "Total", "Total no corresponde con SubTotal - Descuento + Trasladados - Retenidos.", "ERROR"),
    "CFDI40120": ("Comprobante", "Total", "Total fuera del límite SAT. Se requiere clave de confirmación.", "ALERTA"),
    "CFDI40121": ("Comprobante", "TipoDeComprobante", "TipoDeComprobante no contiene un valor del catálogo c_TipoDeComprobante.", "ERROR"),
    "CFDI40122": ("Comprobante", "Exportacion", "Exportacion contiene '02'. Debe existir el complemento de Comercio Exterior.", "ERROR"),
    "CFDI40123": ("Comprobante", "Exportacion", "Exportacion no contiene un valor del catálogo c_Exportacion.", "ERROR"),
    "CFDI40124": ("Comprobante", "MetodoPago", "MetodoPago no contiene un valor del catálogo c_MetodoPago.", "ERROR"),
    "CFDI40125": ("Comprobante", "MetodoPago", "MetodoPago no debe existir cuando TipoDeComprobante es T o P.", "ERROR"),
    "CFDI40126": ("Comprobante", "LugarExpedicion", "LugarExpedicion no contiene un valor del catálogo c_CodigoPostal.", "ERROR"),
    "CFDI40138": ("Emisor", "Nombre", "RFC del emisor no se encuentra en la lista de RFC inscritos no cancelados del SAT.", "ERROR"),
    "CFDI40139": ("Emisor", "Nombre", "Nombre del emisor no coincide con el nombre registrado en el SAT para el RFC.", "ALERTA"),
    "CFDI40140": ("Emisor", "RegimenFiscal", "RegimenFiscal no contiene un valor del catálogo c_RegimenFiscal.", "ERROR"),
    "CFDI40141": ("Emisor", "RegimenFiscal", "RegimenFiscal no corresponde con el tipo de persona (física o moral) del RFC.", "ERROR"),
    "CFDI40143": ("Receptor", "Rfc", "RFC del receptor no existe en la lista de RFC inscritos no cancelados del SAT.", "ERROR"),
    "CFDI40144": ("Receptor", "Nombre", "Nombre del receptor no se encuentra en la lista de RFC inscritos no cancelados.", "ERROR"),
    "CFDI40145": ("Receptor", "Nombre", "Nombre del receptor no coincide con el nombre registrado en el SAT.", "ALERTA"),
    "CFDI40146": ("Receptor", "Rfc", "RFC del receptor debe ser XAXX010101000 cuando aplica público en general.", "ERROR"),
    "CFDI40147": ("Receptor", "DomicilioFiscalReceptor", "CP del receptor no se encuentra en la lista de RFC inscritos no cancelados.", "ERROR"),
    "CFDI40148": ("Receptor", "DomicilioFiscalReceptor", "CP del receptor no corresponde al RFC registrado en el SAT.", "ALERTA"),
    "CFDI40157": ("Receptor", "RegimenFiscalReceptor", "RegimenFiscalReceptor no contiene un valor del catálogo c_RegimenFiscal.", "ERROR"),
    "CFDI40158": ("Receptor", "RegimenFiscalReceptor", "RegimenFiscalReceptor no corresponde con el tipo de persona del RFC.", "ERROR"),
    "CFDI40160": ("Receptor", "UsoCFDI", "UsoCFDI no contiene un valor del catálogo c_UsoCFDI.", "ERROR"),
    "CFDI40161": ("Receptor", "UsoCFDI", "UsoCFDI no corresponde con el tipo de persona (física o moral) del receptor.", "ERROR"),
    "CFDI40162": ("Concepto", "ClaveProdServ", "ClaveProdServ no contiene un valor del catálogo c_ClaveProdServ.", "ERROR"),
    "CFDI40163": ("Concepto", "ClaveProdServ", "No existe el complemento requerido para el valor de ClaveProdServ.", "ERROR"),
    "CFDI40164": ("Concepto", "ClaveProdServ", "No está declarado el impuesto relacionado con el valor de ClaveProdServ.", "ERROR"),
    "CFDI40165": ("Concepto", "ClaveUnidad", "ClaveUnidad no contiene un valor del catálogo c_ClaveUnidad.", "ERROR"),
    "CFDI40166": ("Concepto", "ValorUnitario", "ValorUnitario debe ser mayor que cero.", "ERROR"),
    "CFDI40167": ("Concepto", "Importe", "Importe no se encuentra entre el límite inferior y superior permitido (Cantidad x ValorUnitario).", "ERROR"),
    "CFDI40168": ("Concepto", "Descuento", "Descuento no contiene la misma cantidad de decimales que el Importe.", "ALERTA"),
    "CFDI40169": ("Concepto", "Descuento", "Descuento es mayor que el Importe del concepto.", "ERROR"),
    "CFDI40170": ("Concepto", "ObjetoImp", "ObjetoImp no contiene un valor del catálogo c_ObjetoImp.", "ERROR"),
    "CFDI40171": ("Concepto", "ObjetoImp", "ObjetoImp es 02 pero no existe el nodo hijo Impuestos en el concepto.", "ERROR"),
    "CFDI40172": ("Concepto", "ObjetoImp", "ObjetoImp es 01 o 03 pero existe el nodo Impuestos en el concepto.", "ERROR"),
    "CFDI40174": ("Concepto/Impuestos/Traslado", "Base", "Base del traslado debe ser mayor que cero.", "ERROR"),
    "CFDI40175": ("Concepto/Impuestos/Traslado", "Impuesto", "Impuesto del traslado no contiene un valor del catálogo c_Impuesto.", "ERROR"),
    "CFDI40176": ("Concepto/Impuestos/Traslado", "TipoFactor", "TipoFactor del traslado no contiene un valor del catálogo c_TipoFactor.", "ERROR"),
    "CFDI40177": ("Concepto/Impuestos/Traslado", "TipoFactor", "TipoFactor es Exento pero existe TasaOCuota. Cuando es Exento no debe existir.", "ERROR"),
    "CFDI40178": ("Concepto/Impuestos/Traslado", "TipoFactor", "TipoFactor es Tasa pero no existe TasaOCuota. Cuando es Tasa debe existir.", "ERROR"),
    "CFDI40179": ("Concepto/Impuestos/Traslado", "TasaOCuota", "TasaOCuota del traslado no contiene un valor del catálogo c_TasaOCuotaIVA.", "ERROR"),
    "CFDI40180": ("Concepto/Impuestos/Traslado", "Importe", "Importe del traslado no corresponde a Base x TasaOCuota.", "ERROR"),
    "CFDI40203": ("Impuestos", "TotalImpuestosRetenidos", "TotalImpuestosRetenidos no es igual a la suma de los importes de retenciones.", "ERROR"),
    "CFDI40205": ("Impuestos", "TotalImpuestosTrasladados", "TotalImpuestosTrasladados no es igual a la suma de los importes de traslados.", "ERROR"),
    "CFDI40218": ("Impuestos/Traslados", "Traslado", "Más de un registro con la misma combinación impuesto+factor+tasa en traslados.", "ERROR"),
    "CFDI40222": ("Comprobante", "Exportacion", "Complemento de Comercio Exterior no debe existir cuando Exportacion no es 02.", "ERROR"),
    "CFDI140224": ("Concepto/Impuestos/Retenciones", "Impuesto", "Valor 001 (ISR) en Retencion del Concepto es inválido en este contexto.", "ERROR"),
    "CFDI140225": ("Concepto/Impuestos/Retenciones", "TasaOCuota", "Debe existir ISR (001) con TasaOCuota correcta en retenciones del concepto.", "ERROR"),
    "CFDI140226": ("Concepto", "ObjetoImp", "ObjetoImp 06 u 08: los valores IVA en traslado y retención deben cumplir regla específica.", "ERROR"),
    "CFDI140227": ("Concepto", "ObjetoImp", "ObjetoImp 07: valor IVA 002 en traslado debe ser 0.", "ERROR"),
    "CFDI140228": ("Concepto", "ClaveProdServ", "TipoDeComprobante I o E con ClaveProdServ de combustibles requiere complemento específico.", "ERROR"),
    "CFDI40999": ("General", "General", "Error no clasificado.", "ERROR"),
    # ── Códigos internos del validador (no son del SAT, pero siguen mismo formato) ──
    "UUID_DUPLICADO": ("TimbreFiscalDigital", "UUID", "UUID duplicado en el lote — posible doble envío.", "ERROR"),
    "SAT_CANCELADO": ("Estatus SAT", "Estado", "El SAT reporta el CFDI como Cancelado: no ampara la deducción ni el acreditamiento.", "CRITICO"),
    "SAT_NO_ENCONTRADO": ("Estatus SAT", "Estado", "El SAT no encuentra el CFDI con ese UUID, RFC y total. Verifica que no esté alterado.", "ERROR"),
    "SAT_NO_VERIFICADO": ("Estatus SAT", "Estado", "No se pudo consultar el estatus en el SAT.", "ALERTA"),
    "UUID_FORMATO_INVALIDO": ("TimbreFiscalDigital", "UUID", "UUID no cumple con el formato GUID estándar.", "ERROR"),
    "RFC_FORMATO_INVALIDO_EMISOR": ("Emisor", "Rfc", "RFC del emisor no cumple con el formato para PF (13 chars) o PM (12 chars).", "ALERTA"),
    "RFC_FORMATO_INVALIDO_RECEPTOR": ("Receptor", "Rfc", "RFC del receptor no cumple con el formato para PF (13 chars) o PM (12 chars).", "ALERTA"),
    "XAXX_USO_INCORRECTO": ("Receptor", "Rfc", "RFC genérico XAXX010101000 solo es válido con UsoCFDI=S01.", "ALERTA"),
    "TIMBRADO_ANTICIPADO": ("TimbreFiscalDigital", "FechaTimbrado", "FechaTimbrado es anterior a la Fecha del comprobante.", "ERROR"),
    "TIMBRADO_TARDIO": ("TimbreFiscalDigital", "FechaTimbrado", "Diferencia entre FechaTimbrado y Fecha supera 72 horas.", "ALERTA"),
    "TIMBRADO_NOCTURNO": ("TimbreFiscalDigital", "FechaTimbrado", "CFDI timbrado en horario nocturno (22:00–05:00). Señal de timbrado automatizado.", "ALERTA"),
}

# ── Patrones de validación ────────────────────────────────────────────────────
PATRON_FECHA = re.compile(
    r"^(20[1-9][0-9])-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])T"
    r"(([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9])$"
)
PATRON_UUID = re.compile(
    r"^[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$"
)
# RFC persona moral: 3 letras + 6 dígitos + 3 homonimia = 12 chars
# RFC persona física: 4 letras + 6 dígitos + 3 homonimia = 13 chars
PATRON_RFC_PF = re.compile(r"^[A-Z&Ñ]{4}[0-9]{6}[A-Z0-9]{3}$")
PATRON_RFC_PM = re.compile(r"^[A-Z&Ñ]{3}[0-9]{6}[A-Z0-9]{3}$")

# ── Catálogos básicos (para validaciones que no requieren el catálogo completo)
TIPOS_COMPROBANTE_VALIDOS = {"I", "E", "T", "N", "P"}
METODOS_PAGO_VALIDOS = {"PUE", "PPD"}
EXPORTACION_VALIDOS = {"01", "02", "03", "04"}
OBJETO_IMP_VALIDOS = {"01", "02", "03", "04", "05", "06", "07", "08"}
TASAS_IVA_VALIDAS = {0.0, 0.08, 0.16}  # Exento, frontera norte, general
TOLERANCIA = 0.01


def _limites(a: float, dec_a: int, b: float, dec_b: Optional[int], dec_resultado: int):
    """
    Límites inferior y superior del Anexo 20 para un producto a × b.

    Cada factor puede variar medio dígito de su último decimal declarado
    (10^-n / 2). El inferior se trunca y el superior se redondea hacia arriba
    a los decimales del resultado. Si dec_b es None, b se toma exacto
    (TasaOCuota en los traslados).
    """
    da = Decimal(10) ** -dec_a / 2
    A, B = Decimal(repr(a)), Decimal(repr(b))
    db = Decimal(0) if dec_b is None else Decimal(10) ** -dec_b / 2
    q = Decimal(10) ** -max(dec_resultado, 0)
    inferior = ((A - da) * (B - db)).quantize(q, rounding=ROUND_FLOOR)
    superior = ((A + da) * (B + db)).quantize(q, rounding=ROUND_CEILING)
    return inferior, superior


def _fuera_de_limites(valor: float, limites) -> bool:
    v = Decimal(repr(valor))
    return v < limites[0] or v > limites[1]


def _error(codigo: str, detalle: str = "", concepto_idx: Optional[int] = None) -> Dict[str, Any]:
    """Construye un dict de error estándar."""
    if codigo not in CODIGOS_ERROR:
        elem, attr, desc, sev = ("General", "General", "Error desconocido.", "ERROR")
    else:
        elem, attr, desc, sev = CODIGOS_ERROR[codigo]

    entrada = {
        "campo": f"{elem}/{attr}" if attr and attr != "General" else elem,
        "codigo_error_sat": codigo,
        "descripcion": f"{desc}{' — ' + detalle if detalle else ''}",
        "severidad": sev,
    }
    if concepto_idx is not None:
        entrada["concepto_idx"] = concepto_idx
    return entrada


def validar_capa1(cfdi: Dict, lote: Optional[List[Dict]] = None) -> List[Dict]:
    """
    Ejecuta todas las validaciones formales del Anexo 20 sobre un CFDI.

    Args:
        cfdi: Dict parseado por xml_parser.parsear_cfdi()
        lote: Lista completa de CFDIs del lote (para detección de UUIDs duplicados)

    Returns:
        Lista de dicts con los hallazgos de validación.
    """
    errores = []
    comp = cfdi.get("comprobante", {})
    emisor = cfdi.get("emisor", {})
    receptor = cfdi.get("receptor", {})
    conceptos = cfdi.get("conceptos", [])
    imp_glob = cfdi.get("impuestos_globales", {})
    tfd = cfdi.get("tfd", {})

    # ── 1. Fecha ─────────────────────────────────────────────────────────────
    fecha_str = comp.get("fecha", "")
    if not fecha_str or not PATRON_FECHA.match(fecha_str):
        errores.append(_error("CFDI40101", f"Fecha recibida: '{fecha_str}'"))

    # ── 2. TipoDeComprobante ─────────────────────────────────────────────────
    tipo = comp.get("tipo_de_comprobante", "")
    if tipo not in TIPOS_COMPROBANTE_VALIDOS:
        errores.append(_error("CFDI40121", f"Valor recibido: '{tipo}'"))

    # ── 3. FormaPago — reglas condicionales ──────────────────────────────────
    forma_pago = comp.get("forma_pago")
    metodo_pago = comp.get("metodo_pago")

    if tipo in {"T", "N", "P"} and forma_pago:
        errores.append(_error("CFDI40103", f"TipoDeComprobante={tipo}, FormaPago={forma_pago}"))

    if metodo_pago == "PPD" and forma_pago != "99":
        errores.append(_error("CFDI40105", f"MetodoPago=PPD pero FormaPago='{forma_pago}'"))

    # ── 4. MetodoPago ────────────────────────────────────────────────────────
    if tipo in {"T", "P"} and metodo_pago:
        errores.append(_error("CFDI40125", f"TipoDeComprobante={tipo}, MetodoPago={metodo_pago}"))

    if metodo_pago and metodo_pago not in METODOS_PAGO_VALIDOS:
        errores.append(_error("CFDI40124", f"Valor recibido: '{metodo_pago}'"))

    # ── 5. Moneda y TipoCambio ───────────────────────────────────────────────
    moneda = comp.get("moneda", "")
    tipo_cambio = comp.get("tipo_cambio")

    if moneda == "MXN" and tipo_cambio is not None and abs(tipo_cambio - 1.0) > 0.0001:
        errores.append(_error("CFDI40114", f"Moneda=MXN, TipoCambio={tipo_cambio}"))

    if moneda not in {"MXN", "XXX", ""} and tipo_cambio is None:
        errores.append(_error("CFDI40115", f"Moneda={moneda} pero TipoCambio no especificado"))

    if moneda == "XXX" and tipo_cambio is not None:
        errores.append(_error("CFDI40116", "Moneda=XXX no debe tener TipoCambio"))

    # ── 6. Exportacion ───────────────────────────────────────────────────────
    exportacion = comp.get("exportacion", "")
    if exportacion and exportacion not in EXPORTACION_VALIDOS:
        errores.append(_error("CFDI40123", f"Valor recibido: '{exportacion}'"))

    if exportacion == "02":
        # Debería existir complemento de comercio exterior — marcamos alerta
        errores.append(_error("CFDI40122", "Verificar que exista complemento de Comercio Exterior"))

    # ── 7. SubTotal = suma de importes de conceptos ──────────────────────────
    if tipo in {"I", "E", "N"}:
        suma_conceptos = sum(c.get("importe", 0.0) for c in conceptos)
        sub_total = comp.get("sub_total", 0.0)
        if abs(sub_total - suma_conceptos) > TOLERANCIA:
            errores.append(_error(
                "CFDI40108",
                f"SubTotal={sub_total:.2f}, Suma conceptos={suma_conceptos:.2f}, "
                f"Diferencia={abs(sub_total - suma_conceptos):.4f}"
            ))

    if tipo in {"T", "P"} and comp.get("sub_total", 0.0) != 0.0:
        errores.append(_error("CFDI40109", f"SubTotal={comp.get('sub_total')} debe ser 0"))

    # ── 8. Descuento <= SubTotal ──────────────────────────────────────────────
    descuento_global = comp.get("descuento")
    if descuento_global is not None and descuento_global > comp.get("sub_total", 0.0):
        errores.append(_error("CFDI40110", f"Descuento={descuento_global}, SubTotal={comp.get('sub_total')}"))

    # ── 9. TotalImpuestosTrasladados y Retenidos ──────────────────────────────
    total_tras_cfdi = imp_glob.get("total_impuestos_trasladados")
    total_ret_cfdi = imp_glob.get("total_impuestos_retenidos")

    suma_tras_conceptos = sum(
        t.get("importe", 0.0)
        for c in conceptos
        for t in c.get("traslados", [])
    )
    suma_ret_conceptos = sum(
        r.get("importe", 0.0)
        for c in conceptos
        for r in c.get("retenciones", [])
    )

    if total_tras_cfdi is not None and abs(total_tras_cfdi - suma_tras_conceptos) > TOLERANCIA:
        errores.append(_error(
            "CFDI40205",
            f"TotalImpuestosTrasladados={total_tras_cfdi:.2f}, Suma traslados conceptos={suma_tras_conceptos:.2f}"
        ))

    if total_ret_cfdi is not None and abs(total_ret_cfdi - suma_ret_conceptos) > TOLERANCIA:
        errores.append(_error(
            "CFDI40203",
            f"TotalImpuestosRetenidos={total_ret_cfdi:.2f}, Suma retenciones conceptos={suma_ret_conceptos:.2f}"
        ))

    # ── 10. Total = SubTotal - Descuento + Trasladados - Retenidos ────────────
    sub_total = comp.get("sub_total", 0.0)
    desc = comp.get("descuento") or 0.0
    tras = total_tras_cfdi or suma_tras_conceptos
    ret = total_ret_cfdi or suma_ret_conceptos
    total_calculado = sub_total - desc + tras - ret
    total_cfdi = comp.get("total", 0.0)

    if abs(total_cfdi - total_calculado) > TOLERANCIA:
        errores.append(_error(
            "CFDI40119",
            f"Total CFDI={total_cfdi:.2f}, Total calculado={total_calculado:.2f}, "
            f"Diferencia={abs(total_cfdi - total_calculado):.4f}"
        ))

    # ── 11. Validaciones de Conceptos ─────────────────────────────────────────

    for idx, concepto in enumerate(conceptos):
        # ValorUnitario > 0
        if tipo in {"I", "E", "N"} and concepto.get("valor_unitario", 0.0) <= 0:
            errores.append(_error("CFDI40166", f"ValorUnitario={concepto.get('valor_unitario')}", idx))

        # Importe entre los límites de Cantidad × ValorUnitario (Anexo 20)
        importe_cfdi = concepto.get("importe", 0.0)
        lim = _limites(
            concepto.get("cantidad", 0.0), concepto.get("dec_cantidad", 6),
            concepto.get("valor_unitario", 0.0), concepto.get("dec_valor_unitario", 6),
            concepto.get("dec_importe", 2),
        )
        if _fuera_de_limites(importe_cfdi, lim):
            errores.append(_error(
                "CFDI40167",
                f"Importe CFDI={importe_cfdi:.2f}, límites permitidos {lim[0]} a {lim[1]}",
                idx
            ))

        # Descuento <= Importe
        descuento_c = concepto.get("descuento")
        if descuento_c is not None and descuento_c > concepto.get("importe", 0.0):
            errores.append(_error("CFDI40169", f"Descuento={descuento_c}, Importe={concepto.get('importe')}", idx))

        # ObjetoImp válido
        objeto_imp = concepto.get("objeto_imp", "")
        if objeto_imp not in OBJETO_IMP_VALIDOS:
            errores.append(_error("CFDI40170", f"Valor recibido: '{objeto_imp}'", idx))

        # ObjetoImp="02" → debe existir nodo Impuestos
        if objeto_imp == "02" and not concepto.get("tiene_impuestos"):
            errores.append(_error("CFDI40171", f"ObjetoImp=02 sin nodo Impuestos", idx))

        # ObjetoImp="01" o "03" → NO debe existir nodo Impuestos
        if objeto_imp in {"01", "03"} and concepto.get("tiene_impuestos"):
            errores.append(_error("CFDI40172", f"ObjetoImp={objeto_imp} pero existe nodo Impuestos", idx))

        # Validar traslados del concepto
        for t in concepto.get("traslados", []):
            if t.get("base", 0.0) <= 0:
                errores.append(_error("CFDI40174", f"Base={t.get('base')}", idx))

            tipo_factor = t.get("tipo_factor", "")
            if tipo_factor == "Exento" and t.get("tasa_o_cuota") is not None:
                errores.append(_error("CFDI40177", "TipoFactor=Exento no debe tener TasaOCuota", idx))

            if tipo_factor == "Tasa" and t.get("tasa_o_cuota") is None:
                errores.append(_error("CFDI40178", "TipoFactor=Tasa debe tener TasaOCuota", idx))

            # Verificar que la tasa IVA sea válida (0%, 8%, 16%)
            tasa = t.get("tasa_o_cuota", 0.0)
            if t.get("impuesto") == "002" and tipo_factor == "Tasa" and tasa not in TASAS_IVA_VALIDAS:
                errores.append(_error("CFDI40179", f"TasaOCuota IVA={tasa} no es 0, 0.08 o 0.16", idx))

            # Importe del traslado entre los límites de Base × TasaOCuota (Anexo 20)
            if tipo_factor == "Tasa" and tasa is not None:
                lim = _limites(
                    t.get("base", 0.0), t.get("dec_base", 6), tasa, None, t.get("dec_importe", 2)
                )
                if _fuera_de_limites(t.get("importe", 0.0), lim):
                    errores.append(_error(
                        "CFDI40180",
                        f"Importe traslado={t.get('importe'):.2f}, límites permitidos {lim[0]} a {lim[1]}", idx
                    ))

    # CFDI40218: en el resumen del comprobante no puede repetirse impuesto+factor+tasa.
    # Los traslados de cada concepto sí se repiten (uno por concepto) y no cuentan aquí.
    traslados_globales_combinaciones = [
        (t.get("impuesto"), t.get("tipo_factor"), t.get("tasa_o_cuota"))
        for t in imp_glob.get("traslados", [])
    ]
    conteo_combos = Counter(traslados_globales_combinaciones)
    if any(v > 1 for v in conteo_combos.values()):
        errores.append(_error("CFDI40218", "Múltiples traslados con misma combinación impuesto+factor+tasa"))

    # ── 12. RFC Emisor — formato ───────────────────────────────────────────────
    rfc_emisor = (emisor.get("rfc") or "").upper()
    if rfc_emisor and rfc_emisor not in {"XAXX010101000", "XEXX010101000"}:
        if not (PATRON_RFC_PF.match(rfc_emisor) or PATRON_RFC_PM.match(rfc_emisor)):
            errores.append(_error("RFC_FORMATO_INVALIDO_EMISOR", f"RFC='{rfc_emisor}'"))

    # ── 13. RFC Receptor — formato ─────────────────────────────────────────────
    rfc_receptor = (receptor.get("rfc") or "").upper()
    if rfc_receptor and rfc_receptor not in {"XAXX010101000", "XEXX010101000"}:
        if not (PATRON_RFC_PF.match(rfc_receptor) or PATRON_RFC_PM.match(rfc_receptor)):
            errores.append(_error("RFC_FORMATO_INVALIDO_RECEPTOR", f"RFC='{rfc_receptor}'"))

    # RFC genérico XAXX solo si UsoCFDI = S01
    uso_cfdi = receptor.get("uso_cfdi", "")
    if rfc_receptor == "XAXX010101000" and uso_cfdi != "S01":
        errores.append(_error("XAXX_USO_INCORRECTO", f"UsoCFDI='{uso_cfdi}' con XAXX — debe ser S01"))

    # ── 14. UUID y fechas del TimbreFiscalDigital ──────────────────────────────
    uuid = tfd.get("uuid", "")
    if uuid:
        if not PATRON_UUID.match(uuid):
            errores.append(_error("UUID_FORMATO_INVALIDO", f"UUID='{uuid}'"))

    fecha_timbrado_str = tfd.get("fecha_timbrado", "")
    if fecha_str and fecha_timbrado_str:
        try:
            fecha_dt = datetime.fromisoformat(fecha_str)
            fecha_timbrado_dt = datetime.fromisoformat(fecha_timbrado_str)

            if fecha_timbrado_dt < fecha_dt:
                errores.append(_error(
                    "TIMBRADO_ANTICIPADO",
                    f"Fecha={fecha_str}, FechaTimbrado={fecha_timbrado_str}"
                ))

            diff_horas = (fecha_timbrado_dt - fecha_dt).total_seconds() / 3600
            if diff_horas > 72:
                errores.append(_error(
                    "TIMBRADO_TARDIO",
                    f"Diferencia={diff_horas:.1f}h (máximo 72h)"
                ))

            # Horario nocturno (22:00–05:00)
            hora = fecha_timbrado_dt.hour
            if hora >= 22 or hora < 5:
                errores.append(_error(
                    "TIMBRADO_NOCTURNO",
                    f"Timbrado a las {fecha_timbrado_dt.strftime('%H:%M:%S')}"
                ))
        except ValueError:
            pass  # Si las fechas no son parseables, CFDI40101 ya las habrá marcado

    # ── 15. Detección de UUID duplicados en el lote ────────────────────────────
    if lote and uuid:
        apariciones = sum(
            1 for c in lote
            if (c.get("tfd", {}).get("uuid") or "").upper() == uuid.upper()
        )
        if apariciones > 1:
            errores.append(_error("UUID_DUPLICADO", f"UUID={uuid} aparece más de una vez en el lote"))

    return errores


def validar_estatus_sat(estatus: Optional[Dict[str, Any]]) -> List[Dict]:
    """
    Convierte el estatus del CFDI ante el SAT en hallazgos formales.

    Args:
        estatus: Dict de `fuentes_sat.consultar_estatus` para este UUID
            (estado: Vigente | Cancelado | No Encontrado | Error), o None si no
            se consultó.

    Returns:
        Lista de errores (vacía si está Vigente o no se consultó).
    """
    if not estatus:
        return []
    estado = (estatus.get("estado") or "").strip()
    if estado == "Vigente":
        return []
    if estado == "Cancelado":
        detalle = estatus.get("estatus_cancelacion") or ""
        return [_error("SAT_CANCELADO", detalle)]
    if estado == "No Encontrado":
        return [_error("SAT_NO_ENCONTRADO")]
    return [_error("SAT_NO_VERIFICADO", estatus.get("error") or estado)]
