import copy

import pytest

from tests.test_capa1 import CFDI_BASE


def hacer_cfdi(**cambios):
    """Copia del CFDI base con cambios por sección: hacer_cfdi(comprobante={...})."""
    c = copy.deepcopy(CFDI_BASE)
    for seccion, valores in cambios.items():
        if isinstance(valores, dict) and isinstance(c.get(seccion), dict):
            c[seccion].update(valores)
        else:
            c[seccion] = valores
    return c


@pytest.fixture
def cfdi():
    return hacer_cfdi
