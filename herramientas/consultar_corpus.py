"""Consulta la cobertura, las fuentes y los textos del corpus nacional sin conexión."""

import argparse
import csv
import gzip
import json
import sqlite3
import sys
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple

from certificar_corpus import version_herramientas
from certificar_documentos import revision_documental
from corpus_nacional import BASE, BD, RAIZ, VERSIONES, cobertura, ruta_oficial
from cotejar_copias import PAGINA_COMPARABLE, texto_oficial
from estructura_documental import cuerpo
from revisiones_lean import compatibles


class Productores(NamedTuple):
    lean: str
    articulado: tuple[str, str]
    documental: tuple[str, str]


EDICION_416 = Productores(
    "4.16.0",
    compatibles("7bcffb4a8cc35357c3967ce35428762771a7d6abafeb3c2cc31e3a5d643dcd66"),
    compatibles("9f3ed18d38c4a76065fb20458fd888a4d3176b8f6d9939e25d1198d63312abb1"),
)


def productores_actuales():
    lean = (RAIZ / "lean-toolchain").read_text().strip().split(":v")[-1]
    return Productores(lean, compatibles(version_herramientas()), compatibles(revision_documental()))


def productores_para_lectura(db):
    # Una base en plena migración muestra el avance con el compilador actual.
    # La certificación y la publicación siempre usan productores_actuales().
    fila = db.execute("SELECT huella_herramientas FROM certificados LIMIT 1").fetchone()
    if fila and fila[0] in EDICION_416.articulado:
        otra = db.execute(
            "SELECT 1 FROM certificados WHERE huella_herramientas NOT IN (?,?) LIMIT 1", EDICION_416.articulado
        ).fetchone()
        if not otra:
            return EDICION_416
    return productores_actuales()


# El módulo documental sólo cuenta para el mismo cuerpo que inspeccionó el extractor principal.
DOCUMENTALES = """
  FROM pruebas_documentales p JOIN certificados c USING(id,version,huella_texto)
  JOIN versiones v USING(id,version)
  WHERE p.huella_modelo IN (?,?) AND c.huella_herramientas IN (?,?) AND c.estado='revisar_estructura'
    AND c.huella_texto=CASE WHEN v.estado='recuperado' THEN v.sha256
        WHEN v.estado='copia_fechada' THEN (SELECT s.sha256 FROM copias s
        WHERE (s.id,s.version)=(v.id,v.version) ORDER BY s.prioridad,s.coleccion LIMIT 1) END
"""


def tiene_documentales(db):
    return (
        db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pruebas_documentales'").fetchone()
        is not None
    )


def documentales_por_norma(db, id_, productores=None):
    if not tiene_documentales(db):
        return []
    productores = productores or productores_actuales()
    return db.execute(
        "SELECT p.* " + DOCUMENTALES + " AND p.id=? ORDER BY p.version",
        (*productores.documental, *productores.articulado, id_),
    )


def informe(db, productores=None):
    productores = productores or productores_actuales()
    estados = cobertura(db)
    etapas = {}
    for version in VERSIONES:
        filas = db.execute(
            f"""
          SELECT COUNT(*) AS catalogo, SUM(directo) AS oficiales, SUM(copia) AS con_copia,
            SUM(copia OR directo) AS disponibles FROM (
            SELECT {PAGINA_COMPARABLE} AS directo, EXISTS(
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
        WHERE cert.huella_herramientas IN (?,?) AND cert.huella_texto=CASE WHEN v.estado='recuperado'
            THEN v.sha256 WHEN v.estado='copia_fechada' THEN (
              SELECT c.sha256 FROM copias c WHERE (c.id,c.version)=(v.id,v.version)
              ORDER BY c.prioridad,c.coleccion LIMIT 1) END GROUP BY cert.version,cert.estado""",
        productores.articulado,
    )
    for e in etapas.values():
        e["lean"] = {}
    for version, estado, n in pruebas:
        etapas[version]["lean"][estado] = n
    for e in etapas.values():
        e["lean_documental"] = {}
    if tiene_documentales(db):
        for v, alcance, n in db.execute(
            "SELECT p.version,CASE WHEN p.estado='verificado' THEN json_extract(p.detalle,'$.alcance') ELSE 'revisar_prueba' END,COUNT(*) "
            + DOCUMENTALES
            + " GROUP BY 1,2",
            (*productores.documental, *productores.articulado),
        ):
            etapas[v]["lean_documental"][alcance] = n
    for e in etapas.values():
        total = e["lean"].get("verificado", 0) + sum(
            n for clase, n in e["lean_documental"].items() if clase != "revisar_prueba"
        )
        e["versiones_con_prueba_lean"] = total
        e["textos_disponibles_sin_prueba_lean"] = e["disponibles"] - total
    normas = db.execute("SELECT COUNT(*) FROM normas").fetchone()[0]
    referidas = db.execute("SELECT COUNT(DISTINCT id) FROM versiones").fetchone()[0]
    return {
        "version_lean_de_las_pruebas": productores.lean,
        "fecha_del_recuento_utc": datetime.now(UTC).isoformat(timespec="seconds"),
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
        "originales_de_atribucion_inferida": db.execute(
            """SELECT COUNT(*) FROM copias WHERE version='original' AND atribucion LIKE 'original inferido%'"""
        ).fetchone()[0],
        "avisos_sintetizados_del_boletin": db.execute(
            """SELECT COUNT(*) FROM copias WHERE formato='aviso sintetizado publicado en PDF'"""
        ).fetchone()[0],
        "versiones_con_solo_aviso_sintetizado": db.execute("""SELECT COUNT(*) FROM copias s JOIN versiones v USING(id,version)
            WHERE s.formato='aviso sintetizado publicado en PDF' AND v.estado='copia_fechada' AND NOT EXISTS (
              SELECT 1 FROM copias c WHERE (c.id,c.version)=(s.id,s.version) AND c.formato!=s.formato)""").fetchone()[0],
        "paginas_de_infoleg_identificadas_como_sintesis_en_el_cotejo": db.execute(
            "SELECT COUNT(*) FROM versiones WHERE detalle='La publicación de InfoLEG se identifica como síntesis.'"
        ).fetchone()[0],
        "sintesis_con_instrumento_completo_seleccionado": db.execute(
            "SELECT COUNT(*) FROM versiones WHERE estado='copia_fechada' AND detalle='La publicación de InfoLEG se identifica como síntesis.'"
        ).fetchone()[0],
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


def certificados_vigentes(db, id_, productores=None):
    productores = productores or productores_actuales()
    return db.execute(
        """
        SELECT cert.* FROM certificados cert JOIN versiones v ON (v.id,v.version)=(cert.id,cert.version)
        WHERE v.id=? AND cert.huella_herramientas IN (?,?) AND cert.huella_texto=CASE
        WHEN v.estado='recuperado' THEN v.sha256 WHEN v.estado='copia_fechada' THEN (
          SELECT c.sha256 FROM copias c WHERE (c.id,c.version)=(v.id,v.version)
          ORDER BY c.prioridad,c.coleccion LIMIT 1) END ORDER BY v.version""",
        (id_, *productores.articulado),
    )


def ficha(db, id_, productores=None):
    productores = productores or productores_actuales()
    fila = db.execute("SELECT * FROM normas WHERE id=?", (id_,)).fetchone()
    if fila is None:
        raise ValueError("El identificador no figura en esta edición del catálogo.")
    return dict(
        fila,
        version_lean_de_las_pruebas=productores.lean,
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
        pruebas_documentales=[
            dict(
                version=r["version"],
                estado=r["estado"],
                huella_texto=r["huella_texto"],
                huella_modelo=r["huella_modelo"],
                **json.loads(r["detalle"]),
            )
            for r in documentales_por_norma(db, id_, productores)
        ],
        certificados=[
            {k: r[k] for k in ("version", "estado", "huella_texto", "huella_herramientas")}
            for r in certificados_vigentes(db, id_, productores)
        ],
    )


def extraer(db, args, productores=None):
    if args.accion == "lean":
        productores = productores or productores_actuales()
        for r in certificados_vigentes(db, args.id, productores):
            if r["version"] == args.version and r["estado"] == "verificado":
                return gzip.decompress(r["modulo_lean_gz"]).decode()
        for r in documentales_por_norma(db, args.id, productores):
            if r["version"] == args.version and r["estado"] == "verificado":
                return gzip.decompress(r["modulo_gz"]).decode()
        raise ValueError("Esta versión todavía no tiene un módulo verificado para el texto seleccionado.")
    if args.accion == "cuerpo":
        r = db.execute(
            """SELECT v.estado,CASE WHEN v.estado='recuperado' THEN v.html_gz ELSE p.texto_gz END AS documento
            FROM versiones v LEFT JOIN copias p ON p.rowid=(SELECT s.rowid FROM copias s
                WHERE (s.id,s.version)=(v.id,v.version) ORDER BY s.prioridad,s.coleccion LIMIT 1)
            WHERE v.id=? AND v.version=? AND v.estado IN ('recuperado','copia_fechada')""",
            (args.id, args.version),
        ).fetchone()
        if not r or r["documento"] is None:
            raise ValueError("Todavía no se recuperó un cuerpo para esta versión.")
        return cuerpo(r)
    if args.coleccion:
        r = db.execute(
            "SELECT texto_gz FROM copias WHERE id=? AND version=? AND coleccion=?",
            (args.id, args.version, args.coleccion),
        ).fetchone()
        if not r:
            raise ValueError("No hay copia de esa colección para la versión indicada.")
        return gzip.decompress(r[0]).decode()
    r = db.execute(
        f"SELECT html_gz FROM versiones v WHERE id=? AND version=? AND {PAGINA_COMPARABLE}",
        (args.id, args.version),
    ).fetchone()
    if not r:
        raise ValueError("Falta una descarga directa. Usá «ficha» para ver las copias disponibles.")
    return texto_oficial(gzip.decompress(r[0]).decode())


def exportar_cotejos(db, salida):
    consulta = db.execute(f"""SELECT n.id AS id_infoleg,n.tipo,n.numero,c.version AS version_copia,
        c.coleccion,c.fecha AS fecha_copia,c.tipo_fecha,c.atribucion,t.version_oficial,t.consulta_oficial,
        t.resultado,t.metodo,t.texto_copia AS sha256_texto_copia,t.texto_oficial AS sha256_texto_oficial
        FROM cotejos t JOIN normas n ON n.id=t.id
        JOIN copias c ON (c.id,c.version,c.coleccion,c.sha256)=(t.id,t.version_copia,t.coleccion,t.archivo_copia)
        JOIN versiones v ON (v.id,v.version,v.sha256)=(t.id,t.version_oficial,t.archivo_oficial)
        WHERE {PAGINA_COMPARABLE} OR t.resultado='sin texto comparable' ORDER BY n.id,c.version,c.coleccion,t.version_oficial""")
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


def huella_modulo(blob, id_, version, prefijo):
    codigo = gzip.decompress(blob)
    nombre = f"Gen.{prefijo}{id_}{version.capitalize()}".encode()
    if b"\nnamespace " + nombre + b"\n" not in codigo or not codigo.rstrip().endswith(b"end " + nombre):
        raise ValueError(f"El módulo guardado no corresponde a {id_} ({version}).")
    return sha256(codigo).hexdigest()


def exportar_versiones(db, salida, solo_pendientes=False, productores=None):
    productores = productores or productores_actuales()
    # Cada versión aparece una sola vez, incluso si se conservan varias copias.
    doc = tiene_documentales(db)
    tabla = (
        "LEFT JOIN pruebas_documentales p ON (p.id,p.version,p.huella_texto)=(v.id,v.version,v.huella) AND p.huella_modelo IN (?,?)"
        if doc
        else ""
    )
    estado_doc = "p.estado" if doc else "NULL"
    detalle_doc = "p.detalle" if doc else "NULL"
    productor_doc = "p.huella_modelo" if doc else "NULL"
    modulo_doc = "p.modulo_gz" if doc else "NULL"
    db.create_function("huella_modulo", 4, huella_modulo, deterministic=True)
    consulta = db.execute(
        f"""
        WITH elegidas AS (
          SELECT v.*,CASE WHEN v.estado='recuperado' THEN v.sha256 ELSE s.sha256 END AS huella,
            CASE WHEN v.estado='recuperado' THEN 'InfoLEG' ELSE s.coleccion END AS procedencia,
            CASE WHEN v.estado='recuperado' THEN 'HTML del portal' ELSE s.formato END AS formato,
            CASE WHEN v.estado='recuperado' THEN 'Identidad y versión del portal' ELSE s.atribucion END AS atribucion
          FROM versiones v LEFT JOIN copias s ON s.rowid=(SELECT t.rowid FROM copias t
            WHERE v.estado='copia_fechada' AND (t.id,t.version)=(v.id,v.version) ORDER BY t.prioridad,t.coleccion LIMIT 1)
        ), filas AS (
          SELECT v.id AS id_infoleg,n.tipo,n.numero,n.fecha,n.organismo,v.version,v.estado AS descarga,
            v.procedencia,v.formato,v.atribucion,v.huella AS sha256,v.enlace_catalogo,v.detalle AS detalle_de_descarga,
            CASE WHEN v.huella IS NULL THEN 'sin texto' WHEN c.estado='verificado' THEN 'articulado verificado'
              WHEN c.estado='revisar_estructura' AND {estado_doc}='verificado' THEN 'documento verificado'
              WHEN c.estado='revisar_prueba' OR {estado_doc}='revisar' THEN 'revisar prueba'
              ELSE 'pendiente de prueba' END AS comprobacion,
            CASE WHEN c.estado='verificado' THEN c.huella_herramientas
                 WHEN c.estado='revisar_estructura' AND {estado_doc}='verificado' THEN {productor_doc} END AS huella_generador_lean,
            CASE WHEN c.estado='verificado' THEN huella_modulo(c.modulo_lean_gz,v.id,v.version,'N')
                 WHEN c.estado='revisar_estructura' AND {estado_doc}='verificado' THEN huella_modulo({modulo_doc},v.id,v.version,'Doc') END AS sha256_modulo_lean,
            CASE WHEN c.estado='revisar_estructura' THEN json_extract({detalle_doc},'$.alcance') END AS alcance_documental,
            COALESCE(json_extract(c.detalle,'$.diagnostico_lean'),json_extract({detalle_doc},'$.diagnostico')) AS diagnostico
          FROM elegidas v JOIN normas n USING(id) LEFT JOIN certificados c
          ON (c.id,c.version,c.huella_texto)=(v.id,v.version,v.huella) AND c.huella_herramientas IN (?,?)
          {tabla}
        ) SELECT * FROM filas
        {"WHERE comprobacion NOT IN ('articulado verificado','documento verificado')" if solo_pendientes else ""}
        ORDER BY id_infoleg,version""",
        (*productores.articulado, *productores.documental) if doc else productores.articulado,
    )
    escritor = csv.writer(salida, lineterminator="\n")
    escritor.writerow([d[0] for d in consulta.description])
    escritor.writerows(consulta)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", default=BD, type=Path)
    sub = cli.add_subparsers(dest="accion", required=True)
    sub.add_parser("cobertura")
    sub.add_parser("inventario", help="Exporta todas las copias y su estado de cotejo en CSV.")
    sub.add_parser("cotejos", help="Exporta a CSV las comparaciones realizadas con InfoLEG.")
    sub.add_parser("versiones", help="Exporta las versiones, las fuentes seleccionadas y las pruebas en CSV.")
    sub.add_parser("pendientes", help="Exporta las versiones que todavía requieren texto o prueba.")
    for nombre in ("ficha", "texto", "cuerpo", "lean"):
        q = sub.add_parser(nombre)
        q.add_argument("id", type=int, help="Identificador numérico de InfoLEG.")
        if nombre in ("texto", "cuerpo", "lean"):
            q.add_argument("version", choices=(*VERSIONES, "indeterminada") if nombre == "texto" else VERSIONES)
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
            elif args.accion in ("versiones", "pendientes"):
                exportar_versiones(
                    db, sys.stdout, solo_pendientes=args.accion == "pendientes", productores=productores_para_lectura(db)
                )
            elif args.accion in ("cuerpo", "lean"):
                productores = productores_para_lectura(db) if args.accion == "lean" else None
                sys.stdout.buffer.write(extraer(db, args, productores).encode("utf-8"))
            elif args.accion in ("cobertura", "ficha"):
                productores = productores_para_lectura(db)
                resultado = informe(db, productores) if args.accion == "cobertura" else ficha(db, args.id, productores)
                print(json.dumps(resultado, ensure_ascii=False, indent=2))
            else:
                print(extraer(db, args))
    except (ValueError, sqlite3.Error) as exc:
        cli.exit(1, f"No se pudo completar la consulta. {exc}\n")


if __name__ == "__main__":
    main()
