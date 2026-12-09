"""Genera testigos de tamaño acotado para la verificación de documentos extensos."""

from generar import lean_str

ANCHO = 32


def lista(valores):
    return "[" + ", ".join(valores) + "]"


def partes(valores):
    return [valores[i : i + ANCHO] for i in range(0, len(valores), ANCHO)]


def modulo(fila, detalle, tramos, grupos, citas, articulos, citados, bytes_en):
    nombre = f"Gen.Doc{fila['id']}{fila['version'].capitalize()}"
    lineas = [
        "import ArLaw.DocumentoPorBloques",
        "import ArLaw.Index",
        "",
        f"namespace {nombre}",
        "open ArLaw ArLaw.Documento ArLaw.Documento.PorBloques",
        "set_option maxRecDepth 100000",
        "set_option maxHeartbeats 8000000",
        f"-- SHA-256 del archivo: {fila['huella_texto']}.",
        f"-- SHA-256 del cuerpo en UTF-8: {detalle['sha256_cuerpo']}.",
    ]
    ts = partes(tramos)
    gs = partes(grupos)
    cs = partes(citas)
    rotulos = sorted(set(articulos) | citados)
    posiciones = {i for filas in articulos.values() for i, _ in filas}
    cantidades_t, cantidades_g = [], []
    for k, bloque in enumerate(ts):
        a = k * ANCHO
        cuenta = sum(i in posiciones for i in range(a, a + len(bloque)))
        cantidades_t.append(cuenta)
        lineas += [
            f"def t{k} : List Tramo := {lista(bloque)}",
            f"theorem cobertura{k} : cubren {bytes_en[a + len(bloque)]} {bytes_en[a]} t{k} = true := by decide +kernel",
            f'theorem articulos{k} : t{k}.countP (fun t => t.clase == "artículo") = {cuenta} := by decide +kernel',
        ]
    lineas += [
        f"def bloques := {lista('t' + str(k) for k in range(len(ts)))}",
        "def tramos := bloques.flatten",
        f"def tabla : Array (Array Tramo) := ⟨{lista('⟨t' + str(k) + '⟩' for k in range(len(ts)))}⟩",
        "theorem dimensionesExactas : dimensiones bloques = true := by decide +kernel",
    ]
    unido = f"(show cubren {bytes_en[-1]} {bytes_en[-1]} [] = true from rfl)"
    for k in reversed(range(len(ts))):
        unido = f"(cubrenAlUnir cobertura{k} {unido})"
    lineas.append(f"theorem coberturaSinHuecos : cubren {bytes_en[-1]} 0 tramos = true := {unido}")
    for k, bloque in enumerate(gs):
        etiquetas = rotulos[k * ANCHO : (k + 1) * ANCHO]
        repetidos = [r for r in etiquetas if len(articulos.get(r, [])) > 1]
        remisiones = [
            f"({lean_str(r)}, {lista(str(p) for _, p in articulos.get(r, []))})"
            for r in etiquetas
            if r in citados
        ]
        cuenta = sum(len(articulos.get(r, [])) for r in etiquetas)
        cantidades_g.append(cuenta)
        previo = "none" if k == 0 else f"(g{k - 1}.getLast?.map Grupo.rotulo)"
        lineas += [
            f"def g{k} : List Grupo := {lista(bloque)}",
            f"theorem indice{k} : gruposValidos tabla {previo} g{k} = true := by decide +kernel",
            f"theorem cantidad{k} : cantidadDeApariciones g{k} = {cuenta} := by decide +kernel",
            f"theorem repeticiones{k} : rotulosRepetidos g{k} = {lista(map(lean_str, repetidos))} := rfl",
            f"theorem remisiones{k} : remisiones g{k} = {lista(remisiones)} := rfl",
        ]
    lineas += [
        f"def grupos : List Grupo := List.flatten {lista('g' + str(k) for k in range(len(gs)))}",
        f"theorem mismaCantidad : ({lista(map(str, cantidades_t))} : List Nat).sum = ({lista(map(str, cantidades_g))} : List Nat).sum := by decide +kernel",
    ]
    for k, bloque in enumerate(cs):
        lineas += [
            f"def c{k} : List Cita := {lista(bloque)}",
            f"theorem citas{k} : c{k}.all (compruebaCita ArLaw.Index.infolegIndex {bytes_en[-1]}) = true := by decide +kernel",
        ]
    lineas += [
        f"def citas : List Cita := List.flatten {lista('c' + str(k) for k in range(len(cs)))}",
        # Comprueba también el índice completo con el verificador compartido y el orden de todos los intervalos.
        f'#eval (show IO Unit from do unless cubren {bytes_en[-1]} 0 tramos && indiceCompleto tramos grupos do throw (IO.userError "Los bloques no reconstruyen el índice del documento."))',
        f"end {nombre}",
        "",
    ]
    return "\n".join(lineas)
