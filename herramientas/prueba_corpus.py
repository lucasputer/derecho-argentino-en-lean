"""Pruebas de regresión para procedencia, versiones, cotejo y extracción del corpus."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import corpus_nacional as nacional
from cotejar_copias import cotejar, texto_oficial
from identificar_reformas import evidencia
from importar_archivo_web import identificar
from importar_bcra import coincide_encabezado
from importar_colecciones import ESQUEMA, fila, guardar_lote, id_de_ficha
from importar_veredicta import procesar_pagina


class CorpusNacional(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        carpeta = Path(temp.name)
        with (
            patch.object(nacional, "CARPETA", carpeta),
            patch.object(nacional, "BD", carpeta / "prueba.sqlite3"),
        ):
            self.db = nacional.abrir()
        self.addCleanup(self.db.close)
        self.db.executescript(ESQUEMA)
        self.db.execute("INSERT INTO normas VALUES(1,'Ley','123','1990-01-01','','Norma de prueba')")
        for version in nacional.VERSIONES:
            self.db.execute(
                "INSERT INTO versiones(id,version,enlace_catalogo) VALUES(1,?,?)",
                (version, nacional.ruta_oficial(1, version)),
            )

    def copia(self, version, texto, coleccion="archivo"):
        self.db.execute(
            "INSERT OR REPLACE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            fila(
                1,
                version,
                coleccion,
                "edición",
                "2020-01-01",
                "captura",
                "enlace de versión",
                "texto",
                "https://ejemplo.invalid",
                "1",
                texto,
                10,
            ),
        )

    def oficial(self, version, texto):
        return (
            f'<link rel="canonical" href="{nacional.BASE}{nacional.ruta_oficial(1, version)}">'
            f'<div class="infoleg-norma-body infoleg-mode-{version}">{texto}</div>'
        ).encode()

    def test_amplia_el_aviso_y_conserva_la_copia_publicada(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from urllib.robotparser import RobotFileParser

        self.copia("original", "Aviso publicado.")
        self.db.execute("UPDATE copias SET formato='aviso sintetizado publicado en PDF'")
        nacional.activar_copias(self.db, "original")
        reglas = RobotFileParser()
        reglas.parse([])
        with (patch.object(nacional, "reglas_del_portal", return_value=(reglas, 0)),
              patch.object(nacional, "turno"), redirect_stdout(StringIO()),
              patch.object(nacional, "descargar", side_effect=[
                  (404, b"", 0), (200, self.oficial("original", "<p>Síntesis: Artículo 1. Texto.</p>"), 0)])):
            nacional.ampliar_avisos(self.db)
        estado, detalle = self.db.execute("SELECT estado,detalle FROM versiones WHERE version='original'").fetchone()
        self.assertEqual(estado, "recuperado")
        self.assertIn("síntesis", detalle)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM copias").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT resultado FROM cotejos").fetchone()[0], "difiere")

    def test_numero_con_barra_usa_la_ruta_del_identificador(self):
        raiz = nacional.BASE + "/normativa/nacional/"
        for referencia in (None, raiz + "resolucion-s/n1-2012-198404"):
            self.assertEqual(
                nacional.url_por_nombre(198404, "original", "Resolución", "S/N1", "2012", referencia),
                raiz + "norma-198404/texto",
            )
        self.assertEqual(
            nacional.url_por_nombre(1, "actualizado", "Ley", "23", "2000", None),
            raiz + "ley-23-1/actualizacion",
        )

    def test_el_instrumento_completo_conserva_el_cotejo_con_la_sintesis(self):
        from types import SimpleNamespace

        from consultar_corpus import extraer

        nacional.guardar(self.db, 1, "original", self.oficial("original", "<p>Síntesis publicada.</p>"), "2026-12-09")
        self.copia("original", "Resolución completa y anexo.", "SSN - Kronos")
        self.db.execute("""UPDATE versiones SET estado='copia_fechada',
            detalle='La publicación de InfoLEG se identifica como síntesis.' WHERE version='original'""")
        cotejar(self.db)
        self.assertEqual(self.db.execute("SELECT cotejo FROM estado_copias").fetchone()[0], "difiere")
        consulta = SimpleNamespace(id=1, version="original", coleccion=None, accion="texto")
        self.assertEqual(extraer(self.db, consulta), "Síntesis publicada.")
        consulta.accion = "cuerpo"
        self.assertEqual(extraer(self.db, consulta), "Resolución completa y anexo.")

    def test_el_certificado_documental_se_invalida_si_cambia_la_copia(self):
        import csv
        import gzip
        import io
        import subprocess
        import sys
        from hashlib import sha256

        from certificar_corpus import version_herramientas
        from certificar_documentos import ESQUEMA as documentos
        from certificar_documentos import revision_documental
        from consultar_corpus import documentales_por_norma, exportar_versiones

        self.copia("original", "Texto archivado.")
        nacional.activar_copias(self.db, "original")
        self.db.execute(documentos)
        huella = self.db.execute("SELECT sha256 FROM copias WHERE id=1").fetchone()[0]
        self.db.execute(
            "INSERT INTO certificados VALUES(?,?,?,?,?,?,NULL)",
            (1, "original", huella, version_herramientas(), "revisar_estructura", "{}"),
        )
        modulo = b"import ArLaw.Documento\nnamespace Gen.Doc1Original\nend Gen.Doc1Original\n"
        self.db.execute(
            "INSERT INTO pruebas_documentales VALUES(?,?,?,?,?,?,?)",
            (1, "original", huella, revision_documental(), "verificado", '{"alcance":"texto_continuo"}', gzip.compress(modulo)),
        )
        inventario = io.StringIO()
        exportar_versiones(self.db, inventario)
        prueba = next(r for r in csv.DictReader(io.StringIO(inventario.getvalue())) if r["version"] == "original")
        self.assertEqual(prueba["sha256_modulo_lean"], sha256(modulo).hexdigest())
        self.db.commit()
        base = self.db.execute("PRAGMA database_list").fetchone()[2]
        exportado = subprocess.check_output([
            sys.executable, str(Path(__file__).with_name("consultar_corpus.py")),
            "--base", base, "lean", "1", "original",
        ])
        self.assertEqual(sha256(exportado).hexdigest(), prueba["sha256_modulo_lean"])
        self.assertEqual(prueba["huella_generador_lean"], revision_documental())
        self.assertEqual(len(list(documentales_por_norma(self.db, 1))), 1)
        self.copia("original", "Cuerpo corregido.")
        self.assertEqual(list(documentales_por_norma(self.db, 1)), [])
        salida = io.StringIO()
        exportar_versiones(self.db, salida, solo_pendientes=True)
        filas = {r["version"]: r for r in csv.DictReader(io.StringIO(salida.getvalue()))}
        self.assertEqual(filas["original"]["comprobacion"], "pendiente de prueba")
        self.assertEqual(filas["actualizado"]["comprobacion"], "sin texto")

    def test_orden_y_procedencia(self):
        self.copia("original", "Original")
        self.copia("indeterminada", "Histórico")
        nacional.activar_copias(self.db, "actualizado")
        self.assertEqual(nacional.cobertura(self.db), {v: {"pendiente": 1} for v in nacional.VERSIONES})
        self.copia("actualizado", "Tildes y espacios")
        nacional.activar_copias(self.db, "actualizado")
        self.assertEqual(nacional.cobertura(self.db)["actualizado"], {"copia_fechada": 1})
        with self.assertRaises(ValueError):
            nacional.guardar(self.db, 1, "actualizado", self.oficial("original", "Otro"), "hoy")

    def test_la_edicion_anterior_se_consulta_con_su_version_de_lean(self):
        from consultar_corpus import (
            EDICION_416,
            certificados_vigentes,
            productores_para_lectura,
        )

        self.copia("original", "Texto archivado.")
        nacional.activar_copias(self.db, "original")
        huella = self.db.execute("SELECT sha256 FROM copias").fetchone()[0]
        self.db.execute(
            "INSERT INTO certificados VALUES(?,?,?,?,?,?,NULL)",
            (1, "original", huella, EDICION_416.articulado[1], "verificado", "{}"),
        )
        lectura = productores_para_lectura(self.db)
        self.assertEqual(lectura.lean, "4.16.0")
        self.assertEqual(len(list(certificados_vigentes(self.db, 1, lectura))), 1)
        self.assertEqual(list(certificados_vigentes(self.db, 1)), [])
        self.copia("original", "Texto corregido.")
        self.assertEqual(list(certificados_vigentes(self.db, 1, lectura)), [])
        self.db.execute(
            "INSERT INTO certificados VALUES(?,?,?,?,?,?,NULL)",
            (1, "actualizado", huella, "productor desconocido", "verificado", "{}"),
        )
        self.assertNotEqual(productores_para_lectura(self.db), EDICION_416)

    def test_cotejo_invalida_huellas_y_distingue_versiones(self):
        self.copia("actualizado", "Artículo 1° Empléase.")
        self.copia("original", "Artículo 1° Empléase.")
        self.copia("indeterminada", "Otro texto")
        html = self.oficial("actualizado", "<p>Artículo 1°</p><p>Empléase.</p><script>omitido</script>")
        nacional.guardar(self.db, 1, "actualizado", html, "2026-12-01")
        self.assertEqual(cotejar(self.db), 2)
        estados = dict(self.db.execute("SELECT version,cotejo FROM estado_copias"))
        self.assertEqual(
            estados, {"original": "sin cotejar", "actualizado": "coincide", "indeterminada": "difiere"}
        )
        self.copia("actualizado", "Artículo 1° Suprímese.")
        self.assertEqual(
            self.db.execute("SELECT cotejo FROM estado_copias WHERE version='actualizado'").fetchone()[0],
            "sin cotejar",
        )
        self.assertEqual(cotejar(self.db, 1), 1)
        self.assertEqual(cotejar(self.db), 0)
        self.assertEqual(
            self.db.execute("SELECT cotejo FROM estado_copias WHERE version='actualizado'").fetchone()[0],
            "difiere",
        )

    def test_copia_con_pagina_oficial_que_solo_deriva_al_emisor(self):
        self.copia("original", "Texto completo del emisor.")
        nacional.guardar(self.db, 1, "original", self.oficial("original",
                         "Enlace autorizado por la entidad citada. Ver PDF."), "2026-12-09")
        cotejar(self.db)
        cotejo, fecha = self.db.execute("SELECT cotejo,consulta_oficial FROM estado_copias").fetchone()
        self.assertEqual((cotejo, fecha), ("sin texto comparable", "2026-12-09"))

    def test_antecedentes_y_cuadros_entran_en_el_cotejo(self):
        texto = self.oficial(
            "actualizado",
            "<p>Norma</p><div id='antecedentes'><table><tr><td>A</td><td>B</td></tr></table></div>",
        )
        self.assertEqual(texto_oficial(texto.decode()), "Norma A B")

    def test_nota_editorial_requiere_relacion_y_fecha(self):
        nota = "(Artículo sustituido por art. 35 de la Ley N° 23.697 B.O. 25/09/1989)"
        rel = {(66, "ley", "23697", "1989-09-25"): {"15"}}
        self.assertIn("InfoLEG 15", evidencia(66, nota, rel))
        self.assertIsNone(evidencia(66, nota.replace("25/09", "26/09"), rel))
        self.assertIsNone(evidencia(66, "Según la Ley N° 23.697 B.O. 25/09/1989", rel))
        self.assertIsNone(evidencia(67, nota, rel))

    def test_archivo_exige_enlace_de_version(self):
        url = nacional.BASE + "/normativa/nacional/ley-123-1"
        self.assertEqual(identificar(url + "/texto", {}), (1, "original"))
        self.assertIsNone(identificar(url, {}))
        self.assertIsNone(identificar(url.replace("www.argentina.gob.ar", "ejemplo.invalid") + "/texto", {}))

    def test_pagina_con_enlace_al_pdf_no_cuenta_como_texto(self):
        html = self.oficial(
            "original", "BANCO CENTRAL. ENLACE AUTORIZADO POR LA ENTIDAD CITADA. Comunicación A."
        )
        self.assertEqual(nacional.guardar(self.db, 1, "original", html, "2026-12-01"), "solo_enlace")
        self.copia("original", "Texto del PDF del emisor")
        nacional.activar_copias(self.db, "original")
        self.assertEqual(nacional.cobertura(self.db)["original"], {"copia_fechada": 1})

    def test_disposicion_con_barra_en_su_numero(self):
        self.assertEqual(id_de_ficha("/normativa/nacional/disposición-400/081-2001-143252"), 143252)
        self.assertIsNone(id_de_ficha("/normativa/nacional/disposición-400/081-2001-143252/texto"))

    def test_una_segunda_ficha_breve_conserva_el_articulado(self):
        self.copia("original", "Artículo 1. Documento completo.", "Boletín recopilado")
        adicional = fila(
            1,
            "original",
            "Boletín recopilado",
            "edición",
            "2026-06-03",
            "edición",
            "enlace único",
            "publicación con fórmula normativa",
            "",
            "1",
            "Comuníquese.",
            50,
        )
        guardar_lote(self.db, [adicional])
        original = self.db.execute("SELECT formato FROM copias WHERE id=1").fetchone()[0]
        self.assertEqual(original, "texto")

    def test_identidad_del_emisor(self):
        texto = 'BANCO CENTRAL DE LA REPÚBLICA ARGENTINA\n COMUNICACIÓN "A" 2820 16/12/98\nTexto'
        self.assertTrue(coincide_encabezado(texto, "A", "2820", "1998-12-16"))
        self.assertFalse(coincide_encabezado(texto, "B", "2820", "1998-12-16"))
        self.assertFalse(coincide_encabezado(texto, "A", "2820", "1998-12-17"))

    def test_edicion_digital_exige_identidad_unica_y_conserva_anexo(self):
        import gzip

        url = "https://veredicta.com.ar/leyes/ley-123"
        identidad = {
            "@type": "Legislation",
            "legislationType": "Ley",
            "legislationIdentifier": "Ley 123",
            "legislationDate": "1990-01-01",
            "legislationDateVersion": "2026-11-15",
            "url": url,
            "legislationJurisdiction": {"name": "Argentina"},
        }
        cabecera = '<title>Norma: texto actualizado</title><script type="application/ld+json">'
        datos = (
            cabecera
            + json.dumps({"@graph": [identidad, {"@type": "Legislation", "url": url + "-referencia"}]})
            + "</script>"
            '<article class="lx-art" data-n="anexo-i-1" id="art-anexo-i-1">'
            '<div class="lx-body"><p>Apruébase el texto.</p></div></article>'
        ).encode()
        clave = ("ley", "123", "1990-01-01")
        registro = procesar_pagina(datos, url, {clave: [(1, "Congreso")]}, {1})
        self.assertIn("ANEXO I\n\nArtículo 1.", gzip.decompress(registro[11]).decode())
        self.assertIsNone(procesar_pagina(datos, url, {clave: [(1, "Congreso"), (2, "Senado")]}, {1}))


if __name__ == "__main__":
    unittest.main()
