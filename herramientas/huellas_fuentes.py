"""Emite las huellas reproducibles del catálogo y de los bloques de texto de InfoLEG."""

from hashlib import sha256
from pathlib import Path

from analizar_normas import CORE_STATUTES, leer_bloques_infoleg


def main():
    raiz = Path(__file__).resolve().parents[1]
    for nombre in ("base-complementaria-infoleg-normas-modificadas",
                   "base-complementaria-infoleg-normas-modificatorias",
                   "base-infoleg-normativa-nacional"):
        ruta = Path("data/infoleg") / f"{nombre}.csv"
        huella = sha256()
        with (raiz / ruta).open("rb") as archivo:
            for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
                huella.update(bloque)
        print(f"{huella.hexdigest()}  {ruta}")

    for nombre in sorted(norma["html_file"] for norma in CORE_STATUTES):
        ruta = Path("data/official_html") / nombre
        bloques = leer_bloques_infoleg(str(raiz / ruta))
        if not bloques:
            raise ValueError(f"No se encontró el cuerpo de la norma en {ruta}")
        huella = sha256("\n".join(bloques).encode("utf-8"))
        print(f"{huella.hexdigest()}  {ruta}#bloques-infoleg")


if __name__ == "__main__":
    main()
