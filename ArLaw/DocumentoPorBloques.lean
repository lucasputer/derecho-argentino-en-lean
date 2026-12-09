import ArLaw.Documento

/-! Comprobación de los mismos rótulos y posiciones en documentos extensos. -/
namespace ArLaw.Documento.PorBloques

/-- Dos intervalos contiguos y cubiertos forman un intervalo cubierto. -/
theorem cubrenAlUnir {medio inicio fin : Nat} {xs ys : List Tramo}
    (h₁ : cubren medio inicio xs = true) (h₂ : cubren fin medio ys = true) :
    cubren fin inicio (xs ++ ys) = true := by
  induction xs generalizing inicio with
  | nil =>
    simp [cubren] at h₁
    subst inicio
    simpa using h₂
  | cons t ts ih =>
    simp only [List.cons_append, cubren, Bool.and_eq_true] at h₁ ⊢
    exact ⟨h₁.1, ih h₁.2⟩

def ancho : Nat := 32

/-- Los bloques completos contienen 32 tramos. El último puede ser más corto. -/
def dimensiones : List (List Tramo) → Bool
  | [] => false
  | [b] => !b.isEmpty && b.length ≤ ancho
  | b :: bs => b.length == ancho && dimensiones bs

/-- Consulta un tramo según su posición global en el texto publicado. -/
def buscar (tabla : Array (Array Tramo)) (i : Nat) : Option Tramo := do
  let bloque ← tabla[i / ancho]?
  bloque[i % ancho]?

def apariciones (tabla : Array (Array Tramo)) (r : String) : Nat → List (Nat × Nat) → Bool
  | _, [] => true
  | minimo, (i, p) :: xs =>
    minimo ≤ i && (match buscar tabla i with
      | some t => t.clase == "artículo" && t.rotulo == r && t.inicio == p
      | none => false) && apariciones tabla r (i+1) xs

def gruposValidos (tabla : Array (Array Tramo)) : Option String → List Grupo → Bool
  | _, [] => true
  | prev, g :: gs =>
    (match prev with | none => true | some s => s < g.rotulo) &&
    apariciones tabla g.rotulo 0 g.apariciones && gruposValidos tabla (some g.rotulo) gs

def cantidadDeApariciones (gs : List Grupo) := gs.foldl (fun n g => n + g.apariciones.length) 0

end ArLaw.Documento.PorBloques
