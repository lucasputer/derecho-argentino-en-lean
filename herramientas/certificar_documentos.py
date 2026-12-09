"""Comprueba en Lean los documentos pendientes de desambiguación o publicados sin articulado."""

import argparse
import gzip
import json
import sqlite3
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import analizar_normas
import estructura_documental as estructura
import generar
import ejecucion_lean
import documento_por_bloques
from revisiones_lean import compatibles
from certificar_corpus import version_herramientas
from corpus_nacional import BD, RAIZ

ESQUEMA = """
CREATE TABLE IF NOT EXISTS pruebas_documentales (
  id INTEGER NOT NULL, version TEXT NOT NULL, huella_texto TEXT NOT NULL,
  huella_modelo TEXT NOT NULL, estado TEXT NOT NULL, detalle TEXT NOT NULL, modulo_gz BLOB,
  PRIMARY KEY(id,version)
)"""
SELECCION = """
SELECT n.id,n.tipo,n.numero,n.fecha,v.version,v.estado,c.huella_texto,p.formato,
  CASE WHEN v.estado='recuperado' THEN v.html_gz ELSE p.texto_gz END AS documento
FROM certificados c JOIN versiones v USING(id,version) JOIN normas n USING(id)
LEFT JOIN copias p ON p.rowid=(SELECT s.rowid FROM copias s WHERE v.estado='copia_fechada'
    AND (s.id,s.version)=(v.id,v.version) ORDER BY s.prioridad,s.coleccion LIMIT 1)
WHERE c.id=? AND c.version=? AND c.estado='revisar_estructura' AND c.huella_herramientas IN (?,?,?)
  AND c.huella_texto=CASE WHEN v.estado='recuperado' THEN v.sha256 ELSE p.sha256 END
"""


# Esta revisión anterior extrajo los mismos artículos y rótulos. Sus resultados
# de compilación se vuelven a comprobar con el verificador actual.
EXTRACTOR_ANTERIOR = "b4da61b4657038b1ea7d9c3befec9334acb9d156d63bdc4e5ce241e1f792d5b4"


def revision_documental():
    h = sha256(version_herramientas().encode())
    for p in (
        Path(__file__),
        Path(estructura.__file__),
        Path(documento_por_bloques.__file__),
        RAIZ / "ArLaw/Documento.lean",
        RAIZ / "ArLaw/DocumentoPorBloques.lean",
    ):
        h.update(p.read_bytes())
    return h.hexdigest()


def verificar(lote):
    if not lote:
        return
    prefijo = "import ArLaw.DocumentoPorBloques\nimport ArLaw.Index\n"
    try:
        entrada = prefijo + "\n".join(r[2].split("import ArLaw.Index\n", 1)[1] + r[3] for r in lote)
        # Un límite por proceso permite aislar un documento grande sin agotar la memoria del equipo.
        salida = ejecucion_lean.ejecutar(
            ["lake", "env", "lean", "--stdin", "-M", "1600", "-j", "1", "-s", "65536"],
            cwd=RAIZ,
            input=entrada + '\n#eval IO.println "VERIFICACION_TERMINADA"\n',
            timeout=300 if len(lote) > 1 else 600,
        )
        error = (
            ""
            if salida.returncode == 0 and salida.stdout.splitlines()[-1:] == ["VERIFICACION_TERMINADA"]
            else (
                (salida.stdout + salida.stderr).strip()[-1800:]
                or f"Lean terminó con código {salida.returncode}."
            )
        )
    except subprocess.TimeoutExpired:
        error = "Lean agotó el tiempo disponible."
    if error and len(lote) > 1:
        mitad = len(lote) // 2
        verificar(lote[:mitad])
        verificar(lote[mitad:])
    else:
        for r in lote:
            r.append(error)


def procesar(claves, caminos, modelo, revision):
    db = sqlite3.connect(BD, timeout=90)
    db.row_factory = sqlite3.Row
    temporales = TemporaryDirectory()
    try:
        lote = []
        for id_, v in claves:
            r = db.execute(SELECCION, (id_, v, *compatibles(modelo), EXTRACTOR_ANTERIOR)).fetchone()
            if r:
                try:
                    cuerpo = estructura.cuerpo(r)
                    detalle, modulo = estructura.modulo(r, caminos, cuerpo)
                    nombre = f"Gen.Doc{id_}{v.capitalize()}"
                    archivo = Path(temporales.name) / f"{nombre}.txt"
                    archivo.write_bytes(cuerpo.encode())
                    lectura = f"\n#eval ArLaw.Documento.comprobarFuente {generar.lean_str(str(archivo))} {detalle['bytes_del_cuerpo']} {nombre}.tramos {nombre}.citas\n"
                    lote.append([r, detalle, modulo, lectura])
                except ValueError as e:
                    lote.append([r, {}, None, "", str(e)])
        pequenos = []
        for r in lote:
            if r[2] and len(r[2]) > 30000:
                verificar([r])
            elif r[2]:
                pequenos.append(r)
        verificar(pequenos)
        with db:
            for r, detalle, modulo, _, error in lote:
                if error:
                    detalle["diagnostico"] = error
                db.execute(
                    "INSERT OR REPLACE INTO pruebas_documentales VALUES(?,?,?,?,?,?,?)",
                    (
                        r["id"],
                        r["version"],
                        r["huella_texto"],
                        revision,
                        "revisar" if error else "verificado",
                        json.dumps(detalle, ensure_ascii=False),
                        gzip.compress(modulo.encode(), mtime=0) if modulo else None,
                    ),
                )
    finally:
        temporales.cleanup()
        db.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--procesos", type=int, default=4)
    cli.add_argument("--limite", type=int)
    cli.add_argument("--seguir", action="store_true")
    args = cli.parse_args()
    if args.procesos < 1 or (args.limite is not None and args.limite < 1):
        cli.error("La cantidad debe ser positiva.")
    subprocess.run(["lake", "build", "ArLaw.DocumentoPorBloques", "ArLaw.Index"], cwd=RAIZ, check=True)
    modelo = version_herramientas()
    revision = revision_documental()
    db = sqlite3.connect(BD, timeout=90)
    db.execute(ESQUEMA)
    claves, _ = analizar_normas.load_infoleg_index()
    caminos = {}
    for _, _, _, parte in generar.partes_del_indice(sorted(claves)):
        caminos.update(parte)
    while True:
        pares = db.execute(
            """SELECT c.id,c.version FROM certificados c
        LEFT JOIN pruebas_documentales p USING(id,version)
        WHERE c.estado='revisar_estructura' AND c.huella_herramientas IN (?,?,?)
          AND (p.id IS NULL OR p.huella_texto!=c.huella_texto OR (p.huella_modelo NOT IN (?,?) OR (p.estado='revisar' AND p.huella_modelo!=?)))
        ORDER BY c.version, (json_extract(c.detalle,'$.articulos_detectados')>150),
                    (c.id*137)%1009, c.id,c.version LIMIT ?""",
            (*compatibles(modelo), EXTRACTOR_ANTERIOR, *compatibles(revision), revision, args.limite or -1),
        ).fetchall()
        if pares:
            print(f"Versiones a comprobar: {len(pares)}.", flush=True)
            with ThreadPoolExecutor(args.procesos) as pool:
                tareas = [
                    pool.submit(procesar, pares[i : i + 16], caminos, modelo, revision)
                    for i in range(0, len(pares), 16)
                ]
                for t in tareas:
                    t.result()
        if not args.seguir or args.limite:
            break
        if not pares:
            if not db.execute(
                "SELECT 1 FROM versiones WHERE estado IN ('pendiente','reintentar') LIMIT 1"
            ).fetchone():
                break
            time.sleep(20)
    db.close()


if __name__ == "__main__":
    main()
