"""
xml_parser.py — Parser de XMLs CFDI 4.0
Extrae todos los campos relevantes del comprobante y retorna un dict estructurado.
Fundamento: Anexo 20 RMF, estándar CFDI versión 4.0
"""

import xml.etree.ElementTree as ET
from typing import Optional, List, Dict, Any
import os
import sys

from constata.config import CFDI_NS, TFD_NS, PAGO_NS


def _tag(ns: str, nombre: str) -> str:
    """Construye un tag con namespace."""
    return f"{{{ns}}}{nombre}"


def _float(valor: Optional[str], default: float = 0.0) -> float:
    """Convierte string a float de forma segura."""
    if valor is None:
        return default
    try:
        return float(valor)
    except (ValueError, TypeError):
        return default


def _decimales(valor: Optional[str]) -> int:
    """Número de decimales con que viene escrito un valor en el XML ("12.340" -> 3)."""
    if not valor or "." not in valor:
        return 0
    return len(valor.split(".", 1)[1])


def parsear_concepto(elem: ET.Element) -> Dict[str, Any]:
    """Parsea un nodo <cfdi:Concepto> y retorna dict estructurado."""
    traslados = []
    retenciones = []

    impuestos_elem = elem.find(_tag(CFDI_NS, "Impuestos"))
    if impuestos_elem is not None:
        trasladosNode = impuestos_elem.find(_tag(CFDI_NS, "Traslados"))
        if trasladosNode is not None:
            for t in trasladosNode.findall(_tag(CFDI_NS, "Traslado")):
                traslados.append({
                    "base": _float(t.get("Base")),
                    "dec_base": _decimales(t.get("Base")),
                    "dec_importe": _decimales(t.get("Importe")),
                    "impuesto": t.get("Impuesto"),
                    "tipo_factor": t.get("TipoFactor"),
                    "tasa_o_cuota": _float(t.get("TasaOCuota")),
                    "importe": _float(t.get("Importe")),
                })
        retencionesNode = impuestos_elem.find(_tag(CFDI_NS, "Retenciones"))
        if retencionesNode is not None:
            for r in retencionesNode.findall(_tag(CFDI_NS, "Retencion")):
                retenciones.append({
                    "base": _float(r.get("Base")),
                    "impuesto": r.get("Impuesto"),
                    "tipo_factor": r.get("TipoFactor"),
                    "tasa_o_cuota": _float(r.get("TasaOCuota")),
                    "importe": _float(r.get("Importe")),
                })

    return {
        "clave_prod_serv": elem.get("ClaveProdServ"),
        "clave_unidad": elem.get("ClaveUnidad"),
        "no_identificacion": elem.get("NoIdentificacion"),
        "descripcion": elem.get("Descripcion"),
        "cantidad": _float(elem.get("Cantidad")),
        "valor_unitario": _float(elem.get("ValorUnitario")),
        "importe": _float(elem.get("Importe")),
        "dec_cantidad": _decimales(elem.get("Cantidad")),
        "dec_valor_unitario": _decimales(elem.get("ValorUnitario")),
        "dec_importe": _decimales(elem.get("Importe")),
        "descuento": _float(elem.get("Descuento")) if elem.get("Descuento") else None,
        "objeto_imp": elem.get("ObjetoImp"),
        "tiene_impuestos": impuestos_elem is not None,
        "traslados": traslados,
        "retenciones": retenciones,
    }


def parsear_cfdi(ruta_xml: str) -> Dict[str, Any]:
    """
    Parsea un XML CFDI 4.0 y retorna dict con todos los campos relevantes.

    Args:
        ruta_xml: Ruta al archivo XML del CFDI.

    Returns:
        Dict con estructura: comprobante, emisor, receptor, conceptos,
        impuestos_globales, tfd, cfdi_relacionados, _meta

    Raises:
        ValueError: Si el archivo no es un CFDI 4.0 válido.
        FileNotFoundError: Si el archivo no existe.
    """
    if not os.path.exists(ruta_xml):
        raise FileNotFoundError(f"Archivo no encontrado: {ruta_xml}")

    try:
        tree = ET.parse(ruta_xml)
        root = tree.getroot()
    except ET.ParseError as e:
        raise ValueError(f"XML malformado en {ruta_xml}: {e}")

    # Verificar que es un CFDI
    if not (root.tag == _tag(CFDI_NS, "Comprobante") or "Comprobante" in root.tag):
        raise ValueError(f"El archivo no parece ser un CFDI válido: {ruta_xml}")

    # ── Emisor ──────────────────────────────────────────────────────────────
    emisor_elem = root.find(_tag(CFDI_NS, "Emisor"))
    emisor = {}
    if emisor_elem is not None:
        emisor = {
            "rfc": emisor_elem.get("Rfc"),
            "nombre": emisor_elem.get("Nombre"),
            "regimen_fiscal": emisor_elem.get("RegimenFiscal"),
            "fac_atr_adquirente": emisor_elem.get("FacAtrAdquirente"),
        }

    # ── Receptor ────────────────────────────────────────────────────────────
    receptor_elem = root.find(_tag(CFDI_NS, "Receptor"))
    receptor = {}
    if receptor_elem is not None:
        receptor = {
            "rfc": receptor_elem.get("Rfc"),
            "nombre": receptor_elem.get("Nombre"),
            "domicilio_fiscal_receptor": receptor_elem.get("DomicilioFiscalReceptor"),
            "residencia_fiscal": receptor_elem.get("ResidenciaFiscal"),
            "num_reg_id_trib": receptor_elem.get("NumRegIdTrib"),
            "regimen_fiscal_receptor": receptor_elem.get("RegimenFiscalReceptor"),
            "uso_cfdi": receptor_elem.get("UsoCFDI"),
        }

    # ── Conceptos ───────────────────────────────────────────────────────────
    conceptos = []
    conceptos_elem = root.find(_tag(CFDI_NS, "Conceptos"))
    if conceptos_elem is not None:
        for c in conceptos_elem.findall(_tag(CFDI_NS, "Concepto")):
            conceptos.append(parsear_concepto(c))

    # ── Impuestos globales ───────────────────────────────────────────────────
    impuestos_globales = {
        "total_impuestos_retenidos": None,
        "total_impuestos_trasladados": None,
        "retenciones": [],
        "traslados": [],
    }
    imp_elem = root.find(_tag(CFDI_NS, "Impuestos"))
    if imp_elem is not None:
        total_ret = imp_elem.get("TotalImpuestosRetenidos")
        total_tras = imp_elem.get("TotalImpuestosTrasladados")
        impuestos_globales["total_impuestos_retenidos"] = _float(total_ret) if total_ret else None
        impuestos_globales["total_impuestos_trasladados"] = _float(total_tras) if total_tras else None

        ret_node = imp_elem.find(_tag(CFDI_NS, "Retenciones"))
        if ret_node is not None:
            for r in ret_node.findall(_tag(CFDI_NS, "Retencion")):
                impuestos_globales["retenciones"].append({
                    "impuesto": r.get("Impuesto"),
                    "importe": _float(r.get("Importe")),
                })

        tras_node = imp_elem.find(_tag(CFDI_NS, "Traslados"))
        if tras_node is not None:
            for t in tras_node.findall(_tag(CFDI_NS, "Traslado")):
                impuestos_globales["traslados"].append({
                    "impuesto": t.get("Impuesto"),
                    "tipo_factor": t.get("TipoFactor"),
                    "tasa_o_cuota": _float(t.get("TasaOCuota")),
                    "importe": _float(t.get("Importe")),
                })

    # ── TimbreFiscalDigital ──────────────────────────────────────────────────
    tfd = {}
    complemento = root.find(_tag(CFDI_NS, "Complemento"))
    if complemento is not None:
        tfd_elem = complemento.find(_tag(TFD_NS, "TimbreFiscalDigital"))
        if tfd_elem is not None:
            tfd = {
                "uuid": tfd_elem.get("UUID") or tfd_elem.get("NoCertificadoSAT", ""),
                "fecha_timbrado": tfd_elem.get("FechaTimbrado"),
                "rfc_prov_cert_sat": tfd_elem.get("RfcProvCertSAT"),
                "no_certificado_sat": tfd_elem.get("NoCertificadoSAT"),
                "sello_cfd": tfd_elem.get("SelloCFD"),
                "sello_sat": tfd_elem.get("SelloSAT"),
                "version": tfd_elem.get("Version"),
            }
            # El UUID puede estar en el atributo UUID
            if tfd_elem.get("UUID"):
                tfd["uuid"] = tfd_elem.get("UUID")

    # ── Complemento de pagos 2.0 (CFDI tipo P) ───────────────────────────────
    pagos = []
    if complemento is not None:
        pagos_elem = complemento.find(_tag(PAGO_NS, "Pagos"))
        if pagos_elem is not None:
            for p in pagos_elem.findall(_tag(PAGO_NS, "Pago")):
                pagos.append({
                    "fecha_pago": p.get("FechaPago"),
                    "forma_pago": p.get("FormaDePagoP"),
                    "moneda": p.get("MonedaP"),
                    "monto": _float(p.get("Monto")),
                    "documentos": [
                        {
                            "id_documento": d.get("IdDocumento"),
                            "num_parcialidad": d.get("NumParcialidad"),
                            "imp_pagado": _float(d.get("ImpPagado")),
                            "imp_saldo_insoluto": _float(d.get("ImpSaldoInsoluto")),
                        }
                        for d in p.findall(_tag(PAGO_NS, "DoctoRelacionado"))
                    ],
                })

    # ── CFDIs Relacionados ───────────────────────────────────────────────────
    cfdi_relacionados = []
    for rel_group in root.findall(_tag(CFDI_NS, "CfdiRelacionados")):
        tipo_relacion = rel_group.get("TipoRelacion")
        for rel in rel_group.findall(_tag(CFDI_NS, "CfdiRelacionado")):
            cfdi_relacionados.append({
                "tipo_relacion": tipo_relacion,
                "uuid": rel.get("UUID"),
            })

    # ── Información Global (CFDI global al público en general) ──────────────
    info_global = {}
    info_global_elem = root.find(_tag(CFDI_NS, "InformacionGlobal"))
    if info_global_elem is not None:
        info_global = {
            "periodicidad": info_global_elem.get("Periodicidad"),
            "meses": info_global_elem.get("Meses"),
            "año": info_global_elem.get("Año"),
        }

    # ── Resultado final ──────────────────────────────────────────────────────
    return {
        "comprobante": {
            "version": root.get("Version"),
            "serie": root.get("Serie"),
            "folio": root.get("Folio"),
            "fecha": root.get("Fecha"),
            "forma_pago": root.get("FormaPago"),
            "no_certificado": root.get("NoCertificado"),
            "condiciones_de_pago": root.get("CondicionesDePago"),
            "sub_total": _float(root.get("SubTotal")),
            "descuento": _float(root.get("Descuento")) if root.get("Descuento") else None,
            "moneda": root.get("Moneda"),
            "tipo_cambio": _float(root.get("TipoCambio")) if root.get("TipoCambio") else None,
            "total": _float(root.get("Total")),
            "tipo_de_comprobante": root.get("TipoDeComprobante"),
            "exportacion": root.get("Exportacion"),
            "metodo_pago": root.get("MetodoPago"),
            "lugar_expedicion": root.get("LugarExpedicion"),
            "confirmacion": root.get("Confirmacion"),
        },
        "emisor": emisor,
        "receptor": receptor,
        "conceptos": conceptos,
        "impuestos_globales": impuestos_globales,
        "tfd": tfd,
        "cfdi_relacionados": cfdi_relacionados,
        "pagos": pagos,
        "info_global": info_global,
        "_meta": {
            "ruta_archivo": ruta_xml,
            "nombre_archivo": os.path.basename(ruta_xml),
        },
    }


def parsear_lote(directorio: str, rfc_receptor: Optional[str] = None) -> List[Dict]:
    """
    Parsea todos los XMLs en un directorio.

    Args:
        directorio: Ruta al directorio con archivos XML.
        rfc_receptor: Si se especifica, filtra solo CFDIs con este RFC receptor.

    Returns:
        Lista de dicts, uno por cada CFDI parseado exitosamente.
        Los errores se registran en el campo '_meta.error'.
    """
    resultados = []
    if not os.path.isdir(directorio):
        raise NotADirectoryError(f"No es un directorio válido: {directorio}")

    archivos = [f for f in os.listdir(directorio) if f.lower().endswith(".xml")]
    if not archivos:
        print(f"⚠️  No se encontraron archivos XML en: {directorio}")
        return resultados

    for archivo in sorted(archivos):
        ruta = os.path.join(directorio, archivo)
        try:
            cfdi = parsear_cfdi(ruta)
            # Filtrar por RFC receptor si se especificó
            if rfc_receptor:
                rfc_en_cfdi = cfdi.get("receptor", {}).get("rfc", "")
                if rfc_en_cfdi and rfc_en_cfdi.upper() != rfc_receptor.upper():
                    continue
            resultados.append(cfdi)
        except Exception as e:
            resultados.append({
                "_meta": {
                    "ruta_archivo": ruta,
                    "nombre_archivo": archivo,
                    "error": str(e),
                    "parse_exitoso": False,
                }
            })

    return resultados
