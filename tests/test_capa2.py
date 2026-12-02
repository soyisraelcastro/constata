"""Capa 2: lógica de negocio y materialidad."""
from constata.validaciones.capa2_materialidad import validar_materialidad


def _criterios(hallazgos):
    return [h["criterio"] for h in hallazgos]


def _concepto(**cambios):
    base = {"clave_prod_serv": "84111600", "descripcion": "Servicios de auditoría fiscal",
            "importe": 10000.0, "cantidad": 1.0, "valor_unitario": 10000.0}
    base.update(cambios)
    return base


def test_cfdi_limpio_sin_hallazgos(cfdi):
    assert validar_materialidad(cfdi()) == []


def test_efectivo_mayor_a_2000_cita_lisr_27_iii(cfdi):
    h = validar_materialidad(cfdi(comprobante={"forma_pago": "01", "total": 2500.0}))
    assert _criterios(h) == ["Pago en Efectivo — No Deducible"]
    assert "LISR art. 27, fracción III" in h[0]["descripcion"]
    assert "CFF" not in h[0]["descripcion"]


def test_efectivo_hasta_2000_no_alerta(cfdi):
    assert validar_materialidad(cfdi(comprobante={"forma_pago": "01", "total": 2000.0})) == []


def test_combustible_en_efectivo_alerta_aunque_sea_menor_a_2000(cfdi):
    c = cfdi(comprobante={"forma_pago": "01", "total": 800.0},
             conceptos=[_concepto(clave_prod_serv="15101514", descripcion="Gasolina magna", importe=689.66)])
    h = validar_materialidad(c)
    assert _criterios(h) == ["Pago en Efectivo — No Deducible"]
    assert "combustible" in h[0]["descripcion"]


def test_transferencia_no_alerta(cfdi):
    assert validar_materialidad(cfdi(comprobante={"forma_pago": "03", "total": 900000.0})) == []


def test_forma_pago_99_con_pue(cfdi):
    h = validar_materialidad(cfdi(comprobante={"forma_pago": "99", "metodo_pago": "PUE"}))
    assert "Forma de Pago No Definida" in _criterios(h)


def test_descripcion_generica_en_monto_alto_es_riesgo_alto(cfdi):
    c = cfdi(conceptos=[_concepto(descripcion="Servicios", importe=150000.0)])
    h = [x for x in validar_materialidad(c) if "Descripción" in x["criterio"]]
    assert h and h[0]["riesgo"] == "ALTO"


def test_descripcion_generica_en_monto_bajo_es_riesgo_medio(cfdi):
    c = cfdi(conceptos=[_concepto(descripcion="Honorarios", importe=5000.0)])
    h = [x for x in validar_materialidad(c) if "Descripción" in x["criterio"]]
    assert h and h[0]["riesgo"] == "MEDIO"


def test_servicio_intensivo_en_personal(cfdi):
    c = cfdi(conceptos=[_concepto(clave_prod_serv="76111500", descripcion="Limpieza de oficinas corporativas")])
    assert "Servicio Intensivo en Personal — Verificar Nómina Emisor" in _criterios(validar_materialidad(c))


def test_emisor_con_giros_dispersos(cfdi):
    lote = [cfdi(conceptos=[_concepto(clave_prod_serv=clave)]) for clave in
            ("10101500", "43211500", "72101500")]
    criterios = _criterios(validar_materialidad(lote[0], lote))
    assert "Incongruencia Insumo-Producto — Múltiples Divisiones" in criterios
