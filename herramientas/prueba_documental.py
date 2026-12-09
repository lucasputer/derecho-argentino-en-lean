"""Pruebas de regresión de la lectura histórica y de los certificados posicionales."""

import gzip
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess

from estructura_documental import marcas, modulo
from importar_bcra import coincide_encabezado, serie_enlazada
from importar_boletin_ots import avisos
from importar_boletines_historicos import avisos as avisos_archivados
from datetime import date
from importar_mercosur import original
from importar_resoluciones_congreso import buscar as buscar_resoluciones
from indices_bcra import claves as claves_del_indice, indices_para
from recuperar_originales_historicos import atribuir
from certificar_corpus import comprobar
from importar_archivo_web import identificar
from recuperar_edicion_boletin import cuerpo_publicado, version_capturada


class PruebaDocumental(unittest.TestCase):
    def test_el_primer_enlace_historico_distingue_original_y_actualizado(self):
        r = {"url_in_articles": [], "summary": "Datos\nTexto completo de la norma", "full_text": "cuerpo"}
        self.assertEqual(version_capturada(r), "original")
        r["summary"] += "\nTexto actualizado de la norma"
        self.assertEqual(version_capturada(r), "actualizado")
        del r["url_in_articles"]
        self.assertIsNone(version_capturada(r))

    def test_el_enlace_al_emisor_y_la_ficha_no_son_cuerpo(self):
        s = "ENLACE AUTORIZADO POR LA ENTIDAD CITADA. " + "Artículo 1. Comuníquese. " * 5
        self.assertIsNone(cuerpo_publicado({"summary": "Ficha", "full_text": s}))
        self.assertIsNone(cuerpo_publicado({"summary": s, "full_text": s}))

    def test_conserva_duplicados_y_anexos_sin_convertir_la_cita_en_articulo(self):
        s = (
            'Artículo 1°.- Sustitúyese el artículo 1° de la Ley 19.550.  "ARTÍCULO 1°.- Texto citado."'
            "\nArtículo 1°.- Segundo rótulo.\nANEXO II\nArtículo 1°.- Texto del anexo."
        )
        self.assertEqual(
            [r for _, c, r in marcas(s) if c == "artículo"], ["cuerpo:1", "cuerpo:1", "anexo ii:1"]
        )
        detalle, fuente = modulo(
            {
                "estado": "copia_fechada",
                "id": 1,
                "version": "original",
                "tipo": "Resolución",
                "numero": "1",
                "fecha": "1990-01-01",
                "huella_texto": "abc",
            },
            {},
            s,
        )
        self.assertEqual(detalle["rotulos_repetidos"], ["cuerpo:1"])
        self.assertEqual(detalle["citas_externas_con_ventana"], 1)
        self.assertEqual(detalle["bytes_del_cuerpo"], len(s.encode()))
        self.assertIn("repeticionesExactas", fuente)

    def test_un_texto_continuo_no_adquiere_articulos_ficticios(self):
        s = "Téngase por Ley de la Nación Nº 25.659, cúmplase y publíquese."
        detalle, _ = modulo(
            {
                "estado": "copia_fechada",
                "id": 2,
                "version": "original",
                "tipo": "Decreto",
                "numero": "3",
                "fecha": "2002-01-01",
                "huella_texto": "abc",
            },
            {},
            s,
        )
        self.assertEqual(detalle["alcance"], "texto_continuo")
        self.assertEqual(detalle["articulos"], 0)
        self.assertEqual(detalle["citas_externas_con_ventana"], 1)

    def test_indice_bancario_respeta_el_ano_y_la_pagina_de_emision(self):
        s = 'B10870 22.10.14 Referencia\fA 5570 3.11.2014 Otra referencia\nB9999 03.11.2015 Otro año'
        self.assertEqual(list(claves_del_indice(s, 2014)), [
            (("10870", "2014-10-22"), ("B", 1)), (("5570", "2014-11-03"), ("A", 2))])
        html = '<a href="/archivos/Pdfs/Indices2014.pdf">2014</a><option value="/archivos/Pdfs/ind0126.pdf">'
        self.assertEqual(len(list(indices_para(html, {"2014-10-22"}))), 1)

    def test_resolucion_sin_numero_exige_el_aviso_y_una_ficha_unica(self):
        pagina = ("Primera Sección BOLETIN OFICIAL Nº 32.517 12\n#I27I#\nHonorable Cámara de Diputados\n"
                  "Resolución S/N\nBs. As., 24/10/2012\nArtículo 1° — Declarar la validez del decreto "
                  "2.111 de fecha 30 de diciembre de 2010.\n#F27F#")
        ficha = {"id_norma": "3", "numero_boletin": "32517", "pagina_boletin": "12",
                 "fecha_boletin": "2012-11-07", "fecha_sancion": "2012-10-24",
                 "organismo_origen": "HONORABLE CAMARA DE DIPUTADOS DE LA NACION",
                 "texto_resumido": "DECLARAR LA VALIDEZ DEL DECRETO 2111 DE FECHA 30 DE DICIEMBRE DE 2010."}
        self.assertEqual([r[:2] for r in buscar_resoluciones(pagina, [ficha])], [(3, "27")])
        self.assertFalse(list(buscar_resoluciones(pagina, [ficha, dict(ficha, id_norma="4")])))
        self.assertFalse(list(buscar_resoluciones(pagina.replace("#F27F#", "#F28F#"), [ficha])))

    def test_cabecera_espaciada_del_banco_central(self):
        s = 'C O M U N I C A C I O N    " B "  6137      I 01/04/97\n A LAS ENTIDADES'
        self.assertTrue(coincide_encabezado(s, "B", "6137", "1997-04-01"))
        self.assertFalse(coincide_encabezado(s, "B", "6138", "1997-04-01"))

    def test_aviso_del_boletin_exige_marcas_fecha_pagina_e_identidad_unica(self):
        texto = (
            "Portada\f  BOLETÍN OFICIAL Nº 36.042 - Primera Sección   2\n#I77I#\n"
            "MINISTERIO\nResolución 91/2026\nCiudad de Buenos Aires, 29/07/2026\n"
            "Artículo 1. Comuníquese.\ne. 30/11/2026 N° 82/26 v. 30/11/2026\n#F77F#"
        )
        llave = ("2026-11-30", "36042", "resolucion", "91", "2026-07-29")

        def buscar(t, candidatos):
            return list(avisos(t, llave[0], "a" * 64, {llave: candidatos}))

        filas = buscar(texto, {12: {2}})
        self.assertEqual([r[0] for r in filas], [12])
        self.assertIn("Artículo 1", gzip.decompress(filas[0][11]).decode())
        self.assertEqual(buscar(texto, {12: {3}}), [])
        self.assertEqual(buscar(texto, {12: {2}, 13: {2}}), [])
        self.assertEqual(buscar(texto.replace("#F77F#", "#F78F#"), {12: {2}}), [])
        self.assertEqual(buscar(texto.replace("e. 30/11", "e. 29/11"), {12: {2}}), [])

    def test_original_historico_requiere_identidad_y_boton_contemporaneos(self):
        identidad = dict(
            url="/normativa/nacional/resolucion-1-2",
            date="1990-01-01",
            entity="Ministerio",
            name="Resolución 1",
            title="Ejemplo",
        )
        fuente = "Artículo 1. Apruébase el texto que forma parte de la presente resolución. " * 3
        antes = dict(identidad, content=fuente)
        despues = dict(identidad, summary="Texto completo de la norma", full_text=fuente)
        self.assertIn("único", atribuir(antes, despues))
        self.assertIsNone(atribuir(antes, dict(despues, date="1990-01-02")))
        dos = dict(despues, summary="Texto completo de la norma\nTexto actualizado de la norma")
        self.assertIsNone(atribuir(antes, dos))
        self.assertIn("inferido", atribuir(antes, dict(dos, full_text=fuente + "Actualización.")))

    def test_solo_un_enlace_al_emisor_dentro_del_cuerpo_identifica_la_serie(self):
        a = '<a href="http://www.bcra.gov.ar/pdfs/comytexord/B6137.pdf">Comunicación</a>'
        cuerpo = f'<div class="infoleg-norma-body">{a}</div>'
        self.assertEqual(serie_enlazada(cuerpo, "6137"), "B")
        self.assertIsNone(serie_enlazada(a, "6137"))
        self.assertIsNone(serie_enlazada(cuerpo, "6138"))
        self.assertIsNone(serie_enlazada(cuerpo.replace("bcra.gov.ar", "ejemplo.invalid"), "6137"))

    def test_aviso_historico_distingue_fecha_pegada_al_numero_y_siguiente_carta(self):
        cabecera = "13 de marzo de 2001 23 BOLETIN OFICIAL Nº 29.607 1ª Sección\n"
        cuerpo = (
            "BANCO CENTRAL DE LA REPUBLICA ARGENTINA\nCOMUNICACION“B”6824.28/02/01.\n"
            "A LAS ENTIDADES FINANCIERAS:\nTexto de la primera carta.\n"
        )
        otro = (
            "BANCO CENTRAL DE LA REPUBLICA ARGENTINA\nCOMUNICACION “C” 1725 (01/03/01)\n"
            "Otra norma.\ne. 13/3 Nº 344.787 v. 13/3/2001"
        )
        encontrados = list(avisos_archivados(cabecera + cuerpo + otro, date(2001, 3, 13), "29607"))
        self.assertEqual([(r[1], r[2], r[5]) for r in encontrados], [(6824, 28, None), (1725, 1, "344.787")])
        self.assertNotIn("Otra norma", encontrados[0][-1])
        self.assertEqual(list(avisos_archivados(cabecera + cuerpo + otro, date(2001, 3, 13), "29606")), [])

    def test_mercosur_exige_numero_y_rechaza_fe_de_erratas(self):
        s = (
            "Archivo original: DIR_123.docx\n"
            + "-" * 70
            + "\nMERCOSUR/CCM/DIR. Nº 12/25\nArtículo 1. Apruébase."
        )
        self.assertIsNotNone(original(s, "CCM/DIR", 12, 2025))
        self.assertIsNone(original(s, "CCM/DIR", 11, 2025))
        self.assertIsNone(original(s.replace("_123.docx", "_FE_123.docx"), "CCM/DIR", 12, 2025))

    def test_una_interrupcion_silenciosa_de_lean_no_aprueba_el_lote(self):
        for codigo, salida in [(-9, ""), (0, ""), (1, "VERIFICACION_TERMINADA\n")]:
            with patch(
                "certificar_corpus.ejecucion_lean.ejecutar",
                return_value=CompletedProcess([], codigo, salida, ""),
            ):
                self.assertTrue(comprobar("example : True := True.intro"))
        with patch(
            "certificar_corpus.ejecucion_lean.ejecutar",
            return_value=CompletedProcess([], 0, "VERIFICACION_TERMINADA\n", ""),
        ):
            self.assertEqual(comprobar("example : True := True.intro"), "")

    def test_lean_rechaza_un_archivo_alterado_y_un_indice_incompleto(self):
        from corpus_nacional import RAIZ
        from generar import lean_str

        with TemporaryDirectory() as carpeta:
            p = Path(carpeta) / "fuente.txt"
            texto = "Artículo 1. Primera aparición.\nArtículo 1. Segunda aparición."
            p.write_bytes(texto.encode())
            r = dict(
                id=1,
                tipo="Resolución",
                numero="2",
                fecha="2026-01-01",
                huella_texto="prueba",
                version="original",
            )
            det, codigo = modulo(r, {}, texto)
            n = "Gen.Doc1Original"
            prueba = f"\n#eval ArLaw.Documento.comprobarFuente {lean_str(str(p))} {det['bytes_del_cuerpo']} {n}.tramos {n}.citas\n"
            axiomas = "".join(
                f"\n#print axioms {n}.{nombre}"
                for nombre in (
                    "coberturaSinHuecos",
                    "indiceDeCadaAparicion",
                    "repeticionesExactas",
                    "destinosPorRotulo",
                    "limitesEIndiceDeLasCitas",
                )
            )

            def lean(s):
                return subprocess.run(
                    ["lake", "env", "lean", "--stdin"],
                    cwd=RAIZ,
                    input=s,
                    text=True,
                    timeout=90,
                    capture_output=True,
                )

            ok = lean(codigo + prueba + axiomas)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertNotIn("sorryAx", ok.stdout)
            self.assertNotIn("Lean.ofReduceBool", ok.stdout)
            p.write_bytes(("X" + texto[1:]).encode())
            rechazo = lean(codigo + prueba)
            self.assertNotEqual(rechazo.returncode, 0)
            self.assertIn("El testigo no corresponde", rechazo.stdout + rechazo.stderr)
            truncado = codigo.replace("[(0, 0), (1, ", "[(1, ")
            self.assertNotEqual(truncado, codigo)
            self.assertNotEqual(lean(truncado).returncode, 0)

    def test_los_bloques_prueban_cobertura_y_rechazan_una_aparicion_inventada(self):
        from corpus_nacional import RAIZ
        from ejecucion_lean import ejecutar

        r = dict(
            id=4, tipo="Resolución", numero="2", fecha="2020-01-01", huella_texto="prueba", version="original"
        )
        texto = "\n".join(f"Artículo {i % 30 + 1}. Tramo {i}." for i in range(37))
        detalle, fuente = modulo(r, {}, texto, por_bloques=True)
        self.assertEqual(detalle["articulos"], 37)
        self.assertIn("cubrenAlUnir cobertura0", fuente)
        orden = ["lake", "env", "lean", "--stdin", "-j1"]
        ok = ejecutar(
            orden, cwd=RAIZ, input=fuente + "\n#print axioms Gen.Doc4Original.coberturaSinHuecos", timeout=60
        )
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertNotIn("sorryAx", ok.stdout)
        mala = fuente.replace("[(0, 0),", "[(1, 0),")
        self.assertNotEqual(mala, fuente)
        error = ejecutar(orden, cwd=RAIZ, input=mala, timeout=60)
        self.assertNotEqual(error.returncode, 0)

    def test_el_vencimiento_del_verificador_termina_tambien_el_proceso_hijo(self):
        import sys
        from ejecucion_lean import ejecutar

        with TemporaryDirectory() as carpeta:
            archivo = Path(carpeta) / "pid"
            codigo = (
                "import pathlib,subprocess,sys,time; "
                "p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(15)']); "
                "pathlib.Path(sys.argv[1]).write_text(str(p.pid));time.sleep(15)"
            )
            with self.assertRaises(subprocess.TimeoutExpired):
                ejecutar([sys.executable, "-c", codigo, str(archivo)], cwd=carpeta, input="", timeout=1.5)
            estado = subprocess.run(
                ["ps", "-p", archivo.read_text(), "-o", "stat="], capture_output=True, text=True
            )
            self.assertTrue(estado.returncode != 0 or estado.stdout.strip().startswith("Z"))

    def test_una_captura_legacy_exige_el_archivo_exacto_del_catalogo(self):
        ruta = "/infolegInternet/anexos/0-4999/15/norma.htm"
        enlaces = {ruta: (15, "original")}
        self.assertEqual(identificar("http://infoleg.mecon.gov.ar" + ruta, enlaces), (15, "original"))
        self.assertIsNone(identificar("http://ejemplo.invalid" + ruta, enlaces))
        self.assertIsNone(identificar("http://infoleg.mecon.gov.ar" + ruta.replace("norma", "texact"), enlaces))


if __name__ == "__main__":
    unittest.main()
