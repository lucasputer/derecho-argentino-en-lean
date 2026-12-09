import ArLaw.Index.Shard00
import ArLaw.Index.Shard01
import ArLaw.Index.Shard02
import ArLaw.Index.Shard03
import ArLaw.Index.Shard04
import ArLaw.Index.Shard05
import ArLaw.Index.Shard06
import ArLaw.Index.Shard07
import ArLaw.Index.Shard08
import ArLaw.Index.Shard09
import ArLaw.Index.Shard10
import ArLaw.Index.Shard11
import ArLaw.Index.Shard12
import ArLaw.Index.Shard13
import ArLaw.Index.Shard14
import ArLaw.Index.Shard15
import ArLaw.Index.Shard16
import ArLaw.Index.Shard17
import ArLaw.Index.Shard18
import ArLaw.Index.Shard19
import ArLaw.Index.Shard20
import ArLaw.Index.Shard21
import ArLaw.Index.Shard22
import ArLaw.Index.Shard23
import ArLaw.Index.Shard24
import ArLaw.Index.Shard25
import ArLaw.Index.Shard26
import ArLaw.Index.Shard27
import ArLaw.Index.Shard28
import ArLaw.Index.Shard29
import ArLaw.Index.Shard30
import ArLaw.Index.Shard31
import ArLaw.Index.Shard32
import ArLaw.Index.Shard33
import ArLaw.Index.Shard34
import ArLaw.Index.Shard35
import ArLaw.Index.Shard36
import ArLaw.Index.Shard37
import ArLaw.Index.Shard38
import ArLaw.Index.Shard39
import ArLaw.Index.Shard40
import ArLaw.Index.Shard41
import ArLaw.Index.Shard42
import ArLaw.Index.Shard43
import ArLaw.Index.Shard44
import ArLaw.Index.Shard45
import ArLaw.Index.Shard46
import ArLaw.Index.Shard47
import ArLaw.Index.Shard48
import ArLaw.Index.Shard49
import ArLaw.Index.Shard50
import ArLaw.Index.Shard51
import ArLaw.Index.Shard52
import ArLaw.Index.Shard53
import ArLaw.Index.Shard54
import ArLaw.Index.Shard55
import ArLaw.Index.Shard56
import ArLaw.Index.Shard57
import ArLaw.Index.Shard58
import ArLaw.Index.Shard59
import ArLaw.Index.Shard60
import ArLaw.Index.Shard61
import ArLaw.Index.Shard62
import ArLaw.Index.Shard63

/-!
# Índice nacional de leyes, decretos y decretos-leyes

Contiene las 102948 claves canónicas de leyes, decretos y decretos-leyes
extraídas del catálogo oficial de InfoLEG (`datos.jus.gob.ar`).
Los 64 módulos forman un árbol balanceado que permite verificar cada
consulta en tiempo logarítmico en el núcleo de Lean 4.
-/

namespace ArLaw.Index

def infolegIndex : IndexTree :=
  (.node "" (.node "" (.node "" (.node "" (.node "" (.node "" shard00 shard01) (.node "" shard02 shard03)) (.node "" (.node "" shard04 shard05) (.node "" shard06 shard07))) (.node "" (.node "" (.node "" shard08 shard09) (.node "" shard10 shard11)) (.node "" (.node "" shard12 shard13) (.node "" shard14 shard15)))) (.node "" (.node "" (.node "" (.node "" shard16 shard17) (.node "" shard18 shard19)) (.node "" (.node "" shard20 shard21) (.node "" shard22 shard23))) (.node "" (.node "" (.node "" shard24 shard25) (.node "" shard26 shard27)) (.node "" (.node "" shard28 shard29) (.node "" shard30 shard31))))) (.node "" (.node "" (.node "" (.node "" (.node "" shard32 shard33) (.node "" shard34 shard35)) (.node "" (.node "" shard36 shard37) (.node "" shard38 shard39))) (.node "" (.node "" (.node "" shard40 shard41) (.node "" shard42 shard43)) (.node "" (.node "" shard44 shard45) (.node "" shard46 shard47)))) (.node "" (.node "" (.node "" (.node "" shard48 shard49) (.node "" shard50 shard51)) (.node "" (.node "" shard52 shard53) (.node "" shard54 shard55))) (.node "" (.node "" (.node "" shard56 shard57) (.node "" shard58 shard59)) (.node "" (.node "" shard60 shard61) (.node "" shard62 shard63))))))

end ArLaw.Index
