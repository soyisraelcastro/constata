# Catálogos SAT — cfdi-validator

Estos archivos JSON contienen los catálogos del SAT para validación de CFDIs 4.0.

## Actualización

Los catálogos deben actualizarse periódicamente desde el portal del SAT:

- **Portal SAT:** https://www.sat.gob.mx/consultas/53693/catalogo-de-productos-y-servicios
- **Catálogos CFDI 4.0:** https://www.sat.gob.mx/cs/Satellite?c=SATInternet
- **Archivo de catálogos (XLS):** `catCFDI_V_4_YYYYMMDD.xls` (publicado en portal SAT)

## Archivos incluidos

| Archivo | Descripción | Fuente |
|---------|-------------|--------|
| `c_RegimenFiscal.json` | Regímenes fiscales SAT 2025 | Catálogo SAT |
| `c_UsoCFDI.json` | Usos del CFDI con indicador PF/PM | Catálogo SAT |
| `c_FormaPago.json` | Formas de pago | Catálogo SAT |
| `c_MetodoPago.json` | Métodos de pago | Catálogo SAT |
| `c_TipoDeComprobante.json` | Tipos de comprobante | Catálogo SAT |
| `c_ObjetoImp.json` | Objeto del impuesto | Catálogo SAT |

## Catálogos NO incluidos (requieren descarga del SAT por tamaño)

- `c_ClaveProdServ.json` — Más de 50,000 claves UNSPSC. Descargar del portal SAT.
- `c_ClaveUnidad.json` — Unidades de medida. Descargar del portal SAT.
- `c_CodigoPostal.json` — Códigos postales mexicanos. Descargar del portal SAT.
- `c_Moneda.json` — Monedas ISO 4217. Descargar del portal SAT.

## Lista 69-B y Lista 69

Para la validación de EFOS, descargar mensualmente:
- **Lista 69-B:** https://www.sat.gob.mx/consultas/76674/consulta-la-lista-de-contribuyentes-con-operaciones-no-verificadas-o-inexistentes-
- **Lista 69:** https://www.sat.gob.mx/consultas/42005/consulta-la-lista-de-contribuyentes-con-creditos-fiscales-firmes

Guardar los CSV en: `data/listas_sat/lista_69b.csv` y `data/listas_sat/lista_69.csv`

## Padrón REPSE

Para verificación de servicios especializados:
- **Portal REPSE STPS:** https://repse.stps.gob.mx
- Exportar el padrón como JSON o CSV y guardarlo en: `data/repse/padron_repse.json`
