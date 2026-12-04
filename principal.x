^DOBLE^ | <D> n | ->
    ~ret n * 2
<-

^CUADRADO^ | <D> n | ->
    ~ret n * n
<-

^MAYOR^ | <D> a, <D> b | ->
    si | a > b | ->
        ~ret a
    <-
    ~ret b
<-

^MENOR^ | <D> a, <D> b | ->
    si | a < b | ->
        ~ret a
    <-
    ~ret b
<-

^ABSOLUTO^ | <D> n | ->
    si | n < 0 | ->
        ~ret -n
    <-
    ~ret n
<-

^ES_PAR^ | <E> n | ->
    ~ret n \ 2 = 0
<-
