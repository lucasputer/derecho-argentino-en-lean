"""Recupera los PDF originales de comunicaciones identificadas en el catálogo de InfoLEG."""

import argparse
import csv
import gzip
import re
import shutil
import subprocess
import time
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.robotparser import RobotFileParser

from corpus_nacional import CARPETA, CATALOGO, abrir
from importar_colecciones import ESQUEMA, fila

SITIO = "https://www.bcra.gob.ar"


def numero_en_cabecera(cabecera, serie, numero):
    palabra = r"[ \t]*".join((*"COMUNICACI", "[OÓ]", "N"))
    m = re.search(palabra + r"""[\s"'“”´«»]*([ABC])[\s"'“”´«»]*(\d[\d.]*)""", cabecera, re.I)
    return m if m and (m[1].upper(), m[2].replace(".", "")) == (serie, numero) else None


def serie_enlazada(html, numero):
    from cotejar_copias import CuerpoVisible

    class EnlacesDelCuerpo(CuerpoVisible):
        def __init__(self):
            super().__init__()
            self.series = set()

        def handle_starttag(self, tag, attrs):
            super().handle_starttag(tag, attrs)
            if self.nivel and tag == "a":
                enlace = dict(attrs).get("href") or ""
                m = re.fullmatch(
                    r"https?://(?:www\.)?bcra\.go[bv]\.ar/(?:archivos/)?pdfs/comytexord/([ABC])(\d+)\.?pdf",
                    enlace,
                    re.I,
                )
                if m and m[2] == numero:
                    self.series.add(m[1].upper())

    lector = EnlacesDelCuerpo()
    lector.feed(html)
    lector.close()
    return next(iter(lector.series)) if len(lector.series) == 1 else None


def coincide_encabezado(texto, serie, numero, fecha):
    cabecera = texto.split("\f", 1)[0][:2000]
    m = numero_en_cabecera(cabecera, serie, numero)
    if not m:
        return False
    contexto = cabecera[max(0, m.start() - 130) : m.end() + 180]
    return contiene_fecha(contexto, fecha)


def contiene_fecha(contexto, fecha):
    for d, mes, a in re.findall(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4}|\d{2})\b", contexto):
        if len(a) == 2 and fecha[:4].endswith(a):
            a = fecha[:4]
        try:
            if date(int(a), int(mes), int(d)).isoformat() == fecha:
                return True
        except ValueError:
            continue
    return False


def numero_y_fecha_en_imagen(texto, serie, numero, fecha):
    # Sólo se usa con el enlace explícito al PDF del emisor. En algunos escaneos
    # la letra de serie entre comillas resulta ilegible incluso después del OCR.
    if any(numero_en_cabecera(texto[:2000], otra, numero) for otra in "ABC" if otra != serie):
        return False
    for linea in texto[:1600].splitlines():
        if re.search(r"COMUNICACI[ÓO]N[^\d\n]{1,20}(?<!\d)" + re.escape(numero) + r"(?!\d)", linea, re.I):
            return contiene_fecha(linea, fecha)
    return False


def transcribir_imagen(ruta, pagina, idioma):
    prefijo = ruta.with_name("pagina")
    subprocess.run(
        [
            "pdftoppm",
            "-f",
            str(pagina),
            "-l",
            str(pagina),
            "-singlefile",
            "-r",
            "210",
            "-gray",
            "-png",
            str(ruta),
            str(prefijo),
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )
    p = subprocess.run(
        ["tesseract", str(prefijo.with_suffix(".png")), "stdout", "-l", idioma],
        check=True,
        capture_output=True,
        timeout=120,
    )
    return p.stdout.decode()


def recuperar(id_, serie, numero, fecha, carpeta, reglas, idioma_ocr=None, enlace_oficial=False, ficha=None):
    url = f"{SITIO}/archivos/Pdfs/comytexord/{serie}{numero}.pdf"
    if not reglas.can_fetch("*", url):
        raise ValueError("El portal excluye la ruta de la comunicación.")
    with TemporaryDirectory(dir=carpeta) as tmp:
        ruta = Path(tmp) / "documento.pdf"
        cabeceras = Path(tmp) / "cabeceras"
        p = subprocess.run(
            [
                "curl",
                "-sS",
                "--retry",
                "4",
                "--retry-connrefused",
                "--max-time",
                "90",
                "-o",
                str(ruta),
                "-D",
                str(cabeceras),
                "-w",
                "%{http_code}",
                url,
            ],
            capture_output=True,
            check=True,
        )
        codigo = int(p.stdout)
        if codigo == 403:
            raise ConnectionError(
                f"El portal respondió HTTP {codigo}. {cabeceras.read_text(errors='replace')[:350]}"
            )
        if codigo in (429, 503):
            raise TimeoutError(f"El emisor solicita postergar las consultas (HTTP {codigo}).")
        if codigo != 200:
            return None
        with ruta.open("rb") as f:
            if f.read(5) != b"%PDF-":
                return None
        p = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(ruta), "-"],
            capture_output=True,
            check=True,
            timeout=120,
        )
        texto = p.stdout.decode()
        paginas = texto.rstrip("\f").split("\f")
        paginas_ocr = []
        if (
            not coincide_encabezado(texto, serie, numero, fecha)
            and idioma_ocr
            and len(paginas[0].strip()) < 100
        ):
            paginas[0] = transcribir_imagen(ruta, 1, idioma_ocr)
            paginas_ocr.append(1)
        if coincide_encabezado(paginas[0], serie, numero, fecha):
            atribucion = "serie, número y fecha coinciden con el encabezado del emisor"
        elif enlace_oficial and numero_en_cabecera(paginas[0][:2000], serie, numero):
            atribucion = "PDF enlazado en el cuerpo de InfoLEG y encabezado coincidente en serie y número; fecha sin corroborar"
        elif enlace_oficial and 1 in paginas_ocr and numero_y_fecha_en_imagen(paginas[0], serie, numero, fecha):
            atribucion = "PDF enlazado por InfoLEG; número y fecha cotejados en la imagen mediante OCR; serie tomada del enlace"
        elif (
            enlace_oficial
            and (id_, serie, numero, fecha) == (408182, "A", "8166", "2024-12-20")
            and sha256(ruta.read_bytes()).hexdigest() == "b2d31bc2e221619dbbc9c91bab9aba63417de521e4d106b43884405e64b80b61"
        ):
            atribucion = (
                "PDF original enlazado por InfoLEG, con la primera hoja sin número ni fecha. "
                "La página 2 de la fe de erratas C 99339 repone ambos datos. Desde el destinatario "
                "hasta el pie, ambas versiones coinciden salvo por espacios, subrayado y el punto final. "
                "https://www.bcra.gob.ar/archivos/Pdfs/comytexord/C99339.pdf#page=2 "
                "(SHA-256 6cfeb5b585267779124b4b0d4050065bfe5e36406de0608137360d60d3bde4ac)."
            )
        elif (
            enlace_oficial
            and ficha
            and (
                otra := next(
                    (s for s in "ABC" if s != serie and coincide_encabezado(paginas[0], s, numero, fecha)), None
                )
            )
        ):
            from importar_boletines_historicos import cotejar_encabezado_bcra

            ejemplar = cotejar_encabezado_bcra(ficha, serie, texto)
            if not ejemplar:
                return None
            atribucion = (
                f"InfoLEG enlaza {serie}{numero}. El PDF imprime {otra}{numero}. "
                f"El Boletín publica {serie}{numero} con la misma fecha y un pasaje coincidente. {ejemplar}"
            )
        else:
            return None
        if idioma_ocr:
            for i in range(1, len(paginas)):
                if len(paginas[i].strip()) < 25:
                    paginas[i] = transcribir_imagen(ruta, i + 1, idioma_ocr)
                    paginas_ocr.append(i + 1)
        if paginas_ocr:
            texto = "\f".join(paginas)
        formato = "texto extraído de PDF"
        if paginas_ocr:
            formato += " con OCR en páginas " + ", ".join(map(str, paginas_ocr))
        with ruta.open("rb") as f:
            huella = sha256()
            for bloque in iter(lambda: f.read(1 << 20), b""):
                huella.update(bloque)
        edicion = huella.hexdigest()
        destino = carpeta / (edicion + ".pdf")
        ruta.replace(destino)
    return fila(
        id_,
        "original",
        "BCRA",
        edicion,
        datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "descarga del PDF del emisor",
        atribucion,
        formato,
        url,
        "bcra/" + destino.name,
        texto,
        3,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--esperar-actualizados", action="store_true")
    cli.add_argument(
        "--solo-enlaces", action="store_true", help="Revisa los PDF ya enlazados por la página de InfoLEG."
    )
    cli.add_argument(
        "--ocr", metavar="IDIOMA", help="Transcribe páginas escaneadas con Tesseract, por ejemplo spa."
    )
    cli.add_argument(
        "--indices", action="store_true", help="Completa las series ausentes con los índices del emisor."
    )
    args = cli.parse_args()
    if args.ocr and not all(shutil.which(x) for x in ("tesseract", "pdftoppm")):
        cli.error("Para transcribir las imágenes hacen falta tesseract y pdftoppm.")
    db = abrir()
    db.executescript(ESQUEMA)
    if args.esperar_actualizados:
        while db.execute("""SELECT 1 FROM versiones WHERE version='actualizado'
                            AND estado IN ('pendiente','reintentar') LIMIT 1""").fetchone():
            time.sleep(60)
    reglas = RobotFileParser()
    reglas.parse(
        subprocess.check_output(["curl", "-fsSL", "--max-time", "30", SITIO + "/robots.txt"])
        .decode()
        .splitlines()
    )
    carpeta = CARPETA / "bcra"
    carpeta.mkdir(exist_ok=True)
    pendientes = {
        i
        for (i,) in db.execute("""SELECT v.id FROM versiones v JOIN normas n USING(id)
        WHERE v.version='original' AND v.estado!='recuperado' AND n.organismo LIKE '%BANCO CENTRAL%'
        AND NOT EXISTS(SELECT 1 FROM copias c WHERE (c.id,c.version)=(v.id,v.version))""")
    }
    indices = {}
    if args.indices and pendientes:
        from indices_bcra import leer

        candidatas = db.execute("""SELECT MIN(id), numero, fecha FROM normas
            WHERE tipo='Comunicación' AND organismo LIKE '%BANCO CENTRAL%'
            GROUP BY numero,fecha HAVING COUNT(*)=1""")
        unicas = {(numero, fecha) for id_, numero, fecha in candidatas if id_ in pendientes}
        indices = {k: v for k, v in leer({f for _, f in unicas}, reglas).items() if k in unicas}
    with CATALOGO.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            id_ = int(r["id_norma"])
            serie, numero = r["clase_norma"], r["numero_norma"]
            if id_ not in pendientes or not numero.isdecimal() or "BANCO CENTRAL" not in r["organismo_origen"]:
                continue
            html = db.execute(
                "SELECT html_gz FROM versiones WHERE id=? AND version='original'", (id_,)
            ).fetchone()[0]
            enlace = serie_enlazada(gzip.decompress(html).decode(), numero) if html else None
            if not enlace and (args.solo_enlaces or r["tipo_norma"] != "Comunicación"):
                continue
            indice = indices.get((numero, r["fecha_sancion"])) if not serie and not enlace else None
            serie = enlace or serie or (indice[0] if indice else None)
            if serie not in ("A", "B", "C"):
                continue
            while True:
                try:
                    registro = recuperar(
                        id_, serie, numero, r["fecha_sancion"], carpeta, reglas, args.ocr, enlace == serie, r
                    )
                    break
                except TimeoutError as exc:
                    print(id_, exc, flush=True)
                    time.sleep(900)
                except (subprocess.SubprocessError, ValueError) as exc:
                    print(id_, exc, flush=True)
                    registro = None
                    break
            if registro:
                if indice:
                    registro = list(registro)
                    registro[6] += f". Serie omitida en InfoLEG. Número y fecha únicos en el índice del BCRA {indice[1]}, SHA-256 {indice[2]}."
                if enlace and (r["clase_norma"] not in ("", enlace) or r["tipo_norma"] != "Comunicación"):
                    registro = list(registro)
                    registro[6] += (
                        f". InfoLEG enlaza al PDF {enlace}{numero}. El catálogo consigna {r['tipo_norma']} y clase {r['clase_norma']!r}"
                    )
                with db:
                    db.execute("INSERT OR IGNORE INTO copias VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", registro)
                    db.execute(
                        """UPDATE versiones SET estado='copia_fechada' WHERE id=? AND version='original'
                                  AND estado IN ('pendiente','reintentar','revisar','solo_enlace')""",
                        (id_,),
                    )
                pendientes.remove(id_)
            time.sleep(max(0.2, reglas.crawl_delay("*") or 0))
    db.close()


if __name__ == "__main__":
    main()
