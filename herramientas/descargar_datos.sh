#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/data/infoleg" "$ROOT/data/official_html"

echo "Descargando el catálogo nacional y las relaciones de modificación de InfoLEG…"
curl -fsSL -o "$ROOT/data/infoleg/base-infoleg-normativa-nacional.zip" \
  "https://datos.jus.gob.ar/dataset/d9a963ea-8b1d-4ca3-9dd9-07a4773e8c23/resource/bf0ec116-ad4e-4572-a476-e57167a84403/download/base-infoleg-normativa-nacional.zip"
curl -fsSL -o "$ROOT/data/infoleg/base-complementaria-infoleg-normas-modificadas.zip" \
  "https://datos.jus.gob.ar/dataset/d9a963ea-8b1d-4ca3-9dd9-07a4773e8c23/resource/0c4fdafe-f4e8-4ac2-bc2e-acf50c27066d/download/base-complementaria-infoleg-normas-modificadas.zip"
curl -fsSL -o "$ROOT/data/infoleg/base-complementaria-infoleg-normas-modificatorias.zip" \
  "https://datos.jus.gob.ar/dataset/d9a963ea-8b1d-4ca3-9dd9-07a4773e8c23/resource/dea3c247-5a5d-408f-a224-39ae0f8eb371/download/base-complementaria-infoleg-normas-modificatorias.zip"

(cd "$ROOT/data/infoleg" && unzip -oq base-infoleg-normativa-nacional.zip && unzip -oq base-complementaria-infoleg-normas-modificadas.zip && unzip -oq base-complementaria-infoleg-normas-modificatorias.zip)

echo "Descargando los textos oficiales de las seis normas nacionales…"
curl -fsSL -o "$ROOT/data/official_html/ley-24430-804.html" \
  "https://www.argentina.gob.ar/normativa/nacional/ley-24430-804/texto"
curl -fsSL -o "$ROOT/data/official_html/ley-26994-235975.html" \
  "https://www.argentina.gob.ar/normativa/nacional/ley-26994-235975/actualizacion"
curl -fsSL -o "$ROOT/data/official_html/ley-11179-16546.html" \
  "https://www.argentina.gob.ar/normativa/nacional/ley-11179-16546/actualizacion"
curl -fsSL -o "$ROOT/data/official_html/ley-20744-25552.html" \
  "https://www.argentina.gob.ar/normativa/nacional/ley-20744-25552/actualizacion"
curl -fsSL -o "$ROOT/data/official_html/ley-19550-25553.html" \
  "https://www.argentina.gob.ar/normativa/nacional/ley-19550-25553/actualizacion"
curl -fsSL -o "$ROOT/data/official_html/ley-19549-22363.html" \
  "https://www.argentina.gob.ar/normativa/nacional/ley-19549-22363/actualizacion"

echo "Los archivos oficiales están en $ROOT/data."
