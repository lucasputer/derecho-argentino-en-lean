"""Repite individualmente las pruebas detenidas por límites de recursos de Lean."""

import argparse
import gzip
import json
import sqlite3
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from certificar_corpus import version_herramientas
from revisiones_lean import compatibles
from ejecucion_lean import ejecutar
from certificar_documentos import revision_documental
from consultar_corpus import certificados_vigentes, documentales_por_norma, extraer
from corpus_nacional import BD, RAIZ
from generar import lean_str


def reintentar(db, memoria):
    primaria, documental = version_herramientas(), revision_documental()
    ids = db.execute(
        """SELECT id FROM certificados WHERE estado='revisar_prueba' AND huella_herramientas IN (?,?)
        UNION SELECT id FROM pruebas_documentales WHERE estado='revisar' AND huella_modelo IN (?,?)""",
        (*compatibles(primaria), *compatibles(documental)),
    ).fetchall()
    for (id_,) in ids:
        for es_documento, registros in [
            (False, list(certificados_vigentes(db, id_))),
            (True, list(documentales_por_norma(db, id_))),
        ]:
            for r in registros:
                if r["estado"] not in ("revisar", "revisar_prueba"):
                    continue
                detalle = json.loads(r["detalle"])
                campo = "diagnostico" if es_documento else "diagnostico_lean"
                blob = r["modulo_gz" if es_documento else "modulo_lean_gz"]
                if not blob:
                    continue
                with TemporaryDirectory() as tmp:
                    modulo = gzip.decompress(blob).decode()
                    if es_documento:
                        fuente = Path(tmp) / "cuerpo.txt"
                        cuerpo = extraer(
                            db, argparse.Namespace(accion="cuerpo", id=id_, version=r["version"])
                        )
                        fuente.write_bytes(cuerpo.encode())
                        nombre = f"Gen.Doc{id_}{r['version'].capitalize()}"
                        modulo += f"\n#eval ArLaw.Documento.comprobarFuente {lean_str(str(fuente))} {detalle['bytes_del_cuerpo']} {nombre}.tramos {nombre}.citas\n"
                    try:
                        p = ejecutar(
                            ["lake", "env", "lean", "--stdin", "-j1", "-s65536", f"-M{memoria}"],
                            input=modulo + '\n#eval IO.println "VERIFICACION_TERMINADA"\n',
                            cwd=RAIZ,
                            timeout=1500,
                        )
                    except subprocess.TimeoutExpired:
                        print(f"{id_} {r['version']}: se agotó el tiempo.", flush=True)
                        continue
                if p.returncode or p.stdout.splitlines()[-1:] != ["VERIFICACION_TERMINADA"]:
                    print(f"{id_} {r['version']}: {p.returncode}. {(p.stdout + p.stderr)[-300:]}", flush=True)
                    continue
                detalle.pop(campo, None)
                detalle["memoria_del_reintento_mib"] = memoria
                tabla = "pruebas_documentales" if es_documento else "certificados"
                revision = "huella_modelo" if es_documento else "huella_herramientas"
                with db:
                    cambio = db.execute(
                        f"UPDATE {tabla} SET estado='verificado',detalle=? WHERE id=? AND version=? AND huella_texto=? AND {revision}=?",
                        (
                            json.dumps(detalle, ensure_ascii=False),
                            id_,
                            r["version"],
                            r["huella_texto"],
                            r[revision],
                        ),
                    )
                if cambio.rowcount:
                    print(f"{id_} {r['version']}: verificado.", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--memoria", type=int, default=6144, help="Máximo de MiB para un único proceso de Lean.")
    args = p.parse_args()
    with sqlite3.connect(BD, timeout=90) as db:
        db.row_factory = sqlite3.Row
        reintentar(db, args.memoria)
