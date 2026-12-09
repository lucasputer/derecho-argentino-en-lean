# Derecho argentino en Lean 4

Este proyecto permite seguir una remisión desde el artículo que la formula hasta el artículo o la norma que cita. Releva seis normas nacionales y usa el catálogo oficial de InfoLEG para identificar leyes, decretos y decretos-leyes. Toma como antecedente el proyecto de derecho federal canadiense en Lean. [Proyecto canadiense](https://github.com/richardsondx/lean-canadian-law)

En **3.928 artículos y disposiciones**, el relevamiento identifica **nueve hallazgos**. Hay dos remisiones sin coincidencia literal, cinco a artículos derogados y dos a decretos históricos ausentes del índice. La auditoría reproduce los pasajes, identifica las normas modificatorias y enlaza las fuentes oficiales. [Leer la auditoría](resultados/auditoria.md)

## Normas y resultados

Las columnas de remisiones y citas cuentan apariciones extraídas. Una frase que menciona dos destinos puede generar dos registros. Los artículos se identifican por contexto y rótulo. Por ejemplo, el art. 1° de la Ley 26.994 y el art. 1° del Código que aprueba tienen claves distintas.

| Norma y texto oficial | Artículos y disposiciones | Derogados | Subdivisiones | Remisiones internas | Sin artículo | A derogados | Citas externas | Sin clave |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Constitución Nacional y Ley 24.430](https://www.argentina.gob.ar/normativa/nacional/ley-24430-804/texto) | 151 | 0 | 71 | 37 | 0 | 0 | 1 | 0 |
| [Código Civil y Comercial y Ley 26.994](https://www.argentina.gob.ar/normativa/nacional/ley-26994-235975/actualizacion) | 2.684 | 4 | 1.695 | 330 | 0 | 0 | 41 | 0 |
| [Código Penal, Ley 11.179](https://www.argentina.gob.ar/normativa/nacional/ley-11179-16546/actualizacion) | 396 | 20 | 366 | 233 | 1 | 2 | 20 | 0 |
| [Ley de Contrato de Trabajo 20.744](https://www.argentina.gob.ar/normativa/nacional/ley-20744-25552/actualizacion) | 293 | 10 | 78 | 142 | 0 | 3 | 16 | 0 |
| [Ley General de Sociedades 19.550](https://www.argentina.gob.ar/normativa/nacional/ley-19550-25553/actualizacion) | 367 | 2 | 329 | 225 | 1 | 0 | 25 | 2 |
| [Ley Nacional de Procedimientos Administrativos 19.549](https://www.argentina.gob.ar/normativa/nacional/ley-19549-22363/actualizacion) | 37 | 0 | 89 | 13 | 0 | 0 | 5 | 0 |
| **Total** | **3.928** | **36** | **2.628** | **980** | **2** | **5** | **108** | **2** |

El extractor clasificó 3.892 unidades como vigentes, 36 como derogadas y ninguna como observada. Los seis árboles tienen cero claves de artículo repetidas. La cifra de 151 para la Constitución comprende 130 artículos permanentes, 17 disposiciones transitorias y los 4 artículos de la ley que ordenó publicar el texto. [Conteos en JSON](resultados/conteos.json)

La disposición rotulada «Undécimo» tiene su propia clave, `transitorias:T11`. Se reconocen citas en singular y plural, como «ley 19.550» y «Leyes Nros. 23.660 y 23.661». Al separar esas citas de las remisiones internas y de las notas editoriales, los conteos preliminares de 3.927 unidades, 988 remisiones internas y 78 citas externas pasaron a los de la tabla.

## Qué verifica Lean

- **Artículos.** El núcleo de Lean 4 comprueba el orden estricto de las claves de cada árbol. Para cada remisión interna, recorre el camino propuesto y compara el rótulo de destino. Para los destinos encontrados, comprueba el estado consignado en los datos. Los teoremas dan las listas exactas de discrepancias del modelo. [Modelo de normas y artículos](ArLaw/Basic.lean) · [Pruebas del Código Penal](Gen/CodigoPenal.lean)
- **Índice de citas.** El árbol contiene **102.948 claves canónicas** de la edición utilizada, correspondientes a 27.346 leyes, 73.142 decretos y 2.460 decretos-leyes. Una coincidencia prueba que la clave pertenece al árbol. Ante una discrepancia, Lean comprueba que el camino aportado no devuelve esa clave. La búsqueda exhaustiva en los datos de origen la hace Python. [Índice en Lean](ArLaw/Index.lean)
- **Grafo de modificaciones.** Las seis normas y sus vecinas directas en ambos sentidos forman un subgrafo inducido de **887 normas y 1.712 relaciones**. Lean prueba que cada arista va de un rango mayor a uno menor y que ningún camino dirigido vuelve al punto de partida. También comprueba que no hay inversiones de fecha en el subgrafo. Para el catálogo completo verifica individualmente los seis pares invertidos seleccionados por Python. [Teorema general](ArLaw/Graph.lean) · [Certificados del relevamiento](Gen/InfolegGraph.lean)

Las pruebas usan Lean 4.16.0 sin Mathlib. En los **38 teoremas generados** no aparecen `sorryAx` ni `Lean.ofReduceBool`. De esos teoremas, 33 están libres de axiomas, cuatro usan `propext` y la prueba de aciclicidad del subgrafo usa `propext` y `Quot.sound`. [Verificador de axiomas](herramientas/verificar_axiomas.lean)

## Qué comprueba Python y hasta dónde llega el relevamiento

Python lee el HTML oficial, reconoce los encabezados, clasifica artículos a partir de notas editoriales, extrae citas, arma el índice y calcula los caminos que recibe Lean. La fidelidad de esa extracción requiere cotejo con la fuente. Los textos argentinos están en HTML sin etiquetas específicas para cada remisión. Una cita implícita puede pasar inadvertida y una rúbrica puede quedar asociada al artículo anterior. Los rangos aportan sus extremos. La etiqueta «vigente» expresa la clasificación del extractor según el texto publicado. [Extractor](herramientas/analizar_normas.py)

El catálogo nacional completo tiene **431.715 filas y 427.012 identificadores distintos** e incluye también resoluciones, disposiciones y otros actos administrativos. Python cruza las dos tablas oficiales de modificaciones, comprueba sus extremos y recorre las **378.002 relaciones distintas**. Encuentra cero ciclos y seis pares cuya fecha de sanción parece invertida. La exhaustividad de ese barrido depende del programa y de la edición descargada. [Resultados del grafo](resultados/grafo_infoleg.json)

El Código Civil y Comercial incluye la ley aprobatoria y el anexo I. El anexo II contiene textos sustitutivos de otras leyes y queda fuera de su articulado. Para la normativa anterior a mayo de 1997, InfoLEG incorpora antecedentes referenciados con cobertura parcial. Los decretos 852/1955 y 3.329/1963 ilustran ese límite. [Ley 26.994](https://www.argentina.gob.ar/normativa/nacional/ley-26994-235975/actualizacion) · [Alcance declarado por InfoLEG](https://datos.gob.ar/dataset/justicia-base-infoleg-normativa-nacional)

El alcance es estructural. La interpretación jurídica, los efectos de una derogación y el derecho provincial quedan fuera de la formalización. En el CSV hay 8.925 filas con `texto_actualizado`, que corresponden a 8.746 normas distintas. Cinco están entre las seis relevadas. La Constitución usa la página de texto oficial de la Ley 24.430. Por eso quedan **8.741 normas con texto actualizado** fuera de esta edición.

## Cómo reproducir la verificación

Desde la raíz del repositorio, con Elan y la versión indicada en `lean-toolchain`, podés verificar los módulos incluidos sin descargar el catálogo ni instalar dependencias de Python.

```sh
export PATH="$HOME/.elan/bin:$PATH"
lake build
lake env lean herramientas/verificar_axiomas.lean
```

Para repetir la extracción necesitás Python 3, Bash, curl y unzip. La copia auditada usa los tres CSV publicados por el Ministerio de Justicia el 02/12/2026 y los seis HTML oficiales consultados el 08/12/2026. Las fuentes en línea se actualizan. Las huellas SHA-256 identifican los tres CSV completos y los bloques del cuerpo de los seis textos oficiales que lee el extractor. [Metadatos oficiales de la edición](https://datos.jus.gob.ar/api/3/action/package_show?id=d9a963ea-8b1d-4ca3-9dd9-07a4773e8c23) · [Huellas de los archivos](resultados/fuentes.sha256)

```sh
./herramientas/descargar_datos.sh
python3 herramientas/huellas_fuentes.py | diff - resultados/fuentes.sha256
python3 herramientas/prueba_extraccion.py
python3 herramientas/generar.py
lake build
lake env lean herramientas/verificar_axiomas.lean
```

El portal puede cambiar los metadatos y el marcado fuera del texto legal entre dos descargas. El cotejo de bloques conserva el orden, el texto y las marcas de cursiva que usa el extractor. Una diferencia señala qué fuente revisar antes de comparar resultados. Las rutas del traspaso `./tools/fetch_data.sh`, `python3 tools/generate.py` y `results/core_audit.md` apuntan a los mismos archivos. Git incluye los módulos generados y los resultados. Las descargas se guardan en `data/` y la compilación en `.lake/`.
