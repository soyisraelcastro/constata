"""
config.py — Configuración global del validador CFDI
Proyecto: Constata
"""

import os

# ── Paths ──────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
CATALOGOS_DIR = os.path.join(DATA_DIR, "catalogos")
CODIGOS_ERROR_DIR = os.path.join(DATA_DIR, "codigos_error")

# ── Umbrales de validación ─────────────────────────────────────────────────
TOLERANCIA_IMPORTE = 0.01          # Diferencia máxima permitida en cálculos monetarios
MONTO_EFECTIVO_ALERTA = 2_000.0    # LISR art. 27 fr. III: pagos > $2,000 deben ser bancarizados
PREFIJO_COMBUSTIBLES = "151015"     # ClaveProdServ de combustibles: bancarizados sin importar el monto
HORAS_TIMBRADO_MAX = 72            # Diferencia máxima Fecha → FechaTimbrado
DESCRIPCION_MIN_CHARS = 10         # Mínimo de caracteres significativos en descripción
MONTO_DESCRIPCION_GENERICA = 100_000.0  # Alerta si descripción genérica + monto > este valor
MONTO_REVISION_MANUAL = 500_000.0  # CFDIs > este monto con score > UMBRAL_REVISION van a revisión
CONCENTRACION_LOTE_PCT = 0.70      # Si emisor representa > 70% del lote = alerta

# ── Scoring ────────────────────────────────────────────────────────────────
UMBRAL_VERDE = 20
UMBRAL_AMARILLO = 50
UMBRAL_ROJO = 99
UMBRAL_REVISION_MANUAL = 50       # Score >= este valor → revisión manual

# ── Horario de timbrado sospechoso ─────────────────────────────────────────
HORA_NOCTURNA_INICIO = 22
HORA_NOCTURNA_FIN = 5

# ── Namespaces XML ─────────────────────────────────────────────────────────
CFDI_NS = "http://www.sat.gob.mx/cfd/4"
TFD_NS = "http://www.sat.gob.mx/TimbreFiscalDigital"
NOMINA_NS = "http://www.sat.gob.mx/nomina12"
PAGO_NS = "http://www.sat.gob.mx/Pagos20"
