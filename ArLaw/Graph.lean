import ArLaw.Basic

/-!
# Grafo de modificaciones de InfoLEG

Cada arista va de la norma modificatoria a la modificada. Un rango topológico que disminuye
a lo largo de todas las aristas certifica la ausencia de ciclos. La comprobación cronológica
compara las fechas de sanción de ambos extremos.
-/

namespace ArLaw.Graph

/-- Relación de modificación entre dos normas, con sus fechas de sanción. -/
structure ModEdge where
  modificatoria : Nat
  modificada : Nat
  fechaModificatoria : String
  fechaModificada : String
  deriving DecidableEq, Repr

/-- Camino dirigido de al menos una arista entre dos normas. -/
inductive Reachable (edges : List (Nat × Nat)) : Nat → Nat → Prop where
  | step : (u, v) ∈ edges → Reachable edges u v
  | trans : (u, w) ∈ edges → Reachable edges w v → Reachable edges u v

/-- El rango disminuye a lo largo de todo camino si disminuye en cada arista. -/
theorem reachable_rank_lt (edges : List (Nat × Nat)) (rank : Nat → Nat)
    (h : ∀ e ∈ edges, rank e.2 < rank e.1)
    {u v : Nat} (hr : Reachable edges u v) : rank v < rank u := by
  induction hr with
  | step hmem => exact h _ hmem
  | trans hmem _ ih => exact Nat.lt_trans ih (h _ hmem)

/-- Un rango estrictamente decreciente excluye los ciclos dirigidos. -/
theorem acyclic_of_rank (edges : List (Nat × Nat)) (rank : Nat → Nat)
    (h : ∀ e ∈ edges, rank e.2 < rank e.1) :
    ∀ u, ¬ Reachable edges u u := by
  intro u hcyc
  exact Nat.lt_irrefl (rank u) (reachable_rank_lt edges rank h hcyc)

/-- Identificador de la norma y rango topológico asignado. -/
structure RankedNode where
  idNorma : Nat
  topoRank : Nat
  deriving DecidableEq, Repr

/-- Árbol de búsqueda de nodos ordenados por identificador de norma. -/
inductive NodeTree where
  | leaf : NodeTree
  | node : RankedNode → NodeTree → NodeTree → NodeTree
  deriving DecidableEq, Repr

/-- Recorre el camino indicado para localizar un nodo. -/
def NodeTree.lookupPath : NodeTree → List Bool → Option RankedNode
  | .leaf, _ => none
  | .node n _ _, [] => some n
  | .node _ l _, false :: rest => l.lookupPath rest
  | .node _ _ r, true :: rest => r.lookupPath rest

/-- Busca un nodo por identificador mediante el orden del árbol. -/
def NodeTree.findId : NodeTree → Nat → Option RankedNode
  | .leaf, _ => none
  | .node n l r, k =>
    if k < n.idNorma then l.findId k
    else if n.idNorma < k then r.findId k
    else some n

/-- Obtiene el rango de una norma. Asigna cero a los identificadores ausentes. -/
def NodeTree.rankOf (t : NodeTree) (id : Nat) : Nat :=
  match t.findId id with
  | some n => n.topoRank
  | none => 0

/-- Comprueba en tiempo lineal el orden estricto por identificador. -/
def NodeTree.isStrictBST (t : NodeTree) (lo hi : Option Nat) : Bool :=
  match t with
  | .leaf => true
  | .node n l r =>
    let okLo := match lo with | none => true | some x => decide (x < n.idNorma)
    let okHi := match hi with | none => true | some y => decide (n.idNorma < y)
    okLo && okHi && l.isStrictBST lo (some n.idNorma) && r.isStrictBST (some n.idNorma) hi

private theorem isStrictBST_bounds :
    ∀ (t : NodeTree) (lo hi : Option Nat) (p : List Bool) (x : RankedNode),
      t.isStrictBST lo hi = true →
      t.lookupPath p = some x →
      (∀ a, lo = some a → a < x.idNorma) ∧ (∀ b, hi = some b → x.idNorma < b)
  | .leaf, _, _, _, _, _, hp => by cases hp
  | .node n l r, lo, hi, [], x, hbst, hp => by
    simp only [NodeTree.lookupPath, Option.some.injEq] at hp
    subst hp
    simp only [NodeTree.isStrictBST, Bool.and_eq_true] at hbst
    constructor
    · intro a ha; subst ha
      simp only [decide_eq_true_eq] at hbst
      exact hbst.1.1.1
    · intro b hb; subst hb
      simp only [decide_eq_true_eq] at hbst
      exact hbst.1.1.2
  | .node n l r, lo, hi, false :: rest, x, hbst, hp => by
    simp only [NodeTree.lookupPath] at hp
    simp only [NodeTree.isStrictBST, Bool.and_eq_true] at hbst
    have hrec := isStrictBST_bounds l lo (some n.idNorma) rest x hbst.1.2 hp
    constructor
    · exact hrec.1
    · intro b hb; subst hb
      have hnb : n.idNorma < b := by
        simp only [decide_eq_true_eq] at hbst
        exact hbst.1.1.2
      exact Nat.lt_trans (hrec.2 n.idNorma rfl) hnb
  | .node n l r, lo, hi, true :: rest, x, hbst, hp => by
    simp only [NodeTree.lookupPath] at hp
    simp only [NodeTree.isStrictBST, Bool.and_eq_true] at hbst
    have hrec := isStrictBST_bounds r (some n.idNorma) hi rest x hbst.2 hp
    constructor
    · intro a ha; subst ha
      have han : a < n.idNorma := by
        simp only [decide_eq_true_eq] at hbst
        exact hbst.1.1.1
      exact Nat.lt_trans han (hrec.1 n.idNorma rfl)
    · exact hrec.2

/-- En un árbol estrictamente ordenado, la búsqueda por identificador recupera el mismo
    nodo que el recorrido por un camino válido. -/
theorem NodeTree.findId_of_lookupPath :
    ∀ (t : NodeTree) (lo hi : Option Nat) (p : List Bool) (x : RankedNode),
      t.isStrictBST lo hi = true →
      t.lookupPath p = some x →
      t.findId x.idNorma = some x
  | .leaf, _, _, _, _, _, hp => by cases hp
  | .node n l r, lo, hi, [], x, _, hp => by
    simp only [NodeTree.lookupPath, Option.some.injEq] at hp
    subst hp
    simp [NodeTree.findId]
  | .node n l r, lo, hi, false :: rest, x, hbst, hp => by
    simp only [NodeTree.lookupPath] at hp
    simp only [NodeTree.isStrictBST, Bool.and_eq_true] at hbst
    have hlt : x.idNorma < n.idNorma :=
      (isStrictBST_bounds l lo (some n.idNorma) rest x hbst.1.2 hp).2 n.idNorma rfl
    simp only [NodeTree.findId, if_pos hlt]
    exact findId_of_lookupPath l lo (some n.idNorma) rest x hbst.1.2 hp
  | .node n l r, lo, hi, true :: rest, x, hbst, hp => by
    simp only [NodeTree.lookupPath] at hp
    simp only [NodeTree.isStrictBST, Bool.and_eq_true] at hbst
    have hgt : n.idNorma < x.idNorma :=
      (isStrictBST_bounds r (some n.idNorma) hi rest x hbst.2 hp).1 n.idNorma rfl
    have hnotlt : ¬ x.idNorma < n.idNorma := Nat.not_lt_of_gt hgt
    simp only [NodeTree.findId, if_neg hnotlt, if_pos hgt]
    exact findId_of_lookupPath r (some n.idNorma) hi rest x hbst.2 hp

/-- Arista con los caminos que identifican sus dos extremos en el árbol. -/
structure RankedEdge where
  src : Nat
  dst : Nat
  srcPath : List Bool
  dstPath : List Bool
  deriving DecidableEq, Repr

/-- Devuelve las aristas cuyos extremos o rangos incumplen el certificado. -/
def treeRankViolations (tree : NodeTree) (edges : List RankedEdge) : List (Nat × Nat) :=
  edges.filterMap fun e =>
    match tree.lookupPath e.srcPath, tree.lookupPath e.dstPath with
    | some sn, some dn =>
      if sn.idNorma == e.src && dn.idNorma == e.dst && dn.topoRank < sn.topoRank then
        none
      else
        some (e.src, e.dst)
    | _, _ => some (e.src, e.dst)

/-- Proyecta cada arista sobre el par de identificadores de origen y destino. -/
def rawEdges (edges : List RankedEdge) : List (Nat × Nat) :=
  edges.map fun e => (e.src, e.dst)

/-- Si el árbol está estrictamente ordenado y cada arista satisface el certificado de rangos,
    ningún camino dirigido de longitud positiva vuelve al nodo de partida. -/
theorem acyclic_of_tree_certificate
    (tree : NodeTree) (edges : List RankedEdge)
    (hbst : tree.isStrictBST none none = true)
    (hzero : treeRankViolations tree edges = []) :
    ∀ u, ¬ Reachable (rawEdges edges) u u := by
  apply acyclic_of_rank (rawEdges edges) tree.rankOf
  intro p hp
  unfold rawEdges at hp
  rw [List.mem_map] at hp
  obtain ⟨e, he, rfl⟩ := hp
  have hstep := ArLaw.filterMap_nil_of_mem
    (fun e : RankedEdge =>
      match tree.lookupPath e.srcPath, tree.lookupPath e.dstPath with
      | some sn, some dn =>
        if sn.idNorma == e.src && dn.idNorma == e.dst && dn.topoRank < sn.topoRank then
          none
        else
          some (e.src, e.dst)
      | _, _ => some (e.src, e.dst))
    edges hzero e he
  dsimp only at hstep
  cases hs : tree.lookupPath e.srcPath with
  | none => simp [hs] at hstep
  | some sn =>
    cases hd : tree.lookupPath e.dstPath with
    | none => simp [hs, hd] at hstep
    | some dn =>
      simp only [hs, hd] at hstep
      split at hstep
      · rename_i hcond
        simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hcond
        obtain ⟨⟨hsid, hdid⟩, hlt⟩ := hcond
        have hfs := NodeTree.findId_of_lookupPath tree none none e.srcPath sn hbst hs
        have hfd := NodeTree.findId_of_lookupPath tree none none e.dstPath dn hbst hd
        unfold NodeTree.rankOf
        rw [← hsid, ← hdid, hfs, hfd]
        exact hlt
      · cases hstep

/-- Selecciona las aristas cuya fecha modificatoria precede a la modificada. Compara cadenas
    de diez caracteres en el orden lexicográfico del formato ISO (AAAA-MM-DD). -/
def chronologicalAnomalies (edges : List ModEdge) : List ModEdge :=
  edges.filter fun e =>
    e.fechaModificatoria.length == 10 &&
    e.fechaModificada.length == 10 &&
    e.fechaModificatoria < e.fechaModificada

end ArLaw.Graph
