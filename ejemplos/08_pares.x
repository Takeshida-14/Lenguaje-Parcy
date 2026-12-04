use principal.x
<E> n : 1
mientras | n < 11 | ->
    si | ES_PAR | n | | ->
        ~imp(n, " es par")
    <-
    si | !ES_PAR | n | | ->
        ~imp(n, " es impar")
    <-
    n : n + 1
<-
