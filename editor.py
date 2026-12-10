"""
EDITOR DEL LENGUAJE PARCY
Editor de texto para escribir, guardar (.cy), compilar y ejecutar programas de Parcy.

Ejecutar con:   python editor.py
(solo usa Tkinter, que ya viene con Python)
"""

import os
import re
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

from analizador import compilar, ErrorX, Nodo
from interprete import Interprete, GeneradorPython, texto

CARPETA = os.path.dirname(os.path.abspath(__file__))
CARPETA_EJEMPLOS = os.path.join(CARPETA, "ejemplos")

# Paleta morada oscura (Dark Purple Theme)
MORADO_OSCURO = "#241734"      # Barras superiores, encabezados y barra de estado
MORADO = "#6b3fa0"             # Botón principal, pestaña activa y acentos
MORADO_HOVER = "#8252bd"       # Hover de botones
MORADO_CLARO = "#35244a"       # Paneles secundarios, bordes y números de línea
FONDO = "#1a1126"              # Fondo general de la ventana
FONDO_EDITOR = "#140d1d"       # Fondo del área de código y consola
FONDO_TABLA = "#1e152b"        # Fondo de las tablas
TINTA = "#ece4f5"              # Texto principal claro
GRIS = "#9c8ab3"               # Texto secundario / números de línea inactivos
VERDE = "#69db7c"              # Cadenas y mensajes de éxito
ROJO = "#ff6b6b"               # Errores
AZUL = "#74c0fc"               # Acciones (~imp, ~esc, ~ret) y entradas

FUENTE_CODIGO = ("Consolas", 13)

PROGRAMA_NUEVO = 'use principal.x\n\n~imp("Hola mundo desde Parcy")\n'

# Colores del resaltado de sintaxis adaptados al tema oscuro
RESALTADO = [
    ("operador",  r"[+\-*/\\<>=&!:|,]",                       "#b197fc", False),
    ("numero",    r"\b\d+(?:\.\d+)?\b",                        "#f783ac", False),
    ("funcion",   r"\^[A-Z][A-Z0-9_]*\^|\b[A-Z][A-Z0-9_]*\b", "#ffa94d", True),
    ("bloque",    r"->|<-",                                    "#da77f2", True),
    ("tipo",      r"<[ESDC]>",                                 "#66d9e8", True),
    ("reservada", r"\b(?:use|si|mientras)\b",                  "#e599f7", True),
    ("accion",    r"~(?:imp|esc|ret)\b",                       AZUL, True),
    ("archivo",   r"\b\w+\.(?:x|cy)\b",                      "#ffd8a8", False),
    ("cadena",    r'"[^"\n]*"?|\'[^\'\n]\'',                   VERDE, False),
]

MANUAL = """MANUAL DEL LENGUAJE PARCY

ESTRUCTURA
  Todo programa empieza con la biblioteca .x que usa:
      use principal.x
  Cada acción termina con un salto de línea.
  Los bloques se abren con ->  y se cierran con <-
  Los programas guardados llevan la extensión .cy

TIPOS DE DATOS
  <E>  entero      hasta 999
  <D>  racional     hasta 999.999
  <S>  cadena      "hola"
  <C>  carácter    'a'

VARIABLES (nombres en minúsculas)
  <E> edad : 25                   declarar con valor
  <D> precio : 10.5, iva : 1.6    varias en una línea
  <E> a, b, c                     declarar sin valor (quedan en 0)
  edad : edad + 1                 asignar
  a : 1, b : 2                    varias asignaciones en una línea

IMPRIMIR Y LEER
  ~imp("Hola ", nombre)           imprime todo junto
  <E> x : ~esc()                  lee un valor
  <E> x : ~esc(~imp("Dame un número"))   muestra un mensaje y lee

CONDICIONAL
  si | edad > 17 | ->
      ~imp("Mayor de edad")
  <-

CICLO
  mientras | i < 10 | ->
      i : i + 1
  <-

FUNCIONES (nombres en MAYÚSCULAS)
  ^DOBLE^ | <E> x | ->
      ~ret x * 2
  <-
  ~imp(DOBLE | 5 |)
  ~imp("resultado: ", DOBLE | 3 |)

OPERADORES
  +  -  *  /     suma, resta, multiplicación, división
  \\              módulo (residuo)
  >  <  =        mayor, menor, igual
  &              y
  !              negación
  +              también une cadenas: "Hola " + nombre

BIBLIOTECA principal.x
  DOBLE | n |   CUADRADO | n |   MAYOR | a, b |   MENOR | a, b |
  ABSOLUTO | n |   ES_PAR | n |

ATAJOS
  F5 ejecutar · F6 solo analizar · Ctrl+N nuevo · Ctrl+O abrir
  Ctrl+S guardar (.cy) · Ctrl+ más / menos tamaño de letra
"""


# =====================================================================
# ÁREA DE CÓDIGO CON NÚMEROS DE LÍNEA Y COLORES
# =====================================================================
class AreaCodigo(tk.Frame):

    def __init__(self, padre, al_cambiar):
        super().__init__(padre, bg=FONDO_EDITOR)
        self.al_cambiar = al_cambiar
        self.lineas_error = set()
        self.tam_fuente = FUENTE_CODIGO[1]
        self.trabajo_resaltado = None

        self.numeros = tk.Canvas(self, width=48, bg=MORADO_CLARO, highlightthickness=0)
        self.numeros.pack(side="left", fill="y")
        self.barra = ttk.Scrollbar(self, orient="vertical")
        self.barra.pack(side="right", fill="y")
        self.texto = tk.Text(self, wrap="none", undo=True, font=FUENTE_CODIGO, bg=FONDO_EDITOR,
                             fg=TINTA, insertbackground="#e599f7", relief="flat", padx=8, pady=6,
                             selectbackground=MORADO, selectforeground="white", tabs=("1c",))
        self.texto.pack(side="left", fill="both", expand=True)
        self.texto.config(yscrollcommand=self._desplazar)
        self.barra.config(command=self._mover_vista)

        for nombre, _, color, negrita in RESALTADO:
            self.texto.tag_configure(nombre, foreground=color,
                                     font=(FUENTE_CODIGO[0], self.tam_fuente, "bold") if negrita else None)
        self.texto.tag_configure("linea_actual", background="#211630")
        self.texto.tag_configure("linea_error", background="#4a1c28")
        self.texto.tag_lower("linea_actual")

        self.texto.bind("<KeyRelease>", self._tecla)
        self.texto.bind("<ButtonRelease-1>", lambda e: self._actualizar_vista())
        self.texto.bind("<Return>", self._enter)
        self.texto.bind("<Tab>", self._tabulador)
        self.texto.bind("<Configure>", lambda e: self.dibujar_numeros())
        self.texto.bind("<MouseWheel>", lambda e: self.after(10, self.dibujar_numeros))

    def obtener(self):
        return self.texto.get("1.0", "end-1c")

    def poner(self, contenido):
        self.texto.delete("1.0", "end")
        self.texto.insert("1.0", contenido)
        self.texto.edit_reset()
        self.texto.mark_set("insert", "1.0")
        self.limpiar_errores()
        self.resaltar()
        self._actualizar_vista()

    def posicion(self):
        linea, col = self.texto.index("insert").split(".")
        return int(linea), int(col) + 1

    def ir_a_linea(self, linea):
        self.texto.mark_set("insert", f"{linea}.0")
        self.texto.see(f"{linea}.0")
        self.texto.focus_set()
        self._actualizar_vista()

    def cambiar_tamano(self, delta):
        self.tam_fuente = max(8, min(30, self.tam_fuente + delta))
        self.texto.config(font=(FUENTE_CODIGO[0], self.tam_fuente))
        for nombre, _, color, negrita in RESALTADO:
            if negrita:
                self.texto.tag_configure(nombre, font=(FUENTE_CODIGO[0], self.tam_fuente, "bold"))
        self.dibujar_numeros()

    def marcar_errores(self, lineas):
        self.limpiar_errores()
        self.lineas_error = set(lineas)
        for n in self.lineas_error:
            self.texto.tag_add("linea_error", f"{n}.0", f"{n}.0 lineend+1c")
        self.dibujar_numeros()

    def limpiar_errores(self):
        self.lineas_error = set()
        self.texto.tag_remove("linea_error", "1.0", "end")
        self.dibujar_numeros()

    def _tecla(self, evento):
        if evento.keysym == "minus":
            self._quitar_sangria_cierre()
        self._actualizar_vista()
        if self.trabajo_resaltado:
            self.after_cancel(self.trabajo_resaltado)
        self.trabajo_resaltado = self.after(150, self.resaltar)
        if evento.keysym not in ("Up", "Down", "Left", "Right", "Home", "End", "Prior", "Next"):
            self.al_cambiar()

    def _enter(self, _evento):
        linea = self.texto.get("insert linestart", "insert")
        sangria = re.match(r"[ \t]*", linea).group()
        if linea.rstrip().endswith("->"):
            sangria += "    "
        self.texto.insert("insert", "\n" + sangria)
        self.texto.see("insert")
        self._tecla(type("E", (), {"keysym": "Return"})())
        return "break"

    def _tabulador(self, _evento):
        self.texto.insert("insert", "    ")
        return "break"

    def _quitar_sangria_cierre(self):
        linea = self.texto.get("insert linestart", "insert")
        if re.fullmatch(r" {4,}<-", linea):
            self.texto.delete("insert linestart", "insert linestart+4c")

    def _desplazar(self, *args):
        self.barra.set(*args)
        self.dibujar_numeros()

    def _mover_vista(self, *args):
        self.texto.yview(*args)
        self.dibujar_numeros()

    def _actualizar_vista(self):
        self.texto.tag_remove("linea_actual", "1.0", "end")
        self.texto.tag_add("linea_actual", "insert linestart", "insert lineend+1c")
        self.dibujar_numeros()

    def dibujar_numeros(self):
        c = self.numeros
        c.delete("all")
        indice = self.texto.index("@0,0")
        actual = self.texto.index("insert").split(".")[0]
        while True:
            info = self.texto.dlineinfo(indice)
            if info is None:
                break
            numero = indice.split(".")[0]
            if int(numero) in self.lineas_error:
                c.create_rectangle(0, info[1], 48, info[1] + info[3], fill="#5c2030", outline="")
                color = ROJO
            else:
                color = "#e599f7" if numero == actual else GRIS
            c.create_text(40, info[1] + info[3] / 2, anchor="e", text=numero, fill=color,
                          font=(FUENTE_CODIGO[0], max(8, self.tam_fuente - 2)))
            indice = self.texto.index(f"{indice}+1line")
            if indice.split(".")[0] == numero:
                break

    def resaltar(self):
        self.trabajo_resaltado = None
        contenido = self.obtener()
        for nombre, patron, _, _ in RESALTADO:
            self.texto.tag_remove(nombre, "1.0", "end")
            for m in re.finditer(patron, contenido):
                self.texto.tag_add(nombre, f"1.0+{m.start()}c", f"1.0+{m.end()}c")


# =====================================================================
# VENTANA PRINCIPAL
# =====================================================================
class EditorParcy:

    def __init__(self, raiz):
        self.raiz = raiz
        self.ruta = None
        self.modificado = False
        self.ultimo_resultado = None

        raiz.title("Editor del Lenguaje Parcy")
        raiz.geometry("1280x780")
        raiz.minsize(980, 600)
        raiz.configure(bg=FONDO)
        self._estilos()
        self._menu()
        self._barra_herramientas()
        self._cuerpo()
        self._barra_estado()
        self._atajos()

        self.editor.poner(PROGRAMA_NUEVO)
        self.marcar_guardado()
        raiz.protocol("WM_DELETE_WINDOW", self.salir)

    def _estilos(self):
        estilo = ttk.Style()
        try:
            estilo.theme_use("clam")
        except tk.TclError:
            pass
        estilo.configure("TPanedwindow", background=FONDO)
        estilo.configure("TNotebook", background=FONDO, borderwidth=0)
        estilo.configure("TNotebook.Tab", padding=(12, 6), font=("Segoe UI", 10, "bold"),
                         background=MORADO_CLARO, foreground=TINTA, borderwidth=0)
        estilo.map("TNotebook.Tab", background=[("selected", MORADO)], foreground=[("selected", "white")])
        estilo.configure("Treeview", font=("Consolas", 10), rowheight=22, background=FONDO_TABLA,
                         fieldbackground=FONDO_TABLA, foreground=TINTA, borderwidth=0)
        estilo.map("Treeview", background=[("selected", MORADO)], foreground=[("selected", "white")])
        estilo.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                         background=MORADO_OSCURO, foreground="white", relief="flat")
        estilo.map("Treeview.Heading", background=[("active", MORADO)])

    def _menu(self):
        barra = tk.Menu(self.raiz, bg=MORADO_OSCURO, fg=TINTA, activebackground=MORADO, activeforeground="white")

        archivo = tk.Menu(barra, tearoff=0, bg=MORADO_OSCURO, fg=TINTA, activebackground=MORADO, activeforeground="white")
        archivo.add_command(label="Nuevo", accelerator="Ctrl+N", command=self.nuevo)
        archivo.add_command(label="Abrir…", accelerator="Ctrl+O", command=self.abrir)
        archivo.add_command(label="Guardar", accelerator="Ctrl+S", command=self.guardar)
        archivo.add_command(label="Guardar como…", accelerator="Ctrl+Shift+S", command=self.guardar_como)
        archivo.add_separator()
        archivo.add_command(label="Salir", command=self.salir)
        barra.add_cascade(label="Archivo", menu=archivo)

        editar = tk.Menu(barra, tearoff=0, bg=MORADO_OSCURO, fg=TINTA, activebackground=MORADO, activeforeground="white")
        editar.add_command(label="Deshacer", accelerator="Ctrl+Z", command=lambda: self._editar("<<Undo>>"))
        editar.add_command(label="Rehacer", accelerator="Ctrl+Y", command=lambda: self._editar("<<Redo>>"))
        editar.add_separator()
        editar.add_command(label="Cortar", accelerator="Ctrl+X", command=lambda: self._editar("<<Cut>>"))
        editar.add_command(label="Copiar", accelerator="Ctrl+C", command=lambda: self._editar("<<Copy>>"))
        editar.add_command(label="Pegar", accelerator="Ctrl+V", command=lambda: self._editar("<<Paste>>"))
        editar.add_separator()
        editar.add_command(label="Letra más grande", accelerator="Ctrl++", command=lambda: self.editor.cambiar_tamano(1))
        editar.add_command(label="Letra más chica", accelerator="Ctrl+-", command=lambda: self.editor.cambiar_tamano(-1))
        barra.add_cascade(label="Editar", menu=editar)

        ejecutar = tk.Menu(barra, tearoff=0, bg=MORADO_OSCURO, fg=TINTA, activebackground=MORADO, activeforeground="white")
        ejecutar.add_command(label="Ejecutar", accelerator="F5", command=lambda: self.compilar(True))
        ejecutar.add_command(label="Solo analizar", accelerator="F6", command=lambda: self.compilar(False))
        barra.add_cascade(label="Ejecutar", menu=ejecutar)

        self.menu_ejemplos = tk.Menu(barra, tearoff=0, bg=MORADO_OSCURO, fg=TINTA, activebackground=MORADO, activeforeground="white")
        for nombre, ruta in self.lista_ejemplos():
            self.menu_ejemplos.add_command(label=nombre, command=lambda r=ruta: self.cargar_ejemplo(r))
        barra.add_cascade(label="Ejemplos", menu=self.menu_ejemplos)

        ayuda = tk.Menu(barra, tearoff=0, bg=MORADO_OSCURO, fg=TINTA, activebackground=MORADO, activeforeground="white")
        ayuda.add_command(label="Manual del lenguaje", accelerator="F1", command=self.ver_manual)
        ayuda.add_command(label="Acerca de", command=self.acerca_de)
        barra.add_cascade(label="Ayuda", menu=ayuda)
        self.raiz.config(menu=barra)

    def _boton(self, padre, texto_boton, comando, principal=False):
        color = MORADO if principal else MORADO_CLARO
        b = tk.Button(padre, text=texto_boton, command=comando, relief="flat", cursor="hand2",
                      font=("Segoe UI", 10, "bold"), padx=12, pady=4, bd=0,
                      bg=color, fg="white" if principal else TINTA,
                      activebackground=MORADO_HOVER,
                      activeforeground="white")
        b.pack(side="left", padx=3, pady=6)
        return b

    def _barra_herramientas(self):
        barra = tk.Frame(self.raiz, bg=FONDO)
        barra.pack(fill="x", padx=10, pady=(6, 0))
        self._boton(barra, "Nuevo", self.nuevo)
        self._boton(barra, "Abrir", self.abrir)
        self._boton(barra, "Guardar", self.guardar)
        tk.Frame(barra, bg=MORADO_CLARO, width=2, height=26).pack(side="left", padx=8)
        self._boton(barra, "Analizar  (F6)", lambda: self.compilar(False))
        self._boton(barra, "▶ Ejecutar  (F5)", lambda: self.compilar(True), principal=True)
        tk.Frame(barra, bg=MORADO_CLARO, width=2, height=26).pack(side="left", padx=8)
        boton_ej = tk.Menubutton(barra, text="Ejemplos ▾", menu=self.menu_ejemplos, relief="flat",
                                 font=("Segoe UI", 10, "bold"), bg=MORADO_CLARO, fg=TINTA, padx=12, pady=4,
                                 activebackground=MORADO_HOVER, activeforeground="white", cursor="hand2")
        boton_ej.pack(side="left", padx=3)
        self._boton(barra, "Manual", self.ver_manual)
        tk.Label(barra, text="Lenguaje Parcy", font=("Segoe UI", 14, "bold"), bg=FONDO,
                 fg="#d0bfff").pack(side="right", padx=8)

    def _cuerpo(self):
        panel = ttk.PanedWindow(self.raiz, orient="horizontal")
        panel.pack(fill="both", expand=True, padx=10, pady=6)

        marco_editor = tk.Frame(panel, bg=MORADO_CLARO, padx=1, pady=1)
        self.editor = AreaCodigo(marco_editor, self.marcar_modificado)
        self.editor.pack(fill="both", expand=True)
        panel.add(marco_editor, weight=3)

        self.pestanas = ttk.Notebook(panel)
        panel.add(self.pestanas, weight=2)

        # Consola
        marco = tk.Frame(self.pestanas, bg=FONDO_EDITOR)
        self.consola = tk.Text(marco, font=("Consolas", 11), bg=FONDO_EDITOR, fg=TINTA, relief="flat",
                               wrap="word", padx=10, pady=8, state="disabled")
        barra = ttk.Scrollbar(marco, command=self.consola.yview)
        self.consola.config(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.consola.pack(fill="both", expand=True)
        for etiqueta, color, negrita in [("fase", GRIS, False), ("ok", VERDE, True), ("error", ROJO, False),
                                         ("salida", TINTA, True), ("entrada", AZUL, False),
                                         ("titulo", "#d0bfff", True)]:
            self.consola.tag_configure(etiqueta, foreground=color,
                                       font=("Consolas", 11, "bold") if negrita else None)
        self.pestanas.add(marco, text="Consola")

        self.tabla_errores = self._tabla("Errores", [("fase", "Fase", 110), ("linea", "Línea", 60),
                                                     ("mensaje", "Mensaje", 520)])
        self.tabla_errores.bind("<Double-1>", self._ir_a_error)
        self.tabla_tokens = self._tabla("Tokens", [("n", "#", 50), ("linea", "Línea", 60),
                                                   ("col", "Col.", 50), ("tipo", "Token", 150),
                                                   ("lexema", "Lexema", 220)])
        self.arbol = self._tabla("Árbol sintáctico", [("linea", "Línea", 70)], arbol=True)
        self.tabla_simbolos = self._tabla("Tabla de símbolos", [
            ("nombre", "Nombre", 120), ("clase", "Clase", 90), ("tipo", "Tipo", 60),
            ("ambito", "Ámbito", 100), ("linea", "Línea", 55), ("valor", "Valor final / entrada", 200)])

        marco = tk.Frame(self.pestanas, bg="#110b19")
        self.codigo_py = tk.Text(marco, font=("Consolas", 11), bg="#110b19", fg="#a6e3a1",
                                 insertbackground="white", relief="flat", padx=10, pady=8, wrap="none")
        barra = ttk.Scrollbar(marco, command=self.codigo_py.yview)
        self.codigo_py.config(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.codigo_py.pack(fill="both", expand=True)
        self.pestanas.add(marco, text="Código Python")

    def _tabla(self, titulo, columnas, arbol=False):
        marco = tk.Frame(self.pestanas, bg=FONDO_TABLA)
        ids = [c[0] for c in columnas]
        t = ttk.Treeview(marco, columns=ids, show="tree headings" if arbol else "headings")
        if arbol:
            t.heading("#0", text="Nodo")
            t.column("#0", width=420, stretch=True)
        for ident, encabezado, ancho in columnas:
            t.heading(ident, text=encabezado, anchor="w")
            t.column(ident, width=ancho, anchor="w", stretch=not arbol)
        barra = ttk.Scrollbar(marco, command=t.yview)
        t.config(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        t.tag_configure("par", background="#261b36")
        self.pestanas.add(marco, text=titulo)
        return t

    def _barra_estado(self):
        barra = tk.Frame(self.raiz, bg=MORADO_OSCURO)
        barra.pack(fill="x", side="bottom")
        self.lbl_archivo = tk.Label(barra, text="", bg=MORADO_OSCURO, fg=TINTA, font=("Segoe UI", 9))
        self.lbl_archivo.pack(side="left", padx=10, pady=3)
        self.lbl_posicion = tk.Label(barra, text="", bg=MORADO_OSCURO, fg=TINTA, font=("Segoe UI", 9))
        self.lbl_posicion.pack(side="right", padx=10)
        self.lbl_estado = tk.Label(barra, text="Listo", bg=MORADO_OSCURO, fg="#d0bfff", font=("Segoe UI", 9))
        self.lbl_estado.pack(side="right", padx=20)
        self._actualizar_posicion()

    def _atajos(self):
        r = self.raiz
        r.bind("<Control-n>", lambda e: self.nuevo())
        r.bind("<Control-o>", lambda e: self.abrir())
        r.bind("<Control-s>", lambda e: self.guardar())
        r.bind("<Control-S>", lambda e: self.guardar_como())
        r.bind("<F5>", lambda e: self.compilar(True))
        r.bind("<F6>", lambda e: self.compilar(False))
        r.bind("<F1>", lambda e: self.ver_manual())
        r.bind("<Control-plus>", lambda e: self.editor.cambiar_tamano(1))
        r.bind("<Control-equal>", lambda e: self.editor.cambiar_tamano(1))
        r.bind("<Control-minus>", lambda e: self.editor.cambiar_tamano(-1))
        t = self.editor.texto
        t.bind("<Control-y>", lambda e: (self._editar("<<Redo>>"), "break")[1])
        t.bind("<Control-o>", lambda e: (self.abrir(), "break")[1])
        t.bind("<Control-n>", lambda e: (self.nuevo(), "break")[1])
        t.bind("<Control-s>", lambda e: (self.guardar(), "break")[1])

    def _editar(self, evento):
        try:
            self.editor.texto.event_generate(evento)
        except tk.TclError:
            pass

    def _actualizar_posicion(self):
        linea, col = self.editor.posicion()
        self.lbl_posicion.config(text=f"Línea {linea}, Col. {col}")
        self.raiz.after(200, self._actualizar_posicion)

    # --- archivos -------------------------------------------------------------------
    @staticmethod
    def lista_ejemplos():
        if not os.path.isdir(CARPETA_EJEMPLOS):
            return []
        archivos = sorted(f for f in os.listdir(CARPETA_EJEMPLOS) if f.endswith((".cy", ".x")))
        lista = []
        for f in archivos:
            ext_len = 3 if f.endswith(".cy") else 2
            nombre = f[:-ext_len].split("_", 1)[-1].replace("_", " ").capitalize()
            lista.append((nombre, os.path.join(CARPETA_EJEMPLOS, f)))
        return lista

    def marcar_modificado(self):
        if not self.modificado:
            self.modificado = True
            self._titulo()

    def marcar_guardado(self):
        self.modificado = False
        self._titulo()

    def _titulo(self):
        nombre = os.path.basename(self.ruta) if self.ruta else "sin_titulo.cy"
        self.raiz.title(f"{'● ' if self.modificado else ''}{nombre} — Editor del Lenguaje Parcy")
        self.lbl_archivo.config(text=self.ruta or "Archivo nuevo (se guardará como .cy)")

    def confirmar_descartar(self):
        if not self.modificado:
            return True
        r = messagebox.askyesnocancel("Cambios sin guardar", "¿Quieres guardar los cambios antes de continuar?")
        if r is None:
            return False
        if r:
            return self.guardar()
        return True

    def nuevo(self):
        if self.confirmar_descartar():
            self.ruta = None
            self.editor.poner(PROGRAMA_NUEVO)
            self.limpiar_paneles()
            self.marcar_guardado()

    def abrir(self):
        if not self.confirmar_descartar():
            return
        ruta = filedialog.askopenfilename(
            title="Abrir programa Parcy",
            initialdir=CARPETA,
            filetypes=[("Programas Parcy", "*.cy"), ("Bibliotecas X", "*.x"), ("Texto", "*.txt"), ("Todos", "*.*")]
        )
        if ruta:
            self.abrir_ruta(ruta)

    def abrir_ruta(self, ruta, como_nuevo=False):
        try:
            with open(ruta, encoding="utf-8") as f:
                contenido = f.read()
        except (OSError, UnicodeDecodeError) as e:
            messagebox.showerror("No se pudo abrir", str(e))
            return
        self.ruta = None if como_nuevo else ruta
        self.editor.poner(contenido)
        self.limpiar_paneles()
        self.marcar_guardado()
        if como_nuevo:
            self.lbl_archivo.config(text=f"Ejemplo: {os.path.basename(ruta)} (Guardar crea una copia .cy)")

    def cargar_ejemplo(self, ruta):
        if self.confirmar_descartar():
            self.abrir_ruta(ruta, como_nuevo=True)

    def guardar(self):
        if self.ruta is None:
            return self.guardar_como()
        try:
            with open(self.ruta, "w", encoding="utf-8") as f:
                f.write(self.editor.obtener())
        except OSError as e:
            messagebox.showerror("No se pudo guardar", str(e))
            return False
        self.marcar_guardado()
        self.lbl_estado.config(text="Guardado")
        return True

    def guardar_como(self):
        ruta = filedialog.asksaveasfilename(
            title="Guardar programa Parcy",
            defaultextension=".cy",
            initialdir=CARPETA,
            initialfile="programa.cy",
            filetypes=[("Programas Parcy", "*.cy"), ("Todos", "*.*")]
        )
        if not ruta:
            return False
        if not ruta.endswith(".cy"):
            ruta += ".cy"
        self.ruta = ruta
        return self.guardar()

    def salir(self):
        if self.confirmar_descartar():
            self.raiz.destroy()

    # --- ejecutar y analizar --------------------------------------------------------------
    def escribir(self, texto_consola, etiqueta=None):
        self.consola.config(state="normal")
        self.consola.insert("end", texto_consola + "\n", etiqueta)
        self.consola.see("end")
        self.consola.config(state="disabled")
        self.consola.update_idletasks()

    def limpiar_paneles(self):
        self.consola.config(state="normal")
        self.consola.delete("1.0", "end")
        self.consola.config(state="disabled")
        for t in (self.tabla_errores, self.tabla_tokens, self.arbol, self.tabla_simbolos):
            t.delete(*t.get_children())
        self.codigo_py.delete("1.0", "end")
        self.editor.limpiar_errores()
        self.pestanas.tab(1, text="Errores")
        self.lbl_estado.config(text="Listo")

    def compilar(self, ejecutar):
        codigo = self.editor.obtener()
        carpeta = os.path.dirname(self.ruta) if self.ruta else CARPETA
        self.limpiar_paneles()
        self.pestanas.select(0)

        inicio = time.perf_counter()
        r = compilar(codigo, carpeta)
        self.ultimo_resultado = r
        self.mostrar_tokens(r.tokens)
        self.mostrar_arbol(r.ast)

        fase_error = r.errores[0].fase if r.errores else None
        self.escribir(f"Procesando {os.path.basename(self.ruta) if self.ruta else 'programa.cy'}…", "titulo")
        pasos = [("Léxico", f"{len(r.tokens)} tokens"),
                 ("Sintáctico", "árbol generado"),
                 ("Semántico", f"{len(r.tabla)} símbolos")]
        for fase, detalle in pasos:
            nombre = f"  Análisis {fase.lower()} ".ljust(28, ".")
            if fase_error == fase:
                self.escribir(f"{nombre} con errores", "error")
                break
            self.escribir(f"{nombre} correcto ({detalle})", "fase")

        if r.errores:
            self.mostrar_errores(r.errores)
            return

        self.mostrar_simbolos(r.tabla)
        try:
            self.codigo_py.insert("1.0", GeneradorPython().generar(r.ast, r.funciones_biblioteca))
            self.escribir("  Generación de código ".ljust(28, ".") + " correcto (Python)", "fase")
        except Exception as e:
            self.escribir(f"  No se pudo generar el código Python: {e}", "error")
        ms = (time.perf_counter() - inicio) * 1000
        self.escribir(f"Proceso exitoso en {ms:.0f} ms.", "ok")
        self.lbl_estado.config(text="Listo")

        if ejecutar:
            self.ejecutar_programa(r)

    def ejecutar_programa(self, r):
        self.escribir("")
        self.escribir("──────── Salida del programa ────────", "titulo")
        interprete = Interprete(salida=lambda t: self.escribir(t, "salida"), entrada=self.leer_dato)
        try:
            memoria = interprete.ejecutar_programa(r.ast, r.funciones_biblioteca)
            self.escribir("─────────────────────────────────────", "titulo")
            self.escribir("Programa terminado sin errores.", "ok")
            self.lbl_estado.config(text="Programa terminado")
            self.mostrar_simbolos(r.tabla, memoria)
        except ErrorX as e:
            self.escribir("─────────────────────────────────────", "titulo")
            self.mostrar_errores([e])
        except RecursionError:
            self.mostrar_errores([ErrorX("de Ejecución", 0, "el programa se llamó a sí mismo demasiadas veces.")])

    def leer_dato(self, mensaje):
        respuesta = simpledialog.askstring("~esc  ·  Entrada de datos", mensaje or "Escribe un valor:",
                                           parent=self.raiz)
        if respuesta is not None:
            self.escribir(f"« {respuesta}", "entrada")
        return respuesta

    def mostrar_errores(self, errores):
        for e in errores:
            self.escribir(f"  {e}", "error")
        for i, e in enumerate(errores):
            self.tabla_errores.insert("", "end", values=(e.fase, e.linea, e.mensaje),
                                      tags=("par",) if i % 2 else ())
        self.pestanas.tab(1, text=f"Errores ({len(errores)})")
        lineas = [e.linea for e in errores if e.linea]
        self.editor.marcar_errores(lineas)
        if lineas:
            self.editor.ir_a_linea(lineas[0])
        total = len(errores)
        self.lbl_estado.config(text=f"{total} error{'es' if total != 1 else ''}")

    def _ir_a_error(self, _evento):
        sel = self.tabla_errores.selection()
        if sel:
            linea = self.tabla_errores.item(sel[0], "values")[1]
            if str(linea).isdigit() and int(linea) > 0:
                self.editor.ir_a_linea(int(linea))

    def mostrar_tokens(self, tokens):
        for i, t in enumerate(tokens, start=1):
            self.tabla_tokens.insert("", "end", values=(i, t.linea, t.columna, t.tipo, t.valor),
                                     tags=("par",) if i % 2 == 0 else ())

    def mostrar_simbolos(self, tabla, memoria=None):
        self.tabla_simbolos.delete(*self.tabla_simbolos.get_children())
        biblioteca = {f.nombre for f in self.ultimo_resultado.funciones_biblioteca} if self.ultimo_resultado else set()
        tabla = [s for s in tabla if s.ambito not in biblioteca]
        for i, s in enumerate(tabla):
            if s.clase == "función":
                valor = s.extra
                tipo = "—"
            else:
                tipo = f"<{s.tipo}>"
                valor = ""
                if memoria is not None and s.ambito == "global" and s.nombre in memoria:
                    valor = texto(memoria[s.nombre][1])
                    if memoria[s.nombre][0] in ("S", "C"):
                        valor = f'"{valor}"'
            self.tabla_simbolos.insert("", "end", values=(s.nombre, s.clase, tipo, s.ambito, s.linea, valor),
                                       tags=("par",) if i % 2 else ())

    def mostrar_arbol(self, ast):
        if ast is None:
            return

        def descripcion(n):
            nombre = type(n).__name__
            d = {
                "Programa": "Programa",
                "Uso": f"use {getattr(n, 'archivo', '')}",
                "Bloque": "Bloque  -> <-",
                "Declaracion": f"Declaración  <{getattr(n, 'tipo', '')}> {getattr(n, 'nombre', '')}",
                "Asignacion": f"Asignación  {getattr(n, 'nombre', '')} :",
                "Si": "si", "Mientras": "mientras",
                "Funcion": f"Función  ^{getattr(n, 'nombre', '')}^",
                "Retorno": "~ret", "Imprimir": "~imp", "Leer": "~esc",
                "Llamada": f"Llamada  {getattr(n, 'nombre', '')}",
                "Literal": f"Literal  {getattr(n, 'valor', '')!r}",
                "Variable": f"Variable  {getattr(n, 'nombre', '')}",
                "Binaria": f"Operación  '{getattr(n, 'operador', '')}'",
                "Unaria": f"Operación  '{getattr(n, 'operador', '')}'",
            }.get(nombre, nombre)
            if getattr(n, "tipo_dato", None) and nombre not in ("Declaracion",):
                d += f"   → <{n.tipo_dato}>" if n.tipo_dato in "EDSC" else ""
            if nombre == "Funcion":
                d += "  | " + ", ".join(f"<{t}> {p}" for t, p in n.parametros) + " |"
            return d

        def agregar(padre, nodo, prefijo=""):
            item = self.arbol.insert(padre, "end", text=prefijo + descripcion(nodo),
                                     values=(nodo.linea or "",), open=True)
            for campo, valor in vars(nodo).items():
                if campo in ("linea", "tipo_dato"):
                    continue
                if isinstance(valor, Nodo):
                    agregar(item, valor, f"{campo}: ")
                elif isinstance(valor, list):
                    for v in valor:
                        if isinstance(v, Nodo):
                            agregar(item, v)

        agregar("", ast)

    def ver_manual(self):
        v = tk.Toplevel(self.raiz)
        v.title("Manual del lenguaje Parcy")
        v.geometry("640x720")
        v.configure(bg=FONDO)
        t = tk.Text(v, font=("Consolas", 11), bg=FONDO_EDITOR, fg=TINTA, relief="flat", padx=16, pady=12)
        barra = ttk.Scrollbar(v, command=t.yview)
        t.config(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        t.insert("1.0", MANUAL)
        t.config(state="disabled")

    def acerca_de(self):
        messagebox.showinfo("Acerca de",
                            "Editor y compilador del Lenguaje Parcy\n\n"
                            "Fases: análisis léxico, sintáctico y semántico,\n"
                            "generación de código (Python) y ejecución.\n\n"
                            "Bibliotecas: .x | Archivos guardados: .cy\n"
                            "Hecho en Python con Tkinter.")


if __name__ == "__main__":
    ventana = tk.Tk()
    EditorParcy(ventana)
    ventana.mainloop()
