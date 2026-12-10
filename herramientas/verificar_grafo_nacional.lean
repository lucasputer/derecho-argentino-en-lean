import Std
import ArLaw.Graph
import Lean.Data.Json

/-! Lee los tres CSV de la edición para comprobar en Lean el grafo nacional completo. -/
namespace GrafoNacional

abbrev Fechas := Std.HashMap Nat String
abbrev Arista := Nat × Nat
abbrev Aristas := Std.HashSet Arista

structure Registro where
  campos : Array String := #[]
  actual : String := ""
  entreComillas : Bool := false
  trasComilla : Bool := false
  deriving Inhabited

def cerrarCampo (limite : Nat) (r : Registro) : Registro :=
  { campos := if r.campos.size < limite then r.campos.push r.actual else r.campos }

def leerCaracter (limite : Nat) (r : Registro) (c : Char) : Registro :=
  if c == '"' then
    { r with entreComillas := !r.entreComillas, trasComilla := r.entreComillas,
             actual := if r.trasComilla && r.campos.size < limite then r.actual.push '"' else r.actual }
  else if c == ',' && !r.entreComillas then cerrarCampo limite r
  else
    { r with trasComilla := false,
             actual := if r.campos.size < limite then r.actual.push c else r.actual }

/-- La acción termina de procesar cada línea antes de pedir la siguiente. -/
partial def mientras (paso : IO Bool) : IO Unit := do
  if ← paso then mientras paso

/-- Lee registros multilínea y conserva sólo las columnas necesarias. -/
def leerCSV [Inhabited α] (ruta : System.FilePath) (cab : Array String) (inicial : α)
    (fila : α → Array String → IO α) : IO (Nat × α) := do
  let archivo ← IO.FS.Handle.mk ruta .read
  let numero ← IO.mkRef 0
  let parcial ← IO.mkRef ({} : Registro)
  let datos ← IO.mkRef inicial
  mientras do
    let linea ← archivo.getLine
    if linea.isEmpty then
      if (← numero.get) == 0 || (← parcial.get).entreComillas then
        throw (IO.userError s!"CSV vacío o incompleto: {ruta}.")
      return false
    let r := (linea.dropEndWhile (fun c : Char => c == '\n' || c == '\r')).foldl
      (leerCaracter cab.size) (← parcial.swap {})
    if r.entreComillas then
      parcial.set (leerCaracter cab.size r '\n')
    else
      let campos := (cerrarCampo cab.size r).campos
      let n ← numero.get
      if campos.size != cab.size then
        throw (IO.userError s!"Faltan columnas en {ruta}, registro {n + 1}.")
      if n == 0 then
        unless campos == cab do throw (IO.userError s!"Cabecera inesperada en {ruta}.")
      else
        datos.set (← fila (← datos.swap default) campos)
      numero.set (n + 1)
    return true
  return ((← numero.get) - 1, ← datos.get)

def natural (s : String) : IO Nat :=
  match s.toNat? with
  | some n => pure n
  | none => throw (IO.userError s!"Identificador ilegible: {s}.")

def precede (a b : Arista) : Bool := a.1 < b.1 || (a.1 == b.1 && a.2 < b.2)

def leerRelaciones (ruta : System.FilePath) (inversa : Bool) : IO (Nat × Aristas) :=
  let cab := #["id_norma_modificatoria", "id_norma_modificada"]
  leerCSV ruta (if inversa then #[cab[1]!, cab[0]!] else cab) ({} : Aristas) fun aristas r => do
    let a ← natural r[0]!
    let b ← natural r[1]!
    return aristas.insert (if inversa then (b, a) else (a, b))

/-- El mismo predicado se evalúa sobre las aristas leídas de los CSV. -/
def decrece (rangos : Std.HashMap Nat Nat) (e : Arista) : Bool :=
  decide (rangos.getD e.2 0 < rangos.getD e.1 0)

theorem aciclicoSiDecrece (aristas : List Arista) (rangos : Std.HashMap Nat Nat)
    (h : aristas.all (decrece rangos) = true) :
    ∀ n, ¬ ArLaw.Graph.Reachable aristas n n := by
  apply ArLaw.Graph.acyclic_of_rank aristas (fun n => rangos.getD n 0)
  intro e he
  exact of_decide_eq_true (List.all_eq_true.mp h e he)

/-- Calcula un orden topológico y comprueba el sentido de cada arista contra ese orden. -/
def comprobar (fechas : Fechas) (aristas : Aristas) : IO (Array Arista) := do
  let mut entrantes : Std.HashMap Nat Nat := {}
  let mut salientes : Std.HashMap Nat (List Nat) := {}
  let mut inversiones := #[]
  for (u,v) in aristas do
    let some fu := fechas[u]? | throw (IO.userError s!"Falta la norma modificatoria {u}.")
    let some fv := fechas[v]? | throw (IO.userError s!"Falta la norma modificada {v}.")
    if fu.length == 10 && fv.length == 10 && fu < fv then inversiones := inversiones.push (u,v)
    entrantes := entrantes.insert v (entrantes.getD v 0 + 1)
    salientes := salientes.insert u (v :: salientes.getD u [])
  let mut orden := #[]
  for (n, _) in fechas do
    if !entrantes.contains n then orden := orden.push n
  let mut i := 0
  let mut rangos : Std.HashMap Nat Nat := {}
  while i < orden.size do
    let u := orden[i]!
    rangos := rangos.insert u (fechas.size - i)
    for v in salientes.getD u [] do
      let grado := entrantes.getD v 0
      entrantes := entrantes.insert v (grado - 1)
      if grado == 1 then orden := orden.push v
    i := i + 1
  if orden.size != fechas.size then throw (IO.userError "Hay un ciclo en el grafo de modificaciones.")
  unless aristas.toList.all (decrece rangos) do
    throw (IO.userError "El certificado de rangos falla para al menos una arista.")
  return inversiones.qsort precede

def auditar (ruta : System.FilePath) : IO Unit := do
  let (filas, fechas) ← leerCSV (ruta / "base-infoleg-normativa-nacional.csv")
    #["id_norma","tipo_norma","numero_norma","clase_norma","organismo_origen","fecha_sancion"]
    ({} : Fechas) fun datos r => do
      let id ← natural r[0]!
      -- El generador del índice conserva la primera ficha de cada identificador repetido.
      return if datos.contains id then datos else datos.insert id r[5]!
  let (na, a) ← leerRelaciones (ruta / "base-complementaria-infoleg-normas-modificadas.csv") true
  let (nb, b) ← leerRelaciones (ruta / "base-complementaria-infoleg-normas-modificatorias.csv") false
  unless a.size == b.size && a.all b.contains do throw (IO.userError "Los dos CSV de modificaciones difieren.")
  let inversiones ← comprobar fechas a
  let informe ← IO.ofExcept (Lean.Json.parse (include_str "../resultados/grafo_infoleg.json"))
  let mut esperadas := #[]
  for registro in ← IO.ofExcept (informe.getObjValAs? (Array Lean.Json) "inversiones_cronologicas") do
    let u ← IO.ofExcept (registro.getObjValAs? Nat "modificatoria_id")
    let v ← IO.ofExcept (registro.getObjValAs? Nat "modificada_id")
    let fu ← IO.ofExcept (registro.getObjValAs? String "modificatoria_fecha_sancion")
    let fv ← IO.ofExcept (registro.getObjValAs? String "modificada_fecha_sancion")
    unless fechas[u]? == some fu && fechas[v]? == some fv do
      throw (IO.userError s!"Las fechas del par {u} → {v} difieren del informe.")
    esperadas := esperadas.push (u,v)
  unless inversiones == esperadas.qsort precede do
    throw (IO.userError s!"Las inversiones difieren del informe: {inversiones}.")
  for (nombre, valor) in [("filas_del_catalogo", filas), ("identificadores_distintos", fechas.size),
                         ("filas_de_modificadas", na), ("filas_de_modificatorias", nb),
                         ("aristas_dirigidas_distintas", a.size)] do
    unless (← IO.ofExcept (informe.getObjValAs? Nat nombre)) == valor do
      throw (IO.userError s!"El recuento de {nombre} difiere del informe.")
  IO.println s!"{filas} filas de catálogo, {fechas.size} normas distintas."
  IO.println s!"{na} y {nb} filas de relaciones, {a.size} aristas distintas coincidentes."
  IO.println s!"Orden topológico comprobado para todos los nodos y todas las aristas. Inversiones de fecha: {inversiones}."

end GrafoNacional

def main (args : List String) : IO Unit :=
  GrafoNacional.auditar (args.headD "data/infoleg")
