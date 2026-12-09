"""Recupera versiones nacionales faltantes desde capturas identificadas de Internet Archive."""

import argparse
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from email.parser import Parser
from email.utils import parsedate_to_datetime
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote, urlencode, urlsplit

from corpus_nacional import BASE, CARPETA, VERSIONES, abrir, ruta_oficial
from importar_archivo_web import extraer_html, identificar
from importar_colecciones import fila


def consultar(par, enlaces):
    for url in enlaces:
        api = "https://archive.org/wayback/available?" + urlencode({"url": url})
        p = subprocess.run(["curl", "-fsSL", "--max-time", "25", api], capture_output=True, check=True)
        r = json.loads(p.stdout).get("archived_snapshots", {}).get("closest")
        if r and r.get("status") == "200" and r.get("available"):
            yield par[0], url, r


def leer(id_, original, r, enlaces, version="actualizado"):
    par = id_, version
    u = urlsplit(r["url"])
    ts = r["timestamp"]
    if (
        u.hostname != "web.archive.org"
        or not re.fullmatch(r"\d{14}", ts)
        or not u.path.startswith("/web/" + ts + "/")
        or identificar(original, enlaces) != par
    ):
        raise ValueError("La referencia de archivo no identifica la norma solicitada.")
    url = "https://web.archive.org" + u.path.replace("/" + ts + "/", "/" + ts + "id_/", 1)
    with TemporaryDirectory() as tmp:
        h = Path(tmp) / "cabeceras"
        p = subprocess.run(
            ["curl", "-g", "-fsS", "--max-time", "45", "-D", str(h), quote(url, safe=":/%?=&")],
            capture_output=True,
            check=True,
        )
        bloques = h.read_text(encoding="latin1").strip().split("\n\n")
        estado, cabeceras = bloques[-1].split("\n", 1)
        if estado.split()[1] != "200":
            raise ValueError("Respuesta archivada sin contenido confirmado.")
        metadatos = Parser().parsestr(cabeceras)
        ref = re.search(r'<([^>]+)>;\s*rel="original"', metadatos.get("link", ""))
        marca = metadatos.get("memento-datetime")
        if not ref or identificar(ref[1], enlaces) != par or not marca:
            raise ValueError("El archivo no confirma la página oficial y la fecha.")
        fecha = parsedate_to_datetime(marca)
        if fecha.strftime("%Y%m%d%H%M%S") != ts:
            raise ValueError("La fecha de la respuesta difiere de la captura pedida.")
        cuerpo = extraer_html(par, original, p.stdout)
        return fila(
            *par,
            "Internet Archive",
            sha256(p.stdout).hexdigest(),
            fecha.isoformat(),
            "fecha de captura confirmada por el archivo",
            "enlace de versión",
            "texto de HTML archivado",
            original,
            url,
            cuerpo,
            30,
        )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--capturas", type=Path, help="Candidatas previamente consultadas, en JSONL.")
    cli.add_argument("--version", choices=VERSIONES, default="actualizado")
    args = cli.parse_args()
    db = abrir()
    enlaces = {
        urlsplit(u).path: (i, v) for i, v, u in db.execute("SELECT id,version,enlace_catalogo FROM versiones")
    }
    pendientes = {
        i: (u, (f + "/" + VERSIONES[args.version] if f else BASE + ruta_oficial(i, args.version)))
        for i, u, f in db.execute(
            """
        SELECT v.id,v.enlace_catalogo,(SELECT c.fuente FROM copias c WHERE c.id=v.id AND
          c.coleccion='Boletín recopilado' LIMIT 1) FROM versiones v WHERE v.version=?
          AND v.estado IN ('pendiente','reintentar','revisar','solo_enlace')""",
            (args.version,),
        )
    }

    def intentar(candidato):
        return leer(*candidato, enlaces, args.version)

    errores = (OSError, ValueError, LookupError, subprocess.SubprocessError)
    candidatas = []
    if args.capturas:
        with args.capturas.open() as f:
            candidatas = [r for l in f if (r := json.loads(l))[0] in pendientes]
    else:
        with ThreadPoolExecutor(3) as pool:
            tareas = [
                pool.submit(lambda i, us: list(consultar((i, args.version), us)), i, us)
                for i, us in pendientes.items()
            ]
            for t in as_completed(tareas):
                try:
                    candidatas.extend(t.result())
                except errores as exc:
                    print(exc, flush=True)
        with (CARPETA / f"capturas_wayback_{args.version}.jsonl").open("w") as f:
            for r in candidatas:
                f.write(json.dumps(r) + "\n")
    print(f"{len(candidatas)} capturas candidatas", flush=True)
    with ThreadPoolExecutor(3) as pool:
        for t in as_completed([pool.submit(intentar, r) for r in candidatas]):
            try:
                registro = t.result()
            except errores as exc:
                print(exc, flush=True)
                continue
            with db:
                previa = db.execute(
                    "SELECT fecha FROM copias WHERE (id,version,coleccion)=(?,?,?)", registro[:3]
                ).fetchone()
                if not previa or previa[0] < registro[4]:
                    db.execute("INSERT OR REPLACE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", registro)
                db.execute(
                    """UPDATE versiones SET estado='copia_fechada' WHERE id=? AND version=?
                           AND estado IN ('pendiente','reintentar','revisar','solo_enlace')""",
                    registro[:2],
                )
    db.close()


if __name__ == "__main__":
    main()
