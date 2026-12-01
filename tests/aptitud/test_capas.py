"""Función de aptitud FF-1: la regla de dependencia entre capas y aislamiento de frameworks.

Propiedad del diseño que protege:
1. Las dependencias apuntan hacia el dominio:
       api  ->  infraestructura  ->  aplicacion  ->  dominio
2. Ni el dominio ni la aplicación importan frameworks ni drivers externos
   (FastAPI, Starlette, psycopg, Pydantic, uvicorn, httpx).

La verifica import-linter con los dos contratos de pyproject.toml. Esta prueba
los ejecuta de dos formas:
1. Sobre el código real: ambos deben cumplirse (si no, el build falla).
2. Sobre un paquete *plantado* con violaciones a propósito (dominio -> aplicación,
   aplicación -> infraestructura, aplicación -> fastapi / psycopg): los MISMOS
   contratos deben detectarlas.
"""

import os
import subprocess
import sys
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
LINT_IMPORTS = Path(sys.executable).parent / "lint-imports"


def contrato_real() -> dict:
    configuracion = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    return configuracion["tool"]["importlinter"]


def correr_lint_imports(directorio: Path, config: Path) -> subprocess.CompletedProcess[str]:
    entorno = {**os.environ, "PYTHONPATH": str(directorio)}
    return subprocess.run(
        [str(LINT_IMPORTS), "--config", str(config), "--no-cache", "--no-logo"],
        cwd=directorio,
        env=entorno,
        capture_output=True,
        text=True,
        check=False,
    )


def test_el_codigo_respeta_la_regla_de_dependencia():
    resultado = correr_lint_imports(RAIZ / "src", RAIZ / "pyproject.toml")
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr
    assert "2 kept, 0 broken" in resultado.stdout


def plantar_paquete(raiz: Path, modulo_violador: str, codigo: str) -> None:
    """Crea un paquete 'plantado' con las mismas capas que compulab."""
    for capa in ("", "dominio", "aplicacion", "infraestructura", "api"):
        carpeta = raiz / "plantado" / capa
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "__init__.py").write_text("")
    (raiz / "plantado" / "aplicacion" / "servicio.py").write_text("VALOR = 1\n")
    (raiz / "plantado" / "infraestructura" / "bd.py").write_text("VALOR = 2\n")
    (raiz / "plantado" / Path(*modulo_violador.split("."))).with_suffix(".py").write_text(codigo)


def config_plantada(raiz: Path) -> Path:
    """Los mismos contratos de pyproject.toml, apuntando al paquete plantado."""
    real = contrato_real()
    contratos = real["contracts"]
    lineas = [
        "[tool.importlinter]",
        'root_package = "plantado"',
        *(["include_external_packages = true"] if real.get("include_external_packages") else []),
        "",
    ]
    for c in contratos:
        lineas.append("[[tool.importlinter.contracts]]")
        lineas.append(f'id = "{c["id"]}"')
        lineas.append(f'name = "{c["name"]}"')
        lineas.append(f'type = "{c["type"]}"')
        if c["type"] == "layers":
            capas = ", ".join(f'"{x.replace("compulab", "plantado")}"' for x in c["layers"])
            lineas.append(f"layers = [{capas}]")
        elif c["type"] == "forbidden":
            fuentes = ", ".join(
                f'"{x.replace("compulab", "plantado")}"' for x in c["source_modules"]
            )
            prohibidos = ", ".join(f'"{x}"' for x in c["forbidden_modules"])
            lineas.append(f"source_modules = [{fuentes}]")
            lineas.append(f"forbidden_modules = [{prohibidos}]")
        lineas.append("")
    config = raiz / "plantado.toml"
    config.write_text("\n".join(lineas), encoding="utf-8")
    return config


def test_detecta_un_dominio_que_importa_la_aplicacion(tmp_path):
    plantar_paquete(tmp_path, "dominio.malo", "from plantado.aplicacion import servicio\n")
    resultado = correr_lint_imports(tmp_path, config_plantada(tmp_path))
    assert resultado.returncode != 0
    assert "BROKEN" in resultado.stdout
    assert "plantado.dominio.malo" in resultado.stdout


def test_detecta_una_aplicacion_que_importa_la_infraestructura(tmp_path):
    plantar_paquete(tmp_path, "aplicacion.mala", "import plantado.infraestructura.bd\n")
    resultado = correr_lint_imports(tmp_path, config_plantada(tmp_path))
    assert resultado.returncode != 0
    assert "BROKEN" in resultado.stdout
    assert "plantado.aplicacion.mala" in resultado.stdout


def test_detecta_una_aplicacion_que_importa_fastapi_o_psycopg(tmp_path):
    plantar_paquete(tmp_path, "aplicacion.fuga", "import fastapi\nimport psycopg\n")
    resultado = correr_lint_imports(tmp_path, config_plantada(tmp_path))
    assert resultado.returncode != 0
    assert "BROKEN" in resultado.stdout
    assert "plantado.aplicacion.fuga" in resultado.stdout
