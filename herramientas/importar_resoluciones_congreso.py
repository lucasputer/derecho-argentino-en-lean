"""Recupera resoluciones sin número de las Cámaras a partir del aviso completo del Boletín."""

import csv
import json
import re
import subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from corpus_nacional import CARPETA, CATALOGO, abrir
from importar_boletin_ots import clave, fecha_del_encabezado
from importar_boletines_historicos import EDICION, pdf_archivado
from importar_colecciones import fila

CAMARAS = {
    "HONORABLE CAMARA DE DIPUTADOS DE LA NACION": "diputados",
    "HONORABLE SENADO DE LA NACION": "senado",
}
AVISO = re.compile(r"#I(\d+)I#((?:(?!#[IF]\d+[IF]#).)+)#F\1F#", re.S)


def normalizar(s):
    s = re.sub(r"(?<=\w)-\s*\n(?=\w)", "", s)
    return " ".join(re.findall(r"[a-z]+|\d+", clave(re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", s))))


def buscar(pagina, fichas):
    cabecera = pagina.splitlines()[0] if pagina else ""
    edicion = EDICION.search(cabecera)
    impresa = re.search(r"\s(\d+)\s*$", cabecera)
    if not edicion or not impresa:
        return
    for m in AVISO.finditer(pagina):
        cuerpo = m[2].strip()
        lineas = cuerpo.splitlines()
        enc = clave(" ".join(lineas[:6]))
        if not re.search(r"\bresolucion\s+s\s*/\s*n\b", enc) or not re.search(r"(?i)art[íi]culo\s+1", cuerpo):
            continue
        texto = " " + normalizar(cuerpo) + " "
        candidatos = []
        for r in fichas:
            if r["numero_boletin"] != edicion[1].replace(".", "") or int(r["pagina_boletin"]) != int(
                impresa[1]
            ):
                continue
            if (
                CAMARAS[r["organismo_origen"]] not in enc
                or fecha_del_encabezado(lineas[:10], r["fecha_boletin"]) != r["fecha_sancion"]
            ):
                continue
            resumen = normalizar(r["texto_resumido"])
            if len(resumen) >= 40 and " " + resumen + " " in texto:
                candidatos.append(int(r["id_norma"]))
        if len(set(candidatos)) == 1:
            yield candidatos[0], m[1], cuerpo


def importar(db):
    pendientes = {
        i
        for (i,) in db.execute("""SELECT id FROM versiones WHERE version='original'
        AND estado IN ('pendiente','reintentar','solo_enlace','revisar')""")
    }
    dias = defaultdict(list)
    fechas = set()
    with CATALOGO.open(newline="") as f:
        for r in csv.DictReader(f):
            if (
                r["tipo_norma"] == "Resolución"
                and r["organismo_origen"] in CAMARAS
                and r["numero_norma"].startswith("S/N")
                and r["pagina_boletin"].isdecimal()
                and "1900" < r["fecha_boletin"] < "2017"
            ):
                dias[r["fecha_boletin"]].append(r)
                if int(r["id_norma"]) in pendientes:
                    fechas.add(r["fecha_boletin"])
    carpeta = CARPETA / "boletines_historicos"
    carpeta.mkdir(exist_ok=True)

    def leer(dia):
        try:
            fuente = pdf_archivado(dia, carpeta)
            if not fuente:
                return []
            ruta, url, huella = fuente
            paginas = (
                subprocess.check_output(["pdftotext", "-raw", str(ruta), "-"], timeout=120)
                .decode()
                .split("\f")
            )
            identificados = {}
            for fisica, pagina in enumerate(paginas, 1):
                for id_, aviso, cuerpo in buscar(pagina, dias[dia]):
                    if id_ not in pendientes:
                        continue
                    ubicacion = json.dumps({"pagina_fisica": fisica, "aviso": aviso}, ensure_ascii=False)
                    r = fila(
                        id_,
                        "original",
                        "Boletín Oficial archivado",
                        huella,
                        dia,
                        "fecha del ejemplar archivado",
                        "cámara, tipo, página, fecha de sanción y resumen íntegro coincidentes con un único aviso",
                        "resolución sin número extraída del PDF del Boletín",
                        url + f"#page={fisica}",
                        ubicacion,
                        cuerpo,
                        5,
                    )
                    identificados[id_] = None if id_ in identificados else r
            return [r for r in identificados.values() if r]
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            print(dia, e, flush=True)
            return []

    with ThreadPoolExecutor(2) as pool:
        for dia, rs in zip(sorted(fechas), pool.map(leer, sorted(fechas))):
            with db:
                db.executemany("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", rs)
                db.executemany(
                    """UPDATE versiones SET estado='copia_fechada' WHERE id=? AND version='original'
                    AND estado IN ('pendiente','reintentar','solo_enlace','revisar')""",
                    [(r[0],) for r in rs],
                )
            print(f"{dia}: {len(rs)} resoluciones.", flush=True)


if __name__ == "__main__":
    with abrir() as db:
        importar(db)
