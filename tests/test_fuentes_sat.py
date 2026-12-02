"""Puente con sat-dm: sin red, con dobles de prueba."""
import builtins
import sys
import types

import pytest

from constata import fuentes_sat


@pytest.fixture
def sin_sat_dm(monkeypatch):
    real_import = builtins.__import__

    def falso(name, *args, **kwargs):
        if name == "sat_descarga" or name.startswith("sat_descarga."):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", falso)


def test_sin_sat_dm_las_listas_quedan_no_verificadas(sin_sat_dm):
    r = fuentes_sat.consultar_listas(["AAA010101AAA"])
    assert not r.verificado and "sat-dm" in r.error and r.por_rfc == {}


def test_sin_sat_dm_el_estatus_queda_no_verificado(sin_sat_dm):
    r = fuentes_sat.consultar_estatus([{"tfd": {"uuid": "x"}}])
    assert not r.verificado


def test_listas_presunto_cuenta_como_69b_y_desvirtuado_no(monkeypatch):
    from sat_descarga.utils import listas_negras as ln

    def falso(rfcs, actualizar=True):
        return ([
            ln.MatchListaNegra("AAA010101AAA", True, "Presunto", "2026-01-10", False),
            ln.MatchListaNegra("BBB010101BBB", True, "Desvirtuado", "2025-03-01", True, ["No localizados"]),
        ], ln.ListasMetadata("2026-11-30", "2026-11-30"))

    monkeypatch.setattr(ln, "consultar_rfcs", falso)
    r = fuentes_sat.consultar_listas(["AAA010101AAA", "BBB010101BBB"])
    assert r.verificado and r.fecha_69b == "2026-11-30"
    assert r.por_rfc["AAA010101AAA"]["en_lista_69b"] is True
    assert r.por_rfc["BBB010101BBB"]["en_lista_69b"] is False
    assert r.por_rfc["BBB010101BBB"]["situacion_69b"] == "Desvirtuado"
    assert r.por_rfc["BBB010101BBB"]["supuestos_69"] == ["No localizados"]


def test_falla_de_red_en_listas_no_rompe(monkeypatch):
    from sat_descarga.utils import listas_negras as ln

    def falla(*a, **k):
        raise RuntimeError("sin red")

    monkeypatch.setattr(ln, "consultar_rfcs", falla)
    r = fuentes_sat.consultar_listas(["AAA010101AAA"])
    assert not r.verificado and "sin red" in r.error


def test_estatus_por_uuid_en_mayusculas(monkeypatch, cfdi):
    from sat_descarga.utils import validacion as v
    enviados = []

    def falso(consultas, concurrency=10):
        enviados.extend(consultas)
        return [v.EstadoCFDI(uuid=c["uuid"], estado="Cancelado") for c in consultas]

    monkeypatch.setattr(v, "validar_masivo", falso)
    r = fuentes_sat.consultar_estatus([cfdi()])
    uuid = cfdi()["tfd"]["uuid"].upper()
    assert r.por_uuid[uuid]["estado"] == "Cancelado"
    assert enviados[0]["total"] == 11600.0 and enviados[0]["emisor_rfc"] == "AAA010101AAA"
