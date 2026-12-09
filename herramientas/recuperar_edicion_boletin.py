"""Recupera cuerpos pendientes según los enlaces que ofrecía la ficha en la edición archivada."""

import argparse
import json
import re
from pathlib import Path

from corpus_nacional import BASE, CARPETA, abrir, activar_disponibles
from importar_colecciones import ARTICULADO, BOLETIN, OTRO_TEXTO, fila, id_de_ficha, obtener


def version_capturada(registro):
    # El esquema de abril de 2024 introdujo estos tres campos y la preferencia por /actualizacion.
    if not {"url_in_articles", "summary", "full_text"} <= registro.keys():
        return None
    lineas = {s.strip().casefold() for s in (registro["summary"] or "").splitlines()}
    if "texto actualizado de la norma" in lineas:
        return "actualizado"
    if "texto completo de la norma" in lineas:
        return "original"
    return None


def cuerpo_publicado(registro):
    texto = (registro["full_text"] or "").strip()
    if len(texto) < 80 or texto == (registro["summary"] or "").strip():
        return None
    if re.search(r"enlaces? autorizad[oa]s? por la entidad citada", texto[:500], re.I):
        return None
    if re.match(r"\s*\(?\s*nota (?:de )?infoleg\b", texto, re.I) and not ARTICULADO.search(texto):
        return None
    if ARTICULADO.search(texto) or OTRO_TEXTO.search(texto):
        return texto
    # Actos breves publicados por extracto, acordadas y comunicaciones con dispositivo sin artículos.
    if re.search(
        r"\b(?:modif[íi]ca(?:se|nse)|apru[ée]ba(?:se|nse)|disp[óo]ne(?:se|nse)|"
        r"establ[ée]ce(?:se|nse)|des[íi]gna(?:se|nse)|comun[íi]ca(?:se|nse)|"
        r"homol[óo]ga(?:se|nse)|sustit[úu]y[ea](?:se|nse)|resuelven|acordaron|"
        r"nos dirigimos a (?:ustedes|Uds)|se hace saber a|por ello.{0,60}resuelve)\b",
        texto,
        re.I,
    ):
        return texto
    return None


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archivos", type=Path, default=CARPETA / "colecciones")
    args = cli.parse_args()
    db = abrir()
    pendientes = set(
        map(
            tuple,
            db.execute("""
        SELECT v.id,v.version FROM versiones v WHERE v.estado!='recuperado'
        AND NOT EXISTS(SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version))"""),
        )
    )
    cantidad = 0
    with obtener(args.archivos, "boletin.jsonl").open(encoding="utf-8") as entrada:
        for linea in entrada:
            r = json.loads(linea)
            id_ = id_de_ficha(r.get("url", ""))
            version = version_capturada(r)
            if (id_, version) not in pendientes:
                continue
            texto = cuerpo_publicado(r)
            if not texto:
                continue
            registro = fila(
                id_,
                version,
                "Boletín recopilado",
                BOLETIN,
                "2026-06-03",
                "edición de la colección",
                "rótulo de enlace de la ficha histórica y regla de selección del recopilador",
                "cuerpo de publicación de la edición archivada",
                BASE + r["url"],
                r["url"],
                texto,
                50,
            )
            with db:
                db.execute("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", registro)
                db.execute(
                    """DELETE FROM copias WHERE id=? AND version='indeterminada' AND coleccion=?
                       AND edicion=? AND sha256=? AND EXISTS (SELECT 1 FROM copias c WHERE c.id=?
                       AND c.version=? AND c.coleccion=? AND c.edicion=? AND c.sha256=?)""",
                    (
                        id_,
                        registro[2],
                        BOLETIN,
                        registro[10],
                        id_,
                        version,
                        registro[2],
                        BOLETIN,
                        registro[10],
                    ),
                )
            pendientes.remove((id_, version))
            cantidad += 1
    activar_disponibles(db)
    print(f"Versiones recuperadas de la edición archivada: {cantidad}.")
    db.close()


if __name__ == "__main__":
    main()
