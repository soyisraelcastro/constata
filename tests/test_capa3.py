"""Capa 3: factores del score que no dependen de criterio (listas, pagos, lote)."""
from constata.validaciones.capa3_algoritmico import calcular_score


def _factores(res):
    return {f["factor"] for f in res["factores_detectados"]}


def _pago_de(uuid):
    return {"tfd": {"uuid": "aaaa0000-0000-0000-0000-000000000001"},
            "comprobante": {"tipo_de_comprobante": "P", "total": 0.0},
            "emisor": {"rfc": "AAA010101AAA"}, "receptor": {"rfc": "LOMA850315XY2"},
            "pagos": [{"documentos": [{"id_documento": uuid}]}]}


def test_69b_suma_y_reporta_la_situacion(cfdi):
    res = calcular_score(cfdi(), {"en_lista_69b": True, "situacion_69b": "Definitivo"})
    f = next(x for x in res["factores_detectados"] if x["factor"] == "lista_69b")
    assert "Definitivo" in f["descripcion"]
    assert res["requiere_revision_manual"]


def test_69_reporta_los_supuestos(cfdi):
    res = calcular_score(cfdi(), {"en_lista_69": True, "supuestos_69": ["No localizados"]})
    f = next(x for x in res["factores_detectados"] if x["factor"] == "lista_69")
    assert "No localizados" in f["descripcion"]


def test_listas_no_verificadas_no_suman(cfdi):
    res = calcular_score(cfdi(), {"en_lista_69b": None, "en_lista_69": None})
    assert not {"lista_69b", "lista_69"} & _factores(res)


def test_ppd_sin_pago_en_el_lote(cfdi):
    c = cfdi(comprobante={"metodo_pago": "PPD", "forma_pago": "99"})
    assert "ppd_sin_complemento" in _factores(calcular_score(c, {}, [c]))


def test_ppd_con_complemento_en_el_lote(cfdi):
    c = cfdi(comprobante={"metodo_pago": "PPD", "forma_pago": "99"})
    pago = _pago_de(c["tfd"]["uuid"].upper())
    assert "ppd_sin_complemento" not in _factores(calcular_score(c, {}, [c, pago]))


def test_efectivo_no_bancarizado(cfdi):
    c = cfdi(comprobante={"forma_pago": "01", "total": 3000.0})
    assert "efectivo_no_bancarizado" in _factores(calcular_score(c, {}))


def test_lote_de_un_solo_receptor_no_marca_dependencia_ni_concentracion(cfdi):
    a = cfdi()
    b = cfdi(emisor={"rfc": "BBB010101BBB"}, tfd={"uuid": "650e8400-e29b-41d4-a716-446655440000"},
             comprobante={"total": 100.0})
    factores = _factores(calcular_score(a, {}, [a, b]))
    assert "emisor_dependencia" not in factores


def test_un_solo_proveedor_no_es_concentracion(cfdi):
    a = cfdi()
    assert "concentracion_lote" not in _factores(calcular_score(a, {}, [a]))


def test_dependencia_con_varios_receptores(cfdi):
    a = cfdi()
    otro = cfdi(emisor={"rfc": "BBB010101BBB"}, receptor={"rfc": "CCC010101CCC"},
                tfd={"uuid": "650e8400-e29b-41d4-a716-446655440000"})
    assert "emisor_dependencia" in _factores(calcular_score(a, {}, [a, otro]))
