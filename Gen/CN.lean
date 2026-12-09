import ArLaw.Basic
import ArLaw.Index

/-!
# Gen.CN: Constitución de la Nación Argentina (Ley 24.430)

Fuente oficial: https://www.argentina.gob.ar/normativa/nacional/ley-24430-804/texto
Identificador de InfoLEG: 804 (LEY-24430)
-/

namespace Gen.CN

open ArLaw

def artTree : ArtTree :=
  (.node { ctx := "cn", label := "5", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "15", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "115", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "107", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "102", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "100", estado := .vigente, subs := ["inc:1.", "inc:2.", "inc:3.", "inc:4.", "inc:5.", "inc:6.", "inc:7.", "inc:8.", "inc:9.", "inc:10.", "inc:11.", "inc:12.", "inc:13."] } (.node { ctx := "cn", label := "10", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "1", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "101", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "105", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "104", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "103", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "106", estado := .vigente, subs := [] } .leaf .leaf))) (.node { ctx := "cn", label := "111", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "11", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "109", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "108", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "110", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "113", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "112", estado := .vigente, subs := [] } .leaf .leaf) (.node { ctx := "cn", label := "114", estado := .vigente, subs := ["inc:1.", "inc:2.", "inc:3.", "inc:4.", "inc:5.", "inc:6."] } .leaf .leaf)))) (.node { ctx := "cn", label := "124", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "12", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "118", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "117", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "116", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "119", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "122", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "121", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "120", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "123", estado := .vigente, subs := [] } .leaf .leaf))) (.node { ctx := "cn", label := "129", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "127", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "126", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "125", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "128", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "14", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "13", estado := .vigente, subs := [] } .leaf .leaf) (.node { ctx := "cn", label := "14 bis", estado := .vigente, subs := [] } .leaf .leaf))))) (.node { ctx := "cn", label := "32", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "24", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "2", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "18", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "17", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "16", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "19", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "22", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "21", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "20", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "23", estado := .vigente, subs := [] } .leaf .leaf))) (.node { ctx := "cn", label := "29", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "27", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "26", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "25", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "28", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "30", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "3", estado := .vigente, subs := [] } .leaf .leaf) (.node { ctx := "cn", label := "31", estado := .vigente, subs := [] } .leaf .leaf)))) (.node { ctx := "cn", label := "41", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "37", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "35", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "34", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "33", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "36", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "4", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "39", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "38", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "40", estado := .vigente, subs := [] } .leaf .leaf))) (.node { ctx := "cn", label := "46", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "44", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "43", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "42", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "45", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "48", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "47", estado := .vigente, subs := [] } .leaf .leaf) (.node { ctx := "cn", label := "49", estado := .vigente, subs := [] } .leaf .leaf)))))) (.node { ctx := "cn", label := "84", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "67", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "59", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "54", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "52", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "51", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "50", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "53", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "57", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "56", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "55", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "58", estado := .vigente, subs := [] } .leaf .leaf))) (.node { ctx := "cn", label := "63", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "61", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "60", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "6", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "62", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "65", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "64", estado := .vigente, subs := [] } .leaf .leaf) (.node { ctx := "cn", label := "66", estado := .vigente, subs := [] } .leaf .leaf)))) (.node { ctx := "cn", label := "76", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "71", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "7", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "69", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "68", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "70", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "74", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "73", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "72", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "75", estado := .vigente, subs := ["inc:1.", "inc:2.", "inc:3.", "inc:4.", "inc:5.", "inc:6.", "inc:7.", "inc:8.", "inc:9.", "inc:10.", "inc:11.", "inc:12.", "inc:13.", "inc:14.", "inc:15.", "inc:16.", "inc:17.", "inc:18.", "inc:19.", "inc:20.", "inc:21.", "inc:22.", "inc:23.", "inc:24.", "inc:25.", "inc:26.", "inc:27.", "inc:28.", "inc:29.", "inc:30.", "inc:31.", "inc:32."] } .leaf .leaf))) (.node { ctx := "cn", label := "80", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "79", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "78", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "77", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "8", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "82", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "81", estado := .vigente, subs := [] } .leaf .leaf) (.node { ctx := "cn", label := "83", estado := .vigente, subs := [] } .leaf .leaf))))) (.node { ctx := "ley", label := "3", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "93", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "89", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "87", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "86", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "85", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "88", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "cn", label := "91", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "90", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "9", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "92", estado := .vigente, subs := [] } .leaf .leaf))) (.node { ctx := "cn", label := "98", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "96", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "95", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "94", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "cn", label := "97", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "ley", label := "1", estado := .vigente, subs := [] } (.node { ctx := "cn", label := "99", estado := .vigente, subs := ["inc:1.", "inc:2.", "inc:3.", "inc:4.", "inc:5.", "inc:6.", "inc:7.", "inc:8.", "inc:9.", "inc:10.", "inc:11.", "inc:12.", "inc:13.", "inc:14.", "inc:15.", "inc:16.", "inc:17.", "inc:18.", "inc:19.", "inc:20."] } .leaf .leaf) (.node { ctx := "ley", label := "2", estado := .vigente, subs := [] } .leaf .leaf)))) (.node { ctx := "transitorias", label := "T17", estado := .vigente, subs := [] } (.node { ctx := "transitorias", label := "T12", estado := .vigente, subs := [] } (.node { ctx := "transitorias", label := "T10", estado := .vigente, subs := [] } (.node { ctx := "transitorias", label := "T1", estado := .vigente, subs := [] } (.node { ctx := "ley", label := "4", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "transitorias", label := "T11", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "transitorias", label := "T15", estado := .vigente, subs := [] } (.node { ctx := "transitorias", label := "T14", estado := .vigente, subs := [] } (.node { ctx := "transitorias", label := "T13", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "transitorias", label := "T16", estado := .vigente, subs := [] } .leaf .leaf))) (.node { ctx := "transitorias", label := "T6", estado := .vigente, subs := [] } (.node { ctx := "transitorias", label := "T4", estado := .vigente, subs := [] } (.node { ctx := "transitorias", label := "T3", estado := .vigente, subs := [] } (.node { ctx := "transitorias", label := "T2", estado := .vigente, subs := [] } .leaf .leaf) .leaf) (.node { ctx := "transitorias", label := "T5", estado := .vigente, subs := [] } .leaf .leaf)) (.node { ctx := "transitorias", label := "T8", estado := .vigente, subs := [] } (.node { ctx := "transitorias", label := "T7", estado := .vigente, subs := [] } .leaf .leaf) (.node { ctx := "transitorias", label := "T9", estado := .vigente, subs := [] } .leaf .leaf)))))))

def internalRefs : List InternalRef := [
  { site := "ley:2", siteVigente := true, target := "ley:1", path := [true, true, false, true, true] },
  { site := "ley:2", siteVigente := true, target := "cn:77", path := [true, false, true, true, false, false, false] },
  { site := "cn:17", siteVigente := true, target := "cn:4", path := [false, true, true, false, true] },
  { site := "cn:36", siteVigente := true, target := "cn:29", path := [false, true, false, true] },
  { site := "cn:99", siteVigente := true, target := "cn:23", path := [false, true, false, false, true, true] },
  { site := "cn:101", siteVigente := true, target := "cn:71", path := [true, false, true, false] },
  { site := "cn:115", siteVigente := true, target := "cn:53", path := [true, false, false, false, false, true] },
  { site := "cn:115", siteVigente := true, target := "cn:114", path := [false, false, false, true, true, true] },
  { site := "cn:116", siteVigente := true, target := "cn:75", path := [true, false, true, false, true, true] },
  { site := "cn:123", siteVigente := true, target := "cn:5", path := [] },
  { site := "transitorias:T2", siteVigente := true, target := "cn:37", path := [false, true, true, false] },
  { site := "transitorias:T2", siteVigente := true, target := "cn:37", path := [false, true, true, false] },
  { site := "transitorias:T3", siteVigente := true, target := "cn:39", path := [false, true, true, false, true, false] },
  { site := "transitorias:T4", siteVigente := true, target := "cn:62", path := [true, false, false, true, false, true] },
  { site := "transitorias:T4", siteVigente := true, target := "cn:62", path := [true, false, false, true, false, true] },
  { site := "transitorias:T4", siteVigente := true, target := "cn:54", path := [true, false, false, false] },
  { site := "transitorias:T5", siteVigente := true, target := "cn:54", path := [true, false, false, false] },
  { site := "transitorias:T5", siteVigente := true, target := "cn:56", path := [true, false, false, false, true, false] },
  { site := "transitorias:T6", siteVigente := true, target := "cn:75", path := [true, false, true, false, true, true] },
  { site := "transitorias:T6", siteVigente := true, target := "cn:75", path := [true, false, true, false, true, true] },
  { site := "transitorias:T7", siteVigente := true, target := "cn:129", path := [false, false, true, true] },
  { site := "transitorias:T7", siteVigente := true, target := "cn:75", path := [true, false, true, false, true, true] },
  { site := "transitorias:T8", siteVigente := true, target := "cn:76", path := [true, false, true] },
  { site := "transitorias:T9", siteVigente := true, target := "cn:90", path := [true, true, false, false, true, false] },
  { site := "transitorias:T10", siteVigente := true, target := "cn:90", path := [true, true, false, false, true, false] },
  { site := "transitorias:T11", siteVigente := true, target := "cn:99", path := [true, true, false, true, true, false] },
  { site := "transitorias:T11", siteVigente := true, target := "cn:99", path := [true, true, false, true, true, false] },
  { site := "transitorias:T12", siteVigente := true, target := "cn:100", path := [false, false, false, false, false] },
  { site := "transitorias:T12", siteVigente := true, target := "cn:101", path := [false, false, false, false, false, true] },
  { site := "transitorias:T12", siteVigente := true, target := "cn:99", path := [true, true, false, true, true, false] },
  { site := "transitorias:T13", siteVigente := true, target := "cn:114", path := [false, false, false, true, true, true] },
  { site := "transitorias:T14", siteVigente := true, target := "cn:114", path := [false, false, false, true, true, true] },
  { site := "transitorias:T14", siteVigente := true, target := "cn:115", path := [false, false] },
  { site := "transitorias:T15", siteVigente := true, target := "cn:129", path := [false, false, true, true] },
  { site := "transitorias:T15", siteVigente := true, target := "cn:114", path := [false, false, false, true, true, true] },
  { site := "transitorias:T15", siteVigente := true, target := "cn:115", path := [false, false] },
  { site := "transitorias:T15", siteVigente := true, target := "cn:129", path := [false, false, true, true] }
]

def externalRefs : List ExternalRef := [
  { site := "cn:17", target := "ley:11179", raw := "Código Penal", path := [true, false, true, true, true, true, true, true, false, false, true, true, false, true, false] }
]

def norma : Norma :=
  { idNorma := 804
    codigo := "LEY-24430"
    titulo := "Constitución de la Nación Argentina (Ley 24.430)"
    fuente := "https://www.argentina.gob.ar/normativa/nacional/ley-24430-804/texto"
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

end Gen.CN
