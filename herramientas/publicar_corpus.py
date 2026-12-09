"""Publica una copia coherente de la base y los inventarios del corpus nacional."""

import argparse
import csv
import gzip
import io
import json
import sqlite3
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from consultar_corpus import exportar_cotejos, exportar_inventario, exportar_versiones, informe
from corpus_nacional import BD


def verificar_huellas(db):
    for tabla, columna in (("versiones", "html_gz"), ("copias", "texto_gz"), ("anexos", "texto_gz")):
        for id_, version, huella, blob in db.execute(
            f"SELECT id,version,sha256,{columna} FROM {tabla} WHERE {columna} IS NOT NULL"
        ):
            if sha256(gzip.decompress(blob)).hexdigest() != huella:
                raise ValueError(f"La huella de {tabla} para {id_} ({version}) difiere del archivo.")


def publicar(origen, destino):
    destino.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=destino) as tmp:
        carpeta = Path(tmp)
        base = carpeta / "corpus-nacional.sqlite3"
        con_origen = sqlite3.connect(origen.resolve().as_uri() + "?mode=ro", uri=True, timeout=90)
        db = sqlite3.connect(base)
        try:
            con_origen.execute("BEGIN")
            con_origen.execute("SELECT valor FROM configuracion WHERE clave='catalogo'").fetchone()
            con_origen.backup(db)
        finally:
            con_origen.close()
        try:
            db.execute("PRAGMA journal_mode=DELETE")
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("La base copiada no superó el control de integridad de SQLite.")
            verificar_huellas(db)
            db.row_factory = sqlite3.Row
            reporte = informe(db)
            cobertura = carpeta / "cobertura_nacional.json"
            cobertura.write_text(json.dumps(reporte, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            cotejos = carpeta / "cotejos_con_infoleg.csv"
            with cotejos.open("w", encoding="utf-8", newline="") as f:
                exportar_cotejos(db, f)
            inventario = carpeta / "inventario-de-copias.zip"
            with ZipFile(inventario, "w", ZIP_DEFLATED, compresslevel=5) as z:
                z.write(cobertura, cobertura.name)
                z.write(cotejos, cotejos.name)
                for nombre, funcion in (
                    ("inventario_de_copias.csv", exportar_inventario),
                    ("versiones_y_pruebas.csv", exportar_versiones),
                    ("pendientes.csv", lambda db, f: exportar_versiones(db, f, solo_pendientes=True)),
                ):
                    with z.open(nombre, "w") as b, io.TextIOWrapper(b, encoding="utf-8-sig", newline="") as f:
                        funcion(db, f)
            with ZipFile(inventario) as z:
                if z.testzip():
                    raise ValueError("El inventario comprimido no superó el control de integridad.")
                with (
                    z.open("versiones_y_pruebas.csv") as b,
                    io.TextIOWrapper(b, encoding="utf-8-sig", newline="") as f,
                ):
                    estados = Counter()
                    for r in csv.DictReader(f):
                        if r["comprobacion"] in ("articulado verificado", "documento verificado") and not (
                            len(r["sha256_modulo_lean"]) == 64 and len(r["huella_generador_lean"]) == 64
                        ):
                            raise ValueError(f"Falta identificar el módulo verificado para {r['id_infoleg']}.")
                        estados[r["version"], r["comprobacion"]] += 1
                for version, e in reporte["etapas"].items():
                    total = sum(n for (v, _), n in estados.items() if v == version)
                    probadas = (
                        estados[version, "articulado verificado"] + estados[version, "documento verificado"]
                    )
                    if (total, probadas, estados[version, "sin texto"]) != (
                        e["catalogo"],
                        e["versiones_con_prueba_lean"],
                        e["pendientes_de_texto"],
                    ):
                        raise ValueError(f"Los totales del inventario difieren de la cobertura para {version}.")
        finally:
            db.close()
        for p in [base, inventario, cobertura, cotejos]:
            p.replace(destino / p.name)
    return reporte


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=BD)
    parser.add_argument("--destino", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(publicar(args.base, args.destino)["etapas"], indent=2, ensure_ascii=False))
