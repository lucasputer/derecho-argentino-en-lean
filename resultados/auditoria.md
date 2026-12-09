# Auditoría de las remisiones y del grafo de InfoLEG

Relevamiento del 8 de diciembre de 2026. En las seis normas analizadas hay **nueve hallazgos** entre las remisiones extraídas. Dos citan rótulos sin coincidencia, cinco remiten a artículos que el texto actualizado marca como derogados y dos citan decretos sin clave en el índice. Los fragmentos entre comillas conservan la redacción de la fuente. Se unificaron los espacios y saltos de línea del HTML. [Remisiones internas](../resultados/remisiones_internas.csv) · [Citas externas](../resultados/citas_externas.csv)

## Dos remisiones sin coincidencia literal

**1. Ley General de Sociedades, art. 386, inc. o) → art. 371.** El inciso dice «Hasta tanto se dicten leyes previstas en el artículo 371». En el texto actualizado, la nota del capítulo III conserva el alcance «arts. 367 a 383, inclusives» y remite al art. 3°, inc. b), de la Ley 26.994 (B.O. 08/10/2014). La derogación entró en vigencia el 01/08/2015. En esa franja ya no hay un encabezado individual para el art. 371. [Ley General de Sociedades, texto actualizado](https://www.argentina.gob.ar/normativa/nacional/ley-19550-25553/actualizacion) · [Ley 26.994, arts. 3° y 7°](https://www.argentina.gob.ar/normativa/nacional/ley-26994-235975/actualizacion)

La historia del número importa. En el texto ordenado por el Decreto 841/84 (B.O. 30/03/1984), el art. 371 empezaba con «La dirección y administración debe estar a cargo de una o más personas físicas». Ya entonces el inc. o) remitía al 371 al hablar de registros. La disposición sobre registros figura en el art. 388. Esa coincidencia temática orienta la lectura histórica. La prueba formal sólo identifica la remisión literal sin destino en el árbol actual. [Decreto 841/84, arts. 371, 386 y 388 del anexo](https://www.argentina.gob.ar/normativa/nacional/norma-78064/texto)

**2. Código Penal, art. 144 quinto → «144 tercero».** El artículo dice «Si se ejecutase el hecho previsto en el artículo 144 tercero». El encabezado de destino en el mismo texto es «ARTICULO 144 ter.-». El art. 1° de la Ley 23.097 empleó la denominación «144 tercero» y su art. 3° incorporó el 144 quinto (B.O. 29/10/1984). El extractor conserva la diferencia entre ambos rótulos. El hallazgo identifica esa diferencia de escritura. [Código Penal, texto actualizado](https://www.argentina.gob.ar/normativa/nacional/ley-11179-16546/actualizacion) · [Ley 23.097](https://www.argentina.gob.ar/normativa/nacional/ley-23097-27281/texto)

## Cinco remisiones a artículos derogados

El párrafo sobre decomiso del **art. 23 del Código Penal** cita «el artículo 213 ter y quáter». El art. 6° de la Ley 26.683 incorporó ese párrafo (B.O. 21/06/2011). La redacción comparte el número 213 entre dos sufijos. [Código Penal, art. 23](https://www.argentina.gob.ar/normativa/nacional/ley-11179-16546/actualizacion) · [Ley 26.683, art. 6°](https://www.argentina.gob.ar/normativa/nacional/ley-26683-183497/texto)

| Hallazgo | Remisión | Constancia del destino en el texto actualizado |
|---|---|---|
| 3 | Art. 23 → art. 213 ter | «Artículo derogado por art. 1° de la Ley N° 26.734» |
| 4 | Art. 23 → art. 213 quáter | «Artículo derogado por art. 2° de la Ley N° 26.734» |

La Ley 26.734 se publicó el 28/12/2011. Cada uno de sus dos primeros artículos deroga uno de los destinos. [Ley 26.734, arts. 1° y 2°](https://www.argentina.gob.ar/normativa/nacional/192137/texto)

El **art. 191 de la Ley de Contrato de Trabajo** conserva dos expresiones, «rige lo dispuesto en el artículo 174 de esta ley» y «rige lo dispuesto en los artículos 175 y 176 de esta ley». El art. 10 de la Ley 26.390 introdujo esa redacción (B.O. 25/06/2008). [Ley de Contrato de Trabajo, art. 191](https://www.argentina.gob.ar/normativa/nacional/ley-20744-25552/actualizacion) · [Ley 26.390, art. 10](https://www.argentina.gob.ar/normativa/nacional/ley-26390-141792/texto)

| Hallazgo | Remisión | Encabezado del destino en el texto actualizado |
|---|---|---|
| 5 | Art. 191 → art. 174 | «Art. 174. —» |
| 6 | Art. 191 → art. 175 | «Art. 175. —» |
| 7 | Art. 191 → art. 176 | «Art. 176. —» |

A cada encabezado le sigue la misma nota, «Artículo derogado por art. 207 de la Ley Nº 27.802 B.O. 6/3/2026». El art. 207 de la Ley de Modernización Laboral enumera expresamente los tres artículos. [Ley de Contrato de Trabajo, arts. 174 a 176](https://www.argentina.gob.ar/normativa/nacional/ley-20744-25552/actualizacion) · [Ley 27.802, art. 207](https://www.argentina.gob.ar/normativa/nacional/ley-27802-423680/texto)

## Dos decretos citados sin clave en el índice

El **art. 385 de la Ley General de Sociedades** contiene una lista de disposiciones derogadas. Las dos citas siguientes designan decretos completos, de modo que la búsqueda de destino se hace por tipo, número y año. [Ley General de Sociedades, art. 385](https://www.argentina.gob.ar/normativa/nacional/ley-19550-25553/actualizacion)

| Hallazgo | Cita textual del art. 385 | Clave buscada |
|---|---|---|
| 8 | «Decreto Nº 852 del 14 de octubre de 1955» | `decreto:852/1955` |
| 9 | «Decreto Nro. 3.329/63» | `decreto:3329/1963` |

Ninguna de las dos claves aparece al recorrer el catálogo descargado. Para el primero hay corroboración independiente en la edición del Boletín Oficial del 20/10/1955, que registra el Decreto 852/1955 sobre sociedades anónimas. Para el segundo, el texto ordenado de 1984 también reproduce la cita. La evidencia reunida para el 3.329/63 llega hasta esa mención. La cobertura declarada del catálogo abarca la primera sección del Boletín Oficial desde mayo de 1997 y agrega normativa anterior referenciada. [Boletín Oficial del 20/10/1955](https://www.boletinoficial.gob.ar/seccion/primera/19551020?rubro=10006) · [Decreto 841/84, art. 385 del anexo](https://www.argentina.gob.ar/normativa/nacional/norma-78064/texto) · [Cobertura de InfoLEG](https://datos.gob.ar/dataset/justicia-base-infoleg-normativa-nacional)

## Seis inversiones cronológicas en el catálogo nacional

En cada fila, InfoLEG registra que la norma de la izquierda modifica a la de la derecha, aunque su fecha de sanción es anterior. Los identificadores permiten ubicar las filas aun cuando una norma tenga varias denominaciones. La comparación usa fechas de **sanción**. Por sí sola no explica la historia legislativa de cada relación. [Datos del grafo](../resultados/grafo_infoleg.json)

| Norma modificatoria | ID | Sanción | Norma modificada | ID | Sanción |
|---|---:|---|---|---:|---|
| Ley 12.750 | 294692 | 18/08/1942 | Ley 13.205 | 295683 | 23/06/1948 |
| Decreto-ley 13.839 | 295462 | 15/05/1946 | Ley 12.908 | 43608 | 18/12/1946 |
| Decreto-ley 15.943 | 295522 | 01/06/1946 | Decreto-ley 333 | 20983 | 14/01/1958 |
| Decreto-ley 15.943 | 295522 | 01/06/1946 | Ley 19.803 | 119942 | 24/08/1972 |
| Decreto-ley 15.943 | 295522 | 01/06/1946 | Decreto-ley 13.128 | 185360 | 22/10/1957 |
| Ley 13.254 | 295721 | 15/09/1948 | Ley 14.184 | 245287 | 21/12/1952 |

Python recorrió las 378.002 relaciones distintas para seleccionar estos seis pares. Lean verificó la inversión de fechas en cada una de las seis filas emitidas. Para las 1.712 aristas del subgrafo de las seis normas, Lean verificó la lista completa y obtuvo cero inversiones.

## Identificadores y relaciones repetidos

Las 431.715 filas del catálogo corresponden a 427.012 identificadores distintos. Hay **4.523 identificadores** con más de una fila y **4.703 filas excedentes** si se conserva una por identificador. Los identificadores repetidos corresponden a 4.432 resoluciones, 89 disposiciones y 2 notas externas. En los actos conjuntos, varios organismos pueden figurar por separado. Por ejemplo, la Resolución Conjunta 54 (ID 235326) tiene una fila para la Secretaría de Comercio y otra para la Secretaría de Agricultura y Ganadería.

El grafo identifica cada norma por `id_norma` y cada relación por el par ordenado (modificatoria, modificada). La tabla de normas modificadas aporta 386.043 filas, con 8.041 repeticiones del mismo par. La tabla de modificatorias aporta 381.390 filas, con 3.388 repeticiones. Al quitar las repeticiones, ambas contienen exactamente los mismos 378.002 pares. Todos sus extremos tienen una ficha en el catálogo. El ordenamiento topológico de Kahn, ejecutado en Python, abarcó el grafo completo sin encontrar ciclos. [Catálogo y tablas de relaciones del Ministerio de Justicia](https://datos.gob.ar/dataset/justicia-base-infoleg-normativa-nacional) · [Cifras de la auditoría](../resultados/grafo_infoleg.json)
