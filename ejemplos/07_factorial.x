use principal.x
^FACTORIAL^ | <E> n | ->
    <E> resultado : 1
    mientras | n > 1 | ->
        resultado : resultado * n
        n : n - 1
    <-
    ~ret resultado
<-
<E> i : 1
mientras | i < 7 | ->
    ~imp(i, "! = ", FACTORIAL | i |)
    i : i + 1
<-
