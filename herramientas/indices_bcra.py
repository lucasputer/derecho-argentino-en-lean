"""Identifica la serie omitida en InfoLEG mediante los índices publicados por el BCRA."""

import re
import subprocess
import tempfile
import time
from collections import defaultdict
from datetime import date
from hashlib import sha256
from pathlib import Path

from corpus_nacional import CARPETA

SITIO = "https://www.bcra.gob.ar"
BUSCADOR = SITIO + "/buscador-de-comunicaciones/"
FILA = re.compile(r"^\s*([ABC])\s*(\d+)[ \t]+(\d{1,2})[./-](\d{1,2})[./-](\d{4}|\d{2})\b", re.M)


def claves(texto, anio):
    for pagina, cuerpo in enumerate(texto.split("\f"), 1):
        for serie, numero, dia, mes, a in FILA.findall(cuerpo):
            if not str(anio).endswith(a):
                continue
            try:
                fecha = date(anio, int(mes), int(dia)).isoformat()
            except ValueError:
                continue
            yield (str(int(numero)), fecha), (serie, pagina)


def indices_para(html, fechas):
    for ruta in dict.fromkeys(re.findall(r'(?:href|value)="(/archivos/Pdfs/[^"#]+\.pdf)"', html, re.I)):
        nombre = ruta.rsplit("/", 1)[-1]
        anual = re.fullmatch(r"[ií]ndices?(?:anual)?(20\d\d)\.pdf", nombre, re.I)
        mensual = re.fullmatch(r"ind(\d\d)(\d\d)\.pdf", nombre, re.I)
        if anual:
            prefijo = anual[1]
        elif mensual:
            prefijo = f"20{mensual[2]}-{mensual[1]}"
        else:
            continue
        if any(f.startswith(prefijo) for f in fechas):
            yield SITIO + ruta, int(prefijo[:4])


def descargar(url, reglas):
    if not reglas.can_fetch("*", url):
        raise ValueError(f"El emisor excluye la ruta {url}.")
    datos = subprocess.check_output(["curl", "-fsS", "--max-time", "45", url])
    if espera := reglas.crawl_delay("*"):
        time.sleep(espera)
    return datos


def leer(fechas, reglas):
    carpeta = CARPETA / "indices_bcra"
    carpeta.mkdir(exist_ok=True)
    html = descargar(BUSCADOR, reglas).decode()
    candidatos = defaultdict(dict)
    for url, anio in indices_para(html, fechas):
        archivo = carpeta / url.rsplit("/", 1)[-1]
        if not archivo.exists():
            datos = descargar(url, reglas)
            if not datos.startswith(b"%PDF-"):
                raise ValueError(f"El índice {url} no contiene un PDF.")
            with tempfile.NamedTemporaryFile(dir=carpeta, delete=False) as tmp:
                tmp.write(datos)
            Path(tmp.name).replace(archivo)
        huella = sha256(archivo.read_bytes()).hexdigest()
        texto = subprocess.check_output(["pdftotext", "-layout", str(archivo), "-"], timeout=90).decode()
        for llave, (serie, pagina) in claves(texto, anio):
            if llave[1] in fechas:
                candidatos[llave][serie] = (serie, f"{url}#page={pagina}", huella)
    return {k: next(iter(v.values())) for k, v in candidatos.items() if len(v) == 1}
