"""Incorpora el articulado de Veredicta cuando se puede identificar su norma en InfoLEG."""

import argparse
import gzip
import json
import re
import subprocess
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree

from corpus_nacional import CARPETA, abrir
from identificar_reformas import tipo_clave
from importar_colecciones import ESQUEMA, fila

SITIO = "https://veredicta.com.ar"
TIPOS = r"(decision-administrativa|decreto-ley|disposicion|instruccion|resolucion(?:-general)?|decreto|ley)"
RUTA = re.compile(rf"^/leyes/{TIPOS}-(\d+)(?:-(\d{{4}})\b)?(?:-[a-z0-9-]+)?$")
IDENTIFICADOR = re.compile(r"([a-z -]+?)\s+(\d[.\d]*)(?:/(\d{4}))?$")


def clave(tipo):
    return tipo_clave(tipo).replace("/", "-").replace(" ", "-").removesuffix("-general")


def obtener(url):
    return subprocess.check_output(
        ["curl", "-fsSL", "--compressed", "--max-time", "35", url], stderr=subprocess.PIPE
    )


def direcciones(datos):
    return [n.text for n in ElementTree.fromstring(datos).iter() if n.tag.endswith("}loc") and n.text]


class Pagina(HTMLParser):
    def __init__(self):
        super().__init__()
        self.metadatos = []
        self.en_json = False
        self.articulo = None
        self.cuerpo = 0
        self.articulos = []
        self.titulo = False
        self.encabezado = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        clases = (a.get("class") or "").split()
        if tag == "script" and a.get("type") == "application/ld+json":
            self.en_json = True
        if tag == "title":
            self.titulo = True
        if tag == "article" and "lx-art" in clases:
            self.articulo = (a.get("data-n", ""), a.get("id", ""), [])
        if self.articulo is not None:
            if tag == "div" and (self.cuerpo or "lx-body" in clases):
                self.cuerpo += 1
            if self.cuerpo and tag in ("p", "li", "br", "tr", "td", "th", "div"):
                self.articulo[2].append("\n")

    def handle_endtag(self, tag):
        if tag == "script":
            self.en_json = False
        if tag == "title":
            self.titulo = False
        if self.cuerpo and tag == "div":
            self.cuerpo -= 1
        if tag == "article" and self.articulo is not None:
            self.articulos.append(self.articulo)
            self.articulo = None
            self.cuerpo = 0

    def handle_data(self, s):
        if self.en_json:
            self.metadatos.append(s)
        if self.titulo:
            self.encabezado.append(s)
        if self.cuerpo:
            self.articulo[2].append(s)


def procesar_pagina(datos, url, por_fecha, buscados):
    p = Pagina()
    p.feed(datos.decode())
    p.close()
    normas = [
        r
        for s in p.metadatos
        for r in json.loads(s).get("@graph", [])
        if r.get("@type") == "Legislation" and r.get("url") == url
    ]
    if len(normas) != 1 or not p.articulos or "texto actualizado" not in "".join(p.encabezado).lower():
        return
    n = normas[0]
    if n.get("legislationJurisdiction", {}).get("name") != "Argentina":
        return
    m = IDENTIFICADOR.fullmatch(tipo_clave(n["legislationIdentifier"]))
    if not m or clave(m[1]) != clave(n["legislationType"]):
        return
    fecha = n["legislationDate"]
    if m[3] and m[3] != fecha[:4]:
        return
    candidatos = por_fecha.get((clave(m[1]), m[2].replace(".", ""), fecha), ())
    atribucion = "tipo, número y fecha de sanción únicos en InfoLEG"
    if len(candidatos) > 1:
        organismo = tipo_clave(n.get("legislationPassedBy", {}).get("name", "")).strip()
        candidatos = [(i, org) for i, org in candidatos if organismo and tipo_clave(org).strip() == organismo]
        atribucion = "tipo, número, fecha de sanción y organismo emisor únicos en InfoLEG"
    if len(candidatos) != 1 or candidatos[0][0] not in buscados:
        return
    id_ = candidatos[0][0]
    revision = n.get("legislationDateVersion")
    if not revision or date.fromisoformat(revision) < date.fromisoformat(fecha):
        return
    bloques = []
    anterior = ""
    for rotulo, ancla, partes in p.articulos:
        lineas = [" ".join(l.split()) for l in "".join(partes).splitlines() if l.strip()]
        if not rotulo or not lineas:
            return
        etiqueta = re.fullmatch(r"(?:(norma|anexo(?:-[a-z0-9-]+)?)-)?(\d+(?:-[a-záéíóúñ]+)*)", rotulo, re.I)
        if not etiqueta:
            return
        actual = etiqueta[1] or "norma"
        if actual.startswith("anexo") and actual != anterior:
            bloques.append(actual.replace("-", " ").upper())
        anterior = actual
        numero = etiqueta[2].replace("-", " ")
        bloques.append("Artículo " + numero + ". — " + lineas[0])
        bloques.extend(lineas[1:])
    huella = sha256(datos).hexdigest()
    return fila(
        id_,
        "actualizado",
        "Veredicta",
        huella,
        revision,
        "versión declarada por el editor",
        atribucion + ". Edición publicada como actualizada.",
        "articulado de edición digital",
        url,
        url,
        "\n\n".join(bloques),
        25,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--indices", type=Path, default=CARPETA / "indices_veredicta")
    args = cli.parse_args()
    args.indices.mkdir(exist_ok=True, parents=True)
    reglas = RobotFileParser()
    reglas.parse(obtener(SITIO + "/robots.txt").decode().splitlines())
    indice = SITIO + "/leyes/sitemap.xml"
    if not reglas.can_fetch("*", indice):
        cli.exit(1, "El sitio excluye el índice de normas.\n")
    db = abrir()
    db.executescript(ESQUEMA)
    por_fecha = defaultdict(list)
    buscados = set()
    por_serie = set()
    for r in db.execute("""SELECT n.*,v.estado FROM normas n LEFT JOIN versiones v ON n.id=v.id
                           AND v.version='actualizado'"""):
        tipo, numero, fecha = clave(r["tipo"]), r["numero"], r["fecha"]
        por_fecha[tipo, numero, fecha].append((r["id"], r["organismo"]))
        if r["estado"] in ("pendiente", "reintentar", "revisar", "solo_enlace"):
            buscados.add(r["id"])
            por_serie.add((tipo, numero, None if tipo == "ley" else fecha[:4]))
    candidatas = set()
    for mapa in direcciones(obtener(indice)):
        if not re.fullmatch(
            re.escape(SITIO) + r"/leyes/sitemap/texto-\d+\.xml", mapa
        ) or not reglas.can_fetch("*", mapa):
            continue
        local = args.indices / mapa.rsplit("/", 1)[1]
        if not local.exists():
            local.write_bytes(obtener(mapa))
        for u in direcciones(local.read_bytes()):
            parsed = urlsplit(u)
            m = RUTA.fullmatch(parsed.path)
            if (
                m
                and parsed.hostname == "veredicta.com.ar"
                and reglas.can_fetch("*", u)
                and (clave(m[1]), m[2], m[3]) in por_serie
            ):
                candidatas.add(u)
    carpeta = CARPETA / "veredicta"
    carpeta.mkdir(exist_ok=True)
    print(f"{len(candidatas)} páginas candidatas", flush=True)

    def visitar(u):
        try:
            datos = obtener(u)
            registro = procesar_pagina(datos, u, por_fecha, buscados)
            if registro:
                archivo = carpeta / (registro[3] + ".html.gz")
                if not archivo.exists():
                    archivo.write_bytes(gzip.compress(datos, mtime=0))
            return registro
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            print(u, exc, flush=True)

    demora = reglas.crawl_delay("*")
    with ThreadPoolExecutor(1 if demora else 3) as pool:

        def visitar_con_pausa(url):
            if demora:
                time.sleep(demora)
            return visitar(url)

        for registro in pool.map(visitar_con_pausa, sorted(candidatas, key=lambda u: ("/ley-" not in u, u))):
            if registro:
                with db:
                    db.execute("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", registro)
                    db.execute(
                        """UPDATE versiones SET estado='copia_fechada' WHERE id=? AND version=?
                                  AND estado IN ('pendiente','reintentar','revisar','solo_enlace')""",
                        registro[:2],
                    )
    db.close()


if __name__ == "__main__":
    main()
