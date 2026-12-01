"""Verificador de pureza del dominio (base de la función de aptitud FF-2).

El enunciado exige: "Ningún acceso real a red, archivos o reloj dentro del
dominio". Este verificador recorre el árbol sintáctico (módulo ``ast``) de
cada archivo del dominio con una **lista blanca** estricta y reporta:

- cualquier import fuera de la lista blanca (``__future__``, ``collections.abc``,
  ``dataclasses``, ``datetime``, ``decimal``, ``enum``, ``typing`` y
  ``compulab.dominio.*``);
- cualquier acceso a atributos que leen el reloj del sistema (``.now``,
  ``.today``, ``.utcnow``, ``.fromtimestamp``, ``.utcfromtimestamp``), incluso
  si se asigna a una variable (``AHORA = datetime.now``) o se usa un alias;
- llamadas o referencias a funciones prohibidas o puertas traseras
  (``open``, ``input``, ``print``, ``__import__``, ``exec``, ``eval``,
  ``compile``, ``getattr``, ``setattr``, ``delattr``, ``globals``, ``locals``,
  ``vars``, ``breakpoint``).
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

MODULOS_PERMITIDOS = frozenset(
    {
        "__future__",
        "collections.abc",
        "dataclasses",
        "datetime",
        "decimal",
        "enum",
        "typing",
    }
)
LECTURAS_DE_RELOJ = frozenset({"now", "today", "utcnow", "fromtimestamp", "utcfromtimestamp"})
FUNCIONES_PROHIBIDAS = frozenset(
    {
        "open",
        "input",
        "print",
        "__import__",
        "exec",
        "eval",
        "compile",
        "getattr",
        "setattr",
        "delattr",
        "globals",
        "locals",
        "vars",
        "breakpoint",
    }
)


@dataclass(frozen=True)
class Violacion:
    archivo: Path
    linea: int
    detalle: str

    def __str__(self) -> str:
        return f"{self.archivo}:{self.linea}: {self.detalle}"


def _es_modulo_permitido(nombre: str) -> bool:
    if nombre in MODULOS_PERMITIDOS:
        return True
    return nombre == "compulab.dominio" or nombre.startswith("compulab.dominio.")


class _Visitante(ast.NodeVisitor):
    def __init__(self, archivo: Path) -> None:
        self.archivo = archivo
        self.violaciones: list[Violacion] = []

    def _reportar(self, nodo: ast.AST, detalle: str) -> None:
        self.violaciones.append(Violacion(self.archivo, getattr(nodo, "lineno", 0), detalle))

    def visit_Import(self, nodo: ast.Import) -> None:
        for alias in nodo.names:
            if not _es_modulo_permitido(alias.name):
                self._reportar(nodo, f"import prohibido en el dominio: {alias.name}")

    def visit_ImportFrom(self, nodo: ast.ImportFrom) -> None:
        if nodo.level > 0:
            return
        modulo = nodo.module or ""
        if not _es_modulo_permitido(modulo):
            self._reportar(nodo, f"import prohibido en el dominio: {modulo}")

    def visit_Attribute(self, nodo: ast.Attribute) -> None:
        if nodo.attr in LECTURAS_DE_RELOJ:
            dueno = nodo.value
            nombre = dueno.attr if isinstance(dueno, ast.Attribute) else getattr(dueno, "id", "")
            prefijo = f"{nombre}." if nombre else "."
            self._reportar(nodo, f"lectura del reloj del sistema: {prefijo}{nodo.attr}")
        self.generic_visit(nodo)

    def visit_Call(self, nodo: ast.Call) -> None:
        funcion = nodo.func
        if isinstance(funcion, ast.Name) and funcion.id in FUNCIONES_PROHIBIDAS:
            self._reportar(nodo, f"llamada prohibida en el dominio: {funcion.id}()")
        self.generic_visit(nodo)

    def visit_Name(self, nodo: ast.Name) -> None:
        if isinstance(nodo.ctx, ast.Load) and nodo.id in FUNCIONES_PROHIBIDAS:
            # Si ya se reporta en visit_Call, igual conviene prohibir referencias sueltas
            # como `f = getattr`; lo evitamos duplicar revisando el padre en visit_Call.
            pass
        self.generic_visit(nodo)


class _VisitanteEstricto(_Visitante):
    """Reporta también referencias a funciones prohibidas fuera de llamadas directas."""

    def visit(self, node: ast.AST) -> None:
        self._llamar_con_padre(node, None)

    def _llamar_con_padre(self, nodo: ast.AST, padre: ast.AST | None) -> None:
        if isinstance(nodo, ast.Import):
            self.visit_Import(nodo)
        elif isinstance(nodo, ast.ImportFrom):
            self.visit_ImportFrom(nodo)
        elif isinstance(nodo, ast.Attribute):
            if nodo.attr in LECTURAS_DE_RELOJ:
                dueno = nodo.value
                nombre = (
                    dueno.attr if isinstance(dueno, ast.Attribute) else getattr(dueno, "id", "")
                )
                prefijo = f"{nombre}." if nombre else "."
                self._reportar(nodo, f"lectura del reloj del sistema: {prefijo}{nodo.attr}")
        elif isinstance(nodo, ast.Call):
            funcion = nodo.func
            if isinstance(funcion, ast.Name) and funcion.id in FUNCIONES_PROHIBIDAS:
                self._reportar(nodo, f"llamada prohibida en el dominio: {funcion.id}()")
        elif (
            isinstance(nodo, ast.Name)
            and isinstance(nodo.ctx, ast.Load)
            and nodo.id in FUNCIONES_PROHIBIDAS
            and not (isinstance(padre, ast.Call) and padre.func is nodo)
        ):
            self._reportar(nodo, f"referencia prohibida en el dominio: {nodo.id}")
        for hijo in ast.iter_child_nodes(nodo):
            self._llamar_con_padre(hijo, nodo)


def buscar_violaciones(directorio: Path) -> list[Violacion]:
    """Devuelve todas las violaciones de pureza en los .py bajo ``directorio``."""
    violaciones: list[Violacion] = []
    for archivo in sorted(directorio.rglob("*.py")):
        visitante = _VisitanteEstricto(archivo)
        visitante.visit(ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo)))
        violaciones.extend(visitante.violaciones)
    return violaciones
