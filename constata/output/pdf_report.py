"""
pdf_report.py — Reporte ejecutivo en PDF para el contador o su cliente.

Usa las mismas recomendaciones y fundamentos que el reporte en Markdown.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Dict, List, Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (
    KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from constata import __version__
from constata.output.markdown_report import FUNDAMENTOS, recomendaciones
from constata.scoring.semaforo import motivos_revision

# ── Paleta ────────────────────────────────────────────────────────────────────
TINTA = colors.HexColor("#1B2430")
GRIS = colors.HexColor("#5F6B7A")
LINEA = colors.HexColor("#D9DEE5")
FONDO = colors.HexColor("#F4F6F8")
SEMAFORO = {
    "VERDE": colors.HexColor("#2E7D32"),
    "AMARILLO": colors.HexColor("#E0A100"),
    "ROJO": colors.HexColor("#C62828"),
    "NEGRO": colors.HexColor("#1B1B1B"),
}
RANGOS = {"VERDE": "0 a 20", "AMARILLO": "21 a 50", "ROJO": "51 a 99", "NEGRO": "100 o más"}
LECTURA = {
    "VERDE": "Sin alertas relevantes",
    "AMARILLO": "Revisar soporte",
    "ROJO": "Revisar antes de deducir",
    "NEGRO": "Emisor en 69-B: revisar de inmediato",
}
NIVEL_REC = {"CRITICO": SEMAFORO["ROJO"], "ALERTA": SEMAFORO["AMARILLO"], "OK": SEMAFORO["VERDE"]}

# ── Estilos ───────────────────────────────────────────────────────────────────
_base = dict(fontName="Helvetica", textColor=TINTA, fontSize=9, leading=12)
E = {
    "titulo": ParagraphStyle("titulo", **{**_base, "fontName": "Helvetica-Bold", "fontSize": 17, "leading": 21}),
    "marca": ParagraphStyle("marca", **{**_base, "fontName": "Helvetica-Bold", "fontSize": 9, "textColor": GRIS}),
    "h2": ParagraphStyle("h2", **{**_base, "fontName": "Helvetica-Bold", "fontSize": 12, "leading": 15,
                                  "spaceBefore": 10, "spaceAfter": 5}),
    "h3": ParagraphStyle("h3", **{**_base, "fontName": "Helvetica-Bold", "fontSize": 9.5, "leading": 12}),
    "txt": ParagraphStyle("txt", **_base),
    "chico": ParagraphStyle("chico", **{**_base, "fontSize": 8, "leading": 10.5}),
    "gris": ParagraphStyle("gris", **{**_base, "fontSize": 8, "leading": 10.5, "textColor": GRIS}),
    "num": ParagraphStyle("num", **{**_base, "fontSize": 8, "leading": 10.5, "alignment": TA_RIGHT}),
    "kpi": ParagraphStyle("kpi", **{**_base, "fontName": "Helvetica-Bold", "fontSize": 13, "leading": 16}),
}

_NO_LATIN = re.compile(r"[^\x00-\xff–—‘’“”•€]")


def _t(texto) -> str:
    """Texto listo para Paragraph: sin emojis, sin raya larga y con XML escapado."""
    s = _NO_LATIN.sub("", str(texto or "")).replace("️", "")
    s = re.sub(r"([.:;])\s+—\s+", r"\1 ", s)
    s = s.replace(" — ", ": ").replace("—", "-").strip()
    return escape(s)


def _p(texto, estilo="txt") -> Paragraph:
    return Paragraph(_t(texto), E[estilo])


def _dinero(x: float) -> str:
    return f"${x:,.2f}"


def _fecha(iso: Optional[str], si_no=None) -> str:
    """ISO a dd/mm/aaaa. Si no es ISO, regresa si_no (o el texto tal cual, o "N/D")."""
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return si_no if si_no is not None else (iso or "N/D")


def _chip(semaforo: str) -> Table:
    t = Table([[semaforo.capitalize()]], colWidths=[18 * mm], rowHeights=[5 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SEMAFORO.get(semaforo, GRIS)),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.black if semaforo == "AMARILLO" else colors.white),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    return t


def _tabla(filas, anchos, encabezado=True, alinear_derecha=()):
    t = Table(filas, colWidths=anchos, repeatRows=1 if encabezado else 0)
    estilo = [
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("TEXTCOLOR", (0, 0), (-1, -1), TINTA),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINEA),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if encabezado:
        estilo += [
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("TEXTCOLOR", (0, 0), (-1, 0), GRIS),
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, TINTA),
        ]
    for col in alinear_derecha:
        estilo.append(("ALIGN", (col, 0), (col, -1), "RIGHT"))
    t.setStyle(TableStyle(estilo))
    return t


class _CanvasNumerado(rl_canvas.Canvas):
    """Canvas que conoce el total de páginas para el pie "Página X de Y"."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._paginas = []

    def showPage(self):
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._paginas)
        for estado in self._paginas:
            self.__dict__.update(estado)
            self._pie(total)
            super().showPage()
        super().save()

    def _pie(self, total):
        ancho, _ = letter
        self.setStrokeColor(LINEA)
        self.setLineWidth(0.5)
        self.line(18 * mm, 14 * mm, ancho - 18 * mm, 14 * mm)
        self.setFont("Helvetica", 7.5)
        self.setFillColor(GRIS)
        self.drawString(18 * mm, 10 * mm,
                        "Constata señala, no determina. La conclusión sobre la deducción es del contador.")
        self.drawRightString(ancho - 18 * mm, 10 * mm, f"Página {self._pageNumber} de {total}")


ANCHO = letter[0] - 36 * mm  # ancho útil de la página (márgenes de 18 mm)
ORDEN = {"NEGRO": 0, "ROJO": 1, "AMARILLO": 2, "VERDE": 3}


def _hallazgos(r: Dict, umbral: Optional[int]) -> List[tuple]:
    """Hallazgos de un CFDI como (clave, etiqueta en negritas, texto)."""
    out = []
    for m in motivos_revision(r, umbral):
        out.append((("rev", m), "Revisión manual", m))
    for e in r.get("errores_formales", []):
        c = e.get("codigo_error_sat", "")
        out.append((("err", c), c, e.get("descripcion", "")))
    for x in r.get("hallazgos_materialidad", []):
        c = x.get("criterio", "")
        out.append((("mat", c), f"{c} ({x.get('riesgo', '')})", x.get("descripcion", "")))
    for f in r.get("factores_score", []):
        if f.get("factor") in ("lista_69b", "lista_69"):
            continue  # ya están en el motivo de revisión y en los indicadores
        out.append((("ind", f.get("factor")), f"Indicador (+{f.get('puntos', 0)})", f.get("descripcion", "")))
    repse = r.get("resultado_repse") or {}
    if repse.get("es_servicio_especializado"):
        for a in repse.get("alertas", []):
            out.append((("repse", a.get("codigo")), "REPSE", a.get("descripcion", "")))
    return out


def _detalle_proveedor(grupo: List[Dict], umbral: Optional[int]) -> List:
    """Ficha de un proveedor: sus CFDI con alertas y los hallazgos agrupados."""
    r0 = grupo[0]
    peor = min((r.get("semaforo", "VERDE") for r in grupo), key=lambda x: ORDEN.get(x, 9))
    total = sum(r.get("total", 0.0) for r in grupo)
    n = len(grupo)
    cab = Table([[
        _p(f"{r0.get('emisor_nombre') or 'N/D'} ({r0.get('emisor_rfc') or 'N/D'})", "h3"),
        _p(f"{n} CFDI · {_dinero(total)}", "num"),
        _chip(peor),
    ]], colWidths=[ANCHO - 70 * mm, 46 * mm, 24 * mm])
    cab.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, 0), (-1, -1), FONDO),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))

    # Hallazgos agrupados: cuántos CFDI del proveedor los tienen y un ejemplo
    agrupados: Dict[tuple, list] = {}
    for r in grupo:
        vistos = set()
        for clave, etiqueta, texto in _hallazgos(r, umbral):
            if clave in vistos:
                continue
            vistos.add(clave)
            agrupados.setdefault(clave, [etiqueta, texto, 0])[2] += 1
    vinetas = []
    for etiqueta, texto, cuenta in agrupados.values():
        cuantos = "" if n == 1 else f" [{'todos' if cuenta == n else f'{cuenta} de {n}'}]"
        vinetas.append(Paragraph(f"<b>{_t(etiqueta)}</b>{cuantos}: {_t(texto)}", E["chico"], bulletText="•"))
    if n > 1 and vinetas:
        vinetas.insert(0, _p("Hallazgos (el texto es el del primer CFDI que lo presenta):", "gris"))

    filas = [["UUID", "Fecha", "Método / forma", "Total", "Score", ""]]
    for r in sorted(grupo, key=lambda x: (ORDEN.get(x.get("semaforo"), 9), -x.get("score", 0), -x.get("total", 0))):
        filas.append([
            r.get("uuid", "")[:8].upper(),
            _fecha(r.get("fecha"), "N/D"),
            f"{r.get('metodo_pago') or 'N/D'} / {r.get('forma_pago') or 'N/D'}",
            _dinero(r.get("total", 0.0)),
            str(r.get("score", 0)),
            _chip(r.get("semaforo", "VERDE")),
        ])
    tabla = _tabla(filas, [28 * mm, 26 * mm, 36 * mm, ANCHO - 140 * mm, 26 * mm, 24 * mm],
                   alinear_derecha=(3, 4))

    bloque = [cab, Spacer(1, 3)]
    # La cabecera, la tabla y los primeros hallazgos van juntos; el resto puede partirse.
    return [KeepTogether(bloque + [tabla, Spacer(1, 3)] + vinetas[:3])] + vinetas[3:] + [Spacer(1, 8)]


def generar_pdf(
    resultados: List[Dict],
    resumen: Dict,
    ruta: str,
    listas=None,
    estatus=None,
    umbral: Optional[int] = None,
) -> str:
    """
    Escribe el reporte ejecutivo en PDF.

    Args:
        resultados: resultados por CFDI (los mismos que van a los JSON).
        resumen: resumen del lote (resumen_lote).
        ruta: archivo de salida.
        listas, estatus: consultas de fuentes_sat (o None si no se hicieron).
        umbral: umbral de revisión manual usado en la corrida.
    """
    doc = SimpleDocTemplate(
        ruta, pagesize=letter,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=20 * mm,
        title="Reporte de revisión de CFDI recibidos", author="Constata",
    )
    ancho = letter[0] - 36 * mm
    h = []

    # ── Encabezado ──
    receptores = sorted({r.get("receptor_rfc") for r in resultados if r.get("receptor_rfc")})
    fechas = sorted(r.get("fecha") for r in resultados if r.get("fecha"))
    periodo = f"{_fecha(fechas[0], 'N/D')} al {_fecha(fechas[-1], 'N/D')}" if fechas else "N/D"
    h.append(_p(f"CONSTATA {__version__}", "marca"))
    h.append(_p("Reporte de revisión de CFDI recibidos", "titulo"))
    h.append(Spacer(1, 3))
    h.append(_p(
        f"Receptor: {', '.join(receptores) or 'N/D'} · Periodo de emisión: {periodo} · "
        f"Generado el {datetime.now().strftime('%d/%m/%Y %H:%M')}", "gris"))
    h.append(Spacer(1, 8))

    # ── Indicadores (dos filas de tres) ──
    dist = resumen["distribucion_semaforo"]
    listas_ok = listas is not None and listas.verificado

    def _en_lista(clave):
        if not listas_ok:
            return "N/V", GRIS
        n = len(resumen.get(clave, []))
        return str(n), (SEMAFORO["ROJO"] if n else TINTA)

    kpis = [
        ("CFDI analizados", str(resumen["total_cfdi_analizados"]), TINTA),
        ("Monto del lote", _dinero(resumen["monto_total_lote"]), TINTA),
        ("Requieren revisión manual", str(resumen.get("cfdi_requieren_revision_manual", 0)), TINTA),
        ("CFDI en riesgo alto o crítico", str(dist["rojo"] + dist["negro"]),
         SEMAFORO["ROJO"] if dist["rojo"] + dist["negro"] else TINTA),
        ("Emisores en la lista 69-B", *_en_lista("emisores_en_lista_69b")),
        ("Emisores en la lista 69", *_en_lista("emisores_en_lista_69")),
    ]
    celdas = [
        [_p(k, "gris"), Paragraph(_t(v), ParagraphStyle("kpi_c", parent=E["kpi"], textColor=c))]
        for k, v, c in kpis
    ]
    filas = []
    for i in (0, 3):
        fila = celdas[i:i + 3]
        filas += [[c[0] for c in fila], [c[1] for c in fila]]
    t = Table(filas, colWidths=[ancho / 3] * 3)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FONDO),
        ("LINEAFTER", (0, 0), (-2, -1), 0.8, colors.white),
        ("LINEBELOW", (0, 1), (-1, 1), 0.8, colors.white),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    h.append(t)
    if not listas_ok:
        h.append(Spacer(1, 2))
        h.append(_p("N/V: no verificado. Las listas no se consultaron o el SAT no respondió.", "gris"))

    # ── Verificación ante el SAT ──
    h.append(_p("Verificación ante el SAT", "h2"))
    if estatus is None:
        txt_estatus = "No se consultó (--sin-estatus)."
    elif not estatus.verificado:
        txt_estatus = f"No verificado: {estatus.error}"
    else:
        from collections import Counter
        cuenta = Counter(str(r.get("estatus_sat")) for r in resultados)
        txt_estatus = "; ".join(f"{estado}: {n} de {len(resultados)}" for estado, n in cuenta.most_common())
    if listas is None:
        txt_listas = "No se consultaron (modo rápido o --sin-listas)."
    elif not listas.verificado:
        txt_listas = f"No verificadas: {listas.error}"
    else:
        txt_listas = f"Lista 69-B al {_fecha(listas.fecha_69b)}; lista 69 al {_fecha(listas.fecha_69)}."
    h.append(_tabla([
        [_p("Estatus de cada CFDI", "chico"), _p(txt_estatus, "chico")],
        [_p("Listas 69 y 69-B", "chico"), _p(txt_listas, "chico")],
    ], [42 * mm, ancho - 42 * mm], encabezado=False))

    # ── Semáforo ──
    h.append(_p("Distribución por semáforo", "h2"))
    dist, montos = resumen["distribucion_semaforo"], resumen["monto_por_semaforo"]
    total_lote = resumen["monto_total_lote"] or 1
    filas = [["", "Score", "Lectura", "CFDI", "Monto", "% del monto"]]
    for nivel in ("VERDE", "AMARILLO", "ROJO", "NEGRO"):
        k = nivel.lower()
        filas.append([_chip(nivel), RANGOS[nivel], LECTURA[nivel], str(dist[k]),
                      _dinero(montos[k]), f"{montos[k] / total_lote:.1%}"])
    h.append(_tabla(filas, [24 * mm, 20 * mm, 58 * mm, 14 * mm, 32 * mm, ancho - 148 * mm],
                    alinear_derecha=(3, 4, 5)))

    # ── Revisión manual ──
    revisar = [r for r in resultados if r.get("requiere_revision_manual")]
    if revisar:
        h.append(_p(f"Requieren revisión manual ({len(revisar)})", "h2"))
        filas = [["Emisor", "UUID", "Total", "Motivo"]]
        for r in sorted(revisar, key=lambda x: -x.get("total", 0)):
            filas.append([
                _p(f"{r.get('emisor_nombre') or ''} ({r.get('emisor_rfc') or ''})", "chico"),
                _p(r.get("uuid", "")[:8].upper(), "chico"),
                _p(_dinero(r.get("total", 0.0)), "num"),
                _p("; ".join(motivos_revision(r, umbral)), "chico"),
            ])
        h.append(_tabla(filas, [62 * mm, 18 * mm, 28 * mm, ancho - 108 * mm], alinear_derecha=(2,)))

    # ── Recomendaciones ──
    h.append(_p("Recomendaciones", "h2"))
    for nivel, texto in recomendaciones(resumen):
        fila = Table([["", _p(texto, "txt")]], colWidths=[2.2 * mm, ancho - 2.2 * mm])
        fila.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), NIVEL_REC[nivel]),
            ("LEFTPADDING", (1, 0), (1, 0), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        h.append(fila)
        h.append(Spacer(1, 3))

    # ── Detalle por proveedor (solo CFDI en amarillo, rojo o negro) ──
    con_alertas = [r for r in resultados if r.get("semaforo") in ("NEGRO", "ROJO", "AMARILLO")]
    if con_alertas:
        por_emisor: Dict[str, List[Dict]] = {}
        for r in con_alertas:
            por_emisor.setdefault(r.get("emisor_rfc") or "N/D", []).append(r)
        grupos = sorted(por_emisor.values(), key=lambda g: (
            min(ORDEN.get(r.get("semaforo"), 9) for r in g),
            -max(r.get("score", 0) for r in g),
            -sum(r.get("total", 0.0) for r in g),
        ))
        h.append(_p(f"Detalle por proveedor ({len(con_alertas)} CFDI en amarillo, rojo o negro "
                    f"de {len(grupos)} proveedores)", "h2"))
        for g in grupos:
            h.extend(_detalle_proveedor(g, umbral))

    # ── Verdes: tabla compacta ──
    verdes = [r for r in resultados if r.get("semaforo") == "VERDE"]
    if verdes:
        h.append(_p(f"CFDI en verde ({len(verdes)})", "h2"))
        filas = [["Emisor", "Fecha", "UUID", "Total", "Score"]]
        for r in sorted(verdes, key=lambda x: -x.get("total", 0)):
            filas.append([
                _p(f"{r.get('emisor_nombre') or ''} ({r.get('emisor_rfc') or ''})", "chico"),
                _fecha(r.get("fecha"), "N/D"),
                r.get("uuid", "")[:8].upper(),
                _dinero(r.get("total", 0.0)),
                str(r.get("score", 0)),
            ])
        h.append(_tabla(filas, [84 * mm, 20 * mm, 20 * mm, 32 * mm, ancho - 156 * mm],
                        alinear_derecha=(3, 4)))

    # ── Fundamentos ──
    h.append(_p("Fundamentos", "h2"))
    for norma, tema in FUNDAMENTOS:
        h.append(Paragraph(f"<b>{_t(norma)}</b>: {_t(tema)}", E["chico"], bulletText="•"))
    h.append(Spacer(1, 4))
    h.append(_p(
        "El SAT no publica sus modelos de riesgo. Fuera de las listas y del estatus, los indicadores "
        "son criterio propio de Constata y sirven para priorizar la revisión, no para concluir.", "gris"))

    doc.build(h, canvasmaker=_CanvasNumerado)
    return ruta
