"""Recupera los PDF originales de comunicaciones identificadas en el catálogo de InfoLEG."""

import argparse
import csv
import re
import subprocess
import time
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.robotparser import RobotFileParser

from corpus_nacional import CARPETA, CATALOGO, abrir
from importar_colecciones import ESQUEMA, fila

SITIO = "https://www.bcra.gob.ar"


def coincide_encabezado(texto, serie, numero, fecha):
    cabecera = texto.split("\f", 1)[0][:2000]
    m = re.search(r"COMUNICACI[OÓ]N\s*[\"“”'´«»]*\s*([ABC])\s*[\"“”'´«»]*\s*(\d[\d.]*)", cabecera, re.I)
    if not m or (m[1].upper(), m[2].replace(".", "")) != (serie, numero):
        return False
    for d, mes, a in re.findall(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4}|\d{2})\b", cabecera):
        if len(a) == 2 and fecha[:4].endswith(a):
            a = fecha[:4]
        try:
            if date(int(a), int(mes), int(d)).isoformat() == fecha:
                return True
        except ValueError:
            continue
    return False


def recuperar(id_, serie, numero, fecha, carpeta, reglas):
    url = f"{SITIO}/archivos/Pdfs/comytexord/{serie}{numero}.pdf"
    if not reglas.can_fetch("*", url):
        raise ValueError("El portal excluye la ruta de la comunicación.")
    with TemporaryDirectory(dir=carpeta) as tmp:
        ruta = Path(tmp) / "documento.pdf"
        cabeceras = Path(tmp) / "cabeceras"
        p = subprocess.run(
            [
                "curl",
                "-sS",
                "--retry",
                "4",
                "--retry-connrefused",
                "--max-time",
                "90",
                "-o",
                str(ruta),
                "-D",
                str(cabeceras),
                "-w",
                "%{http_code}",
                url,
            ],
            capture_output=True,
            check=True,
        )
        codigo = int(p.stdout)
        if codigo == 403:
            raise ConnectionError(
                f"El portal respondió HTTP {codigo}. {cabeceras.read_text(errors='replace')[:350]}"
            )
        if codigo in (429, 503):
            raise TimeoutError(f"El emisor solicita postergar las consultas (HTTP {codigo}).")
        if codigo != 200:
            return None
        with ruta.open("rb") as f:
            if f.read(5) != b"%PDF-":
                return None
        p = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(ruta), "-"],
            capture_output=True,
            check=True,
            timeout=120,
        )
        texto = p.stdout.decode()
        if not coincide_encabezado(texto, serie, numero, fecha):
            return None
        with ruta.open("rb") as f:
            huella = sha256()
            for bloque in iter(lambda: f.read(1 << 20), b""):
                huella.update(bloque)
        edicion = huella.hexdigest()
        destino = carpeta / (edicion + ".pdf")
        ruta.replace(destino)
    return fila(
        id_,
        "original",
        "BCRA",
        edicion,
        datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "descarga del PDF del emisor",
        "serie, número y fecha coinciden con el encabezado del emisor",
        "texto extraído de PDF",
        url,
        "bcra/" + destino.name,
        texto,
        3,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--esperar-actualizados", action="store_true")
    args = cli.parse_args()
    db = abrir()
    db.executescript(ESQUEMA)
    if args.esperar_actualizados:
        while db.execute("""SELECT 1 FROM versiones WHERE version='actualizado'
                            AND estado IN ('pendiente','reintentar') LIMIT 1""").fetchone():
            time.sleep(60)
    reglas = RobotFileParser()
    reglas.parse(
        subprocess.check_output(["curl", "-fsSL", "--max-time", "30", SITIO + "/robots.txt"])
        .decode()
        .splitlines()
    )
    carpeta = CARPETA / "bcra"
    carpeta.mkdir(exist_ok=True)
    pendientes = {
        i
        for (i,) in db.execute("""SELECT v.id FROM versiones v JOIN normas n USING(id)
        WHERE v.version='original' AND v.estado!='recuperado' AND n.tipo='Comunicación'
        AND NOT EXISTS(SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version))""")
    }
    with CATALOGO.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            id_ = int(r["id_norma"])
            serie, numero = r["clase_norma"], r["numero_norma"]
            if (
                id_ not in pendientes
                or serie not in ("A", "B", "C")
                or not numero.isdecimal()
                or "BANCO CENTRAL" not in r["organismo_origen"]
            ):
                continue
            while True:
                try:
                    registro = recuperar(id_, serie, numero, r["fecha_sancion"], carpeta, reglas)
                    break
                except TimeoutError as exc:
                    print(id_, exc, flush=True)
                    time.sleep(900)
                except (subprocess.SubprocessError, ValueError) as exc:
                    print(id_, exc, flush=True)
                    registro = None
                    break
            if registro:
                with db:
                    db.execute("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", registro)
                    db.execute(
                        """UPDATE versiones SET estado='copia_fechada' WHERE id=? AND version='original'
                                  AND estado IN ('pendiente','reintentar','revisar','solo_enlace')""",
                        (id_,),
                    )
                pendientes.remove(id_)
            time.sleep(max(0.2, reglas.crawl_delay("*") or 0))
    db.close()


if __name__ == "__main__":
    main()
