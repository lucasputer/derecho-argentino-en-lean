"""Recupera originales desde las ediciones PDF con huella publicada por el Boletín Oficial."""

import argparse
import bisect
import csv
import gzip
import json
import re
import subprocess
import tempfile
import time
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser

from corpus_nacional import CARPETA, CATALOGO, abrir
from importar_colecciones import fila

BASE = "https://otslist.boletinoficial.gob.ar"
MARCA = re.compile(r"#([IF])(\d+)\1#")
NORMA = re.compile(
    r"^(ley|decreto|disposici[oó]n|resoluci[oó]n|decisi[oó]n administrativa|directiva|circular|acordada|instrucci[oó]n|nota externa|acta|comunicaci[oó]n)(?:[ \t]+(?:general|conjunta|sintetizada|reservada))*[ \t]+(?:[Nn][°º][ \t]*)?(?:[“\"']?[ABC][”\"']?[ \t]+)?([\d.]+)\s*/\s*(\d{4}|\d{2})[ \t]*$",
    re.I,
)
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
FECHA = re.compile(
    r"(?:^[A-ZÁÉÍÓÚÜÑa-záéíóúüñ][A-ZÁÉÍÓÚÜÑa-záéíóúüñ ,.’'-]{1,75},[ \t]*|\bFecha[ \t]*:[ \t]*|\bde fecha[ \t]+)"
    r"(\d{1,2})(?:[/-](\d{1,2})[/-]|[ \t]+de[ \t]+([a-záéíóú]+)[ \t]+de[ \t]+)(\d{4}|\d{2})\b",
    re.I | re.M,
)


def fecha_del_encabezado(lineas, publicacion):
    entrada = re.split(
        r"(?im)^\s*(?:VISTO\b|CONSIDERANDO\b|ART[ÍI]CULO\s+1\b)", "\n".join(lineas)[:900], maxsplit=1
    )[0]
    fechas = set()
    for d, m, nombre, a in FECHA.findall(entrada):
        if nombre:
            nombre = nombre.lower().replace("setiembre", "septiembre")
            if nombre not in MESES:
                continue
            m = str(MESES.index(nombre) + 1)
        if len(a) == 2:
            a = publicacion[:2] + a
        try:
            fechas.add(date(int(a), int(m), int(d)).isoformat())
        except ValueError:
            continue
    return next(iter(fechas)) if len(fechas) == 1 else None


PAGINA = re.compile(
    r"(?im)(?:^|(?<=\f))[ \t]*bolet[ií]n oficial\s+n[°ºo]?\.?\s*([\d.]+)\s*[-–—]\s*primera secci[oó]n[^\n]*$"
)
PIE = re.compile(
    r"\be\.\s*(\d{1,2})/(\d{1,2})/(\d{4})\s+N[°º]\s*[\d.]+/\d{2,4}\s+v\.\s*\d{1,2}/\d{1,2}/\d{4}", re.I
)


def clave(s):
    return " ".join(
        "".join(c for c in unicodedata.normalize("NFD", s.casefold()) if not unicodedata.combining(c)).split()
    )


def obtener(url, destino, reglas=None):
    if reglas is not None and not reglas.can_fetch("*", url):
        raise ValueError("La ruta está excluida por el servicio OTS.")
    p = subprocess.run(
        ["curl", "-sSL", "--max-time", "90", "-o", str(destino), "-w", "%{http_code}", url],
        capture_output=True,
        check=True,
    )
    codigo = int(p.stdout)
    if codigo not in (200, 404):
        raise HTTPError(url, codigo, f"HTTP {codigo}", None, None)
    return codigo


def fechas_y_huellas(html):
    for dia, tabla in re.findall(r"<h4[^>]*>(\d{2}-\d{2}-\d{4})</h4>(.*?)(?=<h4|\Z)", html, re.S | re.I):
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tabla, re.S | re.I):
            c = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)
            if len(c) < 3 or c[0].strip() != "1":
                continue
            h = c[1].strip().lower()
            if re.fullmatch("[0-9a-f]{64}", h) and f"/ots/download/{h}/0/" in c[2]:
                yield datetime.strptime(dia, "%d-%m-%Y").date().isoformat(), h


def documento(h, carpeta, reglas):
    url = BASE + f"/ots/download/{h}/0/"
    archivo = carpeta / (h + ".pdf")
    if not archivo.is_file():
        with tempfile.TemporaryDirectory(dir=carpeta) as tmp:
            t = Path(tmp) / "edicion.pdf"
            if obtener(url, t, reglas) != 200:
                raise ValueError("Falta el PDF publicado.")
            if sha256(t.read_bytes()).hexdigest() != h:
                raise ValueError("El PDF no coincide con la huella del Boletín Oficial.")
            t.replace(archivo)
    elif sha256(archivo.read_bytes()).hexdigest() != h:
        raise ValueError("Cambió el PDF guardado.")
    cache = archivo.with_suffix(".txt.gz")
    if cache.is_file():
        try:
            return gzip.decompress(cache.read_bytes()).decode()
        except (gzip.BadGzipFile, EOFError, UnicodeDecodeError):
            pass
    p = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(archivo), "-"],
        capture_output=True,
        check=True,
        timeout=120,
    )
    with tempfile.TemporaryDirectory(dir=carpeta) as tmp:
        nuevo = Path(tmp) / cache.name
        nuevo.write_bytes(gzip.compress(p.stdout, compresslevel=4, mtime=0))
        nuevo.replace(cache)
    return p.stdout.decode()


def avisos(texto, fecha_publicacion, h, catalogo):
    paginas = [m.start() for m in re.finditer("\f", texto)]
    boletin = PAGINA.search(texto)
    if not boletin:
        return
    nro_boletin = boletin[1].replace(".", "")
    marcas = list(MARCA.finditer(texto))
    for inicio, fin in zip(marcas, marcas[1:]):
        if inicio[1] != "I" or fin[1] != "F" or fin[2] != inicio[2]:
            continue
        seccion = PAGINA.sub("", texto[inicio.end() : fin.start()]).strip()
        lineas = [s.strip() for s in seccion.splitlines() if s.strip()]
        pie = PIE.search(seccion[-380:])
        if not pie or f"{pie[3]}-{int(pie[2]):02d}-{int(pie[1]):02d}" != fecha_publicacion:
            continue
        encabezado = next(
            ((k, NORMA.fullmatch(s)) for k, s in enumerate(lineas[:8]) if NORMA.fullmatch(s)), None
        )
        if encabezado is None:
            continue
        indice, m = encabezado
        tipo, num, anio = m.groups()
        num = num.replace(".", "").lstrip("0") or "0"
        sancion = fecha_del_encabezado(lineas[indice + 1 : indice + 10], fecha_publicacion)
        if not sancion or not sancion[:4].endswith(anio):
            continue
        pagina = bisect.bisect_left(paginas, inicio.start()) + 1
        llave = (fecha_publicacion, nro_boletin, clave(tipo), num, sancion)
        candidatos = catalogo.get(llave, {})
        # La página del catálogo y el inicio real del aviso deben corresponder.
        ids = {i for i, pags in candidatos.items() if pagina in pags}
        if len(ids) != 1:
            continue
        id_ = next(iter(ids))
        ubicacion = json.dumps(
            {
                "pdf": "boletin_ots/" + h + ".pdf",
                "aviso": inicio[2],
                "pagina_inicial": pagina,
                "pagina_final": bisect.bisect_left(paginas, fin.start()) + 1,
            },
            ensure_ascii=False,
        )
        yield fila(
            id_,
            "original",
            "Boletín Oficial (PDF con huella)",
            h,
            fecha_publicacion,
            "publicación oficial",
            "boletín, fecha de publicación, página, tipo, número y fecha de sanción coincidentes",
            "aviso sintetizado publicado en PDF"
            if "sintetizada" in m[0].casefold()
            else "aviso publicado en PDF",
            "https://otslist.boletinoficial.gob.ar/ots/download/" + h + "/0/",
            ubicacion,
            seccion,
            2,
        )


def clasificar_avisos_guardados(db):
    ajustes = []
    for r in db.execute("""SELECT id,sha256,texto_gz FROM copias
                           WHERE coleccion='Boletín Oficial (PDF con huella)' AND formato='aviso publicado en PDF'"""):
        lineas = [l.strip() for l in gzip.decompress(r[2]).decode().splitlines() if l.strip()]
        encabezado = next((l for l in lineas[:8] if NORMA.fullmatch(l)), "")
        if "sintetizada" in encabezado.casefold():
            ajustes.append((r[0], r[1]))
    with db:
        db.executemany(
            """UPDATE copias SET formato='aviso sintetizado publicado en PDF'
            WHERE id=? AND sha256=? AND coleccion='Boletín Oficial (PDF con huella)' AND version='original'""",
            ajustes,
        )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--carpeta", type=Path, default=CARPETA / "boletin_ots")
    cli.add_argument(
        "--solo-cache", action="store_true", help="Revisa las ediciones locales sin consultar el servidor."
    )
    args = cli.parse_args()
    carpeta = args.carpeta
    carpeta.mkdir(parents=True, exist_ok=True)
    db = abrir()
    faltan = {
        i
        for (i,) in db.execute("""SELECT id FROM versiones v WHERE version='original' AND estado!='recuperado'
         AND NOT EXISTS(SELECT 1 FROM copias c WHERE (v.id,v.version)=(c.id,c.version))""")
    }
    catalogo = defaultdict(lambda: defaultdict(set))
    dias = defaultdict(set)
    with CATALOGO.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if not r["pagina_boletin"].isdecimal() or not r["numero_norma"].isdecimal():
                continue
            i = int(r["id_norma"])
            llave = (
                r["fecha_boletin"],
                r["numero_boletin"],
                clave(r["tipo_norma"]),
                str(int(r["numero_norma"])),
                r["fecha_sancion"],
            )
            catalogo[llave][i].add(int(r["pagina_boletin"]))
            if i in faltan:
                dias[r["fecha_boletin"]].add(i)
    reglas = RobotFileParser()
    if args.solo_cache:
        reglas.parse([])
    else:
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "robots"
            estado = obtener(BASE + "/robots.txt", f)
            reglas.parse(f.read_text().splitlines() if estado == 200 else [])

    def recuperar(par):
        dia, h = par
        try:
            texto = documento(h, carpeta, reglas)
            rs = [r for r in avisos(texto, dia, h, catalogo) if r[0] in faltan]
            # Una misma publicación abreviada no reemplaza un segundo aviso homónimo.
            vistos = {}
            for r in rs:
                vistos[r[0]] = None if r[0] in vistos else r
            return [r for r in vistos.values() if r]
        except (subprocess.SubprocessError, ValueError, OSError) as e:
            if isinstance(e, HTTPError) and e.code in (401, 403, 429, 503):
                raise
            print(dia, str(e), flush=True)
            return []

    with ThreadPoolExecutor(1 if reglas.crawl_delay("*") else 2) as ejecutor:
        pagina = 1
        ultimo = 1
        while pagina <= ultimo:
            indice = carpeta / f"indice-{pagina}.html"
            # El listado pagina hacia atrás desde la última publicación. Se refresca al iniciar.
            url = BASE + "/ots/?page=" + str(pagina)
            if (args.solo_cache and not indice.exists()) or (
                not args.solo_cache and obtener(url, indice, reglas) != 200
            ):
                break
            html = indice.read_text()
            if pagina == 1:
                ultimo = max([1] + [int(n) for n in re.findall(r"\?page=(\d+)", html)])
            candidatos = list(fechas_y_huellas(html))
            ids_pagina = set().union(*(dias.get(d, set()) for d, _ in candidatos))
            # Mientras se recorren las ediciones, InfoLEG y los demás importadores
            # pueden haber recuperado el texto. Evitamos solicitar entonces el PDF.
            actuales = {
                i
                for i in ids_pagina
                if db.execute(
                    """SELECT 1 FROM versiones v WHERE v.id=? AND v.version='original'
                AND v.estado!='recuperado' AND NOT EXISTS(SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version))""",
                    (i,),
                ).fetchone()
            }
            diario = [(dia, h) for dia, h in candidatos if dias.get(dia, set()) & actuales]
            if args.solo_cache:
                diario = [(d, h) for d, h in diario if (carpeta / (h + ".pdf")).is_file()]
            total = 0
            for rs in ejecutor.map(recuperar, diario):
                with db:
                    db.executemany("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", rs)
                    db.executemany(
                        """UPDATE versiones SET estado='copia_fechada' WHERE id=? AND version='original'
                         AND estado IN ('pendiente','revisar','reintentar','solo_enlace')""",
                        [(r[0],) for r in rs],
                    )
                total += len(rs)
                if reglas.crawl_delay("*"):
                    time.sleep(reglas.crawl_delay("*"))
            print(f"Página {pagina}/{ultimo}: {len(diario)} ediciones; {total} avisos.", flush=True)
            pagina += 1
    clasificar_avisos_guardados(db)
    db.close()


if __name__ == "__main__":
    main()
