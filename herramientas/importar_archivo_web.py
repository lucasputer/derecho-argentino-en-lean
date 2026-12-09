"""Recupera capturas históricas de páginas oficiales en los archivos WARC de Common Crawl."""

import argparse
import gzip
import io
import json
import re
import subprocess
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from corpus_nacional import CARPETA, Identidad, abrir
from cotejar_copias import CuerpoVisible
from importar_colecciones import ARTICULADO, ESQUEMA, OTRO_TEXTO, fila

CDN = "https://data.commoncrawl.org/"
DOMINIOS_HISTORICOS = {
    "servicios.infoleg.gob.ar",
    "infoleg.gov.ar",
    "www.infoleg.gov.ar",
    "infoleg.mecon.gov.ar",
    "infoleg.mecon.gob.ar",
}
PREFIJOS = tuple(
    sorted(
        {"ar,gob,argentina)/normativa/nacional/"}
        | {
            ",".join(reversed(dominio.removeprefix("www.").split("."))) + ")/infoleginternet/anexos/"
            for dominio in DOMINIOS_HISTORICOS
        }
    )
)


def rango(url, inicio, largo):
    p = subprocess.run(
        [
            "curl",
            "-fsSL",
            "--max-time",
            "45",
            "--retry",
            "2",
            "--retry-all-errors",
            "--range",
            f"{inicio}-{inicio + largo - 1}",
            url,
        ],
        capture_output=True,
        check=True,
    )
    if len(p.stdout) != largo:
        raise ValueError("La respuesta del archivo no contiene el intervalo solicitado.")
    return p.stdout


def indice(coleccion, carpeta):
    destino = carpeta / (coleccion + ".jsonl")
    if destino.is_file():
        return destino
    url = f"{CDN}cc-index/collections/{coleccion}/indexes/"
    tam = 2 * 1024**2
    datos = rango(url + "cluster.idx", 0, tam)
    while datos.splitlines()[-2].split(b" ", 1)[0].decode() < PREFIJOS[-1] + "~":
        datos += rango(url + "cluster.idx", len(datos), tam)
    entradas = [l.split("\t") for l in datos.decode(errors="replace").splitlines()[:-1]]
    claves = [e[0].split(" ", 1)[0] for e in entradas]
    segmentos = set()
    for prefijo in PREFIJOS:
        segmentos.update(
            range(max(0, bisect_left(claves, prefijo) - 1), bisect_left(claves, prefijo + "\uffff"))
        )
    temporal = destino.with_suffix(".parcial")
    with temporal.open("w") as salida:
        for n in sorted(segmentos):
            _, archivo, inicio, largo, *_ = entradas[n]
            for linea in gzip.decompress(rango(url + archivo, int(inicio), int(largo))).decode().splitlines():
                clave, fecha, registro = linea.split(" ", 2)
                if not clave.startswith(PREFIJOS):
                    continue
                r = json.loads(registro)
                if (
                    r.get("status") == "200"
                    and "html" in r.get("mime", "")
                    and re.search(
                        r"/(?:texto|actualizacion|(?:norma|texact)\.html?)/?$", urlsplit(r["url"]).path, re.I
                    )
                ):
                    salida.write(json.dumps(dict(r, fecha=fecha, coleccion=coleccion)) + "\n")
    temporal.replace(destino)
    return destino


def identificar(url, enlaces):
    u = urlsplit(url)
    if u.scheme not in ("https", "http"):
        return None
    if u.hostname in DOMINIOS_HISTORICOS:
        return enlaces.get(u.path)
    if u.hostname in ("www.argentina.gob.ar", "argentina.gob.ar"):
        m = re.fullmatch(r"/normativa/nacional/(?:[^/]*-)?(\d+)/(texto|actualizacion)/?", u.path)
        if m:
            return int(m[1]), "original" if m[2] == "texto" else "actualizado"
    return None


class CuerpoHistorico(CuerpoVisible):
    def __init__(self, contenedor="body"):
        super().__init__()
        self.contenedor = contenedor

    def handle_starttag(self, tag, attrs):
        if tag == self.contenedor:
            self.nivel = 1
        elif self.nivel:
            if tag in ("header", "footer", "nav", "script", "style"):
                self.oculto += 1
            if tag in self.separadores:
                self.partes.append("\n")

    def handle_endtag(self, tag):
        if tag in ("header", "footer", "nav", "script", "style"):
            self.oculto = max(0, self.oculto - 1)
        if tag in self.separadores:
            self.partes.append("\n")
        if tag == self.contenedor:
            self.nivel = 0


def extraer_html(par, url, datos, charset=None):
    if urlsplit(url).hostname in DOMINIOS_HISTORICOS:
        meta = re.search(rb'<meta\b[^>]*charset\s*=\s*["\x27]?([a-z0-9_-]+)', datos[:16000], re.I)
        codificacion = meta[1].decode() if meta else (charset or "cp1252")
        if codificacion.lower() in ("iso-8859-1", "latin1"):
            codificacion = "cp1252"
        texto = datos.decode(codificacion)
        parser = CuerpoHistorico()
    else:
        texto = datos.decode()
        identidad = Identidad()
        identidad.feed(texto)
        identidad.close()
        if (
            not identidad.canonica
            or identificar(identidad.canonica, {}) != par
            or identidad.modo not in (None, par[1])
        ):
            raise ValueError("La URL canónica o la versión de la captura difiere del catálogo.")
        parser = CuerpoVisible() if identidad.modo else CuerpoHistorico("article")
    parser.feed(texto)
    parser.close()
    cuerpo = "".join(parser.partes)
    if not ARTICULADO.search(cuerpo) and not (len(cuerpo.strip()) >= 100 and OTRO_TEXTO.search(cuerpo)):
        raise ValueError("Sin encabezado de artículo reconocible.")
    return cuerpo


def capturar(par_y_registro):
    from warcio.archiveiterator import ArchiveIterator

    par, r = par_y_registro
    archivo = r["filename"]
    if not re.fullmatch(r"crawl-data/[\w./-]+\.warc\.gz", archivo) or ".." in archivo:
        raise ValueError("Ruta WARC inesperada.")
    buf = rango(CDN + archivo, int(r["offset"]), int(r["length"]))
    reg = next(ArchiveIterator(io.BytesIO(buf), check_digests="raise"))
    if (
        reg.rec_type != "response"
        or reg.http_headers.get_statuscode() != "200"
        or reg.rec_headers.get_header("WARC-Target-URI") != r["url"]
        or reg.rec_headers.get_header("WARC-Payload-Digest", "").upper() != "SHA1:" + r["digest"].upper()
    ):
        raise ValueError("La respuesta archivada difiere del índice CDX.")
    fecha_warc = datetime.fromisoformat(reg.rec_headers.get_header("WARC-Date").replace("Z", "+00:00"))
    if fecha_warc.strftime("%Y%m%d%H%M%S") != r["fecha"]:
        raise ValueError("La fecha WARC difiere del índice CDX.")
    datos = reg.content_stream().read()
    if reg.digest_checker.passed is not True or reg.rec_headers.get_header("WARC-Truncated"):
        raise ValueError("Captura truncada o sin huella comprobada.")
    cuerpo = extraer_html(par, r["url"], datos, r.get("charset"))
    fecha = datetime.strptime(r["fecha"], "%Y%m%d%H%M%S").isoformat() + "Z"
    ubicacion = json.dumps({k: r[k] for k in ("filename", "offset", "length", "digest", "fecha")})
    return fila(
        *par,
        "Common Crawl",
        r["coleccion"],
        fecha,
        "captura WARC en UTC",
        "enlace de versión",
        "texto de HTML archivado",
        r["url"],
        ubicacion,
        cuerpo,
        30,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--indices", type=Path, default=CARPETA / "indices_web")
    cli.add_argument("--version", required=True, choices=("actualizado", "original"))
    cli.add_argument("--desde", default="CC-MAIN-2017-47")
    cli.add_argument("--hasta", default="CC-MAIN-2026-47")
    cli.add_argument("--solo-indices-locales", action="store_true")
    args = cli.parse_args()
    args.indices.mkdir(parents=True, exist_ok=True)
    if not args.solo_indices_locales:
        colecciones = json.loads(
            subprocess.check_output(["curl", "-fsSL", "https://index.commoncrawl.org/collinfo.json"])
        )
        for col in colecciones:
            if args.desde <= col["id"] <= args.hasta:
                try:
                    indice(col["id"], args.indices)
                except (ValueError, OSError, subprocess.SubprocessError) as exc:
                    print(col["id"], exc, flush=True)
    db = abrir()
    db.executescript(ESQUEMA)
    enlaces = {
        urlsplit(u).path: (i, v) for i, v, u in db.execute("SELECT id,version,enlace_catalogo FROM versiones")
    }
    pendientes = {
        (i, v)
        for i, v in db.execute(
            """
        SELECT id,version FROM versiones v WHERE version=? AND estado!='recuperado' AND NOT EXISTS
        (SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version))""",
            (args.version,),
        )
    }
    candidatos = {}
    for archivo in args.indices.glob("CC-MAIN-*.jsonl"):
        if not args.desde <= archivo.stem <= args.hasta:
            continue
        with archivo.open() as f:
            for linea in f:
                r = json.loads(linea)
                par = identificar(r["url"], enlaces)
                if par in pendientes:
                    candidatos.setdefault(par, {})[r["fecha"]] = r
    print(f"{len(candidatos)} versiones con capturas candidatas", flush=True)

    from warcio.exceptions import ArchiveLoadFailed

    def probar(par):
        for _, r in sorted(candidatos[par].items(), reverse=True):
            try:
                return capturar((par, r))
            except (
                ArchiveLoadFailed,
                OSError,
                ValueError,
                LookupError,
                EOFError,
                StopIteration,
                subprocess.SubprocessError,
            ) as exc:
                print(par, r["fecha"], str(exc), flush=True)
        return None

    with ThreadPoolExecutor(4) as ejecutor:
        for tarea in as_completed([ejecutor.submit(probar, par) for par in candidatos]):
            registro = tarea.result()
            if registro:
                with db:
                    db.execute("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", registro)
                    etapa = db.execute("SELECT valor FROM configuracion WHERE clave='etapa'").fetchone()
                    if args.version == "actualizado" or (etapa and etapa[0] in ("original", "terminada")):
                        db.execute(
                            """UPDATE versiones SET estado='copia_fechada' WHERE id=? AND version=?
                                      AND estado IN ('pendiente','reintentar','revisar','solo_enlace')""",
                            registro[:2],
                        )
    db.close()


if __name__ == "__main__":
    main()
