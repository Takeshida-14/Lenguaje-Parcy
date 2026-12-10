"""
INTÉRPRETE Y GENERADOR DE CÓDIGO DEL LENGUAJE PARCY
    4. Generación de código -> class GeneradorPython : AST -> código equivalente en Python
    5. Ejecución            -> class Interprete      : recorre el AST y ejecuta el programa
"""

from analizador import (
    ErrorX, Programa, Bloque, Declaracion, Asignacion, Si, Mientras, Funcion, Retorno,
    Imprimir, Leer, Llamada, Literal, Variable, Binaria, Unaria, MAX_ENTERO, MAX_RACIONAL,
)

LIMITE_CICLO = 10000
LIMITE_LLAMADAS = 100


def texto(valor):
    if isinstance(valor, bool):
        return "verdadero" if valor else "falso"
    if isinstance(valor, float):
        s = f"{valor:.3f}".rstrip("0")
        return s + "0" if s.endswith(".") else s
    return str(valor)


class SenalRetorno(Exception):
    def __init__(self, valor):
        super().__init__()
        self.valor = valor


class Interprete:
    def __init__(self, salida=print, entrada=input):
        self.salida = salida
        self.entrada = entrada
        self.globales = {}
        self.pila = [self.globales]
        self.funciones = {}
        self.profundidad = 0
        self.ultimo_mensaje = ""

    def error(self, linea, mensaje):
        raise ErrorX("de Ejecución", linea, mensaje)

    def buscar(self, nombre, linea):
        for ambito in (self.pila[-1], self.globales):
            if nombre in ambito:
                return ambito[nombre]
        self.error(linea, f"la variable '{nombre}' no existe.")

    def convertir(self, tipo, valor, linea, nombre):
        if valor is None:
            self.error(linea, f"no hay valor para guardar en '{nombre}' (la función no usó ~ret).")
        if tipo in ("E", "D") and isinstance(valor, str):
            try:
                valor = int(valor) if tipo == "E" else float(valor)
            except ValueError:
                esperado = "un entero" if tipo == "E" else "un número racional"
                self.error(linea, f"'{valor}' no es {esperado} (variable '{nombre}').")
        if tipo == "E":
            if isinstance(valor, bool) or not isinstance(valor, int):
                if isinstance(valor, float) and valor.is_integer():
                    valor = int(valor)
                else:
                    self.error(linea, f"'{nombre}' es <E> entero y recibió {texto(valor)}.")
            if abs(valor) > MAX_ENTERO:
                self.error(linea, f"{valor} no cabe en '{nombre}': los enteros llegan hasta {MAX_ENTERO}.")
        elif tipo == "D":
            if isinstance(valor, bool) or not isinstance(valor, (int, float)):
                self.error(linea, f"'{nombre}' es <D> racional y recibió '{texto(valor)}'.")
            valor = round(float(valor), 3)
            if abs(valor) > MAX_RACIONAL:
                self.error(linea, f"{texto(valor)} no cabe en '{nombre}': los racionales llegan hasta {MAX_RACIONAL}.")
        elif tipo == "S":
            valor = texto(valor)
        elif tipo == "C":
            valor = texto(valor)
            if len(valor) != 1:
                self.error(linea, f"'{nombre}' es <C> y solo guarda un carácter, recibió '{valor}'.")
        return valor

    def ejecutar_programa(self, programa, funciones_biblioteca=()):
        for f in list(funciones_biblioteca) + [s for s in programa.sentencias if isinstance(s, Funcion)]:
            self.funciones[f.nombre] = f
        for s in programa.sentencias:
            self.ejecutar(s)
        return self.globales

    def ejecutar(self, nodo):
        if isinstance(nodo, Bloque):
            for s in nodo.sentencias:
                self.ejecutar(s)
        elif isinstance(nodo, Declaracion):
            valor = self.evaluar(nodo.valor) if nodo.valor is not None else self.por_defecto(nodo.tipo)
            self.pila[-1][nodo.nombre] = [nodo.tipo, self.convertir(nodo.tipo, valor, nodo.linea, nodo.nombre)]
        elif isinstance(nodo, Asignacion):
            celda = self.buscar(nodo.nombre, nodo.linea)
            celda[1] = self.convertir(celda[0], self.evaluar(nodo.valor), nodo.linea, nodo.nombre)
        elif isinstance(nodo, Si):
            if self.condicion(nodo.condicion):
                self.ejecutar(nodo.bloque)
        elif isinstance(nodo, Mientras):
            vueltas = 0
            while self.condicion(nodo.condicion):
                self.ejecutar(nodo.bloque)
                vueltas += 1
                if vueltas >= LIMITE_CICLO:
                    self.error(nodo.linea, f"el ciclo dio más de {LIMITE_CICLO} vueltas; parece infinito.")
        elif isinstance(nodo, Funcion):
            pass
        elif isinstance(nodo, Retorno):
            raise SenalRetorno(self.evaluar(nodo.valor))
        elif isinstance(nodo, Imprimir):
            self.imprimir(nodo)
        else:
            self.evaluar(nodo, necesita_valor=False)

    @staticmethod
    def por_defecto(tipo):
        return {"E": 0, "D": 0.0, "S": "", "C": " "}[tipo]

    def condicion(self, nodo):
        valor = self.evaluar(nodo)
        if not isinstance(valor, bool):
            self.error(nodo.linea, "la condición no dio verdadero ni falso.")
        return valor

    def imprimir(self, nodo):
        linea = "".join(texto(self.evaluar(a)) for a in nodo.argumentos)
        self.ultimo_mensaje = linea
        self.salida(linea)

    def evaluar(self, nodo, necesita_valor=True):
        if isinstance(nodo, Literal):
            return nodo.valor
        if isinstance(nodo, Variable):
            return self.buscar(nodo.nombre, nodo.linea)[1]
        if isinstance(nodo, Leer):
            mensaje = ""
            if isinstance(nodo.mensaje, Imprimir):
                self.imprimir(nodo.mensaje)
                mensaje = self.ultimo_mensaje
            elif nodo.mensaje is not None:
                mensaje = texto(self.evaluar(nodo.mensaje))
            valor = self.entrada(mensaje or self.ultimo_mensaje)
            if valor is None:
                self.error(nodo.linea, "se canceló la lectura de datos.")
            return valor.strip()
        if isinstance(nodo, Llamada):
            valor = self.llamar(nodo)
            if valor is None and necesita_valor:
                self.error(nodo.linea, f"la función {nodo.nombre} no regresó ningún valor (falta ~ret).")
            return valor
        if isinstance(nodo, Unaria):
            v = self.evaluar(nodo.expresion)
            if nodo.operador == "!":
                return not v
            return -self.numero(v, nodo.linea)
        if isinstance(nodo, Binaria):
            return self.operar(nodo)
        self.error(nodo.linea, "expresión desconocida.")

    def numero(self, valor, linea):
        if isinstance(valor, str):
            try:
                return int(valor)
            except ValueError:
                try:
                    return float(valor)
                except ValueError:
                    self.error(linea, f"'{valor}' no es un número.")
        return valor

    def operar(self, nodo):
        op = nodo.operador
        a = self.evaluar(nodo.izquierda)
        if op == "&":
            return bool(a) and bool(self.evaluar(nodo.derecha))
        b = self.evaluar(nodo.derecha)

        if op == "+" and (nodo.izquierda.tipo_dato in ("S", "C") or nodo.derecha.tipo_dato in ("S", "C")):
            return texto(a) + texto(b)
        if op == "=":
            if isinstance(a, str) != isinstance(b, str):
                a, b = self.numero(a, nodo.linea), self.numero(b, nodo.linea)
            return a == b
        if op in "<>" and isinstance(a, str) and isinstance(b, str) and                 nodo.izquierda.tipo_dato in ("S", "C"):
            return a < b if op == "<" else a > b

        a, b = self.numero(a, nodo.linea), self.numero(b, nodo.linea)
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op in ("/", "\\") and b == 0:
            self.error(nodo.linea, "no se puede dividir entre cero.")
        if op == "/":
            return a / b
        if op == "\\":
            return a % b
        if op == "<":
            return a < b
        if op == ">":
            return a > b
        self.error(nodo.linea, f"operador desconocido '{op}'.")

    def llamar(self, nodo):
        f = self.funciones.get(nodo.nombre)
        if f is None:
            self.error(nodo.linea, f"la función {nodo.nombre} no existe.")
        argumentos = [self.evaluar(a) for a in nodo.argumentos]
        if self.profundidad >= LIMITE_LLAMADAS:
            self.error(nodo.linea, f"demasiadas llamadas seguidas a {nodo.nombre} (máximo {LIMITE_LLAMADAS}).")

        local = {}
        for (tipo, nombre), valor in zip(f.parametros, argumentos):
            local[nombre] = [tipo, self.convertir(tipo, valor, nodo.linea, nombre)]
        self.pila.append(local)
        self.profundidad += 1
        try:
            self.ejecutar(f.bloque)
            return None
        except SenalRetorno as r:
            return r.valor
        finally:
            self.pila.pop()
            self.profundidad -= 1


class GeneradorPython:
    """Traduce el programa Parcy a un programa de Python que hace lo mismo."""

    CONVERSION = {"E": "int", "D": "float", "S": "str", "C": "str"}

    def generar(self, programa, funciones_biblioteca=()):
        lineas = [
            f"# Código generado a partir de un programa en lenguaje Parcy ({programa.uso.archivo})",
            "",
            "def _texto(v):",
            "    if isinstance(v, bool):",
            "        return 'verdadero' if v else 'falso'",
            "    if isinstance(v, float):",
            "        s = f'{v:.3f}'.rstrip('0')",
            "        return s + '0' if s.endswith('.') else s",
            "    return str(v)",
            "",
        ]
        usadas = self.funciones_usadas(programa)
        for f in funciones_biblioteca:
            if f.nombre in usadas:
                lineas += self.sentencia(f, 0) + [""]
        for s in programa.sentencias:
            if isinstance(s, Funcion):
                lineas += self.sentencia(s, 0) + [""]
        cuerpo = [s for s in programa.sentencias if not isinstance(s, Funcion)]
        for s in cuerpo:
            lineas += self.sentencia(s, 0)
        return "\n".join(lineas) + "\n"

    def funciones_usadas(self, nodo, encontradas=None):
        encontradas = set() if encontradas is None else encontradas
        if isinstance(nodo, Llamada):
            encontradas.add(nodo.nombre)
        for valor in vars(nodo).values():
            hijos = valor if isinstance(valor, list) else [valor]
            for h in hijos:
                if isinstance(h, (Programa, Bloque, Declaracion, Asignacion, Si, Mientras, Funcion,
                                  Retorno, Imprimir, Leer, Llamada, Binaria, Unaria)):
                    self.funciones_usadas(h, encontradas)
        return encontradas

    def bloque(self, bloque, nivel):
        lineas = []
        for s in bloque.sentencias:
            lineas += self.sentencia(s, nivel)
        return lineas or ["    " * nivel + "pass"]

    def sentencia(self, s, nivel):
        sp = "    " * nivel
        if isinstance(s, Declaracion):
            if s.valor is None:
                valor = {"E": "0", "D": "0.0", "S": "''", "C": "' '"}[s.tipo]
            else:
                valor = self.expr(s.valor)
                if s.valor.tipo_dato == "?" or (s.tipo == "D" and s.valor.tipo_dato == "E"):
                    valor = f"{self.CONVERSION[s.tipo]}({valor})"
            return [f"{sp}{s.nombre} = {valor}"]
        if isinstance(s, Asignacion):
            return [f"{sp}{s.nombre} = {self.expr(s.valor)}"]
        if isinstance(s, Si):
            return [f"{sp}if {self.expr(s.condicion)}:"] + self.bloque(s.bloque, nivel + 1)
        if isinstance(s, Mientras):
            return [f"{sp}while {self.expr(s.condicion)}:"] + self.bloque(s.bloque, nivel + 1)
        if isinstance(s, Funcion):
            params = ", ".join(n for _, n in s.parametros)
            conversiones = [f"{sp}    {n} = {self.CONVERSION[t]}({n})" for t, n in s.parametros]
            return [f"{sp}def {s.nombre}({params}):"] + conversiones + self.bloque(s.bloque, nivel + 1)
        if isinstance(s, Retorno):
            return [f"{sp}return {self.expr(s.valor)}"]
        if isinstance(s, Imprimir):
            return [f"{sp}{self.imprimir(s)}"]
        return [f"{sp}{self.expr(s)}"]

    def imprimir(self, s):
        partes = ", ".join(f"_texto({self.expr(a)})" for a in s.argumentos)
        return f"print({partes}, sep='')" if partes else "print()"

    def expr(self, e):
        if isinstance(e, Literal):
            return repr(e.valor)
        if isinstance(e, Variable):
            return e.nombre
        if isinstance(e, Llamada):
            return f"{e.nombre}({', '.join(self.expr(a) for a in e.argumentos)})"
        if isinstance(e, Leer):
            if isinstance(e.mensaje, Imprimir):
                partes = " + ".join(f"_texto({self.expr(a)})" for a in e.mensaje.argumentos)
                return f"input({partes} + '\\n')" if partes else "input()"
            if e.mensaje is not None:
                return f"input(_texto({self.expr(e.mensaje)}))"
            return "input()"
        if isinstance(e, Unaria):
            return f"(not {self.expr(e.expresion)})" if e.operador == "!" else f"(-{self.expr(e.expresion)})"
        if isinstance(e, Binaria):
            a, b = self.expr(e.izquierda), self.expr(e.derecha)
            op = e.operador
            if op == "+" and "S" in (e.tipo_dato,):
                return f"(_texto({a}) + _texto({b}))"
            simbolo = {"=": "==", "&": "and", "\\": "%"}.get(op, op)
            return f"({a} {simbolo} {b})"
        return "None"
