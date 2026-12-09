"""Contrasta las dos ediciones del Boletín del 18 de abril de 2024 para recuperar originales."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from corpus_nacional import BASE, CARPETA, abrir, activar_disponibles
from cotejar_copias import normalizar
from identificar_reformas import NOTA
from importar_colecciones import ARTICULADO, FUENTES, HF, OTRO_TEXTO, fila, id_de_ficha, obtener

ANTERIOR = "fcef7614b0b07e1092031386506826169f69cdb4"
NUEVA = "0428fe91dadbd2b10b937220502b235bb2feaf3c"
ARCHIVOS = {
    "boletin-2024-04-18-anterior.jsonl": (
        ANTERIOR,
        "ad882fbbf36cadea76f31205588851abdf29d4e01a3db935cd87d33073cde327",
    ),
    "boletin-2024-04-18.jsonl": (NUEVA, "680782d2bfecbb8e0ffa0e4c9978de33d962b3266d50ea5c8241d6525fa0529e"),
}
IDENTIDAD = ("url", "date", "entity", "name", "title")
ORIGINAL = "texto completo de la norma"
ACTUALIZADO = "texto actualizado de la norma"


def atribuir(antes, despues):
    if not despues or any(antes[k] != despues[k] for k in IDENTIDAD):
        return
    etiquetas = [
        s.strip().casefold()
        for s in despues["summary"].splitlines()
        if s.strip().casefold() in (ORIGINAL, ACTUALIZADO)
    ]
    if etiquetas not in ([ORIGINAL], [ORIGINAL, ACTUALIZADO]):
        return
    original = normalizar(antes["content"] or "")
    posterior = normalizar(despues["full_text"] or "")
    ficha = normalizar(despues["summary"] or "")
    if min(len(original), len(posterior)) < 80 or original == ficha or posterior == ficha:
        return
    if re.search(
        r"enlaces? autorizad[oa]s? por la entidad citada|fecha de sanci[óo]n.{0,60}publicada en el bolet[ií]n",
        original[:1000],
        re.I,
    ):
        return
    if re.match(
        r"\(?nota (?:de )?infoleg|ver (?:anexo|archivo)|texto (?:no disponible|pendiente)", original, re.I
    ):
        return
    if antes["name"].casefold().startswith("comunicación") and not re.search(
        r"nos dirigimos|comunicamos a|por la presente", original, re.I
    ):
        return
    if etiquetas == [ORIGINAL]:
        if original == posterior:
            return (
                "único enlace original en la ficha de abril de 2024 y cuerpos coincidentes en ambas ediciones"
            )
        return
    if (
        original == posterior
        or NOTA.search(original)
        or re.search(r"ver antecedentes normativos", original, re.I)
    ):
        return
    if ARTICULADO.search(original) or OTRO_TEXTO.search(original):
        return "original inferido del orden de los botones de la ficha en abril de 2024 y de dos cuerpos distintos"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archivos", type=Path, default=CARPETA / "colecciones")
    args = cli.parse_args()
    for nombre, (rev, huella) in ARCHIVOS.items():
        FUENTES[nombre] = (
            f"{HF}/marianbasti/boletin-oficial-argentina/resolve/{rev}/boletin-oficial-argentina.jsonl",
            huella,
        )
    db = abrir()
    ids = {
        r[0]
        for r in db.execute("""SELECT id FROM versiones v WHERE version='original' AND estado!='recuperado'
            AND NOT EXISTS(SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version))""")
    }

    def leer(nombre):
        with obtener(args.archivos, nombre).open() as archivo:
            for l in archivo:
                r = json.loads(l)
                i = id_de_ficha(r["url"])
                if i in ids:
                    yield i, r

    pares = {}
    for i, r in leer("boletin-2024-04-18.jsonl"):
        pares[i] = None if i in pares else r
    candidatos = {}
    for i, r in leer("boletin-2024-04-18-anterior.jsonl"):
        evidencia = atribuir(r, pares.get(i))
        if evidencia:
            registro = fila(
                i,
                "original",
                "Boletín recopilado (abril de 2024)",
                ANTERIOR,
                "2024-04-18",
                "edición archivada; corroboración de ficha en " + NUEVA,
                evidencia,
                "publicación histórica con o sin articulado",
                BASE + r["url"],
                r["url"],
                r["content"].strip(),
                55,
            )
            if i not in candidatos:
                candidatos[i] = registro
            elif candidatos[i] and candidatos[i][10] != registro[10]:
                candidatos[i] = None
    resultados = [r for r in candidatos.values() if r]
    with db:
        db.executemany("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", resultados)
    activar_disponibles(db)
    print(dict(Counter(r[6] for r in resultados)))
    db.close()


if __name__ == "__main__":
    main()
