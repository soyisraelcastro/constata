# Constata

Revisa la materialidad de tus CFDIs recibidos. Toma una carpeta de XML (CFDI 4.0) y te dice cuáles revisar primero y por qué.

- Validación formal contra el Anexo 20 y el estatus de cada CFDI en el SAT (vigente, cancelado, no encontrado).
- Cruce de cada emisor contra las listas del SAT: Art. 69-B CFF (operaciones inexistentes) y Art. 69 CFF.
- Lógica de negocio y materialidad: descripciones genéricas, pagos no bancarizados, giros incongruentes.
- Servicios especializados (REPSE) y las formalidades que exigen.
- Semáforo por CFDI y reporte del lote en Markdown, CSV y JSON.

Constata **señala, no determina**. Prioriza qué revisar; la conclusión sobre la deducción es del contador.

---

## Instalación

Requiere Python 3.10 o superior.

```bash
git clone https://github.com/soyisraelcastro/constata.git
cd constata
pip install -e ".[sat]"
```

El extra `sat` instala [sat-dm](https://github.com/soyisraelcastro/sat-dm), que consulta las listas 69 y 69-B y el estatus de los CFDI en los servicios públicos del SAT. No pide FIEL ni contraseña. Sin ese extra (`pip install -e .`) Constata funciona solo con los XML y marca esos datos como "no verificado".

---

## Uso

```bash
# Análisis completo
constata -d ./mis_xmls

# Solo validación formal (más estatus en el SAT)
constata -d ./xmls --modo rapido

# Sin red: ni listas ni estatus
constata -d ./xmls --sin-listas --sin-estatus

# Filtrar por RFC receptor, cambiar el umbral de revisión y la carpeta de salida
constata -d ./xmls --rfc-receptor LOMA850315XY2 --umbral-score 40 -o ./reportes/junio
```

También funciona `python -m constata`.

| Parámetro | Descripción | Default |
|-----------|-------------|---------|
| `--directorio / -d` | Carpeta con los XML | *Requerido* |
| `--modo` | `rapido` (capa 1) o `completo` (4 capas) | `completo` |
| `--rfc-receptor` | Analiza solo los CFDI de ese receptor | Todos |
| `--umbral-score` | Score a partir del cual se pide revisión manual | 50 |
| `--output / -o` | Carpeta de salida | `./resultados` |
| `--sin-pdf` | No generar el reporte en PDF | No |
| `--sin-json` | No generar un JSON por CFDI | No |
| `--sin-listas` | No cruzar contra las listas 69 y 69-B | No |
| `--sin-estatus` | No consultar el estatus de cada CFDI | No |

La primera consulta de listas baja unos 45 MB del SAT y los guarda en `~/.sat-descarga/listas`. Después solo se renuevan si tienen más de 7 días.

---

## Las 4 capas

| Capa | Qué revisa | Fundamento |
|------|------------|------------|
| 1 | Validación formal y estatus en el SAT | Anexo 20 RMF, arts. 29 y 29-A CFF |
| 2 | Lógica de negocio y materialidad | Estándar Ponce, art. 27 LISR |
| 3 | Indicadores de riesgo y listas del SAT | Arts. 69 y 69-B CFF |
| 4 | Servicios especializados | Art. 15-D CFF, art. 27 fr. V LISR, arts. 13 a 15 LFT, art. 15-A LSS |

### Capa 1. Validación formal

- Estructura, emisor y receptor, conceptos, impuestos y timbre, con los códigos de error de la matriz del SAT (31 reglas hoy).
- UUID repetido en el lote.
- **Estatus en el SAT.** Un CFDI cancelado no ampara la deducción ni el acreditamiento; uno que el SAT no encuentra con ese UUID, RFC y total puede estar alterado. Los dos se marcan para revisión manual.

### Capa 2. Lógica de negocio y materialidad

Parte de la lógica de negocio que expone Alejandro Ponce Rivera: para vender un bien o prestar un servicio, el negocio tuvo que comprar y gastar en algo congruente con eso. Si ese consumo no aparece, la operación no se sostiene.

- Descripciones genéricas o insuficientes (“Servicios”, “Honorarios varios”), con más peso en montos altos.
- Pago en efectivo mayor a $2,000, o de combustible por cualquier monto: no cumple con el pago bancarizado del art. 27, fracción III, de la LISR.
- Forma de pago 99 sin liquidar.
- Emisor que factura giros incompatibles entre sí (divisiones UNSPSC).
- Servicios intensivos en personal: avisa que hay que verificar la nómina del proveedor.

### Capa 3. Indicadores de riesgo

- **Listas del SAT.** Emisor en la 69-B como Presunto o Definitivo (+100, semáforo negro) o en la 69 (+50). Desvirtuado y Sentencia Favorable aparecen en el detalle por CFDI, pero no suman.
- PPD sin un CFDI de pago en el lote que lo liquide.
- Efectivo no bancarizado, RFC genérico en montos altos, ciclos de facturación y otros patrones del lote.

El SAT no publica sus modelos de riesgo. Fuera de las listas, estos indicadores son criterio propio, no criterios oficiales, y están en revisión.

### Capa 4. REPSE

Para limpieza, seguridad, construcción, RH, TI en sitio y otros servicios especializados:

- Detección por clave de producto o descripción.
- Consecuencias de contratar sin registro: no deducible ni acreditable (art. 15-D CFF), multa también para quien se beneficia (art. 1004-C LFT) y responsabilidad solidaria (art. 14 LFT y art. 15-A LSS).
- Formalidades: contrato escrito (art. 14 LFT), registro vigente (se renueva cada tres años, art. 15 LFT) y, en cada pago, copia de los CFDI de nómina, del entero de retenciones y de las cuotas IMSS e INFONAVIT (art. 27 fr. V LISR).

La consulta del registro por RFC todavía no está integrada.

---

## Semáforo

| Semáforo | Score | Lectura |
|----------|-------|---------|
| ✅ Verde | 0 a 20 | Sin alertas relevantes |
| ⚠️ Amarillo | 21 a 50 | Revisar soporte |
| 🔴 Rojo | 51 a 99 | Revisar antes de deducir |
| ⛔ Negro | 100 o más | Emisor en 69-B: revisar de inmediato |

Además del score, se pide revisión manual cuando el CFDI está cancelado o no existe en el SAT, el emisor aparece en alguna lista, hay un servicio especializado sin REPSE verificado o un UUID repetido.

---

## Archivos de salida

```
resultados/20260615_103000/
├── reporte_ejecutivo.pdf   # Reporte para el contador o su cliente
├── reporte_ejecutivo.md    # El mismo reporte en Markdown
├── resumen_lote.json       # Estadísticas del lote
├── alertas_criticas.csv    # Solo CFDIs rojo o negro, para Excel
└── {uuid_corto}.json       # Detalle por CFDI
```

---

## Límites

- Revisa lo que ve el **receptor**. No ve la nómina, las compras ni las cancelaciones del proveedor, así que la capacidad material del proveedor se tiene que documentar aparte.
- Que el proveedor pueda prestar el servicio no prueba que esta operación ocurrió. El contrato, los entregables y la evidencia de cada operación quedan fuera de su alcance.
- Analiza CFDI 4.0.

## En desarrollo

- Checklist APIC por proveedor: activos, personal, infraestructura y capacidad material, los cuatro elementos del primer párrafo del art. 69-B CFF.
- Consulta de REPSE por RFC.

---

## Tests

```bash
pip install -e ".[sat,dev]"
pytest
```

Los tests no usan la red: las consultas al SAT se simulan.

---

## Fuentes normativas

- Anexo 20 RMF, estándar técnico del CFDI 4.0, y Matriz de errores CFDI 4.0 del SAT.
- CFF: arts. 29 y 29-A (comprobantes y su cancelación), 49-Bis (visita por CFDI presuntamente falsos), 69 y 69-B (listas) y 15-D (servicios especializados).
- LISR: art. 27, fracciones III (pago bancarizado mayor a $2,000 y combustibles) y V (verificación del REPSE al pagar).
- LFT: arts. 13, 14 y 15 (subcontratación, contrato escrito, registro y responsabilidad solidaria) y 1004-C (multas).
- LSS: art. 15-A (información cuatrimestral y responsabilidad solidaria).
- Estándar Ponce: criterios que expone Alejandro Ponce Rivera en sus conferencias y videos sobre operaciones inexistentes y materialidad (activos, personal, infraestructura y capacidad material; congruencia entre lo que se compra y lo que se factura). “Estándar Ponce” es el nombre con que Constata agrupa esos criterios, no el título de una publicación.

Los artículos se verificaron contra el texto vigente en 2026 con [leyes-mx](https://github.com/soyisraelcastro/leyes-mx), que toma las leyes de la Cámara de Diputados. Últimas reformas en el DOF: CFF 09-04-2026, LISR 01-04-2024, LFT 14-05-2026 y LSS 15-01-2026. El Anexo 20 y la Matriz de errores no están en esa base: vienen directamente del SAT.

Los listados y el estatus vienen de los servicios públicos del SAT a través de [sat-dm](https://github.com/soyisraelcastro/sat-dm).

---

## Licencia

[MIT](LICENSE).
