use principal.x
<E> edad : 18
si | edad > 17 | ->
    ~imp("Eres mayor de edad")
<-
si | !(edad > 17) | ->
    ~imp("Eres menor de edad")
<-
si | edad > 12 & edad < 20 | ->
    ~imp("Además eres adolescente")
<-
