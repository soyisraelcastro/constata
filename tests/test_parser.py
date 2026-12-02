"""Parser: CFDI de ingreso de ejemplo y complemento de pagos 2.0."""
from pathlib import Path

from constata.ingestion.xml_parser import parsear_cfdi

AQUI = Path(__file__).parent

PAGO_XML = """<?xml version="1.0" encoding="UTF-8"?>
<cfdi:Comprobante xmlns:cfdi="http://www.sat.gob.mx/cfd/4" xmlns:pago20="http://www.sat.gob.mx/Pagos20"
  xmlns:tfd="http://www.sat.gob.mx/TimbreFiscalDigital" Version="4.0" Fecha="2025-07-01T10:00:00"
  SubTotal="0" Moneda="XXX" Total="0" TipoDeComprobante="P" Exportacion="01" LugarExpedicion="06600">
  <cfdi:Emisor Rfc="AAA010101AAA" Nombre="EMPRESA EJEMPLO" RegimenFiscal="601"/>
  <cfdi:Receptor Rfc="LOMA850315XY2" Nombre="ANTONIO LOPEZ MARTINEZ" DomicilioFiscalReceptor="06000"
    RegimenFiscalReceptor="612" UsoCFDI="CP01"/>
  <cfdi:Conceptos><cfdi:Concepto ClaveProdServ="84111506" Cantidad="1" ClaveUnidad="ACT" Descripcion="Pago"
    ValorUnitario="0" Importe="0" ObjetoImp="01"/></cfdi:Conceptos>
  <cfdi:Complemento>
    <pago20:Pagos Version="2.0">
      <pago20:Totales MontoTotalPagos="11600.00"/>
      <pago20:Pago FechaPago="2025-06-30T12:00:00" FormaDePagoP="03" MonedaP="MXN" Monto="11600.00">
        <pago20:DoctoRelacionado IdDocumento="550E8400-E29B-41D4-A716-446655440000" MonedaDR="MXN"
          NumParcialidad="1" ImpSaldoAnt="11600.00" ImpPagado="11600.00" ImpSaldoInsoluto="0.00" ObjetoImpDR="01"/>
      </pago20:Pago>
    </pago20:Pagos>
    <tfd:TimbreFiscalDigital Version="1.1" UUID="aaaa0000-0000-0000-0000-000000000001"
      FechaTimbrado="2025-07-01T10:01:00" RfcProvCertSAT="SAT970701NN3"/>
  </cfdi:Complemento>
</cfdi:Comprobante>
"""


def test_parsea_el_ejemplo_de_ingreso():
    c = parsear_cfdi(str(AQUI / "cfdi_valido_ejemplo.xml"))
    assert c["comprobante"]["tipo_de_comprobante"] == "I"
    assert c["tfd"]["uuid"]
    assert c["pagos"] == []


def test_parsea_complemento_de_pagos(tmp_path):
    ruta = tmp_path / "pago.xml"
    ruta.write_text(PAGO_XML, encoding="utf-8")
    c = parsear_cfdi(str(ruta))
    assert len(c["pagos"]) == 1
    pago = c["pagos"][0]
    assert pago["forma_pago"] == "03" and pago["monto"] == 11600.0
    doc = pago["documentos"][0]
    assert doc["id_documento"] == "550E8400-E29B-41D4-A716-446655440000"
    assert doc["imp_pagado"] == 11600.0 and doc["imp_saldo_insoluto"] == 0.0
