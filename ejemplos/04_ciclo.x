use principal.x
<E> contador : 1
mientras | contador < 6 | ->
    ~imp("Vuelta número ", contador)
    contador : contador + 1
<-
~imp("Fin del ciclo")
