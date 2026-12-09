"""Incorpora copias fechadas de normas del MERCOSUR identificadas por el catálogo nacional."""

import argparse
import csv
import io
import re
import tarfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from corpus_nacional import CARPETA, abrir, activar_disponibles
from importar_colecciones import FUENTES, fila, obtener

REVISION = "86342963349515c55b8a13fef68841c8e43e2377"
PAQUETE = "mercosur-86342963.tar.gz"
ARCHIVO = "https://codeload.github.com/silvia-mov/normativa-mercosur/tar.gz/" + REVISION
HUELLA = "02f2fec1c4ee4150377a8c1a3aa30d63f751fec9f57622e850097d99d3f5cd89"
ORGANOS = {
    "Directiva CCM": ("Directiva", "COMISION DE COMERCIO DEL MERCOSUR", "CCM/DIR"),
    "Resolución GMC": ("Resolución", "GRUPO DEL MERCADO COMUN", "GMC/RES"),
    "Decisión CMC": ("Decisión", "CONSEJO DEL MERCADO COMUN", "CMC/DEC"),
}


def original(texto, codigo, numero, anio):
    cabecera, separador, cuerpo = texto.partition("-" * 70)
    if not separador or not cuerpo.strip():
        return
    if re.search(r"fe de erratas|[_ -](?:FERR|FE)[_ .-]|texto ordenado", cabecera, re.I):
        return
    clave = re.escape(codigo).replace("/", r"\s*/\s*")
    m = re.search(
        r"MERCOSUR\s*/\s*" + clave + r"\.?\s*N[°ºo]?\.?\s*(\d+)\s*/\s*(\d{4}|\d{2})\b",
        cuerpo[:900],
        re.I,
    )
    if (
        m
        and int(m[1]) == numero
        and str(anio).endswith(m[2])
        and re.search(r"art[íi]culo\s*1|art\.\s*1", cuerpo, re.I)
    ):
        return cuerpo.strip()


def importar(db, archivo):
    candidatos = defaultdict(list)
    for r in db.execute(
        """
        SELECT n.id,n.tipo,n.organismo,n.numero,n.fecha,v.estado,
          EXISTS(SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version)) AS tiene_copia
        FROM normas n JOIN versiones v USING(id) WHERE v.version='original'
          AND n.organismo IN (?,?,?)""",
        tuple(o[1] for o in ORGANOS.values()),
    ):
        if r["numero"].isdecimal():
            candidatos[r["tipo"], r["organismo"], int(r["numero"]), r["fecha"]].append(r)
    raiz = "normativa-mercosur-" + REVISION + "/"
    lotes = {}
    with tarfile.open(archivo) as tar:
        indice = tar.extractfile(raiz + "indices/indice_normativa_mercosur.csv")
        for r in csv.DictReader(io.TextIOWrapper(indice, encoding="utf-8-sig")):
            if r["TIPO"] not in ORGANOS or r["IDIOMA_TEXTO"] != "ES" or not r["TEXTO"] or r["NOTA"]:
                continue
            tipo, organismo, codigo = ORGANOS[r["TIPO"]]
            try:
                numero, anio = map(int, r["NUMERO"].split("/"))
                fecha = datetime.strptime(r["FECHA"], "%d/%m/%Y").date()
            except ValueError:
                continue
            ids = candidatos.get((tipo, organismo, numero, fecha.isoformat()), [])
            if len(ids) != 1 or ids[0]["tiene_copia"] or ids[0]["estado"] == "recuperado" or anio != fecha.year:
                continue
            cuerpo = original(tar.extractfile(raiz + r["TEXTO"]).read().decode(), codigo, numero, anio)
            if not cuerpo:
                continue
            id_ = ids[0]["id"]
            fuente = "https://github.com/silvia-mov/normativa-mercosur/blob/" + REVISION + "/" + r["TEXTO"]
            registro = fila(
                id_,
                "original",
                "Normativa del MERCOSUR en texto",
                REVISION,
                "2026-12-03",
                "edición de la colección independiente",
                "órgano, número, año y fecha de aprobación coincidentes",
                "texto convertido del documento del MERCOSUR",
                fuente,
                r["TEXTO"],
                cuerpo,
                8,
            )
            lotes[id_] = None if id_ in lotes else registro
    with db:
        registros = [r for r in lotes.values() if r]
        db.executemany("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", registros)
    activar_disponibles(db)
    return len(registros)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archivos", type=Path, default=CARPETA / "colecciones")
    args = cli.parse_args()
    FUENTES[PAQUETE] = (ARCHIVO, HUELLA)
    with abrir() as db:
        print(f"Copias identificadas: {importar(db, obtener(args.archivos, PAQUETE))}.")
