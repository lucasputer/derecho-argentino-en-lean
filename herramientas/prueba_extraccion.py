"""Pruebas de las grafías y notas editoriales que afectan los conteos del relevamiento."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import analizar_normas as normas


class ExtraccionDeNormas(unittest.TestCase):
    def test_undecimo_tiene_clave_y_remisiones_propias(self):
        html = """<div class="infoleg-norma-body">
            <p>DISPOSICIONES TRANSITORIAS</p>
            <p>Décima. Primera referencia.</p>
            <p>Undécimo. Rige lo dispuesto en el Artículo 99 inc. 4.</p>
            <p>Duodécima. Disposición siguiente.</p>
        </div>"""
        with TemporaryDirectory() as carpeta, patch.object(normas, "HTML_DIR", carpeta):
            Path(carpeta, "cn.html").write_text(html, encoding="utf-8")
            cn = dict(normas.CORE_STATUTES[0], html_file="cn.html")
            articulos = normas.parse_html_to_articles(cn)
        self.assertEqual([a.key for a in articulos], [f"transitorias:T{i}" for i in (10, 11, 12)])
        refs = normas.extract_internal_refs_from_article(articulos[1], 1, articulos, cn)
        self.assertEqual([(r.site, r.target) for r in refs], [("transitorias:T11", "cn:99")])

    def test_citas_por_numero_y_norma_de_origen(self):
        texto = ("La ley 19.550, la Ley N 11.719 y las leyes 15 y 48. "
                 "El decreto-ley 1.285/58 y el Decreto Ley 17.250/67. La ley 20.744.")
        claves = {"decreto-ley:1285/1958", "ley:17250"}
        refs = normas.extract_external_refs_from_text(texto, "cuerpo:1", {"ley_num": "20744"}, claves)
        self.assertCountEqual([r.target for r in refs], [
            "ley:19550", "ley:11719", "ley:15", "ley:48", "decreto-ley:1285/1958", "ley:17250",
        ])
        self.assertRegex(" de la Ley Nº 19.550", normas.EXT_OWNER_AFTER_RE)

    def test_nota_con_inciso_y_parentesis_interiores(self):
        nota = "(Inciso b) sustituido por art. 48 de la Ley Nº 27.802 B.O. 6/3/2026 (suplemento).)"
        bloque = ("Rige la ley 19.550. <<I>>(Inciso b) sustituido por art. 48 de la<</I>> "
                  "<<I>>Ley Nº 27.802<</I>> <<I>>B.O. 6/3/2026 (suplemento).)<</I>>")
        self.assertEqual(normas.strip_editorial_notes(bloque), ("Rige la ley 19.550.", [nota]))


if __name__ == "__main__":
    unittest.main()
