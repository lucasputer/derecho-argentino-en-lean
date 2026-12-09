#!/usr/bin/env python3
"""Importa ediciones reproducibles de colecciones públicas para la auditoría de InfoLEG."""

import argparse
import gzip
import json
import re
import subprocess
import tarfile
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from corpus_nacional import CARPETA, abrir, activar_disponibles, preparar

HF = "https://huggingface.co/datasets"
LAWCODEX = "19f66ed4421b3b14b98bae6f68c09086ebd072de"
UNLU = "869c546c67b1f980f8ba8b496cf96f4171ddfec0"
IPFS = "e992b7726860196fef3807302d13f82fe8ad2c60"
BOLETIN = "f5dffdf364bdd21ee1e1c0728ed0ea38392c0f6c"
FUENTES = {
    "lawcodex.tar.gz": (
        f"https://codeload.github.com/LawCodex/ar/tar.gz/{LAWCODEX}",
        "ec5f11a0a97e8bb82e00133cb70fcaf2b1b6751edcc1224d31db6dd50bb18c27",
    ),
    "unlu.jsonl": (
        f"{HF}/LICDIA-UNLu/normativa-universitaria-argentina/resolve/{UNLU}/data/normativa.jsonl",
        "3ee569080531369a1ae4c566fe5b043c85e91ed82983561fe6c821d7df832f39",
    ),
    "boletin.jsonl": (
        f"{HF}/marianbasti/boletin-oficial-argentina/resolve/{BOLETIN}/boletin-oficial-argentina.jsonl",
        "2b3a12fee19b1a2305907f3e8713032f7274090e7765656256385c1156d88c77",
    ),
}
for nombre, huella in [
    ("laws.parquet", "2a26e54d564dc088bf78a7e7755cefa4b76721b9adb86ad459a9060faf39302b"),
    (
        "laws-ar-decretos-tip1-r3-20261129-00001.parquet",
        "2eb0cd2d3ac8aaf4658afa66cd0b7b81062ac8931df727d4f8a29c9165fd1fe2",
    ),
    (
        "laws-ar-decretos-tip2-r3c-20261129-00001.parquet",
        "198c789393a2da5d2c1f4ff0e6c4b39b9de3f7cce50af0acde86be40741124e3",
    ),
]:
    FUENTES[f"ipfs/{nombre}"] = (
        f"{HF}/endomorphosis/ipfs_argentina_laws/resolve/{IPFS}/data/{nombre}",
        huella,
    )

ARTICULADO = re.compile(r"\b(?:art[íi]culo|art\.)\s*1\s*[°.º—-]", re.I)
OTRO_TEXTO = re.compile(
    r"\b(?:art[íi]culo|art\.)\s*(?:primero|[úu]nico|1(?![0-9]))\b|"
    r"\b(?:resuelve[n]?|dispone[n]?|decreta[n]?|decide[n]?|acuerda[n]?)\s*:|"
    r"t[ée]ngase por ley de la naci[óo]n|(?:comun[íi]quese|reg[íi]strese),\s*(?:publ[íi]quese|comun[íi]quese)|"
    r"\b(?:el directorio|este directorio|el tribunal)\s+(?:resuelve|acuerda)\b",
    re.I,
)
ESQUEMA = """
    CREATE TABLE IF NOT EXISTS copias (
      id INTEGER NOT NULL, version TEXT NOT NULL, coleccion TEXT NOT NULL, edicion TEXT NOT NULL,
      fecha TEXT NOT NULL, tipo_fecha TEXT NOT NULL, atribucion TEXT NOT NULL, formato TEXT NOT NULL,
      fuente TEXT NOT NULL, ubicacion TEXT NOT NULL, sha256 TEXT NOT NULL, texto_gz BLOB NOT NULL,
      prioridad INTEGER NOT NULL, PRIMARY KEY(id,version,coleccion)
    );
    CREATE TABLE IF NOT EXISTS anexos (
      id INTEGER NOT NULL, version TEXT NOT NULL, coleccion TEXT NOT NULL, edicion TEXT NOT NULL,
      posicion INTEGER NOT NULL, url TEXT NOT NULL, paginas INTEGER, paginas_ocr INTEGER,
      sha256 TEXT NOT NULL, texto_gz BLOB NOT NULL, PRIMARY KEY(id,version,coleccion,posicion)
    );
    CREATE INDEX IF NOT EXISTS elegir_copia ON copias(version,id,prioridad);
"""


def obtener(carpeta, nombre):
    ruta = carpeta / nombre
    url, huella = FUENTES[nombre]
    if not ruta.is_file():
        ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = ruta.with_suffix(ruta.suffix + ".parcial")
        subprocess.run(
            [
                "curl",
                "--fail",
                "--location",
                "--silent",
                "--show-error",
                "--retry",
                "2",
                "--output",
                str(temporal),
                url,
            ],
            check=True,
        )
        temporal.replace(ruta)
    if huella:
        h = sha256()
        with ruta.open("rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        if h.hexdigest() != huella:
            raise ValueError(f"La huella de {nombre} difiere de la registrada para esta edición.")
    return ruta


def fila(
    id_,
    version,
    coleccion,
    edicion,
    fecha,
    tipo_fecha,
    atribucion,
    formato,
    fuente,
    ubicacion,
    texto,
    prioridad,
):
    datos = texto.encode()
    return (
        id_,
        version,
        coleccion,
        edicion,
        fecha,
        tipo_fecha,
        atribucion,
        formato,
        fuente,
        ubicacion,
        sha256(datos).hexdigest(),
        gzip.compress(datos, compresslevel=4, mtime=0),
        prioridad,
    )


def lawcodex(carpeta, enlaces):
    with tarfile.open(obtener(carpeta, "lawcodex.tar.gz"), "r|gz") as tar:
        for item in tar:
            if not item.isfile() or not item.name.endswith(".md"):
                continue
            contenido = tar.extractfile(item).read().decode()
            partes = contenido.split("---\n", 2)
            if len(partes) != 3 or partes[0]:
                continue
            meta = dict(re.findall(r"^([a-z_]+): (.+)$", partes[1], re.M))
            meta = {k: v.strip('"') for k, v in meta.items()}
            url = meta.get("source_text", "").replace("http:", "https:", 1)
            par = enlaces.get(url)
            if not par or meta.get("infoleg_id") != str(par[0]):
                continue
            if not ARTICULADO.search(partes[2]):
                continue
            yield fila(
                *par,
                "LawCodex",
                LAWCODEX,
                meta["retrieved"],
                "captura declarada",
                "enlace de versión",
                "markdown",
                url,
                item.name,
                partes[2],
                10,
            )


def universidad(carpeta, enlaces):
    with obtener(carpeta, "unlu.jsonl").open(encoding="utf-8") as f:
        for linea in f:
            r = json.loads(linea)
            url = (r["texto_url"] or "").replace("http:", "https:", 1)
            par = enlaces.get(url)
            if (
                not par
                or str(par[0]) != str(r["id_infoleg"])
                or par[1] != r["version_texto"]
                or not r["texto"]
            ):
                continue
            yield fila(
                *par,
                "UNLu",
                UNLU,
                r["descargado"],
                "captura declarada",
                "enlace de versión",
                "texto",
                url,
                str(par[0]),
                r["texto"],
                5,
            )


def guardar_anexos(db, carpeta, enlaces):
    with obtener(carpeta, "unlu.jsonl").open(encoding="utf-8") as f, db:
        for linea in f:
            r = json.loads(linea)
            par = enlaces.get((r["texto_url"] or "").replace("http:", "https:", 1))
            if (
                not par
                or str(par[0]) != str(r["id_infoleg"])
                or par[1] != r["version_texto"]
                or not r["texto"]
            ):
                continue
            for pos, anexo in enumerate(r.get("anexos") or [], 1):
                texto = (anexo.get("texto") or "").encode()
                db.execute(
                    "INSERT OR REPLACE INTO anexos VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (
                        *par,
                        "UNLu",
                        UNLU,
                        pos,
                        anexo["url"],
                        anexo.get("paginas"),
                        anexo.get("paginas_ocr"),
                        sha256(texto).hexdigest(),
                        gzip.compress(texto, mtime=0),
                    ),
                )


def investigadores(carpeta, enlaces):
    import duckdb

    cn = duckdb.connect()
    for nombre in FUENTES:
        if not nombre.endswith(".parquet"):
            continue
        ruta = obtener(carpeta, nombre)
        cur = cn.execute(
            "SELECT source_url,text,id,retrieved_at,metadata_json FROM read_parquet(?)", [str(ruta)]
        )
        while grupo := cur.fetchmany(200):
            for url, texto, clave, fecha, metadatos in grupo:
                url = (url or "").replace("http:", "https:", 1)
                par = enlaces.get(url)
                if not par or not texto:
                    continue
                md = json.loads(metadatos or "{}")
                formato = "texto con datos testados" if md.get("x_redacted") else "texto"
                yield fila(
                    *par,
                    "IPFS-InfoLEG",
                    IPFS,
                    fecha or "2026-11-30",
                    "captura declarada" if fecha else "edición de la colección",
                    "enlace de versión",
                    formato,
                    url,
                    clave,
                    texto,
                    20,
                )


def id_de_ficha(ruta):
    # Algunos números de disposición incluyen una barra, tal como en el catálogo oficial.
    m = re.fullmatch(r"/normativa/nacional/(?:[^/?#]+(?:/\d+[^/?#]*)*-)?(\d+)/?", ruta)
    return int(m[1]) if m else None


def boletin(carpeta, versiones, solo_adicionales=False):
    from identificar_reformas import cargar_relaciones, evidencia

    relaciones = cargar_relaciones({i for i, v in versiones.items() if len(v) > 1})
    with obtener(carpeta, "boletin.jsonl").open(encoding="utf-8") as f:
        for linea in f:
            r = json.loads(linea)
            ruta = r.get("url", "")
            id_ = id_de_ficha(ruta)
            disponibles = versiones.get(id_)
            if not disponibles:
                continue
            s = (r.get("full_text") or "").strip()
            if s == (r.get("summary") or "").strip():
                continue
            articulado = ARTICULADO.search(s)
            if articulado and solo_adicionales:
                continue
            if not articulado and (len(s) < 100 or not OTRO_TEXTO.search(s)):
                continue
            version = next(iter(disponibles)) if len(disponibles) == 1 else "indeterminada"
            atribucion = "inferida del único enlace del catálogo"
            if version == "indeterminada":
                prueba = evidencia(id_, s, relaciones)
                if prueba:
                    version, atribucion = "actualizado", prueba
                else:
                    atribucion = "versión sin identificar"
            yield fila(
                id_,
                version,
                "Boletín recopilado",
                BOLETIN,
                "2026-06-03",
                "edición de la colección",
                atribucion,
                "texto sin estructura HTML" if articulado else "publicación con fórmula normativa",
                "https://www.argentina.gob.ar" + ruta,
                str(id_),
                s,
                50,
            )


def guardar_lote(db, grupo):
    # Algunas fichas se repiten en el JSONL. El registro con articulado
    # conserva su lugar aunque después aparezca una publicación más breve.
    con_articulado = [r for r in grupo if r[7] != "publicación con fórmula normativa"]
    adicionales = [r for r in grupo if r[7] == "publicación con fórmula normativa"]
    with db:
        db.executemany("INSERT OR REPLACE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", con_articulado)
        db.executemany("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", adicionales)


def importar(db, registros):
    grupo = []
    for r in registros:
        grupo.append(r)
        if len(grupo) == 250:
            guardar_lote(db, grupo)
            grupo.clear()
    guardar_lote(db, grupo)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archivos", type=Path, default=CARPETA / "colecciones")
    args = cli.parse_args()
    db = abrir()
    preparar(db)
    db.executescript(ESQUEMA)
    enlaces = {
        r[2].replace("http:", "https:", 1): (r[0], r[1])
        for r in db.execute("SELECT id,version,enlace_catalogo FROM versiones")
    }
    versiones = defaultdict(set)
    for id_, v in enlaces.values():
        versiones[id_].add(v)
    guardar_anexos(db, args.archivos, enlaces)
    for registros in [
        universidad(args.archivos, enlaces),
        lawcodex(args.archivos, enlaces),
        investigadores(args.archivos, enlaces),
        boletin(args.archivos, versiones),
    ]:
        importar(db, registros)
        activar_disponibles(db)
    with db:
        db.execute("""DELETE FROM copias AS ind WHERE ind.version='indeterminada' AND EXISTS(
            SELECT 1 FROM copias c WHERE c.id=ind.id AND c.version='actualizado' AND
              (c.coleccion,c.edicion,c.sha256)=(ind.coleccion,ind.edicion,ind.sha256))""")
    from cotejar_copias import cotejar

    cotejar(db)
    print([tuple(r) for r in db.execute("SELECT version,COUNT(DISTINCT id) FROM copias GROUP BY version")])
    db.close()


if __name__ == "__main__":
    main()
