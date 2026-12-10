"""Compara el texto visible de cada copia con una descarga identificada del portal oficial."""

import gzip
import re
import unicodedata
from hashlib import sha256
from html.parser import HTMLParser

from corpus_nacional import abrir


class CuerpoVisible(HTMLParser):
    """Extrae todo el cuerpo, incluidos cuadros y antecedentes, sin navegación del portal."""

    separadores = frozenset(
        ["article", "blockquote", "br", "caption", "dd", "div", "dl", "dt", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "li", "ol", "p", "pre", "table", "td", "th", "tr", "ul"]
    )

    def __init__(self):
        super().__init__()
        self.nivel = 0
        self.oculto = 0
        self.partes = []

    def handle_starttag(self, etiqueta, atributos):
        if not self.nivel:
            if etiqueta == "div" and "infoleg-norma-body" in (dict(atributos).get("class") or "").split():
                self.nivel = 1
            return
        if etiqueta == "div":
            self.nivel += 1
        if etiqueta in ("script", "style"):
            self.oculto += 1
        if etiqueta in self.separadores:
            self.partes.append("\n")

    def handle_endtag(self, etiqueta):
        if self.nivel:
            if etiqueta in self.separadores:
                self.partes.append("\n")
            if etiqueta == "div":
                self.nivel -= 1
            if etiqueta in ("script", "style"):
                self.oculto = max(0, self.oculto - 1)

    def handle_data(self, datos):
        if self.nivel and not self.oculto:
            self.partes.append(datos)


def normalizar(texto):
    return " ".join(unicodedata.normalize("NFC", texto).split())


def texto_oficial(html):
    parser = CuerpoVisible()
    parser.feed(html)
    parser.close()
    return normalizar("".join(parser.partes))


def texto_copia(texto, formato):
    if formato == "markdown":
        texto = re.sub(r"(?m)^#{1,6}[ \t]+", "", texto)
        texto = re.sub(r"\[([^\]\n]+)\]\([^()\s]+\)", r"\1", texto)
        texto = re.sub(r"\*\*([^*\n]+)\*\*", r"\1", texto)
    return normalizar(texto)


METODO = "cuerpo-visible-nfc-espacios-v2"
PAGINA_COMPARABLE = "(v.estado='recuperado' OR COALESCE(v.detalle,'')='La publicación de InfoLEG se identifica como síntesis.')"
ESQUEMA = """
CREATE TABLE IF NOT EXISTS cotejos (
    id INTEGER NOT NULL, version_copia TEXT NOT NULL, coleccion TEXT NOT NULL,
    version_oficial TEXT NOT NULL, consulta_oficial TEXT NOT NULL, metodo TEXT NOT NULL,
    archivo_oficial TEXT NOT NULL, archivo_copia TEXT NOT NULL,
    texto_oficial TEXT NOT NULL, texto_copia TEXT NOT NULL, resultado TEXT NOT NULL,
    PRIMARY KEY(id,version_copia,coleccion,version_oficial)
);
"""
VISTA = f"""CREATE VIEW IF NOT EXISTS estado_copias AS
SELECT c.id,c.version,c.coleccion,c.edicion,c.fecha,c.tipo_fecha,c.atribucion,c.formato,c.fuente,
       c.ubicacion,c.sha256,t.version_oficial,t.consulta_oficial,t.metodo,
       COALESCE(t.resultado,'sin cotejar') AS cotejo
FROM copias c LEFT JOIN (
    SELECT t.* FROM cotejos t JOIN versiones v ON (v.id,v.version)=(t.id,t.version_oficial)
    WHERE v.sha256=t.archivo_oficial AND ({PAGINA_COMPARABLE} OR t.resultado='sin texto comparable')
) t ON (c.id,c.version,c.coleccion,c.sha256)=(t.id,t.version_copia,t.coleccion,t.archivo_copia);
"""


def preparar_esquema(db):
    db.executescript(ESQUEMA)
    previa = db.execute("SELECT sql FROM sqlite_master WHERE type='view' AND name='estado_copias'").fetchone()
    if previa and PAGINA_COMPARABLE in previa[0]:
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DROP VIEW IF EXISTS estado_copias")
        db.execute(VISTA)


def cotejar(db, id_norma=None):
    preparar_esquema(db)
    filtro = "AND v.id=?" if id_norma is not None else ""
    parametros = (METODO, id_norma) if filtro else (METODO,)
    filas = db.execute(
        f"""
      SELECT v.id,v.version,v.consulta,v.sha256 AS oficial,v.html_gz,{PAGINA_COMPARABLE} AS comparable,c.version AS version_copia,
             c.coleccion,c.sha256 AS copia,c.texto_gz,c.formato
      FROM versiones v JOIN copias c ON c.id=v.id AND c.version IN (v.version,'indeterminada')
      LEFT JOIN cotejos t ON (t.id,t.version_oficial,t.version_copia,t.coleccion)=(v.id,v.version,c.version,c.coleccion)
      WHERE v.html_gz IS NOT NULL AND v.sha256 IS NOT NULL AND (t.metodo IS NOT ? OR t.archivo_oficial IS NOT v.sha256
            OR t.archivo_copia IS NOT c.sha256 OR t.consulta_oficial IS NOT v.consulta)
      {filtro} ORDER BY v.id,v.version""",
        parametros,
    )
    ultimo = None
    lote = []
    for r in filas:
        if (r["id"], r["version"]) != ultimo:
            oficial = texto_oficial(gzip.decompress(r["html_gz"]).decode()) if r["comparable"] else ""
            ho = sha256(oficial.encode()).hexdigest()
            ultimo = r["id"], r["version"]
        copia = texto_copia(gzip.decompress(r["texto_gz"]).decode(), r["formato"])
        hc = sha256(copia.encode()).hexdigest()
        estado = (
            "sin texto comparable"
            if not (oficial and copia)
            else ("coincide" if oficial == copia else "difiere")
        )
        lote.append(
            (
                r["id"],
                r["version_copia"],
                r["coleccion"],
                r["version"],
                r["consulta"],
                METODO,
                r["oficial"],
                r["copia"],
                ho,
                hc,
                estado,
            )
        )
    with db:
        db.executemany("INSERT OR REPLACE INTO cotejos VALUES(?,?,?,?,?,?,?,?,?,?,?)", lote)
    return len(lote)


if __name__ == "__main__":
    from importar_colecciones import ESQUEMA as esquema_copias

    with abrir() as db:
        db.executescript(esquema_copias)
        print(f"Comparaciones registradas: {cotejar(db)}")
