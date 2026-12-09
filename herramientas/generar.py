#!/usr/bin/env python3
"""Genera los módulos de Lean 4 y los informes de la auditoría de normas nacionales."""

from __future__ import annotations

import csv
import json
import os
import sys
from collections import Counter, defaultdict, deque
from typing import Dict, List, Optional, Sequence, Set, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "herramientas"))

import analizar_normas as ps

INDEX_DIR = os.path.join(ROOT, "ArLaw", "Index")
GEN_DIR = os.path.join(ROOT, "Gen")
RESULTS_DIR = os.path.join(ROOT, "resultados")


def lean_str(s: str) -> str:
    """Representa una cadena de Python como un literal de Lean 4."""
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def lean_bool_list(path: Sequence[bool]) -> str:
    if not path:
        return "[]"
    return "[" + ", ".join("true" if b else "false" for b in path) + "]"


def lean_estado(estado: str) -> str:
    return f".{estado}"


def build_balanced_tree_and_paths(
    items: Sequence,
    key_fn,
    prefix: Tuple[bool, ...] = (),
) -> Tuple[Optional[Tuple], Dict[object, List[bool]]]:
    """Arma un árbol balanceado con la secuencia ordenada y guarda el camino hasta cada clave."""
    paths: Dict[object, List[bool]] = {}

    def _rec(lo: int, hi: int, cur_path: List[bool]):
        if lo >= hi:
            return None
        mid = (lo + hi) // 2
        item = items[mid]
        paths[key_fn(item)] = list(cur_path)
        left = _rec(lo, mid, cur_path + [False])
        right = _rec(mid + 1, hi, cur_path + [True])
        return (item, left, right)

    tree = _rec(0, len(items), list(prefix))
    return tree, paths


def render_index_tree(node) -> str:
    if node is None:
        return ".leaf"
    k, l, r = node
    return f"(.node {lean_str(k)} {render_index_tree(l)} {render_index_tree(r)})"


def render_art_node(a: ps.ParsedArticle) -> str:
    subs_s = "[" + ", ".join(lean_str(s) for s in a.subs) + "]"
    return f"{{ ctx := {lean_str(a.ctx)}, label := {lean_str(a.label)}, estado := {lean_estado(a.estado)}, subs := {subs_s} }}"


def render_art_tree(node) -> str:
    if node is None:
        return ".leaf"
    a, l, r = node
    return f"(.node {render_art_node(a)} {render_art_tree(l)} {render_art_tree(r)})"


def render_ranked_node_tree(node) -> str:
    if node is None:
        return ".leaf"
    (nid, rank), l, r = node
    return f"(.node {{ idNorma := {nid}, topoRank := {rank} }} {render_ranked_node_tree(l)} {render_ranked_node_tree(r)})"


def partes_del_indice(sorted_keys: List[str], num_shards: int = 64):
    """Produce los mismos subárboles y caminos para el índice y sus usuarios."""
    assert num_shards > 0 and (num_shards & (num_shards - 1)) == 0
    bits = num_shards.bit_length() - 1
    n = len(sorted_keys)
    for s in range(num_shards):
        lo = (s * n) // num_shards
        hi = ((s + 1) * n) // num_shards
        bucket = sorted_keys[lo:hi]
        # El prefijo indica el camino desde la raíz hasta el grupo.
        prefix = tuple(bool((s >> (bits - 1 - b)) & 1) for b in range(bits))
        tree, paths = build_balanced_tree_and_paths(bucket, lambda x: x, prefix=prefix)
        yield s, len(bucket), tree, paths


def generate_infoleg_index_shards(sorted_keys: List[str], num_shards: int = 64) -> Dict[str, List[bool]]:
    """Distribuye las claves ordenadas en una cantidad de módulos que es potencia de dos."""
    os.makedirs(INDEX_DIR, exist_ok=True)
    all_paths: Dict[str, List[bool]] = {}
    shard_names: List[str] = []
    for s, cantidad, tree, paths in partes_del_indice(sorted_keys, num_shards):
        all_paths.update(paths)

        mod_name = f"Shard{s:02d}"
        shard_names.append(mod_name)
        shard_path = os.path.join(INDEX_DIR, f"{mod_name}.lean")
        with open(shard_path, "w", encoding="utf-8") as f:
            f.write("import ArLaw.Basic\n\n")
            f.write("namespace ArLaw.Index\n\n")
            f.write(f"/-- Parte {s:02d} del índice nacional de InfoLEG ({cantidad} claves canónicas). -/\n")
            f.write(f"def shard{s:02d} : IndexTree :=\n  {render_index_tree(tree)}\n\n")
            f.write("end ArLaw.Index\n")

    # Une los grupos mediante un árbol balanceado.
    def _combine(lo: int, hi: int) -> str:
        if hi - lo == 1:
            return f"shard{lo:02d}"
        mid = (lo + hi) // 2
        return f"(.node \"\" {_combine(lo, mid)} {_combine(mid, hi)})"

    index_lean = os.path.join(ROOT, "ArLaw", "Index.lean")
    with open(index_lean, "w", encoding="utf-8") as f:
        for mn in shard_names:
            f.write(f"import ArLaw.Index.{mn}\n")
        f.write("\n/-!\n")
        f.write("# Índice nacional de leyes, decretos y decretos-leyes\n\n")
        f.write(f"Contiene las {len(sorted_keys)} claves canónicas de leyes, decretos y decretos-leyes\n")
        f.write("extraídas del catálogo oficial de InfoLEG (`datos.jus.gob.ar`).\n")
        f.write(f"Los {num_shards} módulos forman un árbol balanceado que permite verificar cada\n")
        f.write("consulta en tiempo logarítmico en el núcleo de Lean 4.\n-/\n\n")
        f.write("namespace ArLaw.Index\n\n")
        f.write("def infolegIndex : IndexTree :=\n")
        f.write(f"  {_combine(0, num_shards)}\n\n")
        f.write("end ArLaw.Index\n")

    return all_paths


def split_tree_into_defs(
    items: Sequence,
    key_fn,
    render_subtree_fn,
    type_name: str,
    def_prefix: str,
    max_per_def: int = 400,
) -> Tuple[List[str], str, Dict[object, List[bool]]]:
    """Divide el árbol de búsqueda en definiciones más chicas y conserva su orden estricto."""
    n = len(items)
    if n <= max_per_def:
        tree, paths = build_balanced_tree_and_paths(items, key_fn)
        return [], render_subtree_fn(tree), paths

    # Usa la mediana como raíz y divide hasta alcanzar el tamaño máximo por definición.
    sub_defs: List[str] = []
    all_paths: Dict[object, List[bool]] = {}
    counter = [0]

    def _build(lo: int, hi: int, cur_path: List[bool]) -> str:
        if lo >= hi:
            return ".leaf"
        if hi - lo <= max_per_def:
            sub_tree, sub_paths = build_balanced_tree_and_paths(
                items[lo:hi], key_fn, prefix=tuple(cur_path)
            )
            all_paths.update(sub_paths)
            idx = counter[0]
            counter[0] += 1
            dname = f"{def_prefix}_{idx}"
            sub_defs.append(f"private def {dname} : {type_name} :=\n  {render_subtree_fn(sub_tree)}\n")
            return dname
        mid = (lo + hi) // 2
        pivot = items[mid]
        all_paths[key_fn(pivot)] = list(cur_path)
        l_expr = _build(lo, mid, cur_path + [False])
        r_expr = _build(mid + 1, hi, cur_path + [True])
        return f"(.node {render_pivot(pivot, type_name)} {l_expr} {r_expr})"

    def render_pivot(item, tname: str) -> str:
        if tname == "ArtTree":
            return render_art_node(item)
        elif tname == "NodeTree":
            nid, rank = item
            return f"{{ idNorma := {nid}, topoRank := {rank} }}"
        raise ValueError(tname)

    root_expr = _build(0, n, [])
    return sub_defs, root_expr, all_paths


def generate_statute_module(
    st: ps.ParsedStatute,
    infoleg_paths: Dict[str, List[bool]],
    directorio: str = GEN_DIR,
) -> dict:
    """Escribe el módulo de la norma y devuelve los conteos de artículos y remisiones."""
    os.makedirs(directorio, exist_ok=True)
    sorted_arts = sorted(st.articles, key=lambda a: a.key)
    sub_defs, art_tree_expr, art_paths = split_tree_into_defs(
        sorted_arts,
        key_fn=lambda a: a.key,
        render_subtree_fn=render_art_tree,
        type_name="ArtTree",
        def_prefix="artSub",
        max_per_def=350,
    )
    art_map = {a.key: a for a in sorted_arts}

    # Calcula las listas esperadas que verificará Lean.
    int_missing = []
    int_derog = []
    int_entries = []
    for r in st.internal_refs:
        path = art_paths.get(r.target, [])
        if r.target not in art_paths:
            int_missing.append((r.site, r.target))
            # Si falta la clave, el camino vacío llega a una raíz distinta del destino.
            path = []
        else:
            dst = art_map[r.target]
            if r.site_vigente and dst.estado != "vigente":
                int_derog.append((r.site, r.target, dst.estado))
        int_entries.append(
            f"  {{ site := {lean_str(r.site)}, siteVigente := {'true' if r.site_vigente else 'false'}, "
            f"target := {lean_str(r.target)}, path := {lean_bool_list(path)} }}"
        )

    ext_missing = []
    ext_entries = []
    for r in st.external_refs:
        path = infoleg_paths.get(r.target, [])
        if r.target not in infoleg_paths:
            ext_missing.append((r.site, r.target, r.raw))
            path = []
        ext_entries.append(
            f"  {{ site := {lean_str(r.site)}, target := {lean_str(r.target)}, "
            f"raw := {lean_str(r.raw)}, path := {lean_bool_list(path)} }}"
        )

    out_path = os.path.join(directorio, f"{st.module}.lean")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("import ArLaw.Basic\n")
        f.write("import ArLaw.Index\n\n")
        titulo = st.titulo.replace("/-", "/ -").replace("-/", "- /")
        f.write(f"/-!\n# Gen.{st.module}: {titulo}\n\n")
        f.write(f"Fuente oficial: {st.fuente}\n")
        f.write(f"Identificador de InfoLEG: {st.id_norma} ({st.codigo})\n-/\n\n")
        f.write(f"namespace Gen.{st.module}\n\n")
        f.write("open ArLaw\n\n")

        for sd in sub_defs:
            f.write(sd + "\n")

        f.write(f"def artTree : ArtTree :=\n  {art_tree_expr}\n\n")
        f.write("def internalRefs : List InternalRef := [\n")
        f.write(",\n".join(int_entries))
        f.write("\n]\n\n")

        f.write("def externalRefs : List ExternalRef := [\n")
        f.write(",\n".join(ext_entries))
        f.write("\n]\n\n")

        f.write("def norma : Norma :=\n")
        f.write("  { idNorma := " + str(st.id_norma) + "\n")
        f.write("    codigo := " + lean_str(st.codigo) + "\n")
        f.write("    titulo := " + lean_str(st.titulo) + "\n")
        f.write("    fuente := " + lean_str(st.fuente) + "\n")
        f.write("    artTree := artTree\n")
        f.write("    internalRefs := internalRefs\n")
        f.write("    externalRefs := externalRefs }\n\n")

        # Unicidad de las claves de artículo.
        f.write("/-- Cada clave de artículo (contexto y rótulo) es única. -/\n")
        f.write("theorem noDuplicateArticles : norma.artTree.isStrictBST none none = true := by\n")
        f.write("  decide\n\n")

        # Remisiones internas sin destino en el camino indicado.
        miss_lit = "[" + ", ".join(f"({lean_str(s)}, {lean_str(t)})" for s, t in int_missing) + "]"
        f.write("/-- Remisiones internas cuyo camino no lleva a la clave citada. -/\n")
        f.write(f"theorem internalMissingFaults_eq : internalMissingFaults norma = {miss_lit} := by\n")
        f.write("  decide\n\n")

        if not int_missing:
            f.write("/-- Cada remisión interna llega a un artículo del árbol de la norma. -/\n")
            f.write("theorem allInternalRefsExist :\n")
            f.write("    ∀ r ∈ norma.internalRefs, ∃ a, norma.artTree.lookup r.path = some a ∧ a.key = r.target :=\n")
            f.write("  internal_all_exist internalMissingFaults_eq\n\n")

        # Remisiones a artículos derogados u observados.
        derog_lit = "[" + ", ".join(
            f"({lean_str(s)}, {lean_str(t)}, {lean_estado(e)})" for s, t, e in int_derog
        ) + "]"
        f.write("/-- Remisiones desde artículos vigentes a artículos derogados u observados. -/\n")
        f.write(f"theorem internalDerogatedFaults_eq : internalDerogatedFaults norma = {derog_lit} := by\n")
        f.write("  decide\n\n")

        # Citas externas sin coincidencia en el camino indicado.
        ext_lit = "[" + ", ".join(
            f"({lean_str(s)}, {lean_str(t)}, {lean_str(raw)})" for s, t, raw in ext_missing
        ) + "]"
        f.write("/-- Citas externas cuyo camino no lleva a la clave citada en el índice de InfoLEG. -/\n")
        f.write(f"theorem externalFaults_eq : externalFaults ArLaw.Index.infolegIndex norma = {ext_lit} := by\n")
        f.write("  decide\n\n")

        if not ext_missing:
            f.write("/-- El índice de InfoLEG contiene la clave de cada cita externa extraída. -/\n")
            f.write("theorem allExternalRefsInInfoleg :\n")
            f.write("    ∀ r ∈ norma.externalRefs, ArLaw.Index.infolegIndex.Contains r.target :=\n")
            f.write("  external_all_in_index externalFaults_eq\n\n")

        f.write(f"end Gen.{st.module}\n")

    return {
        "modulo": st.module,
        "codigo": st.codigo,
        "id_norma": st.id_norma,
        "titulo": st.titulo,
        "fuente": st.fuente,
        "articulos": len(st.articles),
        "vigente": sum(1 for a in st.articles if a.estado == "vigente"),
        "derogado": sum(1 for a in st.articles if a.estado == "derogado"),
        "observado": sum(1 for a in st.articles if a.estado == "observado"),
        "subdivisiones": sum(len(a.subs) for a in st.articles),
        "claves_de_articulo_repetidas": len(st.duplicate_keys),
        "remisiones_internas": len(st.internal_refs),
        "remisiones_sin_articulo": len(int_missing),
        "remisiones_a_articulos_sin_vigencia": len(int_derog),
        "citas_externas": len(st.external_refs),
        "citas_externas_sin_clave": len(ext_missing),
        "_missing_rows": [
            {"modulo": st.module, "codigo": st.codigo, "tipo": "articulo_ausente", "origen": s, "destino": t, "estado_del_destino": "ausente"}
            for s, t in int_missing
        ] + [
            {"modulo": st.module, "codigo": st.codigo, "tipo": "remision_a_articulo_sin_vigencia", "origen": s, "destino": t, "estado_del_destino": e}
            for s, t, e in int_derog
        ],
        "_ext_rows": [
            {"modulo": st.module, "codigo": st.codigo, "origen": s, "destino": t, "cita_textual": raw}
            for s, t, raw in ext_missing
        ],
    }


def analyze_and_generate_infoleg_graph(core_ids: Set[int]) -> dict:
    """Analiza el grafo completo. Emite los certificados del subgrafo de las seis normas y las inversiones cronológicas detectadas en el catálogo."""
    base_csv = os.path.join(ps.INFOLEG_DIR, "base-infoleg-normativa-nacional.csv")
    modificadas_csv = os.path.join(ps.INFOLEG_DIR, "base-complementaria-infoleg-normas-modificadas.csv")
    modificatorias_csv = os.path.join(ps.INFOLEG_DIR, "base-complementaria-infoleg-normas-modificatorias.csv")

    normas: Dict[int, dict] = {}
    ids_con_texto = set()
    filas_con_texto = 0
    raw_base_rows = 0
    dup_id_counts: Counter = Counter()
    with open(base_csv, encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            raw_base_rows += 1
            nid = int(r["id_norma"])
            if r["texto_actualizado"].strip():
                filas_con_texto += 1
                ids_con_texto.add(nid)
            dup_id_counts[nid] += 1
            if nid not in normas:
                normas[nid] = r

    duplicate_id_norma_count = sum(1 for c in dup_id_counts.values() if c > 1)

    edges_modificadas: Set[Tuple[int, int]] = set()
    modificadas_raw_rows = 0
    with open(modificadas_csv, encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            modificadas_raw_rows += 1
            a = int(r["id_norma_modificada"])
            b = int(r["id_norma_modificatoria"])
            edges_modificadas.add((b, a))  # La norma b modifica la norma a.

    edges_modificatorias: Set[Tuple[int, int]] = set()
    modificatorias_raw_rows = 0
    with open(modificatorias_csv, encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            modificatorias_raw_rows += 1
            b = int(r["id_norma_modificatoria"])
            a = int(r["id_norma_modificada"])
            edges_modificatorias.add((b, a))

    assert edges_modificadas == edges_modificatorias, "Las tablas de modificaciones difieren después de eliminar las repeticiones."

    dangling_endpoints = sum(1 for u, v in edges_modificadas if u not in normas or v not in normas)
    self_loops = sum(1 for u, v in edges_modificadas if u == v)

    # Aplica el algoritmo de Kahn a todos los nodos con aristas.
    adj_out: Dict[int, List[int]] = defaultdict(list)
    adj_in: Dict[int, List[int]] = defaultdict(list)
    indeg: Dict[int, int] = defaultdict(int)
    graph_nodes: Set[int] = set()
    for u, v in edges_modificadas:
        adj_out[u].append(v)
        adj_in[v].append(u)
        indeg[v] += 1
        graph_nodes.add(u)
        graph_nodes.add(v)

    q = deque(n for n in graph_nodes if indeg[n] == 0)
    visited = 0
    while q:
        x = q.popleft()
        visited += 1
        for y in adj_out[x]:
            indeg[y] -= 1
            if indeg[y] == 0:
                q.append(y)
    global_acyclic = (visited == len(graph_nodes))

    # Inversiones cronológicas según las fechas de sanción.
    global_inversions = []
    for u, v in sorted(edges_modificadas):
        du = normas[u]["fecha_sancion"].strip()
        dv = normas[v]["fecha_sancion"].strip()
        if len(du) == 10 and len(dv) == 10 and du < dv:
            global_inversions.append({
                "modificatoria_id": u,
                "modificatoria_norma": f"{normas[u]['tipo_norma']} {normas[u]['numero_norma']}",
                "modificatoria_fecha_sancion": du,
                "modificatoria_titulo": normas[u]["titulo_resumido"],
                "modificada_id": v,
                "modificada_norma": f"{normas[v]['tipo_norma']} {normas[v]['numero_norma']}",
                "modificada_fecha_sancion": dv,
                "modificada_titulo": normas[v]["titulo_resumido"],
            })

    # Incluye las seis normas y sus vecinas directas en ambos sentidos.
    hop1_nodes: Set[int] = set(core_ids)
    for c in core_ids:
        for m in adj_in[c]:
            hop1_nodes.add(m)
        for t in adj_out[c]:
            hop1_nodes.add(t)

    induced_edges = sorted((u, v) for u in hop1_nodes for v in adj_out[u] if v in hop1_nodes)

    # El rango de la modificatoria debe superar el de la modificada.
    sub_out: Dict[int, List[int]] = defaultdict(list)
    sub_indeg: Dict[int, int] = {n: 0 for n in hop1_nodes}
    for u, v in induced_edges:
        sub_out[u].append(v)
        sub_indeg[v] += 1

    sq = deque(sorted(n for n, d in sub_indeg.items() if d == 0))
    order: List[int] = []
    while sq:
        x = sq.popleft()
        order.append(x)
        for y in sub_out[x]:
            sub_indeg[y] -= 1
            if sub_indeg[y] == 0:
                sq.append(y)
    assert len(order) == len(hop1_nodes), "El subgrafo de las seis normas contiene un ciclo."

    # Asigna los rangos en orden topológico decreciente.
    n_sub = len(order)
    rank_of = {nid: (n_sub - i) for i, nid in enumerate(order)}
    for u, v in induced_edges:
        assert rank_of[v] < rank_of[u]

    sorted_ranked_nodes = sorted((nid, rank_of[nid]) for nid in hop1_nodes)
    node_sub_defs, node_tree_expr, node_paths = split_tree_into_defs(
        sorted_ranked_nodes,
        key_fn=lambda pair: pair[0],
        render_subtree_fn=render_ranked_node_tree,
        type_name="NodeTree",
        def_prefix="nodeSub",
        max_per_def=250,
    )

    out_path = os.path.join(GEN_DIR, "InfolegGraph.lean")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("import ArLaw.Graph\n\n")
        f.write("/-!\n# Grafo de modificaciones de InfoLEG\n\n")
        f.write(f"El subgrafo inducido por las seis normas y sus vecinas directas reúne\n")
        f.write(f"   {len(hop1_nodes)} normas y {len(induced_edges)} relaciones dirigidas.\n")
        f.write("El núcleo de Lean verifica que el subgrafo es acíclico\n")
        f.write("y que sus fechas comparables respetan el orden de sanción.\n")
        f.write(f"También comprueba las fechas de los {len(global_inversions)} pares que Python detectó\n")
        f.write(f"al recorrer las {len(edges_modificadas)} relaciones distintas del catálogo.\n-/\n\n")
        f.write("namespace Gen.InfolegGraph\n\n")
        f.write("open ArLaw.Graph\n\n")

        for sd in node_sub_defs:
            f.write(sd + "\n")

        f.write(f"def coreNodes : NodeTree :=\n  {node_tree_expr}\n\n")

        f.write("def coreRankedEdges : List RankedEdge := [\n")
        f.write(",\n".join(
            f"  {{ src := {u}, dst := {v}, srcPath := {lean_bool_list(node_paths[u])}, dstPath := {lean_bool_list(node_paths[v])} }}"
            for u, v in induced_edges
        ))
        f.write("\n]\n\n")

        f.write("def coreDatedEdges : List ModEdge := [\n")
        f.write(",\n".join(
            f"  {{ modificatoria := {u}, modificada := {v}, "
            f"fechaModificatoria := {lean_str(normas[u]['fecha_sancion'].strip())}, "
            f"fechaModificada := {lean_str(normas[v]['fecha_sancion'].strip())} }}"
            for u, v in induced_edges
        ))
        f.write("\n]\n\n")

        f.write("def globalChronologicalInversions : List ModEdge := [\n")
        f.write(",\n".join(
            f"  {{ modificatoria := {inv['modificatoria_id']}, modificada := {inv['modificada_id']}, "
            f"fechaModificatoria := {lean_str(inv['modificatoria_fecha_sancion'])}, "
            f"fechaModificada := {lean_str(inv['modificada_fecha_sancion'])} }}"
            for inv in global_inversions
        ))
        f.write("\n]\n\n")

        f.write("/-- El árbol de nodos está estrictamente ordenado por identificador de InfoLEG. -/\n")
        f.write("theorem coreNodes_strictBST : coreNodes.isStrictBST none none = true := by\n")
        f.write("  decide\n\n")

        f.write("set_option maxRecDepth 4096 in\n")
        f.write("/-- Cada arista va de un rango topológico mayor a uno menor. -/\n")
        f.write("theorem coreEdges_rankValid : treeRankViolations coreNodes coreRankedEdges = [] := by\n")
        f.write("  decide\n\n")

        f.write("/-- Ningún camino dirigido del subgrafo de las seis normas\n")
        f.write("    vuelve a su punto de partida. -/\n")
        f.write("theorem coreGraph_acyclic : ∀ u, ¬ Reachable (rawEdges coreRankedEdges) u u :=\n")
        f.write("  acyclic_of_tree_certificate coreNodes coreRankedEdges coreNodes_strictBST coreEdges_rankValid\n\n")

        f.write("set_option maxRecDepth 4096 in\n")
        f.write("/-- Las fechas comparables del subgrafo respetan el orden de sanción. -/\n")
        f.write("theorem coreGraph_chronologicallyConsistent : chronologicalAnomalies coreDatedEdges = [] := by\n")
        f.write("  decide\n\n")

        f.write("/-- En cada par seleccionado del catálogo, la fecha de sanción de la modificatoria\n")
        f.write("    es anterior a la fecha de la modificada. -/\n")
        f.write("theorem globalInversions_verified :\n")
        f.write("    chronologicalAnomalies globalChronologicalInversions = globalChronologicalInversions := by\n")
        f.write("  decide\n\n")

        f.write("end Gen.InfolegGraph\n")

    pares_invertidos = {(r["modificatoria_id"], r["modificada_id"]) for r in global_inversions}
    return {
        "filas_del_catalogo": raw_base_rows,
        "identificadores_distintos": len(normas),
        "identificadores_repetidos": duplicate_id_norma_count,
        "filas_con_texto_actualizado": filas_con_texto,
        "normas_con_texto_actualizado": len(ids_con_texto),
        "normas_con_texto_actualizado_fuera_del_relevamiento": len(ids_con_texto - core_ids),
        "tipos_de_norma_con_identificador_repetido": dict(Counter(
            normas[nid]["tipo_norma"] for nid, n in dup_id_counts.items() if n > 1
        )),
        "filas_excedentes": raw_base_rows - len(normas),
        "filas_de_modificadas": modificadas_raw_rows,
        "aristas_repetidas_en_modificadas": modificadas_raw_rows - len(edges_modificadas),
        "filas_de_modificatorias": modificatorias_raw_rows,
        "aristas_repetidas_en_modificatorias": modificatorias_raw_rows - len(edges_modificatorias),
        "aristas_dirigidas_distintas": len(edges_modificadas),
        "tablas_coinciden_al_quitar_repeticiones": True,
        "aristas_con_extremo_ausente": dangling_endpoints,
        "bucles": self_loops,
        "grafo_completo_aciclico_segun_kahn": global_acyclic,
        "cantidad_de_inversiones_cronologicas": len(global_inversions),
        "inversiones_cronologicas": global_inversions,
        "subgrafo_de_las_seis_normas": {
            "nodos": len(hop1_nodes),
            "aristas": len(induced_edges),
            "inversiones_cronologicas": sum(
                (u, v) in pares_invertidos for u, v in induced_edges
            ),
        },
    }


def main():
    os.makedirs(RESULTS_DIR, exist_ok=True)
    os.makedirs(GEN_DIR, exist_ok=True)

    print("Leyendo el catálogo oficial de InfoLEG…")
    infoleg_keys, _ = ps.load_infoleg_index()
    sorted_keys = sorted(infoleg_keys)
    print(f"   -> {len(sorted_keys)} claves de leyes, decretos y decretos-leyes")

    print("Generando las 64 partes del índice en ArLaw/Index/…")
    infoleg_paths = generate_infoleg_index_shards(sorted_keys, num_shards=64)

    print("Leyendo los textos oficiales de las seis normas…")
    statutes = ps.parse_all_core_statutes(infoleg_keys)

    print("Generando un módulo de Lean 4 por norma…")
    statute_summaries = []
    internal_fault_rows = []
    external_fault_rows = []
    for st in statutes:
        s = generate_statute_module(st, infoleg_paths)
        internal_fault_rows.extend(s.pop("_missing_rows"))
        external_fault_rows.extend(s.pop("_ext_rows"))
        statute_summaries.append(s)
        print(
            f"   -> Gen/{st.module}.lean: {s['articulos']} artículos ({s['derogado']} derogados), "
            f"{s['remisiones_internas']} remisiones internas ({s['remisiones_sin_articulo']} sin artículo, {s['remisiones_a_articulos_sin_vigencia']} a artículos sin vigencia), "
            f"citas externas: {s['citas_externas']} ({s['citas_externas_sin_clave']} sin clave)"
        )

    print("Analizando el grafo completo y generando Gen/InfolegGraph.lean…")
    core_ids = {s["id_norma"] for s in statute_summaries}
    graph_audit = analyze_and_generate_infoleg_graph(core_ids)
    print(
        f"   -> Gen/InfolegGraph.lean: {graph_audit['subgrafo_de_las_seis_normas']['nodos']} nodos, "
        f"{graph_audit['subgrafo_de_las_seis_normas']['aristas']} aristas en el subgrafo, "
        f"{graph_audit['cantidad_de_inversiones_cronologicas']} inversiones cronológicas en el catálogo"
    )

    # Módulos de entrada de ambas bibliotecas.
    with open(os.path.join(ROOT, "ArLaw.lean"), "w", encoding="utf-8") as f:
        f.write("import ArLaw.Basic\n")
        f.write("import ArLaw.Graph\n")
        f.write("import ArLaw.Index\n")

    with open(os.path.join(ROOT, "Gen.lean"), "w", encoding="utf-8") as f:
        for s in statute_summaries:
            f.write(f"import Gen.{s['modulo']}\n")
        f.write("import Gen.InfolegGraph\n")

    # Informes en JSON y CSV.
    totals = {
        "normas": len(statute_summaries),
        "articulos": sum(s["articulos"] for s in statute_summaries),
        "articulos_vigentes": sum(s["vigente"] for s in statute_summaries),
        "articulos_derogados": sum(s["derogado"] for s in statute_summaries),
        "articulos_observados": sum(s["observado"] for s in statute_summaries),
        "subdivisiones": sum(s["subdivisiones"] for s in statute_summaries),
        "claves_de_articulo_repetidas": sum(s["claves_de_articulo_repetidas"] for s in statute_summaries),
        "remisiones_internas": sum(s["remisiones_internas"] for s in statute_summaries),
        "remisiones_sin_articulo": sum(s["remisiones_sin_articulo"] for s in statute_summaries),
        "remisiones_a_articulos_sin_vigencia": sum(s["remisiones_a_articulos_sin_vigencia"] for s in statute_summaries),
        "citas_externas": sum(s["citas_externas"] for s in statute_summaries),
        "citas_externas_sin_clave": sum(s["citas_externas_sin_clave"] for s in statute_summaries),
        "claves_del_indice_en_lean": len(sorted_keys),
    }

    with open(os.path.join(RESULTS_DIR, "conteos.json"), "w", encoding="utf-8") as f:
        json.dump({"totales": totals, "normas": statute_summaries, "grafo_infoleg": graph_audit}, f, indent=2, ensure_ascii=False)

    with open(os.path.join(RESULTS_DIR, "remisiones_internas.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, lineterminator="\n", fieldnames=["modulo", "codigo", "tipo", "origen", "destino", "estado_del_destino"])
        w.writeheader()
        w.writerows(internal_fault_rows)

    with open(os.path.join(RESULTS_DIR, "citas_externas.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, lineterminator="\n", fieldnames=["modulo", "codigo", "origen", "destino", "cita_textual"])
        w.writeheader()
        w.writerows(external_fault_rows)

    with open(os.path.join(RESULTS_DIR, "grafo_infoleg.json"), "w", encoding="utf-8") as f:
        json.dump(graph_audit, f, indent=2, ensure_ascii=False)

    print("Módulos e informes generados. Ejecutá «lake build» para verificar los certificados.")


if __name__ == "__main__":
    main()
