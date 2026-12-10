# Derecho argentino en Lean 4

Este proyecto permite seguir una remisión desde el artículo que la formula hasta el artículo o la norma que cita. La auditoría inicial cubre seis normas nacionales. La ampliación incorpora las versiones originales y actualizadas que enlaza el catálogo de InfoLEG, con procedencia y cotejo por copia.

En **3.928 artículos y disposiciones**, el relevamiento identifica **nueve hallazgos**. Hay dos remisiones sin coincidencia literal, cinco a artículos derogados y dos a decretos históricos ausentes del índice. La auditoría reproduce los pasajes, identifica las normas modificatorias y enlaza las fuentes oficiales. [Leer la auditoría](resultados/auditoria.md)

## Guía rápida

Podés leer la [auditoría de las seis normas](resultados/auditoria.md) en GitHub. Para consultar las **199.187 versiones** sin conexión, descargá la base SQLite de la [edición del 9 de diciembre de 2026](https://github.com/lucasputer/derecho-argentino-en-lean/releases/tag/v2026.12.09). La misma entrega incluye el inventario de fuentes y pruebas en CSV.

Con Python 3.11 o posterior y la CLI de GitHub (`gh`) autenticada en una cuenta con acceso, ejecutá estos comandos desde el directorio donde quieras guardar el proyecto.

```sh
gh repo clone lucasputer/derecho-argentino-en-lean
cd derecho-argentino-en-lean
mkdir -p data/nacional
gh release download v2026.12.09 --pattern corpus-nacional.sqlite3.gz --output data/nacional/corpus.sqlite3.gz
gzip -d data/nacional/corpus.sqlite3.gz
```

**Consultá una ley.** La Ley de Contrato de Trabajo 20.744 tiene el identificador **25552** en InfoLEG. La ficha muestra las fuentes y las versiones disponibles. El segundo comando abre el texto que se usó para verificar la versión actualizada.

```sh
python3 herramientas/consultar_corpus.py ficha 25552
python3 herramientas/consultar_corpus.py cuerpo 25552 actualizado | less
```

Para buscar otra ley por número, abrí la base en un lector de SQLite y ejecutá, por ejemplo, `SELECT id, titulo FROM normas WHERE tipo = 'Ley' AND numero = '20744';`. Usá el `id` de la fila para consultar su ficha.

**Repetí la prueba en Lean.** El repositorio usa Lean 4.36.0. La edición del 9 de diciembre conserva las pruebas hechas con Lean 4.16.0. La ficha y el informe de cobertura indican la versión del compilador correspondiente a esas pruebas. Con Elan instalado, estos comandos compilan el proyecto y vuelven a comprobar el módulo elegido con Lean 4.36.0. [Instalación de Elan](https://github.com/leanprover/elan)

```sh
lake build
python3 herramientas/consultar_corpus.py lean 25552 actualizado > data/nacional/ContratoDeTrabajo.lean
lake env lean data/nacional/ContratoDeTrabajo.lean
```

## Corpus nacional

El catálogo contiene **427.012 normas nacionales**. De ellas, **190.625** tienen al menos un enlace al texto y **236.387** sólo tienen ficha en esta edición. Hay **8.746 versiones actualizadas** y **190.441 versiones originales**. Una norma puede figurar en ambos grupos. La columna «tipo» del catálogo permite distinguir las leyes de las resoluciones, los decretos y los demás actos. [Catálogo del Ministerio de Justicia](https://datos.jus.gob.ar/es_AR/dataset/base-de-datos-legislativos-infoleg) · [Recuento fechado de la ampliación](resultados/cobertura_nacional.json) · [Copias cotejadas con InfoLEG, en CSV](resultados/cotejos_con_infoleg.csv)

Las dos etapas terminaron. Lean comprobó las **8.746 versiones actualizadas** y las **190.441 versiones originales** enlazadas por el catálogo. De las **199.187 versiones**, 162.391 tienen una prueba sobre el articulado y 36.796 tienen una prueba documental sobre el cuerpo conservado. Cada fila del inventario identifica el texto utilizado y el módulo de Lean que compiló. La Constitución ingresó con la auditoría inicial.

El cotejo específico de 41 avisos abreviados encontró que InfoLEG también los publicó en síntesis. Para seis de esas normas se recuperó y comprobó el instrumento completo de la Superintendencia de Seguros de la Nación. Para las otras 35, la prueba corresponde a la síntesis publicada. En 3.094 copias, la atribución al original surge de comparar ediciones históricas. La base registra además 218.725 copias sin cotejo directo con InfoLEG. El informe distingue las copias de las versiones, porque una versión puede tener varias fuentes.

| Qué querés saber | Dónde mirarlo |
|---|---|
| ¿De dónde salió el texto? | La ficha muestra la colección, la edición, la fecha, el significado de esa fecha, la URL y la huella SHA-256. Las distintas copias de una norma se conservan por separado. |
| ¿Es la versión original o una actualización? | La atribución indica si hay enlace de versión, una única opción en el catálogo o una nota de reforma corroborada. En este último caso se registra el ID de la norma modificatoria. La versión «indeterminada» queda disponible para consulta y fuera de ambos totales. |
| ¿Se cotejó con InfoLEG? | Cada copia figura como «sin cotejar», «coincide», «difiere» o «sin texto comparable». Cada cotejo identifica la versión oficial y la fecha de consulta. Si la página consultada sólo remite al emisor, la copia figura como «sin texto comparable». |
| ¿Qué incluye el cotejo? | Se compara el cuerpo visible completo, incluidos los antecedentes y los cuadros en HTML. Se normalizan Unicode y espacios. En Markdown se retiran marcas de encabezado, enlaces y negrita. La comparación conserva palabras, números, acentos y puntuación. Una diferencia puede deberse al formato, a omisiones o a una reforma. |
| ¿Qué pasó con los anexos? | Los anexos de la UNLu tienen URL, huella, páginas y cantidad de páginas con OCR cuando la colección informa esos datos. Puede haber anexos externos, imágenes o cuadros ausentes de una copia o de su transcripción. El cotejo del cuerpo tiene ese límite. |
| ¿Compiló en Lean? | «Verificado» indica que Lean comprobó el módulo para el texto y la versión de las herramientas registrados. Las normas con numeración repetida y las publicaciones sin articulado tienen una segunda prueba sobre el cuerpo conservado, indicada en «lean_documental». «Revisar prueba» conserva el diagnóstico de Lean. |

Para consultar la base local, el número que sigue al comando es el **identificador de InfoLEG**. Por ejemplo, el 25552 corresponde a la Ley de Contrato de Trabajo. La consulta de cobertura cuenta cada versión una sola vez aunque haya varias copias. Para consultar una entrega congelada, agregá `--base /ruta/corpus-nacional.sqlite3` antes de la acción. Podés abrir esa base y compilar los módulos exportados sin conexión.

```sh
python3 herramientas/consultar_corpus.py cobertura
python3 herramientas/consultar_corpus.py cotejos
python3 herramientas/consultar_corpus.py pendientes > data/nacional/pendientes.csv
python3 herramientas/consultar_corpus.py inventario > data/nacional/inventario.csv
python3 herramientas/consultar_corpus.py ficha 25552
python3 herramientas/consultar_corpus.py texto 25552 actualizado
python3 herramientas/consultar_corpus.py ficha 62
python3 herramientas/consultar_corpus.py texto 62 actualizado --coleccion 'Boletín recopilado'
```

### Fuentes de las copias fechadas

- El archivo **Boletín recopilado** conserva una ficha y, cuando se recuperó, el texto de la norma. Se descartan los registros cuyo texto repite el resumen. Se incorporan cuerpos con encabezado de artículo o fórmulas normativas reconocibles. Cuando el archivo repite una ficha, se da prioridad al registro con articulado. Una nota editorial permite identificar una actualización cuando coinciden el tipo, el número y la fecha de publicación de la modificatoria con una relación posterior registrada por InfoLEG. [Colección del 3 de junio de 2026](https://huggingface.co/datasets/marianbasti/boletin-oficial-argentina/tree/f5dffdf364bdd21ee1e1c0728ed0ea38392c0f6c) · [Código publicado por el recopilador](https://github.com/sandbox-ai/Boletin-Oficial-Argentina)
- **LawCodex**, **UNLu** e **IPFS-InfoLEG** aportan ediciones con enlace al texto original o actualizado. La UNLu conserva anexos y algunos documentos de IPFS tienen datos personales testados. [LawCodex](https://github.com/LawCodex/ar/tree/19f66ed4421b3b14b98bae6f68c09086ebd072de) · [UNLu](https://huggingface.co/datasets/LICDIA-UNLu/normativa-universitaria-argentina/tree/869c546c67b1f980f8ba8b496cf96f4171ddfec0) · [IPFS-InfoLEG](https://huggingface.co/datasets/endomorphosis/ipfs_argentina_laws/tree/e992b7726860196fef3807302d13f82fe8ad2c60)
- **Common Crawl** aporta capturas históricas de páginas oficiales. Se comprueban la URL, el código HTTP, la integridad de la captura WARC y la correspondencia con el catálogo. La ficha conserva la fecha, el archivo y la ubicación exacta del registro. Para **Internet Archive** se comprueban la fecha de captura y el enlace original que devuelve el archivo, además de la identidad de la página oficial. [Common Crawl](https://commoncrawl.org/get-started) · [API de Wayback Machine](https://archive.org/help/wayback_api.php)
- **Veredicta** publica ediciones del articulado con fecha de revisión. Se cruzan el tipo, el número y la fecha de sanción con el catálogo nacional. Si hay homónimas, se exige además que coincida el nombre del organismo emisor y quede una única norma. Se guarda el HTML por su huella y se distingue la transcripción de los artículos del texto con preámbulo y anexos. [Procedencia y frecuencia de revisión](https://veredicta.com.ar/leyes/acerca)
- El **Banco Central** publica sus comunicaciones en PDF. Se acepta el archivo emitido cuando la serie, el número y la fecha de su encabezado coinciden con InfoLEG. Cuando la página de InfoLEG enlaza expresamente al mismo PDF y coincide su número de serie, se registra también cualquier fecha que quedó sin corroborar. Se guarda el PDF con su huella y una transcripción para búsqueda. Las páginas procesadas por OCR quedan identificadas. Con la opción `--indices`, una serie omitida se recupera cuando hay una única coincidencia de número y fecha tanto en el catálogo como en los índices del Banco. La ficha enlaza la página del índice y conserva su huella. Si la serie impresa en el PDF difiere de la enlazada por InfoLEG, se exige además cotejar la serie, el número, la fecha y un pasaje con la página del Boletín. La ficha documenta ambos rótulos. [Buscador de comunicaciones del BCRA](https://www.bcra.gob.ar/buscador-de-comunicaciones/)

- El **Boletín Oficial** publica un PDF de la primera sección por edición, con su huella SHA-256. Se comprueba la huella y se identifica el aviso por los dos marcadores de publicación, el ejemplar, la página y los datos de la norma. La ficha permite volver al aviso impreso por el identificador del aviso o por su página. La base conserva también el tipo de publicación. Un aviso sintetizado conserva ese alcance. Si es la única copia, la acción `ampliar-avisos` consulta también la versión de InfoLEG. La cobertura cuenta por separado los casos donde el aviso sigue siendo la única fuente y las páginas que se identifican como síntesis en ese cotejo. Para las resoluciones sin número del Congreso se comprueban la Cámara, la fecha, la página y el resumen íntegro dentro de un único aviso delimitado del ejemplar. Para comunicaciones antiguas también se usan ejemplares de la colección histórica de Internet Archive. Se cotejan la identidad del ejemplar, su huella archivada, la página, la serie cuando está disponible y la fecha de la comunicación. En la Directiva 12/09 del MERCOSUR se revisó la transcripción de las dos imágenes del texto original. El ejemplar también reproduce la fe de erratas. [Transcripción y ubicación en el ejemplar](resultados/transcripciones/boletines.json) · [Ediciones oficiales con huella](https://otslist.boletinoficial.gob.ar/ots/) · [Colección histórica](https://archive.org/details/boletinoficialdelarepublicaargentina)
- Para seis resoluciones de la **Superintendencia de Seguros de la Nación** publicadas en síntesis, se recuperó el instrumento con sus considerandos y articulado de Kronos o de la Unión de Aseguradoras de Riesgos del Trabajo. Se cotejaron el identificador del documento, la fecha y la huella del PDF. Lean usa la transcripción del instrumento. La ficha conserva también la síntesis publicada. [Resolución 347/2025 completa en Kronos](https://kronos.ssn.gob.ar/Home/DescargarArchivo?idArchivo=3178390) · [Colección de la UART](https://www.uart.org.ar/juridico/resoluciones-ssn/)
- Dos **ediciones del 18 de abril de 2024** permiten contrastar la ficha que identificaba los botones de InfoLEG con el cuerpo que descargó el recopilador ese día. Si figuraban ambos botones, la atribución al original se marca como inferida y exige dos cuerpos diferentes y la misma identidad documental. El inventario conserva esa distinción y el estado de cotejo por separado. [Primera edición](https://huggingface.co/datasets/marianbasti/boletin-oficial-argentina/tree/fcef7614b0b07e1092031386506826169f69cdb4) · [Segunda edición](https://huggingface.co/datasets/marianbasti/boletin-oficial-argentina/tree/0428fe91dadbd2b10b937220502b235bb2feaf3c)
- La colección independiente **Normativa del MERCOSUR en texto** aporta copias en castellano de documentos con órgano, número, año y fecha de aprobación coincidentes. También se comprueban la identidad en el encabezado del cuerpo y la presencia de articulado. Se excluyen las versiones identificadas como fe de erratas. [Edición del 3 de diciembre de 2026](https://github.com/silvia-mov/normativa-mercosur/tree/86342963349515c55b8a13fef68841c8e43e2377) · [Buscador oficial del MERCOSUR](https://normas.mercosur.int/)

### Cómo reproducir la ampliación

Con Python 3.11 o posterior, podés importar las colecciones desde la raíz del proyecto después de descargar los CSV oficiales. Las fuentes, ediciones y huellas están en los importadores. Para el contenido en Parquet se usa DuckDB y para los archivos WARC se usa warcio. El importador de comunicaciones requiere `pdftotext` de Poppler. La base SQLite, los PDF y las capturas se guardan en `data/nacional/`.

```sh
python3 -m venv data/entorno
data/entorno/bin/python -m pip install duckdb warcio
python3 herramientas/corpus_nacional.py preparar
data/entorno/bin/python herramientas/importar_colecciones.py
data/entorno/bin/python herramientas/importar_archivo_web.py --version actualizado
python3 herramientas/importar_veredicta.py
python3 herramientas/recuperar_edicion_boletin.py
python3 herramientas/recuperar_originales_historicos.py
python3 herramientas/importar_mercosur.py
python3 herramientas/importar_boletin_ots.py
python3 herramientas/importar_boletines_historicos.py
python3 herramientas/importar_resoluciones_congreso.py
python3 herramientas/importar_wayback.py
data/entorno/bin/python herramientas/importar_archivo_web.py --version original
python3 herramientas/cotejar_copias.py
```

La descarga directa se reanuda desde la base y escribe el avance en `data/nacional/avance.json` aproximadamente cada cinco minutos de actividad. Respeta la espera del portal y registra los errores por documento. Con la descarga iniciada, el importador del BCRA puede esperar el turno de los originales y el verificador de Lean puede procesar los textos que vayan llegando. Los procesos de descarga y de certificación pueden ejecutarse en terminales separadas. Para los PDF escaneados del BCRA, la opción `--ocr spa` usa Tesseract con los datos de castellano instalados.

```sh
python3 herramientas/corpus_nacional.py descargar
python3 herramientas/corpus_nacional.py ampliar-avisos
python3 herramientas/importar_resoluciones_ssn.py
python3 herramientas/importar_bcra.py --esperar-actualizados --indices
export PATH="$HOME/.elan/bin:$PATH"
python3 herramientas/certificar_corpus.py --seguir
python3 herramientas/certificar_documentos.py --seguir
```

Si un certificado queda en «revisar prueba» por falta de memoria, podés repetirlo en forma individual con `python3 herramientas/reintentar_pruebas.py`. La opción `--memoria` fija el límite por proceso en MiB.

Con `python3 herramientas/consultar_corpus.py lean ID VERSION` podés exportar un módulo ya verificado y repetir la comprobación con `lake env lean`. El corpus abarca normativa nacional. En las normas incorporadas, el verificador de citas externas reconoce las claves del índice de leyes, decretos y decretos-leyes. Los datos de esta edición permiten contar las normas sin enlace y las versiones pendientes de recuperación. [Pruebas de procedencia y cotejo](herramientas/prueba_corpus.py)

### Documentos con numeración repetida o sin artículos

Una comunicación del BCRA puede estar organizada por puntos y páginas. En un anexo puede volver a aparecer el artículo 1°. El control documental conserva esas apariciones y sus posiciones en bytes UTF-8. El núcleo de Lean comprueba que los tramos cubren todo el cuerpo sin huecos, que el índice incluye cada aparición de artículo detectada y que los destinos informados corresponden a ese índice. Para las citas externas comprueba los límites declarados y el resultado del camino en el índice nacional. Durante la compilación, Lean abre además el cuerpo conservado y compara los comienzos de cada tramo y el texto literal de cada cita con su contexto. La fidelidad de la transcripción y la interpretación jurídica requieren consultar la fuente. [Modelo documental](ArLaw/Documento.lean) · [Pruebas de regresión](herramientas/prueba_documental.py)

Para los documentos extensos, las pruebas se dividen en bloques de hasta 32 tramos, grupos de rótulos o citas. El núcleo comprueba el contenido y la numeración de cada bloque, los enlaces entre bloques consecutivos y la igualdad entre el total de apariciones indexadas y el total de artículos detectados. Una prueba compone los intervalos y demuestra la cobertura sin huecos de todo el cuerpo. Lean ejecuta además el control del índice completo con los mismos datos. Cada certificado conserva la huella del texto y la de las herramientas que lo produjeron. El lector admite las revisiones compatibles enumeradas en el repositorio. [Prueba de composición](ArLaw/DocumentoPorBloques.lean) · [Revisiones admitidas](herramientas/revisiones_lean.py)

La consulta `cuerpo ID VERSION` exporta los bytes exactos usados para el control documental. La consulta `versiones` enumera todas las combinaciones de norma y versión. En la entrega, `versiones_y_pruebas.csv` indica la fuente elegida, la huella del texto y el resultado para cada una. Para cada prueba aprobada también figuran la revisión del generador y la huella SHA-256 del archivo Lean exportable. `pendientes.csv` lista los casos que requieren texto o comprobación. Ambos se incluyen en `inventario-de-copias.zip`. Para generar una entrega desde una base terminada, ejecutá `python3 herramientas/publicar_corpus.py --destino entrega`. La publicación comprueba las huellas de los archivos guardados y concilia los totales del CSV con los de la base.

## Seis normas de la auditoría inicial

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
- **Grafo de modificaciones.** Las seis normas y sus vecinas directas en ambos sentidos forman un subgrafo inducido de **887 normas y 1.712 relaciones**. Lean prueba que cada arista va de un rango mayor a uno menor y que ningún camino dirigido vuelve al punto de partida. También comprueba que no hay inversiones de fecha en el subgrafo. Para el catálogo completo, un programa en Lean lee los tres CSV, comprueba los extremos y la igualdad de las dos tablas de relaciones, y evalúa un certificado de rangos sobre las 378.002 aristas. El teorema `aciclicoSiDecrece` prueba que ese control excluye ciclos. El programa también identifica las seis inversiones de fecha y las compara con el informe. [Teorema general](ArLaw/Graph.lean) · [Certificados del relevamiento](Gen/InfolegGraph.lean) · [Verificador nacional en Lean](herramientas/verificar_grafo_nacional.lean) · [Resultado sobre los tres CSV](resultados/grafo_nacional_en_lean.txt)

Con Lean 4.36.0, la auditoría de los **38 teoremas generados** encontró uno libre de axiomas, uno que usa sólo `propext`, seis que usan `propext` y `Quot.sound` y 30 que también usan `Classical.choice`. Ninguno depende de `sorryAx` ni de `Lean.ofReduceBool`. El proyecto usa la biblioteca estándar de Lean. [Verificador de axiomas](herramientas/verificar_axiomas.lean)

## Qué comprueba Python y hasta dónde llega el relevamiento

Python lee el HTML oficial, reconoce los encabezados, clasifica artículos a partir de notas editoriales, extrae citas, arma el índice y calcula los caminos que recibe Lean. La fidelidad de esa extracción requiere cotejo con la fuente. Los textos argentinos están en HTML sin etiquetas específicas para cada remisión. Una cita implícita puede pasar inadvertida y una rúbrica puede quedar asociada al artículo anterior. Los rangos aportan sus extremos. La etiqueta «vigente» expresa la clasificación del extractor según el texto publicado. [Extractor](herramientas/analizar_normas.py)

El catálogo nacional completo tiene **431.715 filas y 427.012 identificadores distintos** e incluye también resoluciones, disposiciones y otros actos administrativos. Python cruza las dos tablas oficiales de modificaciones, comprueba sus extremos y recorre las **378.002 relaciones distintas**. Encuentra cero ciclos y seis pares cuya fecha de sanción parece invertida. El verificador independiente en Lean reproduce el barrido sobre los tres CSV de esa edición. [Resultados del grafo](resultados/grafo_infoleg.json)

El Código Civil y Comercial incluye la ley aprobatoria y el anexo I. El anexo II contiene textos sustitutivos de otras leyes y queda fuera de su articulado. Para la normativa anterior a mayo de 1997, InfoLEG incorpora antecedentes referenciados con cobertura parcial. Los decretos 852/1955 y 3.329/1963 ilustran ese límite. [Ley 26.994](https://www.argentina.gob.ar/normativa/nacional/ley-26994-235975/actualizacion) · [Alcance declarado por InfoLEG](https://datos.gob.ar/dataset/justicia-base-infoleg-normativa-nacional)

El alcance es estructural. La interpretación jurídica, los efectos de una derogación y el derecho provincial quedan fuera de la formalización. En el CSV hay 8.925 filas con `texto_actualizado`, que corresponden a 8.746 normas distintas. Cinco están entre las seis relevadas. La Constitución usa la página de texto oficial de la Ley 24.430. Las **8.741 restantes** corresponden a la ampliación nacional descrita arriba.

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
lake env lean --run herramientas/verificar_grafo_nacional.lean
```

El portal puede cambiar los metadatos y el marcado fuera del texto legal entre dos descargas. El cotejo de bloques conserva el orden, el texto y las marcas de cursiva que usa el extractor. Una diferencia señala qué fuente revisar antes de comparar resultados. Las rutas del traspaso `./tools/fetch_data.sh`, `python3 tools/generate.py` y `results/core_audit.md` apuntan a los mismos archivos. Git incluye los módulos generados y los resultados. Las descargas se guardan en `data/` y la compilación en `.lake/`.
