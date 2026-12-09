import ArLaw.Basic
import ArLaw.Index

/-!
# Gen.LNPA: Ley Nacional de Procedimientos Administrativos (Ley 19.549)

Fuente oficial: https://www.argentina.gob.ar/normativa/nacional/ley-19549-22363/actualizacion
Identificador de InfoLEG: 22363 (LEY-19549)
-/

namespace Gen.LNPA

open ArLaw

def artTree : ArtTree :=
  (.node { ctx := "cuerpo", label := "25", estado := .vigente, subs := ["inc:a)", "inc:b)", "inc:c)", "inc:d)"] } (.node { ctx := "cuerpo", label := "17", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "12", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "10", estado := .vigente, subs := ["inc:a)", "inc:b)"] } (.node { ctx := "cuerpo", label := "1 bis", estado := .vigente, subs := ["inc:a)", "ap:(i)", "ap:(ii)", "ap:(iii)", "ap:(iv)", "inc:b)", "inc:c)", "inc:d)", "inc:e)", "inc:f)", "inc:g)", "ap:(i)", "ap:(ii)", "ap:(iii)", "ap:(iv)", "ap:(v)", "ap:(vi)", "ap:(vii)", "ap:(viii)", "ap:(ix)", "inc:h)", "inc:i)", "inc:j)", "inc:k)"] } (.node { ctx := "cuerpo", label := "1", estado := .vigente, subs := ["inc:a)", "ap:(i)", "ap:(ii)", "inc:b)", "ap:(i)", "ap:(ii)", "inc:c)", "inc:d)"] } .leaf .leaf) .leaf) (.node { ctx := "cuerpo", label := "11", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cuerpo", label := "15", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "14", estado := .vigente, subs := ["inc:a)", "ap:(i)", "ap:(ii)", "ap:(iii)", "ap:(iv)", "ap:(v)", "inc:b)", "ap:(i)", "ap:(ii)", "ap:(iii)", "ap:(iv)", "ap:(v)"] } (.node { ctx := "cuerpo", label := "13", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cuerpo", label := "16", estado := .vigente, subs := [] } .leaf .leaf))) (.node { ctx := "cuerpo", label := "21", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "2", estado := .vigente, subs := ["inc:a)", "inc:b)", "inc:c)"] } (.node { ctx := "cuerpo", label := "19", estado := .vigente, subs := ["inc:a)", "inc:b)"] } (.node { ctx := "cuerpo", label := "18", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cuerpo", label := "20", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cuerpo", label := "23", estado := .vigente, subs := ["inc:a)", "ap:(i)", "ap:(ii)", "ap:(iii)", "ap:(iv)", "inc:b)", "ap:(i)", "ap:(ii)", "ap:(iii)", "ap:(iv)", "inc:c)", "ap:(i)", "ap:(ii)", "ap:(iii)", "ap:(iv)", "inc:d)", "inc:e)"] } (.node { ctx := "cuerpo", label := "22", estado := .vigente, subs := [] } .leaf .leaf) (.node { ctx := "cuerpo", label := "24", estado := .vigente, subs := ["inc:a)", "ap:(i)", "ap:(ii)", "inc:b)"] } .leaf .leaf)))) (.node { ctx := "cuerpo", label := "33", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "29", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "27", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "26", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "25 bis", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cuerpo", label := "28", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cuerpo", label := "31", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "30", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "3", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cuerpo", label := "32", estado := .vigente, subs := ["inc:a)", "inc:b)", "inc:c)"] } .leaf .leaf))) (.node { ctx := "cuerpo", label := "7", estado := .vigente, subs := ["inc:a)", "inc:b)", "inc:c)", "inc:d)", "inc:e)", "inc:f)"] } (.node { ctx := "cuerpo", label := "5", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "4", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "34", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cuerpo", label := "6", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cuerpo", label := "8 bis", estado := .vigente, subs := [] } (.node { ctx := "cuerpo", label := "8", estado := .vigente, subs := [] } .leaf .leaf) (.node { ctx := "cuerpo", label := "9", estado := .vigente, subs := ["inc:a)", "inc:b)", "inc:c)", "inc:d)"] } .leaf .leaf)))))

def internalRefs : List InternalRef := [
  { site := "cuerpo:2", siteVigente := true, target := "cuerpo:1", path := [false, false, false, false, false] },
  { site := "cuerpo:6", siteVigente := true, target := "cuerpo:30", path := [true, false, true, false] },
  { site := "cuerpo:15", siteVigente := true, target := "cuerpo:14", path := [false, false, true, false] },
  { site := "cuerpo:17", siteVigente := true, target := "cuerpo:14", path := [false, false, true, false] },
  { site := "cuerpo:23", siteVigente := true, target := "cuerpo:10", path := [false, false, false] },
  { site := "cuerpo:23", siteVigente := true, target := "cuerpo:9", path := [true, true, true, true] },
  { site := "cuerpo:23", siteVigente := true, target := "cuerpo:1", path := [false, false, false, false, false] },
  { site := "cuerpo:23", siteVigente := true, target := "cuerpo:1", path := [false, false, false, false, false] },
  { site := "cuerpo:24", siteVigente := true, target := "cuerpo:10", path := [false, false, false] },
  { site := "cuerpo:27", siteVigente := true, target := "cuerpo:22", path := [false, true, true, false] },
  { site := "cuerpo:30", siteVigente := true, target := "cuerpo:23", path := [false, true, true] },
  { site := "cuerpo:30", siteVigente := true, target := "cuerpo:24", path := [false, true, true, true] },
  { site := "cuerpo:31", siteVigente := true, target := "cuerpo:23", path := [false, true, true] }
]

def externalRefs : List ExternalRef := [
  { site := "cuerpo:3", target := "ley:24430", raw := "Constitución Nacional", path := [true, true, true, false, false, false, true, true, false, true, false, true, true, false, false] },
  { site := "cuerpo:6", target := "ley:17454", raw := "Código Procesal Civil y Comercial de la Nación", path := [true, true, false, true, false, false, false, false, false, true, false, true] },
  { site := "cuerpo:24", target := "ley:24430", raw := "Constitución Nacional", path := [true, true, true, false, false, false, true, true, false, true, false, true, true, false, false] },
  { site := "cuerpo:25 bis", target := "ley:17454", raw := "Código Procesal Civil y Comercial de la Nación", path := [true, true, false, true, false, false, false, false, false, true, false, true] },
  { site := "cuerpo:29", target := "decreto-ley:1285/1958", raw := "decreto-ley 1.285/58", path := [false, false, false, false, false, false, false, false, true, false, true, true, true, true, false, false] }
]

def norma : Norma :=
  { idNorma := 22363
    codigo := "LEY-19549"
    titulo := "Ley Nacional de Procedimientos Administrativos (Ley 19.549)"
    fuente := "https://www.argentina.gob.ar/normativa/nacional/ley-19549-22363/actualizacion"
    artTree := artTree
    internalRefs := internalRefs
    externalRefs := externalRefs }

/-- Cada clave de artículo (contexto y rótulo) es única. -/
theorem noDuplicateArticles : norma.artTree.isStrictBST none none = true := by
  decide

/-- Remisiones internas cuyo camino no lleva a la clave citada. -/
theorem internalMissingFaults_eq : internalMissingFaults norma = [] := by
  decide

/-- Cada remisión interna llega a un artículo del árbol de la norma. -/
theorem allInternalRefsExist :
    ∀ r ∈ norma.internalRefs, ∃ a, norma.artTree.lookup r.path = some a ∧ a.key = r.target :=
  internal_all_exist internalMissingFaults_eq

/-- Remisiones desde artículos vigentes a artículos derogados u observados. -/
theorem internalDerogatedFaults_eq : internalDerogatedFaults norma = [] := by
  decide

/-- Citas externas cuyo camino no lleva a la clave citada en el índice de InfoLEG. -/
theorem externalFaults_eq : externalFaults ArLaw.Index.infolegIndex norma = [] := by
  decide

/-- El índice de InfoLEG contiene la clave de cada cita externa extraída. -/
theorem allExternalRefsInInfoleg :
    ∀ r ∈ norma.externalRefs, ArLaw.Index.infolegIndex.Contains r.target :=
  external_all_in_index externalFaults_eq

end Gen.LNPA
