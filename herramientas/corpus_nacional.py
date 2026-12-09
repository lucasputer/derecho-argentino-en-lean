#!/usr/bin/env python3
"""Recupera las versiones nacionales de InfoLEG en orden y conserva el cuerpo oficial."""

import argparse
import csv
import fcntl
import gzip
import json
import re
import sqlite3
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote
from urllib.robotparser import RobotFileParser

from analizar_normas import CORE_STATUTES

RAIZ = Path(__file__).resolve().parents[1]
CARPETA = RAIZ / "data" / "nacional"
CATALOGO = RAIZ / "data/infoleg/base-infoleg-normativa-nacional.csv"
BASE = "https://www.argentina.gob.ar"
VERSIONES = {"actualizado": "actualizacion", "original": "texto"}
BD = CARPETA / "corpus.sqlite3"


def ruta_oficial(norma, version):
    return f"/normativa/nacional/norma-{norma}/{VERSIONES[version]}"


class Identidad(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonica = None
        self.modo = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "link" and "canonical" in (a.get("rel") or "").split():
            self.canonica = a.get("href")
        if tag == "div":
            clases = set((a.get("class") or "").split())
            if "infoleg-norma-body" in clases:
                for v in VERSIONES:
                    if f"infoleg-mode-{v}" in clases:
                        self.modo = v


def verificar_documento(datos, norma, version):
    identidad = Identidad()
    identidad.feed(datos.decode("utf-8"))
    identidad.close()
    if identidad.canonica != BASE + ruta_oficial(norma, version) or identidad.modo != version:
        raise ValueError("La página no identifica el texto y la versión solicitados.")


def abrir():
    CARPETA.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(BD, timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS configuracion (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS normas (
            id INTEGER PRIMARY KEY, tipo TEXT NOT NULL, numero TEXT NOT NULL,
            fecha TEXT NOT NULL, organismo TEXT NOT NULL, titulo TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS versiones (
            id INTEGER NOT NULL, version TEXT NOT NULL, enlace_catalogo TEXT NOT NULL,
            estado TEXT NOT NULL DEFAULT 'pendiente', intentos INTEGER NOT NULL DEFAULT 0,
            reintentar REAL NOT NULL DEFAULT 0, detalle TEXT, consulta TEXT,
            sha256 TEXT, html_gz BLOB, PRIMARY KEY(id,version)
        );
        CREATE INDEX IF NOT EXISTS por_etapa ON versiones(version,estado,reintentar,id);
    """)
    from certificar_corpus import ESQUEMA as esquema_certificados
    from cotejar_copias import ESQUEMA as esquema_cotejos
    from importar_colecciones import ESQUEMA as esquema_copias

    db.executescript(esquema_copias)
    db.executescript(esquema_cotejos)
    db.execute(esquema_certificados)
    return db


def guardar(db, norma, version, datos, consulta):
    verificar_documento(datos, norma, version)
    from cotejar_copias import texto_oficial

    cuerpo = texto_oficial(datos.decode())
    remite = re.search(r"enlaces? autorizad[oa]s? por la entidad citada", cuerpo[:450], re.I)
    estado = "recuperado"
    detalle = None
    if not cuerpo or (remite and len(cuerpo) < 1200 and not re.search(r"art[íi]culo\s+1\b", cuerpo, re.I)):
        detalle = "La página oficial contiene sólo una remisión a otro documento o carece de texto visible."
        copia = db.execute(
            "SELECT 1 FROM copias WHERE id=? AND version=? LIMIT 1", (norma, version)
        ).fetchone()
        estado = "copia_fechada" if copia else "solo_enlace"
    db.execute(
        """UPDATE versiones SET estado=?,detalle=?,consulta=?,sha256=?,html_gz=?
                  WHERE id=? AND version=?""",
        (
            estado,
            detalle,
            consulta,
            sha256(datos).hexdigest(),
            gzip.compress(datos, compresslevel=6, mtime=0),
            norma,
            version,
        ),
    )
    return estado


def preparar(db):
    h = sha256()
    with CATALOGO.open("rb") as archivo:
        for bloque in iter(lambda: archivo.read(1 << 20), b""):
            h.update(bloque)
    huella = h.hexdigest()
    previa = db.execute("SELECT valor FROM configuracion WHERE clave='catalogo'").fetchone()
    if previa:
        if previa[0] != huella:
            raise ValueError(
                "El catálogo cambió de edición. Conservá esta base y usá otra para la nueva edición."
            )
        return
    with db, CATALOGO.open(encoding="utf-8", newline="") as archivo:
        for r in csv.DictReader(archivo):
            id_ = int(r["id_norma"])
            db.execute(
                "INSERT OR IGNORE INTO normas VALUES(?,?,?,?,?,?)",
                (
                    id_,
                    r["tipo_norma"],
                    r["numero_norma"],
                    r["fecha_sancion"],
                    r["organismo_origen"],
                    r["titulo_resumido"],
                ),
            )
            for version in VERSIONES:
                enlace = r[f"texto_{version}"].strip()
                if enlace:
                    db.execute(
                        "INSERT OR IGNORE INTO versiones(id,version,enlace_catalogo) VALUES(?,?,?)",
                        (id_, version, enlace),
                    )
        for norma in CORE_STATUTES:
            ruta = RAIZ / "data" / "official_html" / norma["html_file"]
            if ruta.is_file():
                version = "original" if norma["fuente"].endswith("/texto") else "actualizado"
                guardar(
                    db,
                    norma["id_norma"],
                    version,
                    ruta.read_bytes(),
                    datetime.fromtimestamp(ruta.stat().st_mtime, timezone.utc).isoformat(),
                )
        db.execute("INSERT INTO configuracion VALUES('catalogo',?)", (huella,))


def cobertura(db):
    return {
        v: {
            r["estado"]: r["n"]
            for r in db.execute(
                "SELECT estado,COUNT(*) AS n FROM versiones WHERE version=? GROUP BY estado", (v,)
            )
        }
        for v in VERSIONES
    }


def activar_copias(db, version):
    with db:
        db.execute(
            """UPDATE versiones SET estado='copia_fechada'
                      WHERE version=? AND estado IN ('pendiente','reintentar','revisar','solo_enlace') AND EXISTS(
                        SELECT 1 FROM copias c WHERE c.id=versiones.id AND c.version=versiones.version)""",
            (version,),
        )


def activar_disponibles(db):
    activar_copias(db, "actualizado")
    etapa = db.execute("SELECT valor FROM configuracion WHERE clave='etapa'").fetchone()
    if etapa and etapa[0] in ("original", "terminada"):
        activar_copias(db, "original")


def descargar(url):
    with tempfile.TemporaryDirectory() as carpeta:
        cabecera = Path(carpeta) / "cabecera"
        cuerpo = Path(carpeta) / "cuerpo"
        p = subprocess.run(
            [
                "curl",
                "--silent",
                "--show-error",
                "--compressed",
                "--max-time",
                "90",
                "--dump-header",
                str(cabecera),
                "--output",
                str(cuerpo),
                "--write-out",
                "%{http_code}",
                url,
            ],
            capture_output=True,
            check=False,
        )
        if p.returncode:
            raise OSError(p.stderr.decode(errors="replace").strip())
        demora = 0
        for linea in cabecera.read_text(encoding="latin1").splitlines():
            if linea.lower().startswith("retry-after:"):
                valor = linea.split(":", 1)[1].strip()
                try:
                    demora = (
                        int(valor)
                        if valor.isdigit()
                        else parsedate_to_datetime(valor).timestamp() - time.time()
                    )
                except (TypeError, ValueError, OverflowError):
                    pass
        return int(p.stdout), cuerpo.read_bytes(), max(0, demora)


def turno(db, intervalo):
    fila = db.execute("SELECT valor FROM configuracion WHERE clave='proxima_consulta'").fetchone()
    if fila:
        time.sleep(max(0, float(fila[0]) - time.time()))
    postergar(db, intervalo)


def postergar(db, segundos):
    with db:
        db.execute(
            "INSERT OR REPLACE INTO configuracion VALUES('proxima_consulta',?)",
            (str(time.time() + segundos),),
        )


def guardar_avance(db, forzar=False):
    from consultar_corpus import informe

    destino = CARPETA / "avance.json"
    if not forzar and destino.exists() and time.time() - destino.stat().st_mtime < 300:
        return
    with db:
        db.execute("BEGIN")
        datos = informe(db)
    temporal = destino.with_suffix(".temporal")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporal.replace(destino)


def url_por_nombre(id_, version, tipo, numero, fecha, fuente):
    prefijo = BASE + "/normativa/nacional/"
    sufijo = VERSIONES[version]
    if fuente and fuente.startswith(prefijo):
        segmento = fuente[len(prefijo) :].strip("/")
        if re.fullmatch(r"[^/?#]+-" + str(id_), segmento):
            return prefijo + quote(segmento, safe="%") + "/" + sufijo
    # S/N, S/N1 y otros números con barra no forman un segmento de URL.
    if fecha and re.fullmatch(r"[\w-]+", numero):
        clase = tipo.lower().replace(" ", "-").replace("/", "-")
        rotulo = f"{clase}-{numero}" if tipo == "Ley" else f"{clase}-{numero}-{fecha[:4]}"
        return prefijo + quote(f"{rotulo}-{id_}") + "/" + sufijo
    return BASE + ruta_oficial(id_, version)


def reglas_del_portal(db):
    turno(db, 10)
    estado, contenido, demora = descargar(BASE + "/robots.txt")
    if estado != 200:
        postergar(db, max(60, demora))
        raise OSError(f"No se pudo consultar robots.txt (HTTP {estado}).")
    reglas = RobotFileParser()
    reglas.parse(contenido.decode().splitlines())
    intervalo = max(10, reglas.crawl_delay("*") or 0)
    postergar(db, intervalo)
    return reglas, intervalo


def ejecutar(db):
    reglas, intervalo = reglas_del_portal(db)
    from cotejar_copias import cotejar
    from importar_colecciones import ESQUEMA

    db.executescript(ESQUEMA)
    cotejar(db)
    for version in VERSIONES:
        with db:
            db.execute("INSERT OR REPLACE INTO configuracion VALUES('etapa',?)", (version,))
        activar_copias(db, version)
        guardar_avance(db, forzar=True)
        while True:
            fila = db.execute(
                """
                SELECT v.id,v.intentos,v.reintentar,n.tipo,n.numero,n.fecha FROM versiones v
                JOIN normas n ON n.id=v.id WHERE v.version=? AND v.estado IN ('pendiente','reintentar')
                ORDER BY (v.reintentar>?), CASE n.tipo WHEN 'Ley' THEN 0 WHEN 'Decreto/Ley' THEN 1
                         WHEN 'Decreto' THEN 2 ELSE 3 END,v.reintentar,v.id LIMIT 1
            """,
                (version, time.time()),
            ).fetchone()
            if not fila:
                break
            id_, intentos, cuando, tipo, numero, fecha = fila
            url = BASE + ruta_oficial(id_, version)
            if intentos % 2 == 0:
                copia = db.execute(
                    """SELECT fuente FROM copias WHERE id=? AND coleccion='Boletín recopilado'
                         ORDER BY version LIMIT 1""",
                    (id_,),
                ).fetchone()
                url = url_por_nombre(id_, version, tipo, numero, fecha, copia[0] if copia else None)
            if not reglas.can_fetch("*", url):
                raise ValueError(f"El portal excluye esta ruta: {url}")
            time.sleep(max(0, cuando - time.time()))
            turno(db, intervalo)
            consulta = datetime.now(timezone.utc).isoformat()
            demora = 0
            codigo = 0
            try:
                codigo, datos, demora = descargar(url)
                if codigo != 200:
                    raise OSError(f"HTTP {codigo}")
                with db:
                    estado = guardar(db, id_, version, datos, consulta)
                    db.execute(
                        "UPDATE versiones SET intentos=intentos+1 WHERE id=? AND version=?", (id_, version)
                    )
            except (OSError, ValueError) as e:
                intentos += 1
                transitorio = codigo in (0, 408, 429) or codigo >= 500
                # Las rutas con el número de la norma pueden llevar a una ficha,
                # en especial cuando el número contiene una barra. La próxima
                # consulta usa el identificador numérico y vuelve a verificar la versión.
                probar_canonica = (
                    url != BASE + ruta_oficial(id_, version)
                    and intentos == 1
                    and (isinstance(e, ValueError) or codigo in (301, 302, 404, 410))
                )
                estado = "reintentar" if probar_canonica or (transitorio and intentos < 5) else "revisar"
                espera = max(demora, min(3600, 30 * 2 ** min(intentos, 7)))
                with db:
                    db.execute(
                        """UPDATE versiones SET estado=?,intentos=?,reintentar=?,detalle=?,consulta=?
                                  WHERE id=? AND version=? AND estado IN ('pendiente','reintentar')""",
                        (estado, intentos, time.time() + espera, str(e), consulta, id_, version),
                    )
                if codigo in (403, 429, 503) or demora:
                    postergar(db, max(intervalo, espera))
                print(f"{version} {id_}: {estado} ({e})", flush=True)
            else:
                cotejar(db, id_)
                print(f"{version} {id_}: {estado}", flush=True)
            guardar_avance(db)
        print(json.dumps(cobertura(db), ensure_ascii=False), flush=True)
    with db:
        db.execute("INSERT OR REPLACE INTO configuracion VALUES('etapa','terminada')")
    guardar_avance(db, forzar=True)


def ampliar_avisos(db):
    from cotejar_copias import cotejar, texto_oficial

    casos = db.execute("""SELECT v.id,v.version,n.tipo,n.numero,n.fecha FROM versiones v JOIN normas n USING(id)
        WHERE v.estado='copia_fechada' AND v.html_gz IS NULL AND EXISTS (
            SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version)
            AND c.formato='aviso sintetizado publicado en PDF')
        AND NOT EXISTS (SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version)
            AND c.formato!='aviso sintetizado publicado en PDF') ORDER BY v.id""").fetchall()
    if not casos:
        return
    reglas, intervalo = reglas_del_portal(db)
    for id_, version, tipo, numero, fecha in casos:
        urls = dict.fromkeys(
            (url_por_nombre(id_, version, tipo, numero, fecha, None), BASE + ruta_oficial(id_, version))
        )
        for url in urls:
            if not reglas.can_fetch("*", url):
                raise ValueError(f"El portal excluye {url}.")
            turno(db, intervalo)
            codigo, datos, demora = descargar(url)
            if codigo in (403, 429, 503) or demora:
                postergar(db, max(60, demora))
                raise OSError(f"El portal respondió HTTP {codigo} al consultar {url}.")
            if codigo != 200:
                continue
            try:
                with db:
                    estado = guardar(db, id_, version, datos, datetime.now(timezone.utc).isoformat())
                    if estado == "recuperado" and re.search(
                        r"\bs[íi]ntesis\s*:|resoluci[óo]n sintetizada",
                        texto_oficial(datos.decode())[:700],
                        re.I,
                    ):
                        db.execute(
                            "UPDATE versiones SET detalle=? WHERE id=? AND version=?",
                            ("La publicación de InfoLEG se identifica como síntesis.", id_, version),
                        )
            except ValueError:
                continue
            cotejar(db, id_)
            print(f"{id_} {version}: {estado} al cotejar el aviso sintetizado.", flush=True)
            break
        else:
            print(f"{id_} {version}: el portal no entregó un texto comparable.", flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("accion", choices=["preparar", "descargar", "estado", "ampliar-avisos"])
    args = cli.parse_args()
    if args.accion == "estado":
        if not BD.exists():
            cli.exit(1, "Todavía no se preparó el catálogo.\n")
        with sqlite3.connect(f"file:{BD}?mode=ro", uri=True) as db:
            db.row_factory = sqlite3.Row
            print(json.dumps(cobertura(db), indent=2))
        return
    CARPETA.mkdir(parents=True, exist_ok=True)
    with (CARPETA / "descarga.lock").open("a") as bloqueo:
        try:
            modo = fcntl.LOCK_EX if args.accion == "ampliar-avisos" else fcntl.LOCK_EX | fcntl.LOCK_NB
            fcntl.flock(bloqueo, modo)
        except BlockingIOError:
            cli.exit(1, "Ya hay una descarga en curso.\n")
        db = abrir()
        try:
            preparar(db)
            print(json.dumps(cobertura(db)), flush=True)
            if args.accion == "descargar":
                ejecutar(db)
            elif args.accion == "ampliar-avisos":
                ampliar_avisos(db)
        finally:
            db.close()


if __name__ == "__main__":
    main()
