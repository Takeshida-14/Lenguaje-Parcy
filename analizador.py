"""
ANALIZADOR DEL LENGUAJE PARCY
Fases del compilador que viven en este archivo:
    1. Análisis léxico      -> lexer()            : texto  -> lista de tokens
    2. Análisis sintáctico  -> class Parser       : tokens -> árbol sintáctico (AST)
    3. Análisis semántico   -> class Semantico    : revisa tipos, variables y funciones

Reglas del lenguaje Parcy:
    use principal.x                   biblioteca que se usa (primera línea, se mantiene .x)
    <E> enteros   <D> racionales   <S> cadenas   <C> caracteres
    <E> edad : 25                     declaración con tipo
    edad : 30                         asignación
    <E> a : 1, b : 2                  varias variables en una sola línea
    si | condición | -> ... <-        condicional
    mientras | condición | -> ... <-  ciclo
    ^NOMBRE^ | <E> x | -> ... <-      declaración de función (nombre en mayúsculas)
    ~ret valor                        regresar un valor
    NOMBRE | 5 |                      llamar a una función
    ~imp("texto", x)                  imprimir
    ~esc()   ~esc(~imp("msg"))        leer un valor del teclado
    ->  abre bloque     <-  cierra bloque     salto de línea = fin de acción
    Enteros hasta 999 y racionales hasta 999.999
"""

import os
import re
from typing import NamedTuple


# =====================================================================
# ERRORES
# =====================================================================
class ErrorX(Exception):
    """Error del compilador con la fase y la línea donde ocurrió."""

    def __init__(self, fase, linea, mensaje):
        super().__init__(f"[Error {fase}] Línea {linea}: {mensaje}")
        self.fase = fase
        self.linea = linea
        self.mensaje = mensaje


# =====================================================================
# 1. ANÁLISIS LÉXICO
# =====================================================================
class Token(NamedTuple):
    tipo: str
    valor: str
    linea: int
    columna: int


MAX_ENTERO = 999
MAX_RACIONAL = 999.999
PALABRAS_RESERVADAS = {"use", "si", "mientras"}

# El orden importa: primero los patrones más largos o más específicos
ESPECIFICACION_TOKENS = [
    ("ARCHIVO_X",      r"[A-Za-z0-9_]+\.x\b"),
    ("RET",            r"~ret\b"),
    ("IMP",            r"~imp\b"),
    ("ESC",            r"~esc\b"),
    ("ACCION_MAL",     r"~\w*"),
    ("TIPO",           r"<[ESDC]>"),
    ("ABRE_BLOQUE",    r"->"),
    ("CIERRA_BLOQUE",  r"<-"),
    ("RACIONAL",        r"\d+\.\d+"),
    ("ENTERO",         r"\d+"),
    ("CADENA",         r'"[^"\n]*"'),
    ("CADENA_ABIERTA", r'"[^"\n]*'),
    ("CARACTER",       r"'[^'\n]'"),
    ("IDENTIFICADOR",  r"[A-Za-z_][A-Za-z0-9_]*"),
    ("ASIG",           r":"),
    ("PIPE",           r"\|"),
    ("CARET",          r"\^"),
    ("COMA",           r","),
    ("PAREN_IZQ",      r"\("),
    ("PAREN_DER",      r"\)"),
    ("OP_ARIT",        r"[+\-*/\\]"),
    ("OP_REL",         r"[><=]"),
    ("OP_LOG",         r"&"),
    ("NEGACION",       r"!"),
    ("SIMBOLO",        r"[.;{}\[\]]"),
    ("FIN_ACCION",     r"\n"),
    ("ESPACIO",        r"[ \t\r]+"),
    ("ERROR",          r"."),
]
REGEX_MAESTRA = re.compile("|".join(f"(?P<{n}>{p})" for n, p in ESPECIFICACION_TOKENS))

# Nombres amigables para los mensajes de error
NOMBRES = {
    "ARCHIVO_X": "un archivo .x", "RET": "~ret", "IMP": "~imp", "ESC": "~esc",
    "TIPO": "un tipo (<E>, <D>, <S>, <C>)", "ABRE_BLOQUE": "'->'", "CIERRA_BLOQUE": "'<-'",
    "RACIONAL": "un racional", "ENTERO": "un entero", "CADENA": "una cadena",
    "CARACTER": "un carácter", "ID_VAR": "un nombre de variable", "ID_FUNCION": "un nombre de función",
    "RESERVADA": "una palabra reservada", "ASIG": "':'", "PIPE": "'|'", "CARET": "'^'",
    "COMA": "','", "PAREN_IZQ": "'('", "PAREN_DER": "')'", "OP_ARIT": "un operador",
    "OP_REL": "un operador de comparación", "OP_LOG": "'&'", "NEGACION": "'!'",
    "SIMBOLO": "un símbolo", "FIN_ACCION": "un salto de línea", "EOF": "el final del archivo",
}


def lexer(codigo):
    """Convierte el texto en tokens. Regresa (tokens, errores)."""
    tokens, errores = [], []
    linea, inicio_linea = 1, 0

    for m in REGEX_MAESTRA.finditer(codigo):
        tipo, valor = m.lastgroup, m.group()
        columna = m.start() - inicio_linea + 1

        if tipo == "FIN_ACCION":
            tokens.append(Token(tipo, "\\n", linea, columna))
            linea += 1
            inicio_linea = m.end()
            continue
        if tipo == "ESPACIO":
            continue

        if tipo == "IDENTIFICADOR":
            # use, si, mientras -> reservadas; MAYÚSCULAS -> función; minúsculas -> variable
            if valor in PALABRAS_RESERVADAS:
                tipo = "RESERVADA"
            elif valor.isupper() and valor[0].isalpha():
                tipo = "ID_FUNCION"
            elif valor[0].islower() and valor == valor.lower():
                tipo = "ID_VAR"
            else:
                errores.append(ErrorX("Léxico", linea,
                    f"'{valor}' no es un nombre válido: las variables van en minúsculas "
                    "y las funciones en MAYÚSCULAS."))
                continue
        elif tipo == "ENTERO" and int(valor) > MAX_ENTERO:
            errores.append(ErrorX("Léxico", linea, f"el entero {valor} pasa el límite de {MAX_ENTERO}."))
        elif tipo == "RACIONAL":
            entera, racionales = valor.split(".")
            if len(entera.lstrip("0")) > 3 or len(racionales) > 3:
                errores.append(ErrorX("Léxico", linea,
                    f"el racional {valor} pasa el límite de {MAX_RACIONAL} (3 cifras y 3 decimales)."))
        elif tipo == "CADENA_ABIERTA":
            errores.append(ErrorX("Léxico", linea, "la cadena no se cerró con comillas."))
            continue
        elif tipo == "ACCION_MAL":
            errores.append(ErrorX("Léxico", linea,
                f"'{valor}' no es una acción. Las acciones son ~imp, ~esc y ~ret."))
            continue
        elif tipo == "ERROR":
            errores.append(ErrorX("Léxico", linea, f"carácter no permitido '{valor}'."))
            continue

        tokens.append(Token(tipo, valor, linea, columna))

    tokens.append(Token("EOF", "EOF", linea, 1))
    return tokens, errores


# =====================================================================
# NODOS DEL ÁRBOL SINTÁCTICO (AST)
# =====================================================================
class Nodo:
    linea = 0
    tipo_dato = None    # lo llena el análisis semántico en las expresiones


class Programa(Nodo):
    def __init__(self, uso, sentencias):
        self.uso, self.sentencias = uso, sentencias


class Uso(Nodo):
    def __init__(self, archivo, linea):
        self.archivo, self.linea = archivo, linea


class Bloque(Nodo):
    def __init__(self, sentencias, linea):
        self.sentencias, self.linea = sentencias, linea


class Declaracion(Nodo):
    def __init__(self, tipo, nombre, valor, linea):
        self.tipo, self.nombre, self.valor, self.linea = tipo, nombre, valor, linea


class Asignacion(Nodo):
    def __init__(self, nombre, valor, linea):
        self.nombre, self.valor, self.linea = nombre, valor, linea


class Si(Nodo):
    def __init__(self, condicion, bloque, linea):
        self.condicion, self.bloque, self.linea = condicion, bloque, linea


class Mientras(Nodo):
    def __init__(self, condicion, bloque, linea):
        self.condicion, self.bloque, self.linea = condicion, bloque, linea


class Funcion(Nodo):
    def __init__(self, nombre, parametros, bloque, linea):
        self.nombre, self.parametros, self.bloque, self.linea = nombre, parametros, bloque, linea


class Retorno(Nodo):
    def __init__(self, valor, linea):
        self.valor, self.linea = valor, linea


class Imprimir(Nodo):
    def __init__(self, argumentos, linea):
        self.argumentos, self.linea = argumentos, linea


class Leer(Nodo):
    def __init__(self, mensaje, linea):
        self.mensaje, self.linea = mensaje, linea      # mensaje: Imprimir, expresión o None


class Llamada(Nodo):
    def __init__(self, nombre, argumentos, linea):
        self.nombre, self.argumentos, self.linea = nombre, argumentos, linea


class Literal(Nodo):
    def __init__(self, valor, tipo, linea):
        self.valor, self.tipo, self.linea = valor, tipo, linea


class Variable(Nodo):
    def __init__(self, nombre, linea):
        self.nombre, self.linea = nombre, linea


class Binaria(Nodo):
    def __init__(self, izquierda, operador, derecha, linea):
        self.izquierda, self.operador, self.derecha, self.linea = izquierda, operador, derecha, linea


class Unaria(Nodo):
    def __init__(self, operador, expresion, linea):
        self.operador, self.expresion, self.linea = operador, expresion, linea


# =====================================================================
# 2. ANÁLISIS SINTÁCTICO (descenso recursivo)
# =====================================================================
class Parser:
    """
    Gramática:
      programa    -> 'use' ARCHIVO_X FIN { sentencia FIN }
      sentencia   -> declaracion | asignacion | si | mientras | funcion | ~ret expr
                     | ~imp(...) | ~esc(...) | llamada
      declaracion -> TIPO ID_VAR [':' expr] { ',' ID_VAR [':' expr] }
      asignacion  -> ID_VAR ':' expr { ',' ID_VAR ':' expr }
      si          -> 'si' '|' expr '|' bloque
      mientras    -> 'mientras' '|' expr '|' bloque
      funcion     -> '^' ID_FUNCION '^' '|' [TIPO ID_VAR {',' TIPO ID_VAR}] '|' bloque
      bloque      -> '->' { sentencia } '<-'
      expr        -> y ;  y -> no {'&' no} ;  no -> '!' no | comparacion
      comparacion -> suma [('>'|'<'|'=') suma]
      suma        -> termino {('+'|'-') termino}
      termino     -> factor {('*'|'/'|'\') factor}
      factor      -> '-' factor | ENTERO | RACIONAL | CADENA | CARACTER | ID_VAR
                     | llamada | ~esc(...) | '(' expr ')'
      llamada     -> ID_FUNCION '|' [expr {',' expr}] '|'
    """

    def __init__(self, tokens, es_biblioteca=False):
        self.tokens = tokens
        self.pos = 0
        self.es_biblioteca = es_biblioteca

    def actual(self):
        return self.tokens[self.pos]

    def ver(self, tipo, valor=None):
        t = self.actual()
        return t.tipo == tipo and (valor is None or t.valor == valor)

    def consumir(self, tipo, valor=None, contexto=""):
        t = self.actual()
        if self.ver(tipo, valor):
            self.pos += 1
            return t
        esperado = f"'{valor}'" if valor else NOMBRES.get(tipo, tipo)
        encontrado = NOMBRES.get(t.tipo, t.tipo) if t.tipo in ("FIN_ACCION", "EOF") else f"'{t.valor}'"
        raise ErrorX("Sintáctico", t.linea,
                     f"se esperaba {esperado}{' ' + contexto if contexto else ''}, pero se encontró {encontrado}.")

    def saltar_lineas(self):
        while self.ver("FIN_ACCION"):
            self.pos += 1

    def fin_de_accion(self):
        if self.ver("FIN_ACCION"):
            self.saltar_lineas()
        elif not (self.ver("EOF") or self.ver("CIERRA_BLOQUE")):
            t = self.actual()
            raise ErrorX("Sintáctico", t.linea,
                         f"sobra '{t.valor}'. Cada acción debe ir en su propia línea.")

    def parse(self):
        self.saltar_lineas()
        uso = None
        if not self.es_biblioteca:
            t = self.actual()
            if not self.ver("RESERVADA", "use"):
                raise ErrorX("Sintáctico", t.linea,
                             "el programa debe empezar con 'use principal.x'.")
            self.consumir("RESERVADA", "use")
            archivo = self.consumir("ARCHIVO_X", contexto="después de 'use'")
            uso = Uso(archivo.valor, t.linea)
            self.fin_de_accion()

        sentencias = []
        while not self.ver("EOF"):
            if self.ver("CIERRA_BLOQUE"):
                raise ErrorX("Sintáctico", self.actual().linea, "hay un '<-' que no cierra ningún bloque.")
            sentencias.extend(self.sentencia())
            self.fin_de_accion()
        return Programa(uso, sentencias)

    def sentencia(self):
        t = self.actual()
        if t.tipo == "TIPO":
            return self.declaracion()
        if t.tipo == "ID_VAR":
            return self.asignacion()
        if t.tipo == "RESERVADA" and t.valor == "si":
            self.pos += 1
            cond = self.condicion("si")
            return [Si(cond, self.bloque(), t.linea)]
        if t.tipo == "RESERVADA" and t.valor == "mientras":
            self.pos += 1
            cond = self.condicion("mientras")
            return [Mientras(cond, self.bloque(), t.linea)]
        if t.tipo == "RESERVADA" and t.valor == "use":
            raise ErrorX("Sintáctico", t.linea, "'use' solo puede ir en la primera línea.")
        if t.tipo == "CARET":
            return [self.funcion()]
        if t.tipo == "RET":
            self.pos += 1
            return [Retorno(self.expresion(), t.linea)]
        if t.tipo == "IMP":
            return [self.imprimir()]
        if t.tipo == "ESC":
            return [self.leer()]
        if t.tipo == "ID_FUNCION":
            return [self.llamada()]
        raise ErrorX("Sintáctico", t.linea, f"no se esperaba '{t.valor}' al inicio de una acción.")

    def declaracion(self):
        tipo = self.consumir("TIPO").valor[1]          # "<E>" -> "E"
        lista = []
        while True:
            nombre = self.consumir("ID_VAR", contexto=f"después del tipo <{tipo}>")
            valor = None
            if self.ver("ASIG"):
                self.pos += 1
                valor = self.expresion()
            lista.append(Declaracion(tipo, nombre.valor, valor, nombre.linea))
            if not self.ver("COMA"):
                return lista
            self.pos += 1

    def asignacion(self):
        lista = []
        while True:
            nombre = self.consumir("ID_VAR")
            self.consumir("ASIG", contexto=f"después de '{nombre.valor}' (para asignar se usa ':')")
            lista.append(Asignacion(nombre.valor, self.expresion(), nombre.linea))
            if not self.ver("COMA"):
                return lista
            self.pos += 1

    def condicion(self, palabra):
        self.consumir("PIPE", contexto=f"después de '{palabra}' (la condición va entre | |)")
        cond = self.expresion()
        self.consumir("PIPE", contexto="para cerrar la condición")
        return cond

    def bloque(self):
        abre = self.consumir("ABRE_BLOQUE", contexto="para abrir el bloque")
        self.saltar_lineas()
        sentencias = []
        while not self.ver("CIERRA_BLOQUE"):
            if self.ver("EOF"):
                raise ErrorX("Sintáctico", abre.linea, "el bloque que se abre aquí con '->' nunca se cierra con '<-'.")
            sentencias.extend(self.sentencia())
            self.fin_de_accion()
        self.consumir("CIERRA_BLOQUE")
        return Bloque(sentencias, abre.linea)

    def funcion(self):
        inicio = self.consumir("CARET")
        nombre = self.consumir("ID_FUNCION", contexto="después de '^' (el nombre va en MAYÚSCULAS)")
        self.consumir("CARET", contexto=f"después de {nombre.valor}")
        self.consumir("PIPE", contexto="para abrir la entrada de la función")
        parametros = []
        if not self.ver("PIPE"):
            while True:
                tipo = self.consumir("TIPO", contexto="para el parámetro").valor[1]
                param = self.consumir("ID_VAR", contexto="para el nombre del parámetro")
                parametros.append((tipo, param.valor))
                if not self.ver("COMA"):
                    break
                self.pos += 1
        self.consumir("PIPE", contexto="para cerrar la entrada de la función")
        return Funcion(nombre.valor, parametros, self.bloque(), inicio.linea)

    def imprimir(self):
        t = self.consumir("IMP")
        self.consumir("PAREN_IZQ", contexto="después de ~imp")
        argumentos = []
        if not self.ver("PAREN_DER"):
            argumentos.append(self.expresion())
            while self.ver("COMA"):
                self.pos += 1
                argumentos.append(self.expresion())
        self.consumir("PAREN_DER", contexto="para cerrar ~imp")
        return Imprimir(argumentos, t.linea)

    def leer(self):
        t = self.consumir("ESC")
        self.consumir("PAREN_IZQ", contexto="después de ~esc")
        mensaje = None
        if self.ver("IMP"):
            mensaje = self.imprimir()
        elif not self.ver("PAREN_DER"):
            mensaje = self.expresion()
        self.consumir("PAREN_DER", contexto="para cerrar ~esc")
        return Leer(mensaje, t.linea)

    def llamada(self):
        nombre = self.consumir("ID_FUNCION")
        self.consumir("PIPE", contexto=f"después de {nombre.valor} (la entrada va entre | |)")
        argumentos = []
        if not self.ver("PIPE"):
            argumentos.append(self.expresion())
            while self.ver("COMA"):
                self.pos += 1
                argumentos.append(self.expresion())
        self.consumir("PIPE", contexto=f"para cerrar la llamada a {nombre.valor}")
        return Llamada(nombre.valor, argumentos, nombre.linea)

    def expresion(self):
        izq = self.negacion()
        while self.ver("OP_LOG"):
            op = self.consumir("OP_LOG")
            izq = Binaria(izq, "&", self.negacion(), op.linea)
        return izq

    def negacion(self):
        if self.ver("NEGACION"):
            t = self.consumir("NEGACION")
            return Unaria("!", self.negacion(), t.linea)
        return self.comparacion()

    def comparacion(self):
        izq = self.suma()
        if self.ver("OP_REL"):
            op = self.consumir("OP_REL")
            izq = Binaria(izq, op.valor, self.suma(), op.linea)
        return izq

    def suma(self):
        izq = self.termino()
        while self.ver("OP_ARIT", "+") or self.ver("OP_ARIT", "-"):
            op = self.consumir("OP_ARIT")
            izq = Binaria(izq, op.valor, self.termino(), op.linea)
        return izq

    def termino(self):
        izq = self.factor()
        while self.ver("OP_ARIT", "*") or self.ver("OP_ARIT", "/") or self.ver("OP_ARIT", "\\"):
            op = self.consumir("OP_ARIT")
            izq = Binaria(izq, op.valor, self.factor(), op.linea)
        return izq

    def factor(self):
        t = self.actual()
        if self.ver("OP_ARIT", "-"):
            self.pos += 1
            return Unaria("-", self.factor(), t.linea)
        if t.tipo == "ENTERO":
            self.pos += 1
            return Literal(int(t.valor), "E", t.linea)
        if t.tipo == "RACIONAL":
            self.pos += 1
            return Literal(float(t.valor), "D", t.linea)
        if t.tipo == "CADENA":
            self.pos += 1
            return Literal(t.valor[1:-1], "S", t.linea)
        if t.tipo == "CARACTER":
            self.pos += 1
            return Literal(t.valor[1:-1], "C", t.linea)
        if t.tipo == "ID_VAR":
            self.pos += 1
            return Variable(t.valor, t.linea)
        if t.tipo == "ID_FUNCION":
            return self.llamada()
        if t.tipo == "ESC":
            return self.leer()
        if t.tipo == "PAREN_IZQ":
            self.pos += 1
            expr = self.expresion()
            self.consumir("PAREN_DER", contexto="para cerrar el paréntesis")
            return expr
        encontrado = NOMBRES.get(t.tipo) if t.tipo in ("FIN_ACCION", "EOF") else f"'{t.valor}'"
        raise ErrorX("Sintáctico", t.linea, f"falta un valor; se encontró {encontrado}.")


# =====================================================================
# 3. ANÁLISIS SEMÁNTICO
# =====================================================================
NOMBRE_TIPO = {"E": "<E> entero", "D": "<D> racional", "S": "<S> cadena",
               "C": "<C> carácter", "L": "lógico", "?": "desconocido"}
NUMEROS = {"E", "D"}
TEXTOS = {"S", "C"}


def compatible(destino, origen):
    if origen == "?":
        return True
    if destino == "D":
        return origen in NUMEROS
    if destino == "S":
        return origen in TEXTOS
    return destino == origen


class Simbolo:
    def __init__(self, nombre, clase, tipo, ambito, linea, extra=None):
        self.nombre, self.clase, self.tipo = nombre, clase, tipo
        self.ambito, self.linea, self.extra = ambito, linea, extra


class Semantico:
    def __init__(self):
        self.ambitos = [{}]
        self.nombres_ambito = ["global"]
        self.funciones = {}
        self.tabla = []
        self.errores = []
        self.funcion_actual = None

    def error(self, linea, mensaje):
        self.errores.append(ErrorX("Semántico", linea, mensaje))

    def declarar(self, nombre, clase, tipo, linea):
        if nombre in self.ambitos[-1]:
            previo = self.ambitos[-1][nombre]
            self.error(linea, f"la variable '{nombre}' ya se declaró en la línea {previo.linea}.")
            return
        s = Simbolo(nombre, clase, tipo, self.nombres_ambito[-1], linea)
        self.ambitos[-1][nombre] = s
        self.tabla.append(s)

    def buscar(self, nombre):
        for ambito in reversed(self.ambitos):
            if nombre in ambito:
                return ambito[nombre]
        return None

    def analizar(self, programa, funciones_biblioteca=()):
        for f in funciones_biblioteca:
            self.registrar_funcion(f, "biblioteca")
        for s in programa.sentencias:
            if isinstance(s, Funcion):
                self.registrar_funcion(s, "programa")
        for f in funciones_biblioteca:
            self.visitar_funcion(f)
        for s in programa.sentencias:
            self.visitar(s)
        return self.errores

    def registrar_funcion(self, f, origen):
        if f.nombre in self.funciones:
            self.error(f.linea, f"la función {f.nombre} ya existe.")
            return
        self.funciones[f.nombre] = f
        params = ", ".join(f"<{t}> {n}" for t, n in f.parametros)
        self.tabla.append(Simbolo(f.nombre, "función", "?", origen, f.linea, f"| {params} |"))

    def visitar(self, nodo):
        metodo = getattr(self, "visitar_" + type(nodo).__name__.lower())
        return metodo(nodo)

    def visitar_bloque(self, nodo):
        for s in nodo.sentencias:
            self.visitar(s)

    def visitar_declaracion(self, nodo):
        if nodo.valor is not None:
            t = self.tipo_de(nodo.valor)
            if not compatible(nodo.tipo, t):
                self.error(nodo.linea, f"no se puede guardar un valor {NOMBRE_TIPO[t]} "
                                       f"en '{nodo.nombre}', que es {NOMBRE_TIPO[nodo.tipo]}.")
        self.declarar(nodo.nombre, "variable", nodo.tipo, nodo.linea)

    def visitar_asignacion(self, nodo):
        t = self.tipo_de(nodo.valor)
        s = self.buscar(nodo.nombre)
        if s is None:
            self.error(nodo.linea, f"la variable '{nodo.nombre}' no está declarada. "
                                   f"Declárala con su tipo, por ejemplo: <E> {nodo.nombre} : 0")
        elif not compatible(s.tipo, t):
            self.error(nodo.linea, f"no se puede guardar un valor {NOMBRE_TIPO[t]} "
                                   f"en '{nodo.nombre}', que es {NOMBRE_TIPO[s.tipo]}.")

    def revisar_condicion(self, cond, palabra, linea):
        t = self.tipo_de(cond)
        if t not in ("L", "?"):
            self.error(linea, f"la condición de '{palabra}' debe ser una comparación (>, <, =).")

    def visitar_si(self, nodo):
        self.revisar_condicion(nodo.condicion, "si", nodo.linea)
        self.visitar(nodo.bloque)

    def visitar_mientras(self, nodo):
        self.revisar_condicion(nodo.condicion, "mientras", nodo.linea)
        self.visitar(nodo.bloque)

    def visitar_funcion(self, nodo):
        if len(self.ambitos) > 1:
            self.error(nodo.linea, "no se puede declarar una función dentro de otro bloque.")
            return
        self.ambitos.append({})
        self.nombres_ambito.append(nodo.nombre)
        anterior, self.funcion_actual = self.funcion_actual, nodo
        for tipo, nombre in nodo.parametros:
            self.declarar(nombre, "parámetro", tipo, nodo.linea)
        self.visitar(nodo.bloque)
        self.funcion_actual = anterior
        self.ambitos.pop()
        self.nombres_ambito.pop()

    def visitar_retorno(self, nodo):
        if self.funcion_actual is None:
            self.error(nodo.linea, "~ret solo se puede usar dentro de una función.")
        self.tipo_de(nodo.valor)

    def visitar_imprimir(self, nodo):
        for a in nodo.argumentos:
            self.tipo_de(a)

    def visitar_leer(self, nodo):
        self.tipo_de(nodo)

    def visitar_llamada(self, nodo):
        self.tipo_de(nodo)

    def tipo_de(self, nodo):
        t = self._tipo(nodo)
        nodo.tipo_dato = t
        return t

    def _tipo(self, nodo):
        if isinstance(nodo, Literal):
            return nodo.tipo
        if isinstance(nodo, Variable):
            s = self.buscar(nodo.nombre)
            if s is None:
                self.error(nodo.linea, f"la variable '{nodo.nombre}' se usa pero no está declarada.")
                return "?"
            return s.tipo
        if isinstance(nodo, Leer):
            if isinstance(nodo.mensaje, Imprimir):
                self.visitar_imprimir(nodo.mensaje)
            elif nodo.mensaje is not None:
                self.tipo_de(nodo.mensaje)
            return "?"
        if isinstance(nodo, Imprimir):
            self.visitar_imprimir(nodo)
            return "?"
        if isinstance(nodo, Llamada):
            for a in nodo.argumentos:
                self.tipo_de(a)
            f = self.funciones.get(nodo.nombre)
            if f is None:
                self.error(nodo.linea, f"la función {nodo.nombre} no existe.")
                return "?"
            if len(nodo.argumentos) != len(f.parametros):
                self.error(nodo.linea, f"{nodo.nombre} recibe {len(f.parametros)} valor(es) "
                                       f"y se le mandaron {len(nodo.argumentos)}.")
            else:
                for a, (tipo, nombre) in zip(nodo.argumentos, f.parametros):
                    if not compatible(tipo, a.tipo_dato):
                        self.error(nodo.linea, f"el parámetro '{nombre}' de {nodo.nombre} es "
                                               f"{NOMBRE_TIPO[tipo]} y recibió {NOMBRE_TIPO[a.tipo_dato]}.")
            return "?"
        if isinstance(nodo, Unaria):
            t = self.tipo_de(nodo.expresion)
            if nodo.operador == "!":
                if t not in ("L", "?"):
                    self.error(nodo.linea, "'!' solo se puede usar con una comparación.")
                return "L"
            if t not in NUMEROS and t != "?":
                self.error(nodo.linea, f"no se puede poner signo negativo a un valor {NOMBRE_TIPO[t]}.")
            return t
        if isinstance(nodo, Binaria):
            a, b = self.tipo_de(nodo.izquierda), self.tipo_de(nodo.derecha)
            op = nodo.operador
            if op == "&":
                if a not in ("L", "?") or b not in ("L", "?"):
                    self.error(nodo.linea, "'&' une dos comparaciones, por ejemplo: x > 1 & x < 9")
                return "L"
            if op in "<>":
                if not ((a in NUMEROS | {"?"} and b in NUMEROS | {"?"})
                        or (a in TEXTOS | {"?"} and b in TEXTOS | {"?"})):
                    self.error(nodo.linea, f"no se puede comparar {NOMBRE_TIPO[a]} con {NOMBRE_TIPO[b]}.")
                return "L"
            if op == "=":
                if "?" not in (a, b) and not ((a in NUMEROS and b in NUMEROS) or
                                              (a in TEXTOS and b in TEXTOS) or a == b):
                    self.error(nodo.linea, f"no se puede comparar {NOMBRE_TIPO[a]} con {NOMBRE_TIPO[b]}.")
                return "L"
            if op == "+" and (a in TEXTOS or b in TEXTOS):
                return "S"
            if "L" in (a, b) or (op != "+" and (a in TEXTOS or b in TEXTOS)):
                malo = a if a not in NUMEROS else b
                self.error(nodo.linea, f"no se puede usar '{op}' con un valor {NOMBRE_TIPO[malo]}.")
                return "?"
            if "?" in (a, b):
                return "?"
            if op == "/":
                return "D"
            if op == "\\":
                if a != "E" or b != "E":
                    self.error(nodo.linea, "el módulo '\\' solo funciona con enteros.")
                return "E"
            return "E" if a == b == "E" else "D"
        return "?"


# =====================================================================
# FUNCIÓN PRINCIPAL: corre las tres fases
# =====================================================================
class Resultado:
    def __init__(self):
        self.tokens, self.errores, self.ast = [], [], None
        self.tabla, self.funciones_biblioteca = [], []

    @property
    def correcto(self):
        return not self.errores


def buscar_biblioteca(nombre, carpeta_programa):
    for carpeta in (carpeta_programa, os.path.dirname(os.path.abspath(__file__))):
        if carpeta:
            ruta = os.path.join(carpeta, nombre)
            if os.path.isfile(ruta):
                return ruta
    return None


def cargar_biblioteca(ruta):
    """Lee un archivo .x de biblioteca y regresa sus funciones."""
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
    tokens, errores = lexer(texto)
    if errores:
        raise errores[0]
    programa = Parser(tokens, es_biblioteca=True).parse()
    funciones = []
    for s in programa.sentencias:
        if not isinstance(s, Funcion):
            raise ErrorX("Sintáctico", s.linea, f"la biblioteca {os.path.basename(ruta)} solo puede tener funciones.")
        funciones.append(s)
    return funciones


def compilar(codigo, carpeta_programa=None):
    """Corre léxico -> sintáctico -> semántico y regresa un Resultado."""
    r = Resultado()

    # 1. Léxico
    r.tokens, r.errores = lexer(codigo)
    if r.errores:
        return r

    # 2. Sintáctico
    try:
        r.ast = Parser(r.tokens).parse()
    except ErrorX as e:
        r.errores = [e]
        return r

    # Biblioteca de 'use' (se mantiene en .x)
    ruta = buscar_biblioteca(r.ast.uso.archivo, carpeta_programa)
    if ruta is None:
        r.errores = [ErrorX("Semántico", r.ast.uso.linea,
                            f"no se encontró la biblioteca '{r.ast.uso.archivo}'.")]
        return r
    try:
        r.funciones_biblioteca = cargar_biblioteca(ruta)
    except ErrorX as e:
        r.errores = [ErrorX(e.fase, e.linea, f"en la biblioteca {r.ast.uso.archivo}: {e.mensaje}")]
        return r

    # 3. Semántico
    sem = Semantico()
    r.errores = sem.analizar(r.ast, r.funciones_biblioteca)
    r.tabla = sem.tabla
    return r
