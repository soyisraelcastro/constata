"""Estatus del CFDI ante el SAT y UUID duplicados (capa 1)."""
from constata.validaciones.capa1_formal import validar_capa1, validar_estatus_sat


def _codigos(errores):
    return [e["codigo_error_sat"] for e in errores]


def test_vigente_no_genera_hallazgos():
    assert validar_estatus_sat({"estado": "Vigente"}) == []


def test_sin_consulta_no_genera_hallazgos():
    assert validar_estatus_sat(None) == []


def test_cancelado_es_critico():
    errores = validar_estatus_sat({"estado": "Cancelado", "estatus_cancelacion": "Cancelado sin aceptación"})
    assert _codigos(errores) == ["SAT_CANCELADO"]
    assert errores[0]["severidad"] == "CRITICO"
    assert "Cancelado sin aceptación" in errores[0]["descripcion"]


def test_no_encontrado():
    assert _codigos(validar_estatus_sat({"estado": "No Encontrado"})) == ["SAT_NO_ENCONTRADO"]


def test_error_de_consulta_queda_como_no_verificado():
    errores = validar_estatus_sat({"estado": "Error", "error": "timeout"})
    assert _codigos(errores) == ["SAT_NO_VERIFICADO"]
    assert errores[0]["severidad"] == "ALERTA"


def test_uuid_duplicado_en_el_lote(cfdi):
    a = cfdi()
    b = cfdi(_meta={"nombre_archivo": "copia.xml"})
    assert "UUID_DUPLICADO" in _codigos(validar_capa1(a, [a, b]))


def test_uuid_duplicado_ignora_mayusculas(cfdi):
    a = cfdi()
    b = cfdi(tfd={"uuid": a["tfd"]["uuid"].upper()})
    assert "UUID_DUPLICADO" in _codigos(validar_capa1(a, [a, b]))


def test_uuid_unico_no_es_duplicado(cfdi):
    a = cfdi()
    b = cfdi(tfd={"uuid": "650e8400-e29b-41d4-a716-446655440000"})
    assert "UUID_DUPLICADO" not in _codigos(validar_capa1(a, [a, b]))
