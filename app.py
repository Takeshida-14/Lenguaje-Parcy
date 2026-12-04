import os
import time
from flask import Flask, render_template, request, jsonify
from analizador import compilar, ErrorX, Nodo
from interprete import Interprete, GeneradorPython, texto

app = Flask(__name__)
CARPETA = os.path.dirname(os.path.abspath(__file__))
CARPETA_EJEMPLOS = os.path.join(CARPETA, "ejemplos")


def serializar_ast(nodo):
    if nodo is None:
        return None
    nombre = type(nodo).__name__
    desc = {
        "Programa": "Programa",
        "Uso": f"use {getattr(nodo, 'archivo', '')}",
        "Bloque": "Bloque -> <-",
        "Declaracion": f"Declaración <{getattr(nodo, 'tipo', '')}> {getattr(nodo, 'nombre', '')}",
        "Asignacion": f"Asignación {getattr(nodo, 'nombre', '')} :",
        "Si": "si",
        "Mientras": "mientras",
        "Funcion": f"Función ^{getattr(nodo, 'nombre', '')}^",
        "Retorno": "~ret",
        "Imprimir": "~imp",
        "Leer": "~esc",
        "Llamada": f"Llamada {getattr(nodo, 'nombre', '')}",
        "Literal": f"Literal {getattr(nodo, 'valor', '')!r}",
        "Variable": f"Variable {getattr(nodo, 'nombre', '')}",
        "Binaria": f"Operación '{getattr(nodo, 'operador', '')}'",
        "Unaria": f"Operación '{getattr(nodo, 'operador', '')}'",
    }.get(nombre, nombre)

    if getattr(nodo, "tipo_dato", None) and nombre not in ("Declaracion",):
        if nodo.tipo_dato in "EDSC":
            desc += f" → <{nodo.tipo_dato}>"
    if nombre == "Funcion":
        desc += " | " + ", ".join(f"<{t}> {p}" for t, p in nodo.parametros) + " |"

    hijos = []
    for campo, valor in vars(nodo).items():
        if campo in ("linea", "tipo_dato"):
            continue
        if isinstance(valor, Nodo):
            h = serializar_ast(valor)
            h["etiqueta"] = f"{campo}: {h['etiqueta']}"
            hijos.append(h)
        elif isinstance(valor, list):
            for v in valor:
                if isinstance(v, Nodo):
                    hijos.append(serializar_ast(v))

    return {"etiqueta": desc, "linea": nodo.linea or "", "hijos": hijos}


@app.route("/")
def index():
    ejemplos = []
    if os.path.isdir(CARPETA_EJEMPLOS):
        for f in sorted(os.listdir(CARPETA_EJEMPLOS)):
            if f.endswith((".cy", ".x")):
                ext_len = 3 if f.endswith(".cy") else 2
                nombre = f[:-ext_len].split("_", 1)[-1].replace("_", " ").capitalize()
                ejemplos.append({"archivo": f, "nombre": nombre})
    return render_template("index.html", ejemplos=ejemplos)


@app.route("/api/ejemplo/<archivo>")
def obtener_ejemplo(archivo):
    ruta = os.path.join(CARPETA_EJEMPLOS, os.path.basename(archivo))
    if os.path.isfile(ruta):
        with open(ruta, encoding="utf-8") as f:
            return jsonify({"codigo": f.read()})
    return jsonify({"error": "No encontrado"}), 404


@app.route("/api/ejecutar", methods=["POST"])
def api_ejecutar():
    datos = request.json
    codigo = datos.get("codigo", "")
    solo_analizar = datos.get("solo_analizar", False)
    entradas = list(datos.get("entradas", []))

    inicio = time.perf_counter()
    r = compilar(codigo, CARPETA)

    tokens_json = [
        {"n": i, "linea": t.linea, "col": t.columna, "tipo": t.tipo, "valor": t.valor}
        for i, t in enumerate(r.tokens, 1)
    ]
    errores_json = [{"fase": e.fase, "linea": e.linea, "mensaje": e.mensaje} for e in r.errores]
    ast_json = serializar_ast(r.ast)

    if r.errores:
        return jsonify({
            "exito": False, "tokens": tokens_json, "errores": errores_json,
            "ast": ast_json, "simbolos": [], "python": "", "salida": []
        })

    try:
        codigo_py = GeneradorPython().generar(r.ast, r.funciones_biblioteca)
    except Exception as e:
        codigo_py = f"# Error generando Python: {e}"

    salida_consola = []
    memoria = None

    if not solo_analizar:
        def leer_web(mensaje):
            if entradas:
                val = entradas.pop(0)
                salida_consola.append({"tipo": "entrada", "texto": f"« {val}"})
                return val
            raise ErrorX("de Ejecución", 0, "Faltan valores en 'Entradas para ~esc()' abajo del editor.")

        interprete = Interprete(
            salida=lambda t: salida_consola.append({"tipo": "salida", "texto": t}),
            entrada=leer_web
        )
        try:
            memoria = interprete.ejecutar_programa(r.ast, r.funciones_biblioteca)
        except ErrorX as e:
            errores_json.append({"fase": e.fase, "linea": e.linea, "mensaje": e.mensaje})
        except RecursionError:
            errores_json.append({"fase": "de Ejecución", "linea": 0, "mensaje": "Recursión infinita."})

    biblioteca = {f.nombre for f in r.funciones_biblioteca}
    simbolos_json = []
    for s in r.tabla:
        if s.ambito in biblioteca:
            continue
        if s.clase == "función":
            simbolos_json.append({"nombre": s.nombre, "clase": s.clase, "tipo": "—", "ambito": s.ambito, "linea": s.linea, "valor": s.extra})
        else:
            val = ""
            if memoria and s.ambito == "global" and s.nombre in memoria:
                val = texto(memoria[s.nombre][1])
                if memoria[s.nombre][0] in ("S", "C"):
                    val = f'"{val}"'
            simbolos_json.append({"nombre": s.nombre, "clase": s.clase, "tipo": f"<{s.tipo}>", "ambito": s.ambito, "linea": s.linea, "valor": val})

    ms = round((time.perf_counter() - inicio) * 1000)
    return jsonify({
        "exito": len(errores_json) == 0,
        "ms": ms,
        "tokens": tokens_json,
        "errores": errores_json,
        "ast": ast_json,
        "simbolos": simbolos_json,
        "python": codigo_py,
        "salida": salida_consola
    })


if __name__ == "__main__":
    app.run(debug=True)