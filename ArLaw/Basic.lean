/-!
# Derecho argentino en Lean 4

Modelo estructural de normas nacionales y de sus remisiones. Cada recorrido por un árbol
balanceado permite comprobar el destino de una cita en tiempo logarítmico.
-/

namespace ArLaw

/-- Árbol binario de claves canónicas del índice de normas. -/
inductive IndexTree where
  | leaf : IndexTree
  | node : String → IndexTree → IndexTree → IndexTree
  deriving DecidableEq, Repr

/-- Recorre el árbol según un camino de bits. Cada bit indica izquierda (`false`) o derecha (`true`). -/
def IndexTree.lookup : IndexTree → List Bool → Option String
  | .leaf, _ => none
  | .node k _ _, [] => some k
  | .node _ l _, false :: rest => l.lookup rest
  | .node _ _ r, true :: rest => r.lookup rest

/-- Una clave pertenece al árbol si algún camino llega hasta ella. -/
def IndexTree.Contains (t : IndexTree) (k : String) : Prop :=
  ∃ path : List Bool, t.lookup path = some k

/-- El camino que devuelve una clave da testimonio de su pertenencia al índice. -/
theorem IndexTree.contains_of_lookup {t : IndexTree} {path : List Bool} {k : String}
    (h : t.lookup path = some k) : t.Contains k :=
  ⟨path, h⟩

/-- Estado del artículo según la clasificación del texto actualizado de InfoLEG. -/
inductive Estado where
  | vigente
  | derogado
  | observado
  deriving DecidableEq, Repr

/-- Subdivisión de un artículo, por ejemplo `inc:a)` o `ap:(i)`. -/
abbrev Sub := String

/-- Artículo o disposición transitoria. El contexto distingue numeraciones que vuelven a empezar,
    como las de la ley aprobatoria, la Constitución y sus disposiciones transitorias. -/
structure Articulo where
  ctx : String
  label : String
  estado : Estado
  subs : List Sub
  deriving DecidableEq, Repr

/-- Combina el contexto con el rótulo para identificar el artículo dentro de la norma. -/
def Articulo.key (a : Articulo) : String :=
  a.ctx ++ ":" ++ a.label

/-- Árbol balanceado de artículos que permite verificar una remisión interna en tiempo logarítmico. -/
inductive ArtTree where
  | leaf : ArtTree
  | node : Articulo → ArtTree → ArtTree → ArtTree
  deriving DecidableEq, Repr

/-- Busca el artículo al que conduce un camino de bits. -/
def ArtTree.lookup : ArtTree → List Bool → Option Articulo
  | .leaf, _ => none
  | .node a _ _, [] => some a
  | .node _ l _, false :: rest => l.lookup rest
  | .node _ _ r, true :: rest => r.lookup rest

/-- Cantidad de artículos del árbol. -/
def ArtTree.size : ArtTree → Nat
  | .leaf => 0
  | .node _ l r => 1 + l.size + r.size

/-- Cantidad de artículos del árbol clasificados con el estado indicado. -/
def ArtTree.countEstado (e : Estado) : ArtTree → Nat
  | .leaf => 0
  | .node a l r => (if a.estado == e then 1 else 0) + l.countEstado e + r.countEstado e

/-- Cantidad de subdivisiones de todos los artículos del árbol. -/
def ArtTree.subCount : ArtTree → Nat
  | .leaf => 0
  | .node a l r => a.subs.length + l.subCount + r.subCount

/-- Comprueba que las claves del subárbol respeten límites estrictos. En la raíz,
    el orden estricto garantiza que cada clave aparezca una sola vez. -/
def ArtTree.isStrictBST (t : ArtTree) (lo hi : Option String) : Bool :=
  match t with
  | .leaf => true
  | .node a l r =>
    let k := a.key
    let okLo := match lo with | none => true | some x => x < k
    let okHi := match hi with | none => true | some y => k < y
    okLo && okHi && l.isStrictBST lo (some k) && r.isStrictBST (some k) hi

/-- Remisión dentro de una norma. Incluye la clave y la vigencia del artículo de origen,
    la clave de destino y el camino propuesto para encontrarla. -/
structure InternalRef where
  site : String
  siteVigente : Bool
  target : String
  path : List Bool
  deriving DecidableEq, Repr

/-- Cita de otra norma. Conserva la clave del artículo de origen, la cita textual, la clave
    canónica de destino (p. ej., `decreto:70/2023`) y el camino propuesto en el índice. -/
structure ExternalRef where
  site : String
  target : String
  raw : String
  path : List Bool
  deriving DecidableEq, Repr

/-- Norma nacional con su fuente, sus artículos y las referencias extraídas. -/
structure Norma where
  idNorma : Nat
  codigo : String
  titulo : String
  fuente : String
  artTree : ArtTree
  internalRefs : List InternalRef
  externalRefs : List ExternalRef
  deriving DecidableEq, Repr

/-- Remisiones internas cuyo camino propuesto no lleva al artículo citado. -/
def internalMissingFaults (n : Norma) : List (String × String) :=
  n.internalRefs.filterMap fun r =>
    match n.artTree.lookup r.path with
    | some a => if a.key == r.target then none else some (r.site, r.target)
    | none => some (r.site, r.target)

/-- Remisiones de artículos clasificados como vigentes a destinos clasificados como derogados u observados. -/
def internalDerogatedFaults (n : Norma) : List (String × String × Estado) :=
  n.internalRefs.filterMap fun r =>
    if !r.siteVigente then none
    else
      match n.artTree.lookup r.path with
      | some a =>
        if a.key == r.target && a.estado != .vigente then
          some (r.site, r.target, a.estado)
        else
          none
      | none => none

/-- Citas externas cuyo camino propuesto no lleva a la clave citada en el índice. -/
def externalFaults (idx : IndexTree) (n : Norma) : List (String × String × String) :=
  n.externalRefs.filterMap fun r =>
    if idx.lookup r.path == some r.target then none
    else some (r.site, r.target, r.raw)

theorem filterMap_nil_of_mem {α β : Type} (f : α → Option β) :
    ∀ (l : List α), l.filterMap f = [] → ∀ x ∈ l, f x = none
  | [], _, _, hx => by cases hx
  | a :: xs, h, x, hx => by
    simp only [List.filterMap] at h
    cases hfa : f a with
    | none =>
      rw [hfa] at h
      cases hx with
      | head => exact hfa
      | tail _ hmem => exact filterMap_nil_of_mem f xs h x hmem
    | some b =>
      rw [hfa] at h
      cases h

/-- Si el verificador de citas externas devuelve la lista vacía, cada destino pertenece al índice. -/
theorem external_all_in_index {idx : IndexTree} {n : Norma}
    (h : externalFaults idx n = []) :
    ∀ r ∈ n.externalRefs, idx.Contains r.target := by
  intro r hr
  have hnone := filterMap_nil_of_mem
    (fun r : ExternalRef =>
      if idx.lookup r.path == some r.target then none else some (r.site, r.target, r.raw))
    n.externalRefs h r hr
  dsimp only at hnone
  split at hnone
  · rename_i heq
    exact ⟨r.path, beq_iff_eq.mp heq⟩
  · cases hnone

/-- Si el verificador de remisiones internas devuelve la lista vacía, existe un artículo con cada clave citada. -/
theorem internal_all_exist {n : Norma}
    (h : internalMissingFaults n = []) :
    ∀ r ∈ n.internalRefs, ∃ a, n.artTree.lookup r.path = some a ∧ a.key = r.target := by
  intro r hr
  have hnone := filterMap_nil_of_mem
    (fun r : InternalRef =>
      match n.artTree.lookup r.path with
      | some a => if a.key == r.target then none else some (r.site, r.target)
      | none => some (r.site, r.target))
    n.internalRefs h r hr
  dsimp only at hnone
  cases hl : n.artTree.lookup r.path with
  | none => simp [hl] at hnone
  | some a =>
    simp only [hl] at hnone
    split at hnone
    · rename_i heq
      exact ⟨a, rfl, beq_iff_eq.mp heq⟩
    · cases hnone

end ArLaw
