# 🔍 cfdi-validator

Validador de lotes de CFDIs tipo Ingreso para México — CFDI 4.0

Analiza archivos XML con **4 capas de validación** y genera reportes con semáforo de riesgo fiscal.

---

## Descripción

Herramienta diseñada para contadores, despachos y auditores que necesitan revisar masivamente
CFDIs recibidos antes de presentar declaraciones o enfrentar revisiones del SAT.

### Las 4 Capas de Validación

| Capa | Nombre | Fundamento |
|------|--------|------------|
| 1 | Validación Formal Anexo 20 | Matriz de Errores SAT CFDI40101–CFDI140228 |
| 2 | Lógica de Negocio y Materialidad | Doctrina Ponce — Estándar de Materialidad Fiscal |
| 3 | Scoring Algorítmico y Patrones de Red | Criterios ACMR-SAT |
| 4 | Servicios Especializados REPSE | Art. 15-D CFF, Art. 15-A LSS |

---

## Instalación

```bash
pip install -r requirements.txt
```

---

## Uso

```bash
# Análisis completo (4 capas)
python main.py --directorio ./mis_xmls

# Solo validación formal (Capa 1)
python main.py -d ./xmls --modo rapido

# Filtrar por RFC receptor y umbral personalizado
python main.py -d ./xmls --rfc-receptor LOMA850315XY2 --umbral-score 40

# Especificar directorio de salida
python main.py -d ./xmls --output ./reportes/junio2025
```

### Parámetros

| Parámetro | Descripción | Default |
|-----------|-------------|---------|
| `--directorio / -d` | Ruta con archivos XML | *Requerido* |
| `--modo` | `rapido` (Capa 1) o `completo` (4 Capas) | `completo` |
| `--rfc-receptor` | Filtrar por RFC del receptor | Todos |
| `--umbral-score` | Score mínimo para revisión manual | 50 |
| `--output / -o` | Directorio de salida | `./resultados` |
| `--sin-json` | No generar JSONs individuales | False |

---

## Semáforo de Riesgo

| Semáforo | Score | Acción |
|----------|-------|--------|
| ✅ VERDE | 0–20 | Bajo riesgo — continuar flujo normal |
| ⚠️ AMARILLO | 21–50 | Riesgo moderado — monitorear |
| 🔴 ROJO | 51–99 | Alto riesgo — revisar con el contador |
| ⛔ NEGRO | 100+ | Crítico — posible EFOS, no deducir |

---

## Archivos de Salida

```
resultados/20250615_103000/
├── reporte_ejecutivo.md    # Reporte legible para el contador
├── resumen_lote.json       # Estadísticas del lote completo
├── alertas_criticas.csv    # Solo CFDIs ROJO/NEGRO para Excel
└── {uuid_corto}.json       # Resultado detallado por cada CFDI
```

---

## Capa 1 — Validación Formal

Verifica el cumplimiento técnico del Anexo 20 RMF con los **códigos de error oficiales SAT**:

- Estructura del XML (Fecha, Total, SubTotal, Descuentos)
- Emisor y Receptor (RFC, Nombre, RegimenFiscal, UsoCFDI)
- Conceptos (ClaveProdServ, ClaveUnidad, Importe, ObjetoImp)
- Impuestos (traslados IVA 16%/8%/0%, retenciones ISR)
- TimbreFiscalDigital (UUID, FechaTimbrado, PAC)
- Reglas especiales: PPD→FormaPago=99, Moneda extranjera→TipoCambio, etc.

Códigos implementados: `CFDI40101` hasta `CFDI140228` (129 validaciones).

---

## Capa 2 — Materialidad (Doctrina Ponce)

Aplica el principio: *"La verdad no está en lo que dices que hiciste, sino en lo que consumiste para poder hacerlo."*

- Detección de descripciones genéricas ("Servicios", "Honorarios varios")
- Alerta por pago en efectivo > $50,000 (Art. 27 CFF)
- Incongruencia insumo-producto (divisiones UNSPSC incompatibles)
- Servicios intensivos en personal sin verificación de nómina del emisor

---

## Capa 3 — Scoring Algorítmico

Tabla de scoring con 15+ factores de riesgo:

- Lista 69-B activa (EFOS): **+100 pts** → semáforo NEGRO inmediato
- Sin nómina timbrada en servicio de personal: **+40 pts**
- RFC nuevo < 6 meses: **+20 pts**
- Timbrado nocturno (22:00–05:00): **+15 pts**
- Ciclos de facturación (emisor también es receptor): **+25 pts**

---

## Capa 4 — REPSE

Para servicios de limpieza, seguridad, construcción, RH, TI en sitio:

- Verificación de registro REPSE en STPS
- Sin registro: **gasto NO deducible** (Art. 15-D CFF) + multa $11,740–$117,390
- Responsabilidad solidaria del receptor por cuotas IMSS (Art. 15-A LSS)
- Lista de formalidades requeridas (contrato, CURP trabajadores, cuotas IMSS)

---

## Actualización de Catálogos SAT

Los catálogos deben actualizarse mensualmente:

```bash
# 1. Descargar catálogos del SAT
# https://www.sat.gob.mx/cs/Satellite?c=SATInternet
# Archivo: catCFDI_V_4_YYYYMMDD.xls

# 2. Convertir a JSON y guardar en data/catalogos/
# Ver instrucciones en data/catalogos/README.md
```

## Actualización Lista 69-B

```bash
# Descargar mensualmente de:
# https://www.sat.gob.mx/consultas/76674/consulta-la-lista-de-contribuyentes
# Guardar en: data/listas_sat/lista_69b.csv

# Integrar en contexto_emisor al llamar calcular_score():
contexto_emisor = {
    "en_lista_69b": rfc in lista_69b_set,
    "en_lista_69": rfc in lista_69_set,
}
```

## Verificación REPSE

```bash
# Portal STPS: https://repse.stps.gob.mx
# Descargar padrón → data/repse/padron_repse.json
# Integrar en contexto_repse al llamar validar_repse()
```

---

## Tests

```bash
python -m pytest tests/ -v
# o
python tests/test_capa1.py
```

---

## Fuentes Normativas

- **Anexo 20 RMF 2025** — Estándar técnico CFDI 4.0 (DOF)
- **Guía de llenado CFDI 4.0** — SAT
- **Matriz de Errores CFDI v4.0** — SAT (25/03/2026)
- **Art. 29 y 29-A CFF** — Obligación de expedir CFDI
- **Art. 69-B CFF** — EFOS y EDOS (operaciones inexistentes)
- **Art. 49-Bis CFF** (2026) — Visita domiciliaria exprés
- **Art. 15-D CFF** — Servicios especializados REPSE
- **Art. 27 Fr. I LISR** — Requisitos de deducción autorizada
- **Art. 15-A LSS** — Responsabilidad solidaria
- **Doctrina Ponce** — Alejandro Ponce Rivera, Estándar de Materialidad Fiscal

---

*cfdi-validator v1.0 — Proyecto de auditoría fiscal preventiva*
