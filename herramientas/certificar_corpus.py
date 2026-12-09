#!/usr/bin/env python3
"""Extrae artículos de las versiones recuperadas y comprueba cada módulo con Lean."""

import argparse
import gzip
import json
import re
import sqlite3
import subprocess
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import analizar_normas as analisis
import generar
import ejecucion_lean
from revisiones_lean import compatibles
from corpus_nacional import BASE, BD, RAIZ, ruta_oficial

CENTRALES = {s["id_norma"]: s for s in analisis.CORE_STATUTES}
ESQUEMA = """
CREATE TABLE IF NOT EXISTS certificados (
  id INTEGER NOT NULL, version TEXT NOT NULL, huella_texto TEXT NOT NULL,
  huella_herramientas TEXT NOT NULL, estado TEXT NOT NULL, detalle TEXT NOT NULL,
  modulo_lean_gz BLOB, PRIMARY KEY(id,version)
)
"""


def version_herramientas():
    h = sha256()
    for ruta in [
        Path(__file__),
        Path(ejecucion_lean.__file__),
        Path(analisis.__file__),
        Path(generar.__file__),
        RAIZ / "ArLaw/Basic.lean",
        RAIZ / "ArLaw/Index.lean",
        RAIZ / "lean-toolchain",
        *sorted((RAIZ / "ArLaw/Index").glob("*.lean")),
    ]:
        h.update(ruta.read_bytes())
    return h.hexdigest()


def bloques_de_copia(texto, formato):
    if formato == "texto sin estructura HTML":
        # Los registros del Boletín juntan párrafos y títulos en una línea.
        # Sólo se separan encabezados con separador explícito de artículo.
        texto = re.sub(
            r"(?i)(?<!\w)((?:art[íi]culo|art\.)\s+\d+(?:\s*[°º])?(?:\s+(?:bis|ter|qu[aá]ter))?\s*\.?\s*[—–-])",
            r"\n\1",
            texto,
        )
    lineas = texto.splitlines()
    if formato == "markdown":
        # Las citas de artículos que una norma reemplaza vienen en negrita.
        # Se conservan como texto y sólo se convierten los encabezados de sección.
        lineas = [re.sub(r"^#{1,6}\s+", "", l) for l in lineas]
    return [l.strip() for l in lineas if l.strip()]


def preparar_modulo(fila, caminos, carpeta):
    id_, version = fila["id"], fila["version"]
    if fila["estado"] == "recuperado":
        p = analisis.InfolegHTMLParser()
        p.feed(gzip.decompress(fila["documento"]).decode())
        p.close()
        bloques = p.blocks
    else:
        texto = gzip.decompress(fila["documento"]).decode()
        bloques = bloques_de_copia(texto, fila["formato"])
    central = CENTRALES.get(id_, {})
    if central and ("original" if central["fuente"].endswith("/texto") else "actualizado") != version:
        central = {}
    numero = fila["numero"].strip()
    es_ley = fila["tipo"] == "Ley" and numero.isdecimal()
    spec = dict(
        central,
        id_norma=id_,
        codigo=central.get("codigo", f"INFOLEG-{id_}"),
        titulo=f"{fila['tipo']} {numero} — {fila['titulo']} ({version})",
        ley_num=numero if es_ley else "",
        separar_anexos=not central,
        module=f"N{id_}{version.capitalize()}",
        fuente=BASE + ruta_oficial(id_, version),
    )
    articulos = analisis.articulos_de_bloques(spec, bloques)
    repetidos = [clave for clave, n in Counter(a.key for a in articulos).items() if n > 1]
    if not articulos or repetidos:
        return (
            "revisar_estructura",
            {"articulos_detectados": len(articulos), "bloques": len(bloques), "claves_repetidas": repetidos},
            None,
        )
    norma = analisis.analizar_articulos(spec, articulos, caminos.keys())
    prefijos = {"Decreto": "decreto", "Decreto/Ley": "decreto-ley"}
    if fila["tipo"] in prefijos and numero.isdecimal() and fila["fecha"][:4].isdigit():
        propia = f"{prefijos[fila['tipo']]}:{int(numero)}/{fila['fecha'][:4]}"
        norma.external_refs = [r for r in norma.external_refs if r.target != propia]
    resumen = generar.generate_statute_module(norma, caminos, str(carpeta))
    texto = (carpeta / (norma.module + ".lean")).read_text()
    procedencia = fila["coleccion"] or "portal oficial"
    fecha = fila["fecha_copia"] or fila["consulta"]
    nota = f"Texto utilizado: {procedencia}. Fecha registrada: {fecha}. SHA-256: {fila['sha256']}."
    texto = texto.replace("Fuente oficial:", nota + "\nPágina de referencia:", 1)
    texto = texto.replace(
        "namespace Gen.", "set_option maxRecDepth 8192\nset_option maxHeartbeats 4000000\n\nnamespace Gen.", 1
    )
    return "para_verificar", resumen, texto


def comprobar(texto):
    p = ejecucion_lean.ejecutar(
        ["lake", "env", "lean", "--stdin", "-j1", "-M1800", "-s65536"],
        cwd=RAIZ,
        input=texto + '\n#eval IO.println "VERIFICACION_TERMINADA"\n',
        timeout=600,
    )
    if p.returncode or p.stdout.splitlines()[-1:] != ["VERIFICACION_TERMINADA"]:
        return (p.stdout + p.stderr).strip()[
            -1500:
        ] or f"Lean terminó sin confirmar el lote (código {p.returncode})."
    return ""


def procesar(db, filas, caminos, revision):
    with tempfile.TemporaryDirectory() as carpeta:
        registros = []
        for fila in filas:
            estado, detalle, texto = preparar_modulo(fila, caminos, Path(carpeta))
            detalle.update(
                origen_del_texto=fila["coleccion"] or "portal oficial",
                edicion=fila["edicion"],
                fecha_de_fuente=fila["fecha_copia"] or fila["consulta"],
                huella_texto=fila["sha256"],
            )
            registros.append([fila, estado, detalle, texto])
        preparados = [r for r in registros if r[3]]
        if preparados:
            cabecera = "import ArLaw.Basic\nimport ArLaw.Index\n"
            cuerpos = [r[3].split("import ArLaw.Index\n", 1)[1] for r in preparados]
            try:
                fallo_lote = comprobar(cabecera + "\n".join(cuerpos))
            except subprocess.TimeoutExpired:
                fallo_lote = "Tiempo de compilación del lote agotado."
            for r in preparados:
                try:
                    fallo = comprobar(r[3]) if fallo_lote else ""
                except subprocess.TimeoutExpired:
                    fallo = "Tiempo de compilación individual agotado."
                r[1] = "revisar_prueba" if fallo else "verificado"
                if fallo:
                    r[2]["diagnostico_lean"] = fallo
        with db:
            for fila, estado, detalle, texto in registros:
                db.execute(
                    "INSERT OR REPLACE INTO certificados VALUES(?,?,?,?,?,?,?)",
                    (
                        fila["id"],
                        fila["version"],
                        fila["sha256"],
                        revision,
                        estado,
                        json.dumps(detalle, ensure_ascii=False),
                        gzip.compress(texto.encode(), mtime=0) if texto else None,
                    ),
                )


# Se enumeran primero las claves. Cada trabajador lee sólo los cuerpos de su lote.
LECTURA = """
          SELECT n.*,v.version,v.estado,
            CASE WHEN v.estado='recuperado' THEN v.sha256 ELSE copia.sha256 END AS sha256,
            CASE WHEN v.estado='recuperado' THEN v.html_gz ELSE copia.texto_gz END AS documento,
            copia.coleccion,copia.edicion,copia.formato,copia.fecha AS fecha_copia,v.consulta
          FROM versiones v JOIN normas n ON n.id=v.id
          LEFT JOIN copias copia ON copia.rowid=(
              SELECT c.rowid FROM copias c WHERE v.estado='copia_fechada'
              AND c.id=v.id AND c.version=v.version ORDER BY c.prioridad,c.coleccion LIMIT 1)
          WHERE v.id=? AND v.version=? AND v.estado IN ('recuperado','copia_fechada')"""


def procesar_grupo(pares, caminos, revision):
    db = sqlite3.connect(BD, timeout=90)
    db.row_factory = sqlite3.Row
    try:
        filas = [db.execute(LECTURA, par).fetchone() for par in pares]
        procesar(db, [f for f in filas if f is not None], caminos, revision)
    finally:
        db.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seguir", action="store_true", help="Procesa también los nuevos textos que lleguen.")
    cli.add_argument("--procesos", type=int, default=2, help="Cantidad de lotes de Lean en paralelo.")
    args = cli.parse_args()
    if args.procesos < 1:
        cli.error("La cantidad de procesos tiene que ser positiva.")
    db = sqlite3.connect(BD, timeout=45)
    db.row_factory = sqlite3.Row
    db.execute(ESQUEMA)
    from importar_colecciones import ESQUEMA as esquema_copias

    db.executescript(esquema_copias)
    subprocess.run(["lake", "build", "ArLaw"], cwd=RAIZ, check=True)
    claves, _ = analisis.load_infoleg_index()
    caminos = {}
    for _, _, _, parte in generar.partes_del_indice(sorted(claves)):
        caminos.update(parte)
    revision = version_herramientas()
    while True:
        pares = db.execute(
            """
            SELECT v.id,v.version FROM versiones v LEFT JOIN certificados c USING(id,version)
            WHERE v.estado IN ('recuperado','copia_fechada') AND
              (c.id IS NULL OR c.huella_herramientas NOT IN (?,?) OR c.huella_texto!=CASE
                WHEN v.estado='recuperado' THEN v.sha256 ELSE (SELECT p.sha256 FROM copias p
                  WHERE (p.id,p.version)=(v.id,v.version) ORDER BY p.prioridad,p.coleccion LIMIT 1) END)
            ORDER BY v.version,v.id""",
            compatibles(revision),
        ).fetchall()
        if pares:
            with ThreadPoolExecutor(args.procesos) as grupos:
                tareas = [
                    grupos.submit(procesar_grupo, pares[i : i + 24], caminos, revision)
                    for i in range(0, len(pares), 24)
                ]
                for tarea in tareas:
                    tarea.result()
        elif (
            args.seguir
            and db.execute(
                "SELECT 1 FROM versiones WHERE estado IN ('pendiente','reintentar') LIMIT 1"
            ).fetchone()
        ):
            time.sleep(20)
        else:
            break
    print(dict(db.execute("SELECT estado,COUNT(*) FROM certificados GROUP BY estado")))
    db.close()


if __name__ == "__main__":
    main()
