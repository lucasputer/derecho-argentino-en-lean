#!/usr/bin/env python3
"""Extrae artículos, subdivisiones, estados y remisiones de los textos oficiales de InfoLEG."""

from __future__ import annotations

import csv
import os
import re
import unicodedata
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Dict, List, Optional, Set, Tuple

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
HTML_DIR = os.path.join(DATA_DIR, "official_html")
INFOLEG_DIR = os.path.join(DATA_DIR, "infoleg")

CORE_STATUTES = [
    {
        "module": "CN",
        "codigo": "LEY-24430",
        "id_norma": 804,
        "ley_num": "24430",
        "titulo": "Constitución de la Nación Argentina (Ley 24.430)",
        "html_file": "ley-24430-804.html",
        "fuente": "https://www.argentina.gob.ar/normativa/nacional/ley-24430-804/texto",
        "self_aliases": [
            "constitucion nacional",
            "constitucion de la nacion argentina",
            "esta constitucion",
            "presente constitucion",
        ],
    },
    {
        "module": "CCCN",
        "codigo": "LEY-26994",
        "id_norma": 235975,
        "ley_num": "26994",
        "titulo": "Código Civil y Comercial de la Nación (Ley 26.994)",
        "html_file": "ley-26994-235975.html",
        "fuente": "https://www.argentina.gob.ar/normativa/nacional/ley-26994-235975/actualizacion",
        "self_aliases": [
            "codigo civil y comercial",
            "codigo civil y comercial de la nacion",
            "este codigo",
            "presente codigo",
        ],
    },
    {
        "module": "CodigoPenal",
        "codigo": "LEY-11179",
        "id_norma": 16546,
        "ley_num": "11179",
        "titulo": "Código Penal de la Nación Argentina (Ley 11.179, T.O. 1984)",
        "html_file": "ley-11179-16546.html",
        "fuente": "https://www.argentina.gob.ar/normativa/nacional/ley-11179-16546/actualizacion",
        "self_aliases": [
            "codigo penal",
            "codigo penal de la nacion",
            "este codigo",
            "presente codigo",
        ],
    },
    {
        "module": "LCT",
        "codigo": "LEY-20744",
        "id_norma": 25552,
        "ley_num": "20744",
        "titulo": "Ley de Contrato de Trabajo (Ley 20.744, T.O. 1976)",
        "html_file": "ley-20744-25552.html",
        "fuente": "https://www.argentina.gob.ar/normativa/nacional/ley-20744-25552/actualizacion",
        "self_aliases": [
            "ley de contrato de trabajo",
            "regimen de contrato de trabajo",
            "esta ley",
            "presente ley",
        ],
    },
    {
        "module": "LGS",
        "codigo": "LEY-19550",
        "id_norma": 25553,
        "ley_num": "19550",
        "titulo": "Ley General de Sociedades (Ley 19.550, T.O. 1984)",
        "html_file": "ley-19550-25553.html",
        "fuente": "https://www.argentina.gob.ar/normativa/nacional/ley-19550-25553/actualizacion",
        "self_aliases": [
            "ley general de sociedades",
            "ley de sociedades comerciales",
            "esta ley",
            "presente ley",
        ],
    },
    {
        "module": "LNPA",
        "codigo": "LEY-19549",
        "id_norma": 22363,
        "ley_num": "19549",
        "titulo": "Ley Nacional de Procedimientos Administrativos (Ley 19.549)",
        "html_file": "ley-19549-22363.html",
        "fuente": "https://www.argentina.gob.ar/normativa/nacional/ley-19549-22363/actualizacion",
        "self_aliases": [
            "ley nacional de procedimiento administrativo",
            "ley de procedimientos administrativos",
            "esta ley",
            "presente ley",
        ],
    },
]

# Claves canónicas de las normas citadas por su nombre.
NAMED_EXTERNAL_NORMS = [
    (r"c[oó]digo\s+civil\s+y\s+comercial(?:\s+de\s+la\s+naci[oó]n)?", "ley:26994"),
    (r"c[oó]digo\s+penal(?:\s+de\s+la\s+naci[oó]n(?:\s+argentina)?)?", "ley:11179"),
    (r"constituci[oó]n\s+nacional|constituci[oó]n\s+de\s+la\s+naci[oó]n\s+argentina", "ley:24430"),
    (r"c[oó]digo\s+civil(?:\s+de\s+la\s+naci[oó]n)?(?!\s+y\s+comercial)", "ley:340"),
    (r"c[oó]digo\s+de\s+comercio", "ley:2637"),
    (r"c[oó]digo\s+procesal\s+civil\s+y\s+comercial\s+de\s+la\s+naci[oó]n", "ley:17454"),
    (r"c[oó]digo\s+procesal\s+penal\s+de\s+la\s+naci[oó]n", "ley:23984"),
    (r"c[oó]digo\s+aduanero", "ley:22415"),
    (r"c[oó]digo\s+aeron[aá]utico", "ley:17285"),
    (r"c[oó]digo\s+de\s+miner[ií]a", "ley:1919"),
    (r"ley\s+de\s+contrato\s+de\s+trabajo", "ley:20744"),
    (r"ley\s+general\s+de\s+sociedades|ley\s+de\s+sociedades\s+comerciales", "ley:19550"),
    (r"ley\s+de\s+concursos(?:\s+y\s+quiebras)?", "ley:24522"),
    (r"ley\s+de\s+seguros", "ley:17418"),
    (r"ley\s+de\s+navegaci[oó]n", "ley:20094"),
]

TRANSITORIAS_ORDINALS = [
    ("Primera", "T1"),
    ("Segunda", "T2"),
    ("Tercera", "T3"),
    ("Cuarta", "T4"),
    ("Quinta", "T5"),
    ("Sexta", "T6"),
    ("Séptima", "T7"),
    ("Septima", "T7"),
    ("Octava", "T8"),
    ("Novena", "T9"),
    ("Décima", "T10"),
    ("Decima", "T10"),
    ("Undécimo", "T11"),
    ("Undécima", "T11"),
    ("Undecima", "T11"),
    ("Duodécima", "T12"),
    ("Duodecima", "T12"),
    ("Decimotercera", "T13"),
    ("Decimocuarta", "T14"),
    ("Decimoquinta", "T15"),
    ("Decimosexta", "T16"),
    ("Decimoséptima", "T17"),
    ("Decimoseptima", "T17"),
]

# Primero se prueban los sufijos más largos para distinguir «tercero» de «ter».
LATIN_SUFFIX_ALT = (
    r"quaterdecies|terdecies|duodecies|undecies|quinquies|septies|sexies|octies|nonies|decies|"
    r"quinque|quinto|qu[aá]ter|cuarto|tercero|ter|bis"
)


def strip_accents(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn"
    )


def normalize_article_label(raw: str) -> str:
    """Normaliza el rótulo del artículo, incluidos los sufijos y números entre paréntesis."""
    s = raw.strip()
    s = re.sub(r"[°º]", "", s)
    # Quita la puntuación entre el número y el sufijo, como en «148: bis» o «189. Bis».
    s = re.sub(r"^(\d+(?:\.\d{3})?)\s*[\.:]\s*(?=[a-zA-Z\(])", r"\1 ", s)
    s = re.sub(r"[\.\,\-—–:]+$", "", s).strip()
    s = re.sub(r"\s+", " ", s)
    parts = s.split(" ")
    if not parts:
        return s
    num = parts[0].replace(".", "")
    if len(parts) == 1:
        return num
    rest = " ".join(parts[1:]).lower()
    rest = strip_accents(rest)
    rest = re.sub(r"[\.\,\-—–:]+$", "", rest).strip()
    return f"{num} {rest}" if rest else num


class InfolegHTMLParser(HTMLParser):
    """Recupera, en orden, los bloques del texto oficial dentro de «infoleg-norma-body»."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_body = False
        self.depth = 0
        self.blocks: List[str] = []
        self.cur: List[str] = []
        self.in_italic = 0
        self.stop = False

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]):
        d = dict(attrs)
        cls = d.get("class") or ""
        tid = d.get("id") or ""
        if not self.in_body and tag == "div" and "infoleg-norma-body" in cls:
            self.in_body = True
            self.depth = 1
            return
        if not self.in_body or self.stop:
            return
        if "antecedentes" in tid.lower() or "antecedentes" in cls.lower():
            self._flush()
            self.stop = True
            return
        if tag == "div":
            self.depth += 1
        if tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "br"):
            self._flush()
        elif tag in ("i", "em"):
            self.in_italic += 1
            self.cur.append("<<I>>")

    def handle_endtag(self, tag: str):
        if not self.in_body or self.stop:
            return
        if tag == "div":
            self.depth -= 1
            if self.depth == 0:
                self._flush()
                self.in_body = False
                return
        if tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr"):
            self._flush()
        elif tag in ("i", "em"):
            if self.in_italic > 0:
                self.in_italic -= 1
                self.cur.append("<</I>>")

    def handle_data(self, data: str):
        if not self.in_body or self.stop:
            return
        self.cur.append(data)

    def _flush(self):
        raw = "".join(self.cur)
        raw = raw.replace("\xa0", " ")
        raw = re.sub(r"\s+", " ", raw).strip()
        if raw:
            self.blocks.append(raw)
        self.cur = []


EDITORIAL_NOTE_RE = re.compile(
    r"\(\s*(?:"
    r"Art[ií]culos?\s+(?:sustituid|incorporad|derogad|observad|vetad|modificad|renumerad|agregad|suprimid|dejado|reemplazad|abrogad)|"
    r"Incisos?\s+(?:sustituid|incorporad|derogad|observad|vetad|modificad|agregad|suprimid|reemplazad)|"
    r"P[aá]rrafos?\s+(?:sustituid|incorporad|derogad|observad|vetad|modificad|agregad|suprimid|reemplazad)|"
    r"Apartados?\s+(?:sustituid|incorporad|derogad|observad|vetad|modificad|agregad|suprimid|reemplazad)|"
    r"Expresi[oó]n\s+|"
    r"Nota\s+Infoleg\s*:|"
    r"Denominaci[oó]n\s+|"
    r"T[ií]tulo\s+(?:[^)]{0,40})?(?:sustituid|incorporad|derogad|modificad)|"
    r"Cap[ií]tulo\s+(?:[^)]{0,40})?(?:sustituid|incorporad|derogad|modificad)|"
    r"Secci[oó]n\s+(?:[^)]{0,40})?(?:sustituid|incorporad|derogad|modificad)|"
    r"Texto\s+(?:ordenado|seg[uú]n|incorporado|sustituido)|"
    r"Multas?\s+(?:actualizad|elevad|modificad)|"
    r"Montos?\s+(?:actualizad|elevad|modificad)|"
    r"Escala\s+penal\s+|"
    r"Derogad[oa]\s+por|"
    r"Sustituid[oa]\s+por|"
    r"Incorporad[oa]\s+por|"
    r"Observad[oa]\s+por|"
    r"Vetad[oa]\s+por|"
    r"Modificad[oa]\s+por|"
    r"Suprimid[oa]\s+por|"
    r"Ver\s+(?:art|Ley|Decreto|Resoluci[oó]n)|"
    r"Por\s+art\.?\s+\d+|"
    r"Vigencia\s*:"
    r")[^)]*\)",
    re.I,
)


def strip_editorial_notes(text: str) -> Tuple[str, List[str]]:
    """Separa las notas editoriales entre paréntesis y quita las marcas de cursiva."""
    notes: List[str] = []

    def _collect(m: re.Match) -> str:
        notes.append(m.group(0))
        return " "

    # InfoLEG divide una misma nota en varias cursivas alrededor de los enlaces.
    # El límite de la cursiva permite conservar paréntesis internos como «inciso b)».
    def separar_cursiva(m: re.Match) -> str:
        tramo = m.group(1).strip()
        if tramo.startswith("(") and tramo.endswith(")") and re.search(r"\bB\.\s*O\.\s*\d", tramo):
            notes.append(tramo)
            return " "
        return m.group(1)

    unido = re.sub(r"<</I>>(\s*)<<I>>", r"\1", text)
    plain = re.sub(r"<<I>>(.*?)<</I>>", separar_cursiva, unido)
    plain = plain.replace("<<I>>", "").replace("<</I>>", "")
    cleaned = EDITORIAL_NOTE_RE.sub(_collect, plain)
    cleaned = re.sub(r"\(\s*[^()]*\bB\.O\.\s*\d{1,2}/\d{1,2}/\d{2,4}[^()]*\)", _collect, cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned, notes


# Encabezados con variantes de puntuación, como "ARTICULO 1°.-", "Art. 14 bis —", "ARTICULO 268 (1). -",
# "ARTICULO 762,-", "ARTICULO 148: bis:", "Art. 189. Bis —", "Art. 132 BIS.", "ARTICULO 117 bis."
ART_HEADER_RE = re.compile(
    rf"^(?:ART[IÍ]CULO|Art\.?)\s+"
    rf"(\d+(?:\s*[°º])?(?:(?:\s*[\.:]?\s*)(?:\(\d+\)|(?:{LATIN_SUFFIX_ALT})))?)"
    rf"\s*(?:\.?[\-—–:]|\,-|\.\s|\.?$)",
    re.I,
)

# Separa la nota editorial del encabezado que le sigue.
GLUED_EDITORIAL_ART_RE = re.compile(
    r"^(\([^)]*(?:sustituid|incorporad|derogad|observad|vetad|modificad|B\.O\.)[^)]*\))\s+"
    r"((?:ART[IÍ]CULO|Art\.?)\s+\d+.*)$",
    re.I,
)

# Encabezados de libros, títulos, capítulos y otras secciones.
STRUCTURAL_HEADING_RE = re.compile(
    r"^(?:LIBRO\s+|T[IÍ]TULO\s+|CAP[IÍ]TULO\s+|SECCI[OÓ]N\s+|PAR[AÁ]GRAFO\s+|PRIMERA\s+PARTE|SEGUNDA\s+PARTE|DISPOSICIONES\s+)",
    re.I,
)

# Incisos y apartados que abren un bloque.
SUB_RE = re.compile(
    r"^(?:"
    r"([a-z]\))\s+|"
    r"(\d+[°º]?\))\s+|"
    r"(\d+[°º]?\.)\s+|"
    r"(\d+[°º])\s+|"
    r"(\((?:i|ii|iii|iv|v|vi|vii|viii|ix|x|\d+)\))\s+"
    r")",
    re.I,
)


@dataclass
class ParsedArticle:
    ctx: str
    label: str
    raw_label: str
    estado: str  # "vigente" | "derogado" | "observado"
    subs: List[str] = field(default_factory=list)
    raw_blocks: List[str] = field(default_factory=list)
    clean_text: str = ""
    editorial_notes: List[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        return f"{self.ctx}:{self.label}"


@dataclass
class ParsedInternalRef:
    site: str
    site_vigente: bool
    target: str
    raw: str
    kind: str  # "expresa" | "relativa" | "extremo_de_rango"


@dataclass
class ParsedExternalRef:
    site: str
    target: str
    raw: str
    kind: str  # "ley" | "decreto" | "decreto-ley" | "norma_por_nombre"


@dataclass
class ParsedStatute:
    module: str
    codigo: str
    id_norma: int
    ley_num: str
    titulo: str
    fuente: str
    articles: List[ParsedArticle]
    internal_refs: List[ParsedInternalRef]
    external_refs: List[ParsedExternalRef]
    duplicate_keys: List[str]


def is_rubric_or_heading(clean_line: str) -> bool:
    """Reconoce los encabezados breves al final del artículo anterior."""
    if not clean_line:
        return True
    if STRUCTURAL_HEADING_RE.match(clean_line):
        return True
    # Las rúbricas, como «Liquidación», suelen ser breves y carecer de verbo conjugado.
    if len(clean_line) <= 90 and len(clean_line.split()) <= 10 and not re.search(
        r"\b(?:ser[aá]|podr[aá]|deber[aá]|quedar[aá]|corresponder[aá]|habr[aá]|regir[aá]|tiene|tienen|rige|rigen|son|es|se\s+\w+)\b",
        clean_line,
        re.I,
    ):
        return True
    return False


def classify_estado(raw_blocks: List[str], notes: List[str]) -> str:
    """Clasifica el artículo según su texto y las notas editoriales."""
    if not raw_blocks:
        return "vigente"
    first_clean, first_notes = strip_editorial_notes(raw_blocks[0])
    first_stub = re.sub(r"[\.\-—–:;\(\)\[\]\s]+", " ", first_clean).strip().lower()
    notes_text = " ".join(first_notes + notes).lower()

    # Detecta si el primer bloque sólo informa una derogación o un veto.
    first_is_empty_or_stub = first_stub in (
        "",
        "derogado",
        "derogada",
        "sin efecto",
        "dejado sin efecto",
        "suprimido",
        "suprimida",
        "observado",
        "observada",
        "vetado",
        "vetada",
    ) or bool(re.match(r"^(?:art[ií]culo\s+)?(?:derogad[oa]|sin\s+efecto|suprimid[oa]|observad[oa]|vetad[oa])\.?$", first_stub))

    if first_is_empty_or_stub:
        # La nota de derogación del artículo en el encabezado tiene prioridad.
        first_notes_text = " ".join(first_notes).lower()
        if any(k in first_notes_text for k in ("artículo derogado", "articulo derogado", "(derogado por", "artículo sin efecto", "articulo sin efecto", "artículo suprimido", "articulo suprimido")):
            return "derogado"
        if any(k in first_notes_text for k in ("artículo observado", "articulo observado", "artículo vetado", "articulo vetado")):
            return "observado"
        # Busca texto normativo entre las notas y los encabezados que siguen.
        has_normative_body = False
        for b in raw_blocks[1:]:
            c, _ = strip_editorial_notes(b)
            if c and not is_rubric_or_heading(c):
                st = re.sub(r"[\.\-—–:;\s]+", " ", c).strip().lower()
                if st not in ("derogado", "derogada", "sin efecto", "suprimido"):
                    has_normative_body = True
                    break
        if not has_normative_body:
            if any(k in first_stub for k in ("derogad", "sin efecto", "suprimid")) or any(
                k in notes_text for k in ("artículo derogado", "articulo derogado", "(derogado", "derogado por", "sin efecto por", "suprimido por")
            ):
                return "derogado"
            if any(k in first_stub for k in ("observad", "vetad")) or any(
                k in notes_text for k in ("artículo observado", "articulo observado", "artículo vetado", "observado por", "vetado por")
            ):
                return "observado"
    return "vigente"


def preprocess_blocks(raw_blocks: List[str]) -> List[str]:
    """Separa una nota editorial del encabezado del artículo siguiente cuando comparten un bloque."""
    out: List[str] = []
    for blk in raw_blocks:
        plain = blk.replace("<<I>>", "").replace("<</I>>", "").strip()
        m = GLUED_EDITORIAL_ART_RE.match(plain)
        if m:
            out.append(m.group(1).strip())
            out.append(m.group(2).strip())
        else:
            out.append(blk)
    return out


def leer_bloques_infoleg(path: str) -> List[str]:
    parser = InfolegHTMLParser()
    with open(path, encoding="utf-8", errors="replace") as fuente:
        parser.feed(fuente.read())
    parser.close()
    return parser.blocks


def parse_html_to_articles(spec: dict) -> List[ParsedArticle]:
    path = os.path.join(HTML_DIR, spec["html_file"])
    return articulos_de_bloques(spec, leer_bloques_infoleg(path))


def articulos_de_bloques(spec: dict, bloques: List[str]) -> List[ParsedArticle]:
    blocks = preprocess_blocks(bloques)

    codigo = spec["codigo"]
    articles: List[ParsedArticle] = []
    cur: Optional[ParsedArticle] = None

    started = codigo not in ("LEY-26994", "LEY-11179")
    ctx = "ley" if codigo in ("LEY-24430", "LEY-26994") else "cuerpo"
    in_transitorias = False
    anexo = 0

    for blk in blocks:
        plain = blk.replace("<<I>>", "").replace("<</I>>", "").strip()

        if re.match(r"^Antecedentes\s+normativos\b", plain, re.I):
            break
        if re.match(r"^[—–\-]*\s*FE\s+DE\s+ERRATAS\s*[—–\-]*$", plain, re.I):
            break

        if spec.get("separar_anexos") and re.fullmatch(
            r"ANEXO(?:\s+(?:[IVXLCDM]+|[A-Z]|[0-9]+))?[.:]?", plain, re.I
        ):
            anexo += 1
            ctx = f"anexo-{anexo}"
            cur = None
            continue

        if not started:
            if codigo == "LEY-26994":
                if re.match(r"^ARTICULO\s+1°\s*—\s*Apru[eé]base\s+el\s+C[oó]digo", plain, re.I):
                    started = True
                else:
                    continue
            elif codigo == "LEY-11179":
                if re.match(r"^ARTICULO\s+1[°º]?\.\-\s*Este\s+C[oó]digo\s+se\s+aplicar[aá]", plain, re.I):
                    started = True
                else:
                    continue

        if codigo == "LEY-24430":
            if re.match(r"^PRIMERA\s+PARTE$", plain):
                ctx = "cn"
                continue
            if re.match(r"^DISPOSICIONES\s+TRANSITORIAS$", plain, re.I):
                ctx = "transitorias"
                in_transitorias = True
                continue
            if in_transitorias and re.match(r"^ARTICULO\s+2[°º]?\.\-", plain):
                ctx = "ley"
                in_transitorias = False

        if codigo == "LEY-26994":
            if re.match(r"^ANEXO\s+I$", plain):
                ctx = "codigo"
                continue
            if re.match(r"^ANEXO\s+II$", plain):
                break

        if codigo == "LEY-24430" and ctx == "transitorias":
            matched_trans = None
            for word, tlabel in TRANSITORIAS_ORDINALS:
                m_tr = re.match(rf"^{word}\.?\s+(.*)$", plain)
                if m_tr:
                    matched_trans = (tlabel, word, m_tr.group(1))
                    break
            if matched_trans:
                tlabel, raw_w, rest = matched_trans
                cur = ParsedArticle(
                    ctx="transitorias",
                    label=tlabel,
                    raw_label=raw_w,
                    estado="vigente",
                    raw_blocks=[rest],
                )
                articles.append(cur)
                continue

        if not plain.startswith("(") and not plain.startswith("“") and not plain.startswith('"'):
            m_art = ART_HEADER_RE.match(plain)
            if m_art:
                raw_lbl = m_art.group(1).strip()
                norm_lbl = normalize_article_label(raw_lbl)
                rest = plain[m_art.end():].strip()
                if not re.match(r"^(?:de\s+la\s+ley|del\s+decreto|del\s+c[oó]digo|y\s+\d)", rest, re.I):
                    cur = ParsedArticle(
                        ctx=ctx,
                        label=norm_lbl,
                        raw_label=raw_lbl,
                        estado="vigente",
                        raw_blocks=[rest] if rest else [],
                    )
                    articles.append(cur)
                    continue

        if cur is not None:
            cur.raw_blocks.append(blk)

    for art in articles:
        clean_lines = []
        all_notes: List[str] = []
        subs: List[str] = []
        for b in art.raw_blocks:
            c, n = strip_editorial_notes(b)
            all_notes.extend(n)
            if c:
                clean_lines.append(c)
                ms = SUB_RE.match(c)
                if ms:
                    if ms.group(1):
                        subs.append(f"inc:{ms.group(1).lower()}")
                    elif ms.group(2):
                        subs.append(f"inc:{ms.group(2)}")
                    elif ms.group(3):
                        subs.append(f"inc:{ms.group(3)}")
                    elif ms.group(4):
                        subs.append(f"inc:{ms.group(4)}")
                    elif ms.group(5):
                        subs.append(f"ap:{ms.group(5).lower()}")
        art.clean_text = "\n".join(clean_lines)
        art.editorial_notes = all_notes
        art.subs = subs
        art.estado = classify_estado(art.raw_blocks, all_notes)

    return articles


def expand_year(yr: str) -> str:
    yr = yr.strip()
    if len(yr) == 4:
        return yr
    if len(yr) == 2 and yr.isdigit():
        n = int(yr)
        return f"20{yr}" if n <= 26 else f"19{yr}"
    return yr


def load_infoleg_index() -> Tuple[Set[str], Dict[str, List[str]]]:
    """Arma el índice con las claves ley:<número>, decreto:<número>/<año> y decreto-ley:<número>/<año>."""
    keys: Set[str] = set()
    num_years: Dict[str, List[str]] = {}
    csv_path = os.path.join(INFOLEG_DIR, "base-infoleg-normativa-nacional.csv")
    with open(csv_path, encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            t = r["tipo_norma"].strip()
            num = r["numero_norma"].strip().replace(".", "")
            if not num or not num.isdigit():
                continue
            yr = r["fecha_sancion"].strip()[:4]
            if not (len(yr) == 4 and yr.isdigit()):
                yr = r["fecha_boletin"].strip()[:4]
            if t == "Ley":
                keys.add(f"ley:{int(num)}")
            elif t == "Decreto":
                if len(yr) == 4 and yr.isdigit():
                    k = f"decreto:{int(num)}/{yr}"
                    keys.add(k)
                    num_years.setdefault(f"decreto:{int(num)}", []).append(yr)
            elif t == "Decreto/Ley":
                if len(yr) == 4 and yr.isdigit():
                    k = f"decreto-ley:{int(num)}/{yr}"
                    keys.add(k)
                    num_years.setdefault(f"decreto-ley:{int(num)}", []).append(yr)
    return keys, num_years


ART_START_TOKEN = (
    rf"\d{{1,4}}(?:\.\d{{3}})?(?:\s*[°º])?"
    rf"(?:\s*(?:\(\d+\)|(?:{LATIN_SUFFIX_ALT})(?!\s+(?:p[aá]rrafo|apartado|inciso|parte|supuesto))))?"
)

# Un sufijo tras «y» u «o» puede compartir número («213 ter y quáter»).
# La coma en «artículo 244, cuarto párrafo» introduce un párrafo.
ART_LIST_RE = re.compile(
    rf"\b(?:art[ií]culos?|arts?\.?)\s+({ART_START_TOKEN}"
    rf"(?:(?:\s*,\s*|\s+y\s+|\s+o\s+|\s+a\s+|\s+al\s+|\s+e\s+){ART_START_TOKEN}"
    rf"|(?:\s+y\s+|\s+o\s+)(?:{LATIN_SUFFIX_ALT})(?!\s+(?:p[aá]rrafo|apartado|inciso|parte|supuesto)))*)",
    re.I,
)

# Fórmulas que atribuyen la cita a otra norma.
EXT_OWNER_AFTER_RE = re.compile(
    r"^\s*(?:(?:/\d+)?(?:,?\s*(?:incisos?|incs?\.?|apartados?|ap\.?|p[aá]rrafos?|primera\s+parte|segunda\s+parte|y\s+concordantes|y\s+ss\.?|y\s+siguientes|[a-z]\)|\d+[°º]?))[^,;\.\n]{0,45})?"
    r"(?:\s*[—–\-]\s*y\s+(?:el\s+)?(?:Cap[ií]tulo|T[ií]tulo|Secci[oó]n|III|IV|V|VI|VII|VIII|IX|X)[^,;\.\n]{0,70})?"
    r"\s*(?:[—–\-]\s*)?(?:de\s+la\s+|del\s+|de\s+las\s+|de\s+los\s+|de\s+|,\s*que\s+se\s+incorporan\s+como\s+art[ií]culos?\s+[^,;\.\n]{0,35}\s+de\s+la\s+)"
    r"(?:"
    r"ley(?:es)?\s+(?:(?:n[°º]?\.?|nros?\.?|nacional(?:es)?)\s*)?\d|"
    r"decreto(?:s)?(?:\s*[-/]\s*ley(?:es)?|\s+de\s+necesidad\s+y\s+urgencia|\s+reglamentario|\s+nacional)?\s*(?:n[°º]\.?|nros?\.?)?\s*\d|"
    r"c[oó]digo\s+(?:civil|penal|de\s+comercio|procesal|aduanero|aeron[aá]utico|de\s+miner[ií]a|alimentario|electoral|tributario|fiscal|rural|de\s+justicia)|"
    r"constituci[oó]n\s+(?:nacional|de\s+la\s+naci[oó]n|provincial)|"
    r"convenci[oó]n|pacto|tratado|protocolo|declaraci[oó]n|carta|"
    r"estatuto|reglamento|contrato|convenio|convenci[oó]n\s+colectiva|acuerdo|acta|"
    r"ley\s+(?:de\s+|general\s+|org[aá]nica|especial|nacional|provincial|respectiva|aplicable|que\s+|citada|mencionada|referida|anterior|precedente)|"
    r"dicha\s+ley|esa\s+ley|aquella\s+ley|tal\s+ley|la\s+citada\s+ley|la\s+mencionada\s+ley|la\s+referida\s+ley|"
    r"norma\s+(?:citada|mencionada|referida|legal)|"
    r"r[eé]gimen|decreto\s+(?:reglamentario|ley|citado|mencionado)|resoluci[oó]n|disposici[oó]n|acordada|ordenanza|carta\s+org[aá]nica"
    r")",
    re.I,
)

SELF_OWNER_AFTER_RE = re.compile(
    r"^\s*(?:,?\s*(?:incisos?|incs?\.?|apartados?|ap\.?|p[aá]rrafos?|primera\s+parte|segunda\s+parte|y\s+concordantes)\s*[^,;\.\n]{0,35})?"
    r"\s*(?:de\s+esta\s+ley|de\s+la\s+presente\s+ley|de\s+este\s+c[oó]digo|del\s+presente\s+c[oó]digo|de\s+esta\s+constituci[oó]n|de\s+la\s+presente\s+constituci[oó]n|de\s+la\s+presente|del\s+mismo\s+c[oó]digo|del\s+mismo\s+cap[ií]tulo|del\s+mismo\s+t[ií]tulo|de\s+este\s+cap[ií]tulo|de\s+este\s+t[ií]tulo|de\s+esta\s+secci[oó]n)",
    re.I,
)


def extract_external_refs_from_text(
    text: str,
    site: str,
    spec: dict,
    infoleg_keys: Set[str],
) -> List[ParsedExternalRef]:
    refs: List[ParsedExternalRef] = []
    seen_spans: List[Tuple[int, int]] = []
    self_ley = str(int(spec["ley_num"])) if spec.get("ley_num") else None

    def _overlaps(s: int, e: int) -> bool:
        return any(not (e <= a or s >= b) for a, b in seen_spans)

    dl_re = re.compile(
        r"\bDecretos?(?:\s*[-/]\s*|\s+)Ley(?:es)?\s*(?:N[°º]\.?|Nros?\.?)?\s*"
        r"(\d{1,2}\.\d{3}|\d{1,5})(?:\s*/\s*(\d{2,4}))?",
        re.I,
    )
    for m in dl_re.finditer(text):
        num = str(int(m.group(1).replace(".", "")))
        yr = expand_year(m.group(2)) if m.group(2) else ""
        seen_spans.append(m.span())
        if yr and f"decreto-ley:{num}/{yr}" in infoleg_keys:
            target = f"decreto-ley:{num}/{yr}"
        elif f"ley:{num}" in infoleg_keys:
            target = f"ley:{num}"
        elif yr:
            target = f"decreto-ley:{num}/{yr}"
        else:
            target = f"decreto-ley:{num}"
        if target != f"ley:{self_ley}":
            refs.append(ParsedExternalRef(site=site, target=target, raw=m.group(0), kind="decreto-ley"))

    dec_slash_re = re.compile(
        r"\bDecretos?(?:\s+de\s+Necesidad\s+y\s+Urgencia|\s+Reglamentarios?|\s+Nacional(?:es)?)?\s*"
        r"(?:N[°º]\.?|Nros?\.?)?\s*(\d{1,2}\.\d{3}|\d{1,6})\s*/\s*(\d{2,4})\b",
        re.I,
    )
    for m in dec_slash_re.finditer(text):
        if _overlaps(*m.span()):
            continue
        num = str(int(m.group(1).replace(".", "")))
        yr = expand_year(m.group(2))
        seen_spans.append(m.span())
        refs.append(ParsedExternalRef(site=site, target=f"decreto:{num}/{yr}", raw=m.group(0), kind="decreto"))

    dec_date_re = re.compile(
        r"\bDecretos?\s*(?:N[°º]\.?|Nros?\.?)?\s*(\d{1,2}\.\d{3}|\d{1,6})\s+del\s+\d{1,2}[°º]?\s+de\s+[a-záéíóú]+\s+de\s+(\d{4})\b",
        re.I,
    )
    for m in dec_date_re.finditer(text):
        if _overlaps(*m.span()):
            continue
        num = str(int(m.group(1).replace(".", "")))
        yr = m.group(2)
        seen_spans.append(m.span())
        refs.append(ParsedExternalRef(site=site, target=f"decreto:{num}/{yr}", raw=m.group(0), kind="decreto"))

    ley_list_re = re.compile(
        r"\bLey(?:es)?\s+(?:Nacional(?:es)?\s+)?(?:N[°º]?\.?|Nros?\.?)?\s*"
        r"((?:\d{1,2}\.\d{3}|\d{1,5})"
        r"(?:(?:\s*,\s*|\s+y\s+)(?:\d{1,2}\.\d{3}|\d{1,5}))*)",
        re.I,
    )
    for m in ley_list_re.finditer(text):
        if _overlaps(*m.span()):
            continue
        prefix = text[max(0, m.start() - 12):m.start()]
        if re.search(r"decreto\s*[-/]\s*$", prefix, re.I):
            continue
        nums = re.findall(r"\d{1,2}\.\d{3}|\d{1,5}", m.group(1))
        has_nro = bool(re.search(r"N[°º]|Nros?|leyes", m.group(0), re.I))
        seen_spans.append(m.span())
        for raw_n in nums:
            n_clean = str(int(raw_n.replace(".", "")))
            if n_clean == self_ley:
                continue
            if not has_nro and "." not in raw_n and int(n_clean) < 100 and int(n_clean) not in (15, 48, 49, 50):
                continue
            refs.append(ParsedExternalRef(site=site, target=f"ley:{n_clean}", raw=m.group(0), kind="ley"))

    self_aliases_norm = [strip_accents(a.lower()) for a in spec.get("self_aliases", [])]
    for pat, target in NAMED_EXTERNAL_NORMS:
        if target == f"ley:{self_ley}":
            continue
        for m in re.finditer(rf"\b(?:{pat})\b", text, re.I):
            if _overlaps(*m.span()):
                continue
            matched_norm = strip_accents(m.group(0).lower())
            if any(matched_norm == sa for sa in self_aliases_norm):
                continue
            seen_spans.append(m.span())
            refs.append(ParsedExternalRef(site=site, target=target, raw=m.group(0), kind="norma_por_nombre"))

    return refs


def parse_ref_tokens(list_str: str) -> List[Tuple[str, str]]:
    """Descompone una enumeración de artículos en rótulos normalizados e identifica los extremos de los rangos."""
    out: List[Tuple[str, str]] = []
    chunks = re.split(r"\s*,\s*|\s+(?:y|o|e)\s+", list_str.strip(), flags=re.I)
    last_base_num: Optional[str] = None
    for ch in chunks:
        ch = ch.strip()
        if not ch:
            continue
        m_rng = re.match(rf"^({ART_START_TOKEN})\s+(?:a|al)\s+({ART_START_TOKEN})$", ch, re.I)
        if m_rng:
            l1 = normalize_article_label(m_rng.group(1))
            l2 = normalize_article_label(m_rng.group(2))
            last_base_num = l2.split(" ")[0]
            out.append((l1, "extremo_de_rango"))
            out.append((l2, "extremo_de_rango"))
        else:
            m_one = re.match(rf"^({ART_START_TOKEN})$", ch, re.I)
            if m_one:
                lbl = normalize_article_label(m_one.group(1))
                last_base_num = lbl.split(" ")[0]
                out.append((lbl, "expresa"))
            elif last_base_num is not None and re.match(rf"^(?:{LATIN_SUFFIX_ALT})$", ch, re.I):
                # En «213 ter y quáter», ambos sufijos corresponden al artículo 213.
                suf = strip_accents(ch.lower())
                out.append((f"{last_base_num} {suf}", "expresa"))
    return out


def extract_internal_refs_from_article(
    art: ParsedArticle,
    art_index_in_ctx: int,
    ctx_articles: List[ParsedArticle],
    spec: dict,
) -> List[ParsedInternalRef]:
    refs: List[ParsedInternalRef] = []
    text = art.clean_text
    if not text:
        return refs

    codigo = spec["codigo"]
    self_ley = str(int(spec["ley_num"])) if spec.get("ley_num") else None

    default_ctx = art.ctx
    if codigo == "LEY-24430" and art.ctx == "transitorias":
        default_ctx = "cn"

    # Remisiones al artículo anterior o siguiente.
    rel_prev = re.compile(r"\bart[ií]culo\s+(?:anterior|precedente)\b", re.I)
    rel_next = re.compile(r"\bart[ií]culo\s+siguiente\b", re.I)
    for m in rel_prev.finditer(text):
        after = text[m.end():m.end() + 80]
        if EXT_OWNER_AFTER_RE.match(after) and not SELF_OWNER_AFTER_RE.match(after):
            continue
        if art_index_in_ctx > 0:
            prev_art = ctx_articles[art_index_in_ctx - 1]
            refs.append(ParsedInternalRef(
                site=art.key,
                site_vigente=(art.estado == "vigente"),
                target=prev_art.key,
                raw=m.group(0),
                kind="relativa",
            ))
    for m in rel_next.finditer(text):
        after = text[m.end():m.end() + 80]
        if EXT_OWNER_AFTER_RE.match(after) and not SELF_OWNER_AFTER_RE.match(after):
            continue
        if art_index_in_ctx + 1 < len(ctx_articles):
            next_art = ctx_articles[art_index_in_ctx + 1]
            refs.append(ParsedInternalRef(
                site=art.key,
                site_vigente=(art.estado == "vigente"),
                target=next_art.key,
                raw=m.group(0),
                kind="relativa",
            ))

    for m in ART_LIST_RE.finditer(text):
        before = text[max(0, m.start() - 90):m.start()]
        after = text[m.end():m.end() + 180]
        # Limita el contexto posterior al próximo punto y coma o salto de línea.
        sent_after = re.split(r"[;\n]", after)[0]
        target_ctx = default_ctx

        if codigo == "LEY-26994" and art.ctx == "ley":
            if re.match(r"^\s*del\s+C[oó]digo\s+Civil\s+y\s+Comercial", after, re.I):
                target_ctx = "codigo"
            elif SELF_OWNER_AFTER_RE.match(after):
                target_ctx = "ley"
            elif EXT_OWNER_AFTER_RE.match(after):
                continue
            elif re.search(r"\bde\s+la\s+ley\s+\d", sent_after, re.I):
                # Cláusula derogatoria de otra norma, por ejemplo "—con excepción del ... artículo 11— y III ... de la ley 25.248"
                continue
            elif re.search(r"C[oó]digo\s+de\s+Comercio|C[oó]digo\s+Civil(?!\s+y\s+Comercial)", before, re.I):
                continue
        elif codigo == "LEY-24430" and art.ctx == "ley":
            if SELF_OWNER_AFTER_RE.match(after):
                target_ctx = "ley"
            elif re.match(r"^\s*de\s+la\s+Constituci[oó]n", after, re.I) or re.search(r"comprendiendo\s+como\s+$", before, re.I):
                target_ctx = "cn"
            elif EXT_OWNER_AFTER_RE.match(after):
                continue
        else:
            is_self_owner = bool(SELF_OWNER_AFTER_RE.match(after))
            if not is_self_owner:
                m_own_ley = re.match(
                    r"^\s*(?:,?\s*(?:incisos?|incs?\.?|apartados?|p[aá]rrafos?|y\s+concordantes)\s*[^,;\.\n]{0,30})?\s*de\s+la\s+ley\s+(?:(?:n[°º]?\.?|nros?\.?)\s*)?(\d{1,2}\.\d{3}|\d{1,5})",
                    after,
                    re.I,
                )
                if m_own_ley and str(int(m_own_ley.group(1).replace(".", ""))) == self_ley:
                    is_self_owner = True
            if not is_self_owner:
                after_norm = strip_accents(after.lower())
                for sa in spec.get("self_aliases", []):
                    if re.match(
                        rf"^\s*(?:,?\s*(?:incisos?|incs?\.?|apartados?|p[aá]rrafos?|y\s+concordantes)\s*[^,;\.\n]{{0,30}})?\s*(?:de\s+la\s+|del\s+){re.escape(strip_accents(sa))}\b",
                        after_norm,
                    ):
                        is_self_owner = True
                        break
            if not is_self_owner and EXT_OWNER_AFTER_RE.match(after):
                continue
            if not is_self_owner and re.search(
                r"(?:ley(?:es)?\s+(?:n[°º]\.?\s*)?\d|decreto(?:s)?(?:\s*[-/]\s*ley)?\s*(?:n[°º]\.?)?\s*\d|c[oó]digo\s+(?:civil|de\s+comercio|penal|procesal)|convenci[oó]n|tratado|pacto|estatuto)\b[^\.]{0,55}\b(?:en\s+sus?|salvo\s+(?:en\s+)?sus?|excepto\s+(?:en\s+)?sus?|seg[uú]n\s+sus?)\s*$",
                before,
                re.I,
            ):
                continue

        for lbl, kind in parse_ref_tokens(m.group(1)):
            refs.append(ParsedInternalRef(
                site=art.key,
                site_vigente=(art.estado == "vigente"),
                target=f"{target_ctx}:{lbl}",
                raw=m.group(0),
                kind=kind,
            ))

    return refs


def analizar_articulos(spec: dict, articles: List[ParsedArticle], infoleg_keys: Set[str]) -> ParsedStatute:
    seen: Set[str] = set()
    dups: List[str] = []
    for a in articles:
        if a.key in seen:
            if a.key not in dups:
                dups.append(a.key)
        else:
            seen.add(a.key)

    by_ctx: Dict[str, List[ParsedArticle]] = {}
    for a in articles:
        by_ctx.setdefault(a.ctx, []).append(a)

    internal_refs: List[ParsedInternalRef] = []
    external_refs: List[ParsedExternalRef] = []
    for ctx, ctx_arts in by_ctx.items():
        for idx, a in enumerate(ctx_arts):
            internal_refs.extend(extract_internal_refs_from_article(a, idx, ctx_arts, spec))
            external_refs.extend(extract_external_refs_from_text(a.clean_text, a.key, spec, infoleg_keys))

    return ParsedStatute(
        module=spec["module"],
        codigo=spec["codigo"],
        id_norma=spec["id_norma"],
        ley_num=spec["ley_num"],
        titulo=spec["titulo"],
        fuente=spec["fuente"],
        articles=articles,
        internal_refs=internal_refs,
        external_refs=external_refs,
        duplicate_keys=dups,
    )


def parse_all_core_statutes(infoleg_keys: Set[str]) -> List[ParsedStatute]:
    return [analizar_articulos(spec, parse_html_to_articles(spec), infoleg_keys) for spec in CORE_STATUTES]


if __name__ == "__main__":
    infoleg_keys, _ = load_infoleg_index()
    print(f"Índice de InfoLEG con {len(infoleg_keys)} claves de leyes, decretos y decretos-leyes.")
    statutes = parse_all_core_statutes(infoleg_keys)
    for st in statutes:
        art_map = {a.key: a for a in st.articles}
        vig = sum(1 for a in st.articles if a.estado == "vigente")
        der = sum(1 for a in st.articles if a.estado == "derogado")
        obs = sum(1 for a in st.articles if a.estado == "observado")
        subs = sum(len(a.subs) for a in st.articles)
        miss = [r for r in st.internal_refs if r.target not in art_map]
        der_refs = [r for r in st.internal_refs if r.site_vigente and r.target in art_map and art_map[r.target].estado != "vigente"]
        ext_miss = [r for r in st.external_refs if r.target not in infoleg_keys]
        print(f"\n=== {st.module} ({st.codigo}) ===")
        print(f"  Artículos: {len(st.articles)} (vigente={vig}, derogado={der}, observado={obs}) | Subdivisiones={subs} | Claves repetidas={st.duplicate_keys}")
        print(f"  Remisiones internas: {len(st.internal_refs)} | Sin artículo={len(miss)} | A artículos sin vigencia={len(der_refs)}")
        print(f"  Citas externas: {len(st.external_refs)} | Sin clave={len(ext_miss)}")
        for r in miss:
            print(f"    [SIN ARTÍCULO]  {r.site} -> {r.target} | Cita={r.raw!r}")
        for r in der_refs:
            print(f"    [SIN VIGENCIA] {r.site} -> {r.target} ({art_map[r.target].estado}) | Cita={r.raw!r}")
        for r in ext_miss:
            print(f"    [SIN CLAVE]  {r.site} -> {r.target} | Cita={r.raw!r}")
