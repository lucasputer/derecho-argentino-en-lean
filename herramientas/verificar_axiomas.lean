import Gen
import Lean

open Lean Elab Command

/-! Revisa las dependencias transitivas de cada teorema de los módulos generados. -/
run_cmd do
  let entorno ← getEnv
  let mut nombres := #[]
  for (nombre, declaracion) in entorno.constants do
    if (`Gen).isPrefixOf nombre then
      if let .thmInfo _ := declaracion then
        nombres := nombres.push nombre
  if nombres.isEmpty then
    throwError "No se encontraron teoremas generados."
  for nombre in nombres.qsort Name.quickLt do
    let axiomas ← collectAxioms nombre
    logInfo m!"{nombre} — axiomas: {axiomas}"
    for axioma in axiomas do
      unless #[``propext, ``Quot.sound, ``Classical.choice].contains axioma do
        throwError "El teorema {nombre} depende del axioma no admitido {axioma}."
  logInfo m!"Teoremas generados verificados: {nombres.size}"
