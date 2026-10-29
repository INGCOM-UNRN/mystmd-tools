"""check-c-snippets no marca como inválidos los fragmentos didácticos (N-MYST-02)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from myst_tools.c_snippet_validator import extraer_y_validar_snippets_c

CERCA = "`" * 3


def _md(*bloques: str) -> str:
    return "\n\n".join(f"{CERCA}c\n{b}\n{CERCA}" for b in bloques)


@pytest.mark.skipif(shutil.which("gcc") is None, reason="requiere gcc")
def test_sentencias_sueltas_y_tipos_de_la_biblioteca_estandar_son_validos():
    resultados = extraer_y_validar_snippets_c(_md("int x = 0;\nx++;", "size_t n = 3;",
                                                  "for (int i = 0; i < 3; i++) {\n    printf(\"%d\\n\", i);\n}"))
    assert [r["valido"] for r in resultados] == [True, True, True], resultados


@pytest.mark.skipif(shutil.which("gcc") is None, reason="requiere gcc")
def test_un_error_real_se_informa_con_la_linea_del_bloque():
    resultados = extraer_y_validar_snippets_c(_md("int main(void)\n{\n    return 0\n}"))
    assert resultados[0]["valido"] is False
    assert "bloque1.c:3" in resultados[0]["detalle"], resultados[0]["detalle"]


def test_un_bloque_marcado_como_fragmento_no_se_compila():
    md = f"{CERCA}{{code-block}} c\n:class: fragmento\nesto no es C;\n{CERCA}\n\n{CERCA}{{code-block}} c\nint y = 2;\n{CERCA}"
    resultados = extraer_y_validar_snippets_c(md)
    assert [r["valido"] for r in resultados] == [True, True]
    assert "fragmento" in resultados[0]["detalle"]


# --- Snippets hardboiled (firmware RV32I): se compilan con `hardboiled build`, no con gcc local. ---
# Supuesto: el bloque se marca con `:class: hardboiled` (el validador lo define otro agente).

FIRMWARE = "int main(void)\n{\n    return 0;\n}"


def _md_hardboiled(codigo: str, clase: str = "hardboiled") -> str:
    return f"{CERCA}{{code-block}} c\n:class: {clase}\n{codigo}\n{CERCA}"


def _simular_build(monkeypatch, returncode: int, stderr: str = ""):
    """Reemplaza la invocación externa de compilación y registra los comandos ejecutados."""
    import subprocess

    import myst_tools.c_snippet_validator as validador

    llamadas = []

    def falso_run(cmd, *args, **kwargs):
        llamadas.append(list(cmd))
        return subprocess.CompletedProcess(cmd, returncode, stdout="", stderr=stderr)

    monkeypatch.setattr(validador.shutil, "which", lambda nombre: f"/usr/bin/{nombre}")
    monkeypatch.setattr(validador.subprocess, "run", falso_run)
    return llamadas


def test_snippet_hardboiled_valido_compila_y_devuelve_valido(monkeypatch):
    llamadas = _simular_build(monkeypatch, 0)
    resultados = extraer_y_validar_snippets_c(_md_hardboiled(FIRMWARE))
    assert len(resultados) == 1
    assert resultados[0]["valido"] is True, resultados
    assert any("hardboiled" in c[0] and "build" in c for c in llamadas), llamadas


def test_snippet_hardboiled_con_error_de_compilacion_devuelve_invalido_con_el_mensaje(monkeypatch):
    mensaje = "bloque1.c:3:15: error: expected ';' before '}' token"
    llamadas = _simular_build(monkeypatch, 1, mensaje)
    resultados = extraer_y_validar_snippets_c(_md_hardboiled("int main(void)\n{\n    return 0\n}"))
    assert resultados[0]["valido"] is False, resultados
    assert "expected ';' before '}' token" in resultados[0]["detalle"], resultados[0]
    assert any("hardboiled" in c[0] and "build" in c for c in llamadas), llamadas


def test_fragmento_hardboiled_sin_main_reintenta_con_main_auxiliar(monkeypatch):
    import subprocess

    import myst_tools.c_snippet_validator as validador

    llamadas = []
    codigos = [1, 0]

    def falso_run(cmd, *args, **kwargs):
        llamadas.append(Path(cmd[-1]).read_text(encoding="utf-8"))
        return subprocess.CompletedProcess(cmd, codigos.pop(0), stdout="", stderr="error")

    monkeypatch.setattr(validador.shutil, "which", lambda nombre: f"/usr/bin/{nombre}")
    monkeypatch.setattr(validador.subprocess, "run", falso_run)
    resultados = extraer_y_validar_snippets_c(_md_hardboiled("void rutina(void) {}"))

    assert resultados[0]["valido"] is True, resultados
    assert len(llamadas) == 2
    assert "int main(void) { return 0; }" in llamadas[1]


def test_snippet_hardboiled_marcado_como_fragmento_sigue_omitido(monkeypatch):
    llamadas = _simular_build(monkeypatch, 1, "error: no debe invocarse")
    md = f"{CERCA}{{code-block}} c\n:class: fragmento\nesto no es C;\n{CERCA}"
    resultados = extraer_y_validar_snippets_c(md)
    assert [r["valido"] for r in resultados] == [True]
    assert "fragmento" in resultados[0]["detalle"]
    assert llamadas == []
