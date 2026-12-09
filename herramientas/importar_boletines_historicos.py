"""Recupera avisos del BCRA desde copias de las ediciones diarias del Boletín en Internet Archive."""

import argparse
import csv
import gzip
import json
import re
import subprocess
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import file_digest
from pathlib import Path

from corpus_nacional import CARPETA, CATALOGO, RAIZ, abrir
from importar_bcra import serie_enlazada
from importar_colecciones import fila

COLECCION = "boletinoficialdelarepublicaargentina"
BANCO = r"BANCO[ \t]*CENTRAL[ \t]*DE[ \t]*LA[ \t]*REP[ÚU]BLICA[ \t]*ARGENTINA"
INICIO = re.compile(
    r"(?im)^\s*("
    + BANCO
    + r")\s*$\n\s*COMUNICACI[ÓO]N\s*(?:N[°º]\s*)?[‘“\"'” ]*([ABC])[’”\"' ]*((?:\d{1,3}\.\d{3}|\d+))[ \t]*(?:\(|[-–—:.]|del)?[ \t]*(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\b[ \t]*\)?"
)
PIE = re.compile(
    r"(?im)^[ \t]*(?:e\.\s*)?(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\s+N[º°o]\.?\s*([\d.]+)\s+v\.\s*(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})[ \t]*$"
)
EDICION = re.compile(r"BOLET[ÍI]N\s+OFICIAL\s+N[°ºo]\.?\s*([\d.]+)", re.I)


def pdf_archivado(dia, carpeta):
    nombre = "Boletin_Oficial_Republica_Argentina_1ra_seccion_" + dia
    archivo = dia + ".pdf"
    destino = carpeta / archivo
    ficha = carpeta / (dia + ".json")
    url = f"https://archive.org/download/{nombre}/{archivo}"
    if not ficha.is_file():
        p = subprocess.run(
            ["curl", "-fsSL", "--max-time", "40", "https://archive.org/metadata/" + nombre],
            capture_output=True,
            check=True,
        )
        metadata = json.loads(p.stdout)
        if not metadata:
            return
        ficha.write_bytes(p.stdout)
    else:
        metadata = json.loads(ficha.read_bytes())
    m = metadata["metadata"]
    if m["identifier"] != nombre or m.get("date", "")[:10] != dia or COLECCION not in m["collection"]:
        return
    entrada = next((r for r in metadata["files"] if r["name"] == archivo and r.get("sha1")), None)
    if not entrada:
        return

    def verificar(ruta):
        with ruta.open("rb") as f:
            return file_digest(f, "sha1").hexdigest() == entrada["sha1"]

    if not destino.exists():
        with tempfile.TemporaryDirectory(dir=carpeta) as tmp:
            temporal = Path(tmp) / archivo
            subprocess.run(
                ["curl", "-fsSL", "--max-time", "90", "-o", str(temporal), url],
                check=True,
                capture_output=True,
            )
            if not verificar(temporal):
                raise ValueError("El PDF recibido difiere del identificado en el archivo.")
            temporal.replace(destino)
    elif not verificar(destino):
        raise ValueError("El PDF guardado difiere de su ficha.")
    return destino, url, entrada["sha1"]


def avisos(pagina, publicacion, boletin, continuacion=""):
    edicion = EDICION.search(pagina[:250])
    if not edicion or edicion[1].replace(".", "") != boletin:
        return
    contenido = pagina + continuacion
    for m in INICIO.finditer(pagina):
        fin = PIE.search(contenido, m.end())
        siguiente = INICIO.search(contenido, m.end())
        if siguiente and (not fin or siguiente.start() < fin.start()):
            carta = contenido[m.end() : siguiente.start()].strip()
            if not re.search(
                r"(?i)A LAS ENTIDADES|A LAS CASAS|A LAS ASOCIACIONES", carta
            ) or not carta.endswith("."):
                continue
            aviso, limite = None, siguiente.start()
        elif fin:
            dd, mm, aa, aviso, *_ = fin.groups()
            if (
                (int(dd), int(mm)) != (publicacion.day, publicacion.month)
                or aa
                and not str(publicacion.year).endswith(aa)
            ):
                continue
            limite = fin.end()
        else:
            continue
        yield (
            m[2].upper(),
            int(m[3].replace(".", "")),
            int(m[4]),
            int(m[5]),
            m[6],
            aviso,
            contenido[m.start() : limite].strip(),
        )


def cotejar_encabezado_bcra(ficha, serie, texto_pdf):
    """Corrobora una serie discordante con la página del ejemplar histórico y su cuerpo."""
    dia, pagina = ficha["fecha_boletin"], ficha["pagina_boletin"]
    carpeta = CARPETA / "boletines_historicos"
    if not pagina.isdecimal() or not (carpeta / (dia + ".pdf")).is_file():
        return
    fuente = pdf_archivado(dia, carpeta)
    if not fuente:
        return
    ruta, url, _ = fuente
    texto = subprocess.check_output(
        ["pdftotext", "-f", pagina, "-l", pagina, "-raw", str(ruta), "-"], timeout=60
    ).decode()
    edicion = EDICION.search(texto[:250])
    if not edicion or edicion[1].replace(".", "") != ficha["numero_boletin"]:
        return
    fecha = date.fromisoformat(ficha["fecha_sancion"])
    for m in INICIO.finditer(texto):
        if not (
            m[2].upper() == serie
            and int(m[3].replace(".", "")) == int(ficha["numero_norma"])
            and int(m[4]) == fecha.day
            and int(m[5]) == fecha.month
            and str(fecha.year).endswith(m[6])
        ):
            continue
        # Un pasaje común de setenta caracteres leído después del destinatario
        # identifica también el contenido de la carta, aun si cambia el espaciado del PDF.
        cuerpo = re.split(r"A LAS ENTIDADES FINANCIERAS\s*:", texto[m.end() :], maxsplit=1, flags=re.I)
        emisor = re.split(r"A LAS ENTIDADES FINANCIERAS\s*:", texto_pdf, maxsplit=1, flags=re.I)
        if len(cuerpo) != 2 or len(emisor) != 2:
            continue

        def letras(s):
            return re.sub(r"[^\w]", "", s.casefold())

        publicado = letras(cuerpo[1][:2400])
        emisor = letras(emisor[1][:2400])
        if any(publicado[i : i + 70] in emisor for i in range(0, min(len(publicado) - 69, 600), 10)):
            return f"{url}#page={pagina}"


def incorporar_transcripciones(db, carpeta, solo_cache=False):
    directorio = RAIZ / "resultados/transcripciones"
    for t in json.loads((directorio / "boletines.json").read_text()):
        pendiente = db.execute(
            """SELECT 1 FROM versiones JOIN normas USING(id) WHERE id=? AND tipo=? AND numero=?
               AND fecha=? AND organismo=? AND version='original' AND estado NOT IN ('recuperado','copia_fechada')""",
            (t["id"], t["tipo"], t["numero"], t["fecha"], t["organismo"]),
        ).fetchone()
        if not pendiente or solo_cache and not (carpeta / (t["publicacion"] + ".pdf")).is_file():
            continue
        fuente = pdf_archivado(t["publicacion"], carpeta)
        if not fuente:
            continue
        pdf, url, _ = fuente
        with pdf.open("rb") as f:
            if file_digest(f, "sha256").hexdigest() != t["sha256_pdf"]:
                raise ValueError(f"Cambió el facsímil cotejado para la norma {t['id']}.")
        r = fila(
            t["id"],
            "original",
            "Boletín Oficial archivado",
            t["sha256_pdf"],
            t["publicacion"],
            "fecha del ejemplar archivado",
            "texto original cotejado visualmente con el facsímil de la publicación",
            "transcripción revisada del facsímil",
            url + "#page=" + str(t["pagina"]),
            json.dumps(
                {"boletin": t["boletin"], "pagina": t["pagina"], "detalle": t["ubicacion"]},
                ensure_ascii=False,
            ),
            (directorio / t["texto"]).read_text().strip(),
            5,
        )
        with db:
            db.execute("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", r)
            db.execute(
                "UPDATE versiones SET estado='copia_fechada' WHERE id=? AND version='original' AND estado!='recuperado'",
                (t["id"],),
            )
        print(f"{t['id']}: transcripción cotejada con el facsímil del Boletín.", flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--carpeta", type=Path, default=CARPETA / "boletines_historicos")
    cli.add_argument("--solo-cache", action="store_true", help="Consulta sólo ejemplares ya descargados.")
    args = cli.parse_args()
    args.carpeta.mkdir(exist_ok=True, parents=True)
    db = abrir()
    incorporar_transcripciones(db, args.carpeta, args.solo_cache)
    faltan = {}
    for r in db.execute("""SELECT v.id,v.html_gz,n.numero,n.tipo FROM versiones v JOIN normas n USING(id)
        WHERE v.version='original' AND n.organismo LIKE '%BANCO CENTRAL%' AND v.estado!='recuperado'
        AND NOT EXISTS(SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version))"""):
        enlace = serie_enlazada(gzip.decompress(r["html_gz"]).decode(), r["numero"]) if r["html_gz"] else None
        if r["tipo"] == "Comunicación" or enlace:
            faltan[r["id"]] = enlace
    dias = defaultdict(list)
    with CATALOGO.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if (
                int(r["id_norma"]) in faltan
                and "BANCO CENTRAL" in r["organismo_origen"]
                and r["pagina_boletin"].isdecimal()
                and r["numero_norma"].isdecimal()
                and r["fecha_boletin"] < "2017"
            ):
                dias[r["fecha_boletin"]].append(r)

    def recuperar(dia):
        try:
            if args.solo_cache and not (args.carpeta / (dia + ".pdf")).is_file():
                return []
            fuente = pdf_archivado(dia, args.carpeta)
            if not fuente:
                return []
            ruta, url, huella = fuente
            texto = subprocess.check_output(
                ["pdftotext", "-raw", "-enc", "UTF-8", str(ruta), "-"], timeout=150
            ).decode()
            paginas = texto.split("\f")
            rs = []
            for r in dias[dia]:
                p = int(r["pagina_boletin"])
                impresas = []
                for fisica, pagina in enumerate(paginas, 1):
                    cabecera = pagina.split("\n", 1)[0]
                    edicion = EDICION.search(cabecera)
                    n = re.search(r"(\d+)[ \t]+BOLET[ÍI]N", cabecera, re.I)
                    if (
                        edicion
                        and edicion[1].replace(".", "") == r["numero_boletin"]
                        and n
                        and int(n[1]) == p
                    ):
                        impresas.append(fisica)
                if len(impresas) > 1 or not impresas and not 1 <= p <= len(paginas):
                    continue
                fisica = impresas[0] if impresas else p
                fecha = date.fromisoformat(r["fecha_sancion"])
                # Sólo se prolonga el aviso a través de páginas del mismo ejemplar.
                # Un segundo encabezado de emisor antes del pie impide asignar el aviso.
                siguientes = []
                for siguiente in paginas[fisica : fisica + 2]:
                    lineas = siguiente.splitlines()
                    h = EDICION.search(lineas[0]) if lineas else None
                    if not h or h[1].replace(".", "") != r["numero_boletin"]:
                        break
                    siguientes.append("\n".join(lineas[1:]))
                matches = [
                    (n, s)
                    for serie, num, d, m, a, n, s in avisos(
                        paginas[fisica - 1],
                        date.fromisoformat(dia),
                        r["numero_boletin"],
                        "".join("\f" + s for s in siguientes),
                    )
                    if (
                        not (serie_esperada := faltan[int(r["id_norma"])] or r["clase_norma"])
                        or serie == serie_esperada
                    )
                    and num == int(r["numero_norma"])
                    and (d, m) == (fecha.day, fecha.month)
                    and str(fecha.year).endswith(a)
                ]
                if len(matches) == 1:
                    numero, cuerpo = matches[0]
                    rs.append(
                        fila(
                            int(r["id_norma"]),
                            "original",
                            "Boletín Oficial archivado",
                            huella,
                            dia,
                            "fecha del ejemplar archivado",
                            "boletín, página, emisor, número y fecha de la comunicación coincidentes",
                            "texto del aviso extraído del PDF histórico"
                            if numero
                            else "carta hasta el encabezado de la siguiente comunicación",
                            url,
                            json.dumps(
                                {
                                    "pdf": str(ruta.relative_to(CARPETA)),
                                    "pagina": p,
                                    "pagina_fisica": fisica,
                                    "pagina_final": p + cuerpo.count("\f"),
                                    "aviso": numero,
                                },
                                ensure_ascii=False,
                            ),
                            cuerpo,
                            5,
                        )
                    )
            return rs
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(dia, str(exc), flush=True)
            return []

    total = 0
    with ThreadPoolExecutor(2) as pool:
        for dia, registros in zip(sorted(dias), pool.map(recuperar, sorted(dias))):
            with db:
                db.executemany("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", registros)
                db.executemany(
                    "UPDATE versiones SET estado='copia_fechada' WHERE id=? AND version='original' AND estado!='recuperado'",
                    [(r[0],) for r in registros],
                )
            total += len(registros)
            if registros:
                print(f"{dia}: {len(registros)} avisos, {total} en total.", flush=True)
    db.close()


if __name__ == "__main__":
    main()
