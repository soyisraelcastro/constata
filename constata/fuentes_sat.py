"""
fuentes_sat.py — Datos públicos del SAT vía sat-dm (opcional).

Constata funciona sin internet solo con los XML. Si está instalado sat-dm
(`pip install "constata[sat]"`), además consulta:

- Listas del SAT: Art. 69-B CFF (operaciones inexistentes) y Art. 69 CFF
  (créditos firmes, exigibles o cancelados, no localizados, sentencias).
- Estatus de cada CFDI en el servicio público de verificación del SAT
  (Vigente, Cancelado, No Encontrado).

Si sat-dm no está instalado o el SAT no responde, el análisis sigue y el
reporte marca esos datos como "no verificado". Nunca se asume "limpio".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional


def sat_dm_disponible() -> bool:
    """True si sat-dm está instalado."""
    try:
        import sat_descarga  # noqa: F401
    except ImportError:
        return False
    return True


@dataclass
class ConsultaListas:
    """Resultado de cruzar los RFC del lote contra las listas del SAT."""
    por_rfc: Dict[str, dict] = field(default_factory=dict)
    fecha_69b: Optional[str] = None
    fecha_69: Optional[str] = None
    error: Optional[str] = None

    @property
    def verificado(self) -> bool:
        return self.error is None


@dataclass
class ConsultaEstatus:
    """Estatus de cada CFDI ante el SAT, por UUID (en mayúsculas)."""
    por_uuid: Dict[str, dict] = field(default_factory=dict)
    error: Optional[str] = None

    @property
    def verificado(self) -> bool:
        return self.error is None


def consultar_listas(rfcs: Iterable[str], actualizar: bool = True) -> ConsultaListas:
    """
    Cruza RFCs contra las listas 69 y 69-B que publica el SAT.

    La primera vez baja ~45 MB y los guarda en caché local
    (~/.sat-descarga/listas); después solo los renueva si tienen más de 7 días.

    `en_lista_69b` es True solo para situación Presunto o Definitivo.
    Desvirtuado y Sentencia Favorable se reportan, pero no cuentan como EFOS.
    """
    if not sat_dm_disponible():
        return ConsultaListas(error='sat-dm no está instalado (pip install "constata[sat]")')
    try:
        from sat_descarga.utils.listas_negras import consultar_rfcs
        matches, meta = consultar_rfcs(rfcs, actualizar=actualizar)
    except Exception as e:  # red caída, SAT sin responder, etc.
        return ConsultaListas(error=f"No se pudieron consultar las listas del SAT: {e}")

    por_rfc = {}
    for m in matches:
        por_rfc[m.rfc] = {
            "en_lista_69b": m.es_efos,
            "situacion_69b": m.situacion_69b,
            "fecha_publicacion_69b": m.fecha_publicacion_69b,
            "en_lista_69": m.en_lista_69,
            "supuestos_69": list(m.supuestos_69),
        }
    return ConsultaListas(
        por_rfc=por_rfc,
        fecha_69b=meta.lista_69b_updated_at,
        fecha_69=meta.lista_69_updated_at,
    )


def consultar_estatus(cfdis: List[dict], concurrencia: int = 10) -> ConsultaEstatus:
    """
    Consulta el estatus de cada CFDI en el servicio público del SAT.

    Args:
        cfdis: CFDIs ya parseados por `parsear_cfdi`.
    """
    if not sat_dm_disponible():
        return ConsultaEstatus(error='sat-dm no está instalado (pip install "constata[sat]")')

    consultas = []
    for c in cfdis:
        uuid = (c.get("tfd", {}).get("uuid") or "").upper()
        if not uuid:
            continue
        consultas.append({
            "uuid": uuid,
            "emisor_rfc": c.get("emisor", {}).get("rfc") or "",
            "receptor_rfc": c.get("receptor", {}).get("rfc") or "",
            "total": c.get("comprobante", {}).get("total", 0.0),
        })
    if not consultas:
        return ConsultaEstatus()

    try:
        from sat_descarga.utils.validacion import validar_masivo
        resultados = validar_masivo(consultas, concurrency=concurrencia)
    except Exception as e:
        return ConsultaEstatus(error=f"No se pudo consultar el estatus en el SAT: {e}")

    por_uuid = {}
    for r in resultados:
        por_uuid[r.uuid.upper()] = {
            "estado": r.estado,
            "es_cancelable": r.es_cancelable,
            "estatus_cancelacion": r.estatus_cancelacion,
            "validacion_efos": r.validacion_efos,
            "error": r.error,
        }
    return ConsultaEstatus(por_uuid=por_uuid)
