"""Identifica una actualización histórica cuando su nota editorial coincide con el grafo oficial."""

import csv
import re
import unicodedata
from datetime import date

from corpus_nacional import CATALOGO

NOTA = re.compile(
    r"\(\s*(?:(?:art[íi]culo|inciso|p[áa]rrafo|apartado|anexo|punto|valor|planilla|"
    r"cap[íi]tulo|t[íi]tulo|secci[óo]n|cuadro|importe|monto|texto)\s+)?"
    r"(?:sustituid|incorporad|derogad|modificad|reemplazad|suprimid|agregad)[oa]\s+por\s+"
    r"[^()]{0,80}?\b(ley|decreto|resoluci[óo]n|disposici[óo]n|decisi[óo]n administrativa|instrucci[óo]n)"
    r"(?:\s+(?:general|nacional))?\s+(?:n(?:ro|[úu]mero)?\.?\s*[°ºo]?\s*)?"
    r"(\d[\d.]*(?:/\d{2,4})?)\b[^()]{0,160}?\bB\.?\s*O[.:]?\s*"
    r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b",
    re.I,
)


def tipo_clave(tipo):
    return "".join(c for c in unicodedata.normalize("NFD", tipo.lower()) if not unicodedata.combining(c))


def cargar_relaciones(ids):
    publicaciones = {}
    with CATALOGO.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            id_ = int(r["id_norma"])
            if id_ in ids and r["fecha_boletin"]:
                publicaciones[id_] = max(publicaciones.get(id_, ""), r["fecha_boletin"])
    relaciones = {}
    archivo = CATALOGO.with_name("base-complementaria-infoleg-normas-modificadas.csv")
    with archivo.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            id_ = int(r["id_norma_modificada"])
            if id_ not in publicaciones or r["fecha_boletin"] <= publicaciones[id_]:
                continue
            clave = (id_, tipo_clave(r["tipo_norma"]), r["nro_norma"].lstrip("0"), r["fecha_boletin"])
            relaciones.setdefault(clave, set()).add(r["id_norma_modificatoria"])
    return relaciones


def evidencia(id_, texto, relaciones):
    for m in NOTA.finditer(texto):
        tipo, numero, dia, mes, anio = m.groups()
        numero, _, anio_norma = numero.partition("/")
        largo = len(anio)
        for completo in [int(anio)] if largo == 4 else [1900 + int(anio), 2000 + int(anio)]:
            try:
                fecha = date(completo, int(mes), int(dia)).isoformat()
            except ValueError:
                continue
            if anio_norma and not fecha[:4].endswith(anio_norma):
                continue
            ids = relaciones.get((id_, tipo_clave(tipo), numero.replace(".", "").lstrip("0"), fecha), set())
            if len(ids) == 1:
                return f"nota editorial y relación oficial con InfoLEG {next(iter(ids))} publicada el {fecha}"
    return None
