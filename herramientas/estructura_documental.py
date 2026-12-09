"""Conserva la posición documental de artículos, anexos, páginas y referencias textuales."""

import gzip
import re
from collections import defaultdict
from hashlib import sha256

import analizar_normas as analisis
from cotejar_copias import CuerpoVisible
from generar import lean_bool_list, lean_str


# Se requiere principio de bloque o una fórmula dispositiva para abrir un artículo.
LIMITE = r"(?:^|(?<=\n)|(?<=\f)|(?<=[ \t][ \t])|(?<=: ))"
ROTULO = r"(?:\d+(?:[º°])?(?:\s+(?:bis|ter|qu[aá]ter))?|primero|primera|[úu]nico)"
ENCABEZADO = re.compile(
    LIMITE + r"[ \t]*(?:#{1,6}[ \t]+)?(?:\*\*)?"
    r"(?P<enc>(?:art[ií]culo|art\.)[ \t]*(?P<rotulo>" + ROTULO + r"))"
    r"(?:\*\*)?[ \t]*(?:[.:][ \t]*[-–—]?|[-–—]|(?=\r?$))",
    re.I | re.M,
)
ANEXO = re.compile(
    LIMITE
    + r"[ \t]*(?:#{1,6}[ \t]+)?(?:\*\*)?(?P<enc>ANEXO[ \t]+(?:[IVXLCDM]+|[A-Z]|\d+))(?=\*\*|[ \t]{2}|[.:]|\r?$)",
    re.I | re.M,
)
PUNTO = re.compile(r"(?m)^[ \t]*(?P<enc>(?P<n>\d{1,3}(?:\.\d{1,3}){1,5}|\d{1,3}[°º)]))\.?[ \t]+(?=\S)")
ORDINALES = {"primero": "1", "primera": "1", "único": "único", "unico": "único"}


def cuerpo(fila):
    datos = gzip.decompress(fila["documento"]).decode()
    if fila["estado"] == "recuperado":
        p = CuerpoVisible()
        p.feed(datos)
        p.close()
        return "".join(p.partes)
    return datos


def marcas(texto):
    inicios = {0: ("texto", "")}
    for m in re.finditer(r"\f(?=.)", texto, re.S):
        inicios[m.end()] = ("página", "")
    for m in PUNTO.finditer(texto):
        inicios[m.start("enc")] = ("punto", m["n"])
    for m in ANEXO.finditer(texto):
        inicios[m.start("enc")] = ("anexo", " ".join(m["enc"].lower().split()))
    for m in ENCABEZADO.finditer(texto):
        if re.match(r"(?:de\b|del\b|y\s+\d)", texto[m.end() : m.end() + 40].lstrip()[:12], re.I):
            continue
        raw = m["rotulo"].lower()
        inicios[m.start("enc")] = ("artículo", ORDINALES.get(raw, analisis.normalize_article_label(raw)))
    posiciones = []
    contexto = "cuerpo"
    for pos, (clase, rotulo) in sorted(inicios.items()):
        if clase == "anexo":
            contexto = rotulo
        if clase == "artículo":
            rotulo = contexto + ":" + rotulo
        if pos < len(texto):
            posiciones.append((pos, clase, rotulo))
    return posiciones


def lista(xs):
    return "[" + ", ".join(xs) + "]"


def modulo(fila, caminos, texto, *, por_bloques=None):
    if not texto.strip():
        raise ValueError("La fuente seleccionada carece de cuerpo textual.")
    posiciones = marcas(texto)
    limites = [p for p, _, _ in posiciones] + [len(texto)]
    espec = {
        "codigo": "INFOLEG-" + str(fila["id"]),
        "ley_num": fila["numero"] if fila["tipo"] == "Ley" and fila["numero"].isdecimal() else "",
    }
    longitudes = [len(texto[a:b].encode()) for a, b in zip(limites, limites[1:])]
    bytes_en = [0]
    for largo in longitudes:
        bytes_en.append(bytes_en[-1] + largo)
    articulos = defaultdict(list)
    tramos, citas = [], []
    citados = set()
    for k, (p, clase, rotulo) in enumerate(posiciones):
        if clase == "artículo":
            articulos[rotulo].append((k, bytes_en[k]))
        muestra = texto[p : min(limites[k + 1], p + 24)]
        tramos.append(
            f"⟨{bytes_en[k]}, {bytes_en[k + 1]}, {lean_str(clase)}, {lean_str(rotulo)}, {lean_str(muestra)}⟩"
        )
        fragmento = texto[p : limites[k + 1]]
        refs = analisis.extract_external_refs_from_text(fragmento, "", espec, caminos.keys())
        # Cada literal conserva sus posiciones y puede mencionar más de una ley.
        literales = defaultdict(set)
        for ref in refs:
            if fila["tipo"] in ("Decreto", "Decreto/Ley") and fila["numero"].isdecimal():
                tipo = "decreto" if fila["tipo"] == "Decreto" else "decreto-ley"
                if ref.target == f"{tipo}:{int(fila['numero'])}/{fila['fecha'][:4]}":
                    continue
            literales[ref.raw].add(ref.target)
        for m in re.finditer(
            r"\bLey de la Naci[óo]n\s*(?:N[º°o]\.?\s*)?(\d{1,2}\.\d{3}|\d{1,5})(?![.\d])", fragmento, re.I
        ):
            literales[m[0]].add("ley:" + str(int(m[1].replace(".", ""))))
        for literal, destinos in literales.items():
            cierre = r"(?!\w)" if literal[-1].isalnum() else ""
            for m in re.finditer(r"(?<!\w)" + re.escape(literal) + cierre, fragmento):
                a, b = m.span()
                izq, der = max(0, a - 8), min(len(fragmento), b + 8)
                inicio_ventana = bytes_en[k] + len(fragmento[:izq].encode())
                inicio = inicio_ventana + len(fragmento[izq:a].encode())
                for destino in sorted(destinos):
                    camino = lean_bool_list(caminos.get(destino, []))
                    existe = "true" if destino in caminos else "false"
                    citas.append(
                        f"⟨{inicio}, {inicio_ventana}, {lean_str(fragmento[izq:der])}, {lean_str(literal)}, {len(literal.encode())}, {lean_str(destino)}, {camino}, {existe}⟩"
                    )
    por_contexto = defaultdict(list)
    corte = len(texto)
    for p, clase, rotulo in reversed(posiciones):
        if clase == "artículo":
            ctx, lbl = rotulo.rsplit(":", 1)
            m = ENCABEZADO.match(texto, p)
            inicio = m.end() if m else p
            por_contexto[ctx].append(
                analisis.ParsedArticle(ctx, lbl, lbl, "vigente", clean_text=texto[inicio:corte])
            )
        if clase in ("artículo", "anexo"):
            corte = p
    for grupo in por_contexto.values():
        grupo.reverse()
        for indice, art in enumerate(grupo):
            citados.update(
                r.target for r in analisis.extract_internal_refs_from_article(art, indice, grupo, espec)
            )
    repetidos = sorted(r for r, pp in articulos.items() if len(pp) > 1)
    grupos = []
    destinos = []
    for r in sorted(set(articulos) | citados):
        ocurrencias = articulos.get(r, [])
        indices = lista(f"({i}, {inicio})" for i, inicio in ocurrencias)
        consultado = "true" if r in citados else "false"
        grupos.append(f"⟨{lean_str(r)}, {consultado}, {indices}⟩")
        if r in citados:
            destinos.append(f"({lean_str(r)}, {lista(str(inicio) for _, inicio in ocurrencias)})")
    clase = (
        "rotulos_repetidos"
        if repetidos
        else (
            "articulos_localizados"
            if articulos
            else ("estructura_documental" if len(tramos) > 1 else "texto_continuo")
        )
    )
    detalle = {
        "alcance": clase,
        "tramos": len(tramos),
        "articulos": sum(map(len, articulos.values())),
        "rotulos_repetidos": repetidos,
        "destinos_internos_consultados": len(citados),
        "citas_externas_con_ventana": len(citas),
        "bytes_del_cuerpo": bytes_en[-1],
        "sha256_cuerpo": sha256(texto.encode()).hexdigest(),
    }
    if por_bloques is None:
        por_bloques = detalle["articulos"] > 180 or len(citas) > 220
    if por_bloques:
        from documento_por_bloques import modulo as generar_por_bloques

        detalle["metodo_documental"] = "pruebas por bloques y comprobación conjunta en Lean"
        return detalle, generar_por_bloques(fila, detalle, tramos, grupos, citas, articulos, citados, bytes_en)
    nombre = f"Doc{fila['id']}{fila['version'].capitalize()}"
    lineas = [
        "import ArLaw.Documento",
        "import ArLaw.Index",
        "",
        f"namespace Gen.{nombre}",
        "open ArLaw ArLaw.Documento",
        "set_option maxRecDepth 100000",
        "set_option maxHeartbeats 8000000",
        f"-- InfoLEG {fila['id']}. Versión {fila['version']}. SHA-256 del archivo: {fila['huella_texto']}.",
        f"-- SHA-256 del cuerpo en UTF-8: {detalle['sha256_cuerpo']}.",
        f"def tramos : List Tramo := {lista(tramos)}",
        f"def grupos : List Grupo := {lista(grupos)}",
        f"def citas : List Cita := {lista(citas)}",
        f"theorem coberturaSinHuecos : cubren {bytes_en[-1]} 0 tramos = true := by decide +kernel",
        "theorem indiceDeCadaAparicion : indiceCompleto tramos grupos = true := by decide +kernel",
        f"theorem repeticionesExactas : rotulosRepetidos grupos = {lista(map(lean_str, repetidos))} := by decide +kernel",
        f"theorem destinosPorRotulo : remisiones grupos = {lista(destinos)} := by decide +kernel",
        f"theorem limitesEIndiceDeLasCitas : citas.all (compruebaCita ArLaw.Index.infolegIndex {bytes_en[-1]}) = true := by decide +kernel",
        f"end Gen.{nombre}",
        "",
    ]
    return detalle, "\n".join(lineas)
