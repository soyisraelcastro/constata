"""
test_capa1.py — Tests básicos para la Capa 1 de validación formal
"""

import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from validaciones.capa1_formal import validar_capa1

CFDI_BASE = {
    "comprobante": {
        "version": "4.0",
        "fecha": "2025-06-15T10:30:00",
        "forma_pago": "03",
        "sub_total": 10000.0,
        "moneda": "MXN",
        "tipo_cambio": None,
        "total": 11600.0,
        "tipo_de_comprobante": "I",
        "exportacion": "01",
        "metodo_pago": "PUE",
        "lugar_expedicion": "06600",
        "descuento": None,
    },
    "emisor": {"rfc": "AAA010101AAA", "nombre": "EMPRESA EJEMPLO SA DE CV", "regimen_fiscal": "601"},
    "receptor": {"rfc": "LOMA850315XY2", "nombre": "ANTONIO LOPEZ MARTINEZ", "domicilio_fiscal_receptor": "06000",
                 "regimen_fiscal_receptor": "612", "uso_cfdi": "G03"},
    "conceptos": [{
        "clave_prod_serv": "84111600",
        "clave_unidad": "E48",
        "descripcion": "Servicios de auditoría fiscal",
        "cantidad": 1.0,
        "valor_unitario": 10000.0,
        "importe": 10000.0,
        "descuento": None,
        "objeto_imp": "02",
        "tiene_impuestos": True,
        "traslados": [{"base": 10000.0, "impuesto": "002", "tipo_factor": "Tasa",
                       "tasa_o_cuota": 0.16, "importe": 1600.0}],
        "retenciones": [],
    }],
    "impuestos_globales": {
        "total_impuestos_trasladados": 1600.0,
        "total_impuestos_retenidos": None,
        "traslados": [{"impuesto": "002", "tipo_factor": "Tasa", "tasa_o_cuota": 0.16, "importe": 1600.0}],
        "retenciones": [],
    },
    "tfd": {
        "uuid": "550e8400-e29b-41d4-a716-446655440000",
        "fecha_timbrado": "2025-06-15T10:35:00",
        "rfc_prov_cert_sat": "SAT970701NN3",
    },
    "_meta": {"nombre_archivo": "test.xml"},
}


class TestCapa1Formal(unittest.TestCase):

    def test_cfdi_valido_sin_errores(self):
        """Un CFDI bien formado no debe generar errores críticos."""
        errores = validar_capa1(CFDI_BASE)
        codigos = [e["codigo_error_sat"] for e in errores]
        # No debe tener errores de tipo ERROR (puede tener INFO o ALERTA de timbrado nocturno)
        errores_criticos = [e for e in errores if e["severidad"] == "ERROR"]
        self.assertEqual(len(errores_criticos), 0,
                         f"CFDI válido generó errores: {[e['codigo_error_sat'] for e in errores_criticos]}")

    def test_fecha_invalida(self):
        """Fecha con formato incorrecto debe generar CFDI40101."""
        import copy
        cfdi = copy.deepcopy(CFDI_BASE)
        cfdi["comprobante"]["fecha"] = "2025/06/15 10:30:00"  # Formato incorrecto
        errores = validar_capa1(cfdi)
        codigos = [e["codigo_error_sat"] for e in errores]
        self.assertIn("CFDI40101", codigos)

    def test_ppd_sin_forma_pago_99(self):
        """MetodoPago=PPD sin FormaPago=99 debe generar CFDI40105."""
        import copy
        cfdi = copy.deepcopy(CFDI_BASE)
        cfdi["comprobante"]["metodo_pago"] = "PPD"
        cfdi["comprobante"]["forma_pago"] = "03"  # Debería ser "99"
        errores = validar_capa1(cfdi)
        codigos = [e["codigo_error_sat"] for e in errores]
        self.assertIn("CFDI40105", codigos)

    def test_total_incorrecto(self):
        """Total incorrecto debe generar CFDI40119."""
        import copy
        cfdi = copy.deepcopy(CFDI_BASE)
        cfdi["comprobante"]["total"] = 12000.0  # Debería ser 11600
        errores = validar_capa1(cfdi)
        codigos = [e["codigo_error_sat"] for e in errores]
        self.assertIn("CFDI40119", codigos)

    def test_objeto_imp_02_sin_impuestos(self):
        """ObjetoImp=02 sin nodo Impuestos debe generar CFDI40171."""
        import copy
        cfdi = copy.deepcopy(CFDI_BASE)
        cfdi["conceptos"][0]["tiene_impuestos"] = False
        errores = validar_capa1(cfdi)
        codigos = [e["codigo_error_sat"] for e in errores]
        self.assertIn("CFDI40171", codigos)

    def test_xaxx_con_uso_cfdi_incorrecto(self):
        """XAXX con UsoCFDI != S01 debe generar XAXX_USO_INCORRECTO."""
        import copy
        cfdi = copy.deepcopy(CFDI_BASE)
        cfdi["receptor"]["rfc"] = "XAXX010101000"
        cfdi["receptor"]["uso_cfdi"] = "G03"  # Debería ser S01
        errores = validar_capa1(cfdi)
        codigos = [e["codigo_error_sat"] for e in errores]
        self.assertIn("XAXX_USO_INCORRECTO", codigos)

    def test_tipo_cambio_mxn_diferente_de_1(self):
        """TipoCambio distinto de 1 con Moneda=MXN debe generar CFDI40114."""
        import copy
        cfdi = copy.deepcopy(CFDI_BASE)
        cfdi["comprobante"]["tipo_cambio"] = 17.50
        errores = validar_capa1(cfdi)
        codigos = [e["codigo_error_sat"] for e in errores]
        self.assertIn("CFDI40114", codigos)

    def test_descuento_mayor_que_importe(self):
        """Descuento mayor que importe en concepto debe generar CFDI40169."""
        import copy
        cfdi = copy.deepcopy(CFDI_BASE)
        cfdi["conceptos"][0]["descuento"] = 15000.0  # Mayor que importe de 10000
        errores = validar_capa1(cfdi)
        codigos = [e["codigo_error_sat"] for e in errores]
        self.assertIn("CFDI40169", codigos)


if __name__ == "__main__":
    unittest.main(verbosity=2)
