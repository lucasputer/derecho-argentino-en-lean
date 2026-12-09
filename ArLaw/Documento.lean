import ArLaw.Basic

/-! Pruebas para textos continuos y documentos con más de una aparición del mismo rótulo. -/
namespace ArLaw.Documento

/-- Intervalo de bytes UTF-8 del cuerpo consultado. El final es exclusivo. -/
structure Tramo where
  inicio : Nat
  fin : Nat
  clase : String
  rotulo : String
  inicioVisible : String
  deriving Repr, DecidableEq

/-- Cada tramo empieza donde termina el anterior y contiene al menos un byte. -/
def cubren (fin : Nat) : Nat → List Tramo → Bool
  | inicio, [] => inicio == fin
  | inicio, t :: ts => t.inicio == inicio && inicio < t.fin && cubren fin t.fin ts

/-- Para cada rótulo conserva el índice del tramo y su posición en bytes.
Una lista vacía documenta un rótulo citado para el que no se detectó ningún artículo. -/
structure Grupo where
  rotulo : String
  consultado : Bool
  apariciones : List (Nat × Nat)

/-- Comprueba los índices y los desplazamientos contra el cuerpo, en orden estricto. -/
def aparicionesValidas (tramos : Array Tramo) (rotulo : String) :
    Nat → List (Nat × Nat) → Bool
  | _, [] => true
  | minimo, (i, pos) :: resto =>
    minimo ≤ i && (match tramos[i]? with
      | some t => t.clase == "artículo" && t.rotulo == rotulo && t.inicio == pos
      | none => false) && aparicionesValidas tramos rotulo (i+1) resto

def gruposOrdenados (tramos : Array Tramo) : Option String → List Grupo → Bool
  | _, [] => true
  | previo, g :: gs =>
    (match previo with | none => true | some r => r < g.rotulo) &&
      aparicionesValidas tramos g.rotulo 0 g.apariciones &&
      gruposOrdenados tramos (some g.rotulo) gs

/-- Cada aparición designa un artículo con el rótulo indicado. El orden excluye duplicar
una aparición dentro del grupo o repetir grupos. La igualdad de cantidades exige cubrir
todos los artículos detectados. -/
def indiceCompleto (tramos : List Tramo) (grupos : List Grupo) : Bool :=
  gruposOrdenados ⟨tramos⟩ none grupos &&
    grupos.foldl (fun n g => n + g.apariciones.length) 0 ==
      tramos.countP (fun t => t.clase == "artículo")

def rotulosRepetidos (grupos : List Grupo) : List String :=
  grupos.filterMap fun g => if g.apariciones.length > 1 then some g.rotulo else none

def remisiones (grupos : List Grupo) : List (String × List Nat) :=
  grupos.filterMap fun g => if g.consultado then some (g.rotulo, g.apariciones.map Prod.snd) else none

/-- La cita debe aparecer dentro del cuerpo y el camino propuesto debe dar el resultado declarado. -/
structure Cita where
  inicio : Nat
  inicioVentana : Nat
  ventana : String
  literal : String
  largo : Nat
  destino : String
  camino : List Bool
  encontrado : Bool

def compruebaCita (indice : IndexTree) (fin : Nat) (c : Cita) : Bool :=
  0 < c.largo && c.inicioVentana ≤ c.inicio && c.inicio + c.largo ≤ fin &&
    ((indice.lookup c.camino == some c.destino) == c.encontrado)

/-- Control directo sobre los bytes del cuerpo recuperado que acompaña a las pruebas del núcleo. -/
def comprobarFuente (archivo : System.FilePath) (longitud : Nat) (tramos : List Tramo)
    (citas : List Cita) : IO Unit := do
  let fuente ← IO.FS.readBinFile archivo
  let inicioCorrecto := fun (t : Tramo) =>
    let bytes := t.inicioVisible.toUTF8
    !t.inicioVisible.isEmpty && t.inicio + bytes.size ≤ t.fin &&
      (fuente.extract t.inicio (t.inicio + bytes.size)).data == bytes.data &&
      (String.fromUTF8? (fuente.extract t.inicio t.fin)).isSome
  let ventanaCorrecta := fun (c : Cita) =>
    let bytes := c.ventana.toUTF8
    c.literal.utf8ByteSize == c.largo && c.inicio + c.largo ≤ c.inicioVentana + bytes.size &&
      (fuente.extract c.inicio (c.inicio+c.largo)).data == c.literal.toUTF8.data &&
      (fuente.extract c.inicioVentana (c.inicioVentana + bytes.size)).data == bytes.data
  unless fuente.size == longitud && cubren longitud 0 tramos &&
      tramos.all inicioCorrecto && citas.all ventanaCorrecta do
    throw (IO.userError "El testigo no corresponde al cuerpo de la versión.")

end ArLaw.Documento
