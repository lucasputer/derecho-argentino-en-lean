"""Revisiones reproducibles cuyas pruebas aprobadas se conservan con la huella de su productor."""

# La aceptación se habilita sólo para el par de revisiones auditado. Una
# modificación posterior de los generadores, el modelo, el índice o Lean cambia
# la huella y requiere una nueva comprobación. Se conserva el productor original.
ANTERIORES = {
    "7bcffb4a8cc35357c3967ce35428762771a7d6abafeb3c2cc31e3a5d643dcd66": "d4b3435a284d7e093fe75795d1bafa848b2856916bc58253136d0b1268d2b44c",
    "9f3ed18d38c4a76065fb20458fd888a4d3176b8f6d9939e25d1198d63312abb1": "522f541610002332ad0572c196d8f7abaa379231c4e5d5462fce3c427d9522c3",
}


def compatibles(actual):
    return actual, ANTERIORES.get(actual, actual)
