"""Capa 4: detección de servicios especializados (REPSE)."""
import pytest

from constata.validaciones.capa4_repse import es_clave_repse, validar_repse


def _cfdi(cfdi, clave, descripcion, importe=5000.0):
    return cfdi(conceptos=[{"clave_prod_serv": clave, "descripcion": descripcion, "importe": importe,
                            "cantidad": 1.0, "valor_unitario": importe}])


@pytest.mark.parametrize("descripcion", [
    "MANTENIMIENTO IMPRESORA BROTHER",
    "Computadora personal Lenovo",
    "Artículos de limpieza para oficina",
    "Botas de seguridad dieléctricas",
    "Materiales para construcción: cemento y varilla",
    "Reparación de llanta",
])
def test_no_son_servicio_especializado(cfdi, descripcion):
    assert validar_repse(_cfdi(cfdi, "01010101", descripcion))["es_servicio_especializado"] is False


@pytest.mark.parametrize("descripcion", [
    "Servicio de limpieza de oficinas mayo 2026",
    "Servicio de vigilancia con 2 guardias",
    "Suministro de personal operativo",
    "Mano de obra para remodelación",
    "Servicio de jardinería",
])
def test_si_son_servicio_especializado(cfdi, descripcion):
    assert validar_repse(_cfdi(cfdi, "01010101", descripcion))["es_servicio_especializado"] is True


def test_familia_72_del_catalogo(cfdi):
    # Caso real: desmontaje de tubería en una estación de servicio (clave 72153303)
    r = validar_repse(_cfdi(cfdi, "72153303", "Desmontaje de tubería para sustitución de válvulas"))
    assert r["es_servicio_especializado"] is True
    assert r["claves_repse_detectadas"][0]["clave"] == "72153303"


def test_es_clave_repse():
    assert es_clave_repse("76111501") and es_clave_repse("72141500") and es_clave_repse("80111601")
    assert not es_clave_repse("81112300") and not es_clave_repse(None) and not es_clave_repse("15101505")
