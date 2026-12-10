"""Recupera instrumentos de la SSN cuyos originales se publicaron en síntesis en InfoLEG."""

import gzip
import re
import subprocess
from datetime import UTC, date, datetime
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from corpus_nacional import CARPETA, abrir
from cotejar_copias import cotejar, texto_oficial
from importar_colecciones import fila

KRONOS = "https://kronos.ssn.gob.ar/Home/DescargarArchivo?idArchivo="
UART = "https://www.uart.org.ar/wp-content/uploads/"
EDICIONES = [
    (414971, KRONOS + "3178390", "2f540ddefb4d6515289baa35dd39d50bc1923b0fefcd9ebf63976005977c8490"),
    (418343, UART + "536-BO.pdf", "3eef92e35514c3ea0cabcff4b3085bac655c44c9b9cc5a6a7904c0962058e85b"),
    (427033, UART + "272-BO.pdf", "6b7207675fdda136b084ef04e5e9b4c85450261be8a3dd99e4de0998ee8bd999"),
    (
        427432,
        UART + "Res.-SSN-290-2026.pdf",
        "e5b220f40f4d1e1788595c99428e49c3a76053940a158c79435d196ee1f7255a",
    ),
    (
        427433,
        UART + "Res.-SSN-291-2026.pdf",
        "489adbe09891971ab5019a149fe5946f254478a18415c8e1fe36b53c0a13a025",
    ),
    (
        430803,
        UART + "Res-SSN-438-2026-1.pdf",
        "5002e9554268270936eceaa0d1829ef0bd095a76ab207c93316447bef18f9260",
    ),
]
MESES = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]


def importar(db):
    carpeta = CARPETA / "resoluciones_ssn"
    carpeta.mkdir(exist_ok=True)
    for id_, url, huella in EDICIONES:
        norma = db.execute(
            """SELECT numero,fecha,html_gz FROM normas JOIN versiones USING(id)
            WHERE id=? AND version='original' AND organismo='SUPERINTENDENCIA DE SEGUROS DE LA NACION'
              AND detalle='La publicación de InfoLEG se identifica como síntesis.'""",
            (id_,),
        ).fetchone()
        if not norma:
            continue
        destino = carpeta / (huella + ".pdf")
        with TemporaryDirectory(dir=carpeta) as tmp:
            pdf = destino if destino.exists() else Path(tmp) / "resolucion.pdf"
            if not pdf.exists():
                subprocess.run(["curl", "-fsSL", "--max-time", "60", "-o", str(pdf), url], check=True)
            if sha256(pdf.read_bytes()).hexdigest() != huella:
                raise ValueError(f"La edición del PDF de la norma {id_} cambió.")
            texto = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], timeout=60).decode()
            fecha = date.fromisoformat(norma["fecha"])
            fecha_impresa = f"{fecha.day} de {MESES[fecha.month - 1]} de {fecha.year}"
            rotulo = f"RESOL-{fecha.year}-{norma['numero']}-APN-SSN#MEC"
            pagina = " ".join(texto.split("\f", 1)[0].split())
            oficial = texto_oficial(gzip.decompress(norma["html_gz"]).decode())
            if not (
                rotulo in oficial
                and "Número: " + rotulo in pagina
                and fecha_impresa in pagina.lower()
                and "VISTO" in pagina
                and re.search(r"^\s*ART[ÍI]CULO\s+1[º°]?\s*[.-]", texto, re.IGNORECASE | re.MULTILINE)
                and all(len(p.strip()) > 100 for p in texto.rstrip("\f").split("\f"))
            ):
                raise ValueError(f"El instrumento {id_} no superó el cotejo de identificación.")
            if pdf != destino:
                pdf.replace(destino)
        coleccion = "SSN - Kronos" if url.startswith(KRONOS) else "UART"
        registro = fila(
            id_,
            "original",
            coleccion,
            huella,
            datetime.now(UTC).isoformat(timespec="seconds"),
            "descarga del instrumento",
            f"Identificador {rotulo} cotejado con la síntesis oficial y fecha con el catálogo.",
            "instrumento de la SSN extraído de PDF",
            url,
            "resoluciones_ssn/" + destino.name,
            texto,
            1,
        )
        with db:
            db.execute("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", registro)
            db.execute(
                "UPDATE versiones SET estado='copia_fechada' WHERE id=? AND version='original'", (id_,)
            )
        cotejar(db, id_)
        print(f"{id_}: instrumento disponible y síntesis de InfoLEG conservada.", flush=True)


if __name__ == "__main__":
    with abrir() as db:
        importar(db)
