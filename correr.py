"""
Corre un programa .cy (o .x) del lenguaje Parcy desde la terminal, sin abrir el editor.
Uso:   python correr.py ejemplos/05_funciones.cy
"""
import os
import sys

from analizador import compilar, ErrorX
from interprete import Interprete


def main():
    if len(sys.argv) != 2:
        print("Uso: python correr.py archivo.cy")
        return
    ruta = sys.argv[1]
    with open(ruta, encoding="utf-8") as f:
        codigo = f.read()
    r = compilar(codigo, os.path.dirname(os.path.abspath(ruta)))
    if r.errores:
        for e in r.errores:
            print(e)
        return
    try:
        Interprete(entrada=lambda mensaje: input("> ")).ejecutar_programa(r.ast, r.funciones_biblioteca)
    except ErrorX as e:
        print(e)


if __name__ == "__main__":
    main()
