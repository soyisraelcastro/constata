"""Flujo completo de analizar_cfdi con fuentes del SAT simuladas."""
from constata.cli import analizar_cfdi
from constata.fuentes_sat import ConsultaEstatus, ConsultaListas


def test_sin_fuentes_todo_queda_no_verificado(cfdi):
    r = analizar_cfdi(cfdi(), [cfdi()], "completo")
    assert r["listas_sat"] == "no verificado"
    assert r["estatus_sat"] == "no verificado"
    assert r["emisor_en_lista_69b"] is False


def test_emisor_en_69b_y_cfdi_cancelado(cfdi):
    c = cfdi()
    uuid = c["tfd"]["uuid"].upper()
    listas = ConsultaListas(por_rfc={"AAA010101AAA": {
        "en_lista_69b": True, "situacion_69b": "Definitivo", "fecha_publicacion_69b": "2026-01-10",
        "en_lista_69": False, "supuestos_69": []}})
    estatus = ConsultaEstatus(por_uuid={uuid: {"estado": "Cancelado"}})
    r = analizar_cfdi(c, [c], "completo", listas, estatus)
    assert r["emisor_en_lista_69b"] is True
    assert r["semaforo"] == "NEGRO"
    assert r["estatus_sat"] == "Cancelado"
    assert "SAT_CANCELADO" in [e["codigo_error_sat"] for e in r["errores_formales"]]
    assert r["requiere_revision_manual"] is True


def test_cancelado_pide_revision_aunque_el_score_sea_bajo(cfdi):
    c = cfdi()
    estatus = ConsultaEstatus(por_uuid={c["tfd"]["uuid"].upper(): {"estado": "Cancelado"}})
    r = analizar_cfdi(c, [c], "rapido", estatus=estatus)
    assert r["score"] == 0 and r["requiere_revision_manual"] is True


def test_falla_del_estatus_se_reporta_sin_romper(cfdi):
    c = cfdi()
    r = analizar_cfdi(c, [c], "rapido", estatus=ConsultaEstatus(error="sin red"))
    assert "SAT_NO_VERIFICADO" in [e["codigo_error_sat"] for e in r["errores_formales"]]
    assert r["requiere_revision_manual"] is False


def test_genera_reporte_pdf(tmp_path, cfdi):
    from constata.cli import analizar_cfdi
    from constata.output.pdf_report import generar_pdf
    from constata.scoring.semaforo import resumen_lote

    lote = [cfdi(), cfdi(comprobante={"forma_pago": "01", "total": 9000.0},
                     tfd={"uuid": "aaaa0000-0000-0000-0000-00000000000a"})]
    resultados = [analizar_cfdi(c, lote, "completo") for c in lote]
    ruta = generar_pdf(resultados, resumen_lote(resultados), str(tmp_path / "reporte.pdf"))
    contenido = (tmp_path / "reporte.pdf").read_bytes()
    assert ruta.endswith("reporte.pdf")
    assert contenido.startswith(b"%PDF") and len(contenido) > 2000
