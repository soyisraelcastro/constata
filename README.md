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
| 4 | Servicios especializados | Art. 15-D CFF, art. 27 fr. V LISR, art. 15-A LSS |

### Capa 1. Validación formal

- Estructura, emisor y receptor, conceptos, impuestos y timbre, con los códigos de error de la matriz del SAT (31 reglas hoy).
- UUID repetido en el lote.
- **Estatus en el SAT.** Un CFDI cancelado no ampara la deducción ni el acreditamiento; uno que el SAT no encuentra con ese UUID, RFC y total puede estar alterado. Los dos se marcan para revisión manual.

### Capa 2. Lógica de negocio y materialidad

Parte del Estándar Ponce: “la verdad no está en lo que dices que hiciste, sino en lo que consumiste para poder hacerlo”.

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
- Consecuencias de contratar sin registro: no deducible (art. 15-D CFF y art. 27 fr. V LISR) y responsabilidad solidaria por cuotas (art. 15-A LSS).
- Formalidades que hay que recabar del contratista.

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
├── reporte_ejecutivo.md    # Reporte para el contador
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

- Checklist APIC por proveedor (Activos, Personal, Infraestructura y Capacidad).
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
- CFF: arts. 29 y 29-A (comprobantes), 69 y 69-B (listas), 15-D (servicios especializados), 49-Bis (visita domiciliaria).
- LISR: art. 27, fracciones I, III y V (requisitos de las deducciones).
- LSS: art. 15-A (responsabilidad solidaria).
- Estándar Ponce: Alejandro Ponce Rivera, “Estándar de Materialidad Fiscal”.

Los listados y el estatus vienen de los servicios públicos del SAT a través de [sat-dm](https://github.com/soyisraelcastro/sat-dm).

---

## Licencia

[MIT](LICENSE).
