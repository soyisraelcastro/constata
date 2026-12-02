"""
Falsos positivos encontrados al correr Constata sobre un lote real de compras
(gasolinera, mayo 2026). Los montos y decimales imitan esos XML; RFC y nombres son ficticios.
"""
from constata.ingestion.xml_parser import parsear_cfdi
from constata.validaciones.capa1_formal import validar_capa1
from constata.validaciones.capa2_materialidad import validar_materialidad

TRASLADO_GLOBAL = '<cfdi:Traslado Base="696090.25" Impuesto="002" TipoFactor="Tasa" TasaOCuota="0.160000" Importe="111346.44"/>'

XML = """<?xml version="1.0" encoding="UTF-8"?>
<cfdi:Comprobante xmlns:cfdi="http://www.sat.gob.mx/cfd/4" xmlns:tfd="http://www.sat.gob.mx/TimbreFiscalDigital"
  Version="4.0" Fecha="2026-05-06T12:00:00" FormaPago="03" SubTotal="696090.25" Moneda="MXN" Total="807436.69"
  TipoDeComprobante="I" Exportacion="01" MetodoPago="PUE" LugarExpedicion="40660">
  <cfdi:Emisor Rfc="AAA010101AAA" Nombre="DISTRIBUIDORA EJEMPLO" RegimenFiscal="601"/>
  <cfdi:Receptor Rfc="BBB010101BBB" Nombre="GASOLINERA EJEMPLO" DomicilioFiscalReceptor="40660"
    RegimenFiscalReceptor="601" UsoCFDI="G01"/>
  <cfdi:Conceptos>
    <cfdi:Concepto ClaveProdServ="15101505" Cantidad="31850.00" ClaveUnidad="LTR" Descripcion="PEMEX DIESEL"
      ValorUnitario="21.83632" Importe="695486.80" ObjetoImp="02">
      <cfdi:Impuestos><cfdi:Traslados><cfdi:Traslado Base="695486.80" Impuesto="002" TipoFactor="Tasa"
        TasaOCuota="0.160000" Importe="111277.89"/></cfdi:Traslados></cfdi:Impuestos>
    </cfdi:Concepto>
    <cfdi:Concepto ClaveProdServ="81112300" Cantidad="2.00" ClaveUnidad="E48" Descripcion="Mantenimiento de equipo de cómputo"
      ValorUnitario="215.517241" Importe="431.034482" ObjetoImp="02">
      <cfdi:Impuestos><cfdi:Traslados><cfdi:Traslado Base="431.034482" Impuesto="002" TipoFactor="Tasa"
        TasaOCuota="0.160000" Importe="68.965517"/></cfdi:Traslados></cfdi:Impuestos>
    </cfdi:Concepto>
    <cfdi:Concepto ClaveProdServ="81112300" Cantidad="1.00" ClaveUnidad="E48" Descripcion="Mantenimiento de impresora"
      ValorUnitario="172.42" Importe="172.420000" ObjetoImp="02">
      <cfdi:Impuestos><cfdi:Traslados><cfdi:Traslado Base="172.420000" Impuesto="002" TipoFactor="Tasa"
        TasaOCuota="0.160000" Importe="27.587200"/></cfdi:Traslados></cfdi:Impuestos>
    </cfdi:Concepto>
  </cfdi:Conceptos>
  <cfdi:Impuestos TotalImpuestosTrasladados="111346.44"><cfdi:Traslados>TRASLADOS_GLOBALES</cfdi:Traslados></cfdi:Impuestos>
  <cfdi:Complemento>
    <tfd:TimbreFiscalDigital Version="1.1" UUID="bbbb0000-0000-0000-0000-000000000002"
      FechaTimbrado="2026-05-06T12:01:00" RfcProvCertSAT="SAT970701NN3"/>
  </cfdi:Complemento>
</cfdi:Comprobante>
"""


def _codigos(tmp_path, xml):
    ruta = tmp_path / "cfdi.xml"
    ruta.write_text(xml, encoding="utf-8")
    return [e["codigo_error_sat"] for e in validar_capa1(parsear_cfdi(str(ruta)))]


def _xml(traslados_globales=TRASLADO_GLOBAL, **reemplazos):
    xml = XML.replace("TRASLADOS_GLOBALES", traslados_globales)
    for viejo, nuevo in reemplazos.values():
        xml = xml.replace(viejo, nuevo)
    return xml


# ── CFDI40218: traslados repetidos solo cuentan en el resumen del comprobante ──

def test_traslados_iguales_en_varios_conceptos_no_son_40218(tmp_path):
    assert "CFDI40218" not in _codigos(tmp_path, _xml())


def test_traslado_repetido_en_el_resumen_si_es_40218(tmp_path):
    assert "CFDI40218" in _codigos(tmp_path, _xml(TRASLADO_GLOBAL * 2))


# ── CFDI40167 y CFDI40180: límites del Anexo 20, no igualdad al centavo ──

def test_importe_dentro_de_limites_no_es_40167(tmp_path):
    # 31850.00 × 21.83632 = 695,486.7920; el emisor redondeó a .80, dentro de los límites
    assert "CFDI40167" not in _codigos(tmp_path, _xml())


def test_importe_fuera_de_limites_si_es_40167(tmp_path):
    xml = _xml(c=('Importe="695486.80" ObjetoImp', 'Importe="695487.80" ObjetoImp'))
    assert "CFDI40167" in _codigos(tmp_path, xml)


def test_traslado_con_seis_decimales_correcto_no_es_40180(tmp_path):
    assert "CFDI40180" not in _codigos(tmp_path, _xml())


def test_traslado_con_un_centavo_de_diferencia_si_es_40180(tmp_path):
    # Caso real: 172.42 × 0.16 = 27.5872, pero el XML decía 27.5772
    xml = _xml(t=('Importe="27.587200"', 'Importe="27.577200"'))
    assert "CFDI40180" in _codigos(tmp_path, xml)


def test_parser_guarda_decimales_declarados(tmp_path):
    ruta = tmp_path / "cfdi.xml"
    ruta.write_text(_xml(), encoding="utf-8")
    c = parsear_cfdi(str(ruta))["conceptos"][0]
    assert (c["dec_cantidad"], c["dec_valor_unitario"], c["dec_importe"]) == (2, 5, 2)
    assert c["traslados"][0]["dec_base"] == 2


# ── Capa 2: CFDI de pago y PPD con forma de pago 99 ──

def test_cfdi_de_pago_no_se_revisa_como_compra(cfdi):
    pago = cfdi(
        comprobante={"tipo_de_comprobante": "P", "forma_pago": None, "metodo_pago": None, "total": 0.0},
        conceptos=[{"clave_prod_serv": "84111506", "descripcion": "Pago", "importe": 0.0}],
    )
    assert validar_materialidad(pago) == []


def test_ppd_con_forma_de_pago_99_es_correcto(cfdi):
    assert validar_materialidad(cfdi(comprobante={"forma_pago": "99", "metodo_pago": "PPD"})) == []


def test_pue_con_forma_de_pago_99_si_alerta(cfdi):
    h = validar_materialidad(cfdi(comprobante={"forma_pago": "99", "metodo_pago": "PUE"}))
    assert [x["criterio"] for x in h] == ["Forma de Pago No Definida"]
