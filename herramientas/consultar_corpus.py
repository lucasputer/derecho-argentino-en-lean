"""Consulta la cobertura, las fuentes y los textos del corpus nacional sin conexión."""

import argparse
import csv
import sys
import gzip
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from certificar_corpus import version_herramientas
from corpus_nacional import BASE, BD, VERSIONES, cobertura, ruta_oficial
from cotejar_copias import texto_oficial


def informe(db):
    estados = cobertura(db)
    etapas = {}
    for version in VERSIONES:
        filas = db.execute(
            """
          SELECT COUNT(*) AS catalogo, SUM(directo) AS oficiales, SUM(copia) AS con_copia,
            SUM(copia OR directo) AS disponibles FROM (
            SELECT v.estado='recuperado' AS directo, EXISTS(
                SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version)) AS copia
            FROM versiones v WHERE v.version=?)""",
            (version,),
        ).fetchone()
        etapas[version] = {
            **dict(filas),
            "pendientes_de_texto": filas["catalogo"] - filas["disponibles"],
            "estados_de_descarga": estados[version],
        }
    pruebas = db.execute(
        """
        SELECT cert.version,cert.estado,COUNT(*) AS cantidad FROM certificados cert JOIN versiones v
        ON (v.id,v.version)=(cert.id,cert.version)
        WHERE cert.huella_herramientas=? AND cert.huella_texto=CASE WHEN v.estado='recuperado'
            THEN v.sha256 WHEN v.estado='copia_fechada' THEN (
              SELECT c.sha256 FROM copias c WHERE (c.id,c.version)=(v.id,v.version)
              ORDER BY c.prioridad,c.coleccion LIMIT 1) END GROUP BY cert.version,cert.estado""",
        (version_herramientas(),),
    )
    for e in etapas.values():
        e["lean"] = {}
    for version, estado, n in pruebas:
        etapas[version]["lean"][estado] = n
    normas = db.execute("SELECT COUNT(*) FROM normas").fetchone()[0]
    referidas = db.execute("SELECT COUNT(DISTINCT id) FROM versiones").fetchone()[0]
    return {
        "fecha_del_recuento_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "huella_catalogo": db.execute("SELECT valor FROM configuracion WHERE clave='catalogo'").fetchone()[0],
        "normas_catalogadas": normas,
        "normas_con_enlace": referidas,
        "normas_sin_enlace": normas - referidas,
        "etapas": etapas,
        "versiones_por_tipo": [
            dict(r)
            for r in db.execute("""
          SELECT n.tipo,v.version,COUNT(*) AS catalogo,SUM(v.estado='recuperado' OR EXISTS(
             SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version))) AS disponibles
          FROM versiones v JOIN normas n USING(id) GROUP BY n.tipo,v.version ORDER BY n.tipo,v.version""")
        ],
        "copias_por_procedencia": [
            dict(r)
            for r in db.execute("""
          SELECT coleccion,version,COUNT(*) AS cantidad FROM copias GROUP BY coleccion,version
          ORDER BY coleccion,version""")
        ],
        "copias_de_version_indeterminada": db.execute(
            "SELECT COUNT(*) FROM copias WHERE version='indeterminada'"
        ).fetchone()[0],
        "anexos_inventariados": db.execute("SELECT COUNT(*) FROM anexos").fetchone()[0],
        "cotejos_con_portal": [
            dict(r)
            for r in db.execute("""
          SELECT cotejo AS resultado,COUNT(*) AS comparaciones FROM estado_copias
          WHERE cotejo!='sin cotejar' GROUP BY cotejo""")
        ],
        "boletin_originales_con_articulado": dict(
            db.execute("""
            SELECT cotejo, COUNT(*) FROM estado_copias WHERE coleccion='Boletín recopilado'
              AND version='original' AND formato='texto sin estructura HTML' GROUP BY cotejo""")
        ),
        "copias_sin_cotejo": db.execute(
            "SELECT COUNT(*) FROM estado_copias WHERE cotejo='sin cotejar'"
        ).fetchone()[0],
    }


def certificados_vigentes(db, id_):
    return db.execute(
        """
        SELECT cert.* FROM certificados cert JOIN versiones v ON (v.id,v.version)=(cert.id,cert.version)
        WHERE v.id=? AND cert.huella_herramientas=? AND cert.huella_texto=CASE
        WHEN v.estado='recuperado' THEN v.sha256 WHEN v.estado='copia_fechada' THEN (
          SELECT c.sha256 FROM copias c WHERE (c.id,c.version)=(v.id,v.version)
          ORDER BY c.prioridad,c.coleccion LIMIT 1) END ORDER BY v.version""",
        (id_, version_herramientas()),
    )


def ficha(db, id_):
    fila = db.execute("SELECT * FROM normas WHERE id=?", (id_,)).fetchone()
    if fila is None:
        raise ValueError("El identificador no figura en esta edición del catálogo.")
    return dict(
        fila,
        versiones=[
            dict(r)
            for r in db.execute(
                """
        SELECT version,enlace_catalogo,estado,consulta,detalle,sha256 FROM versiones WHERE id=?
        ORDER BY version""",
                (id_,),
            )
        ],
        copias=[
            dict(r)
            for r in db.execute(
                "SELECT * FROM estado_copias WHERE id=? ORDER BY version,coleccion,version_oficial", (id_,)
            )
        ],
        anexos=[
            dict(r)
            for r in db.execute(
                "SELECT version,coleccion,posicion,url,paginas,paginas_ocr,sha256 FROM anexos WHERE id=? ORDER BY posicion",
                (id_,),
            )
        ],
        certificados=[
            {k: r[k] for k in ("version", "estado", "huella_texto", "huella_herramientas")}
            for r in certificados_vigentes(db, id_)
        ],
    )


def extraer(db, args):
    if args.accion == "lean":
        for r in certificados_vigentes(db, args.id):
            if r["version"] == args.version and r["estado"] == "verificado":
                return gzip.decompress(r["modulo_lean_gz"]).decode()
        raise ValueError("Esta versión todavía no tiene un módulo verificado para el texto seleccionado.")
    if args.coleccion:
        r = db.execute(
            "SELECT texto_gz FROM copias WHERE id=? AND version=? AND coleccion=?",
            (args.id, args.version, args.coleccion),
        ).fetchone()
        if not r:
            raise ValueError("No hay copia de esa colección para la versión indicada.")
        return gzip.decompress(r[0]).decode()
    r = db.execute(
        "SELECT html_gz FROM versiones WHERE id=? AND version=? AND estado='recuperado'",
        (args.id, args.version),
    ).fetchone()
    if not r:
        raise ValueError("Falta una descarga directa. Usá «ficha» para ver las copias disponibles.")
    return texto_oficial(gzip.decompress(r[0]).decode())


def exportar_cotejos(db, salida):
    consulta = db.execute("""SELECT n.id AS id_infoleg,n.tipo,n.numero,c.version AS version_copia,
        c.coleccion,c.fecha AS fecha_copia,c.tipo_fecha,c.atribucion,t.version_oficial,t.consulta_oficial,
        t.resultado,t.metodo,t.texto_copia AS sha256_texto_copia,t.texto_oficial AS sha256_texto_oficial
        FROM cotejos t JOIN normas n ON n.id=t.id
        JOIN copias c ON (c.id,c.version,c.coleccion,c.sha256)=(t.id,t.version_copia,t.coleccion,t.archivo_copia)
        JOIN versiones v ON (v.id,v.version,v.sha256)=(t.id,t.version_oficial,t.archivo_oficial)
        WHERE v.estado='recuperado' ORDER BY n.id,c.version,c.coleccion,t.version_oficial""")
    salida_csv = csv.writer(salida, lineterminator="\n")
    salida_csv.writerow([d[0] for d in consulta.description] + ["url_oficial"])
    for r in consulta:
        salida_csv.writerow([*r, BASE + ruta_oficial(r["id_infoleg"], r["version_oficial"])])


def exportar_inventario(db, salida):
    consulta = db.execute("""SELECT e.id AS id_infoleg,n.tipo,n.numero,n.organismo,e.version,
        e.coleccion,e.edicion,e.fecha,e.tipo_fecha,e.atribucion,e.formato,e.fuente,e.ubicacion,
        e.sha256,e.cotejo,e.version_oficial,e.consulta_oficial FROM estado_copias e JOIN normas n
        ON n.id=e.id ORDER BY e.id,e.version,e.coleccion,e.version_oficial""")
    salida_csv = csv.writer(salida, lineterminator="\n")
    salida_csv.writerow([d[0] for d in consulta.description])
    salida_csv.writerows(consulta)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", default=BD, type=Path)
    sub = cli.add_subparsers(dest="accion", required=True)
    sub.add_parser("cobertura")
    sub.add_parser("inventario", help="Exporta todas las copias y su estado de cotejo en CSV.")
    sub.add_parser("cotejos", help="Exporta a CSV las comparaciones realizadas con InfoLEG.")
    for nombre in ("ficha", "texto", "lean"):
        q = sub.add_parser(nombre)
        q.add_argument("id", type=int, help="Identificador numérico de InfoLEG.")
        if nombre in ("texto", "lean"):
            q.add_argument(
                "version", choices=(*VERSIONES, "indeterminada") if nombre == "texto" else VERSIONES
            )
        if nombre == "texto":
            q.add_argument("--coleccion", help="Nombre de la colección tal como figura en la ficha.")
    args = cli.parse_args()
    try:
        with sqlite3.connect(args.base.resolve().as_uri() + "?mode=ro", uri=True, timeout=45) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")
            if args.accion == "cotejos":
                exportar_cotejos(db, sys.stdout)
            elif args.accion == "inventario":
                exportar_inventario(db, sys.stdout)
            elif args.accion in ("cobertura", "ficha"):
                resultado = informe(db) if args.accion == "cobertura" else ficha(db, args.id)
                print(json.dumps(resultado, ensure_ascii=False, indent=2))
            else:
                print(extraer(db, args))
    except (ValueError, sqlite3.Error) as exc:
        cli.exit(1, f"No se pudo completar la consulta. {exc}\n")


if __name__ == "__main__":
    main()
