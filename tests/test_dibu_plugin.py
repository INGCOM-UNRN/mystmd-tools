"""Tests para integración y actualización de dibu-myst (`myst-tools dibu-plugin`)."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from myst_tools.cli import app
from myst_tools.dibu_plugin import (
    asegurar_plugin_en_myst_yml,
    descargar_release,
    describir_plugin,
    integrar_o_actualizar_dibu,
)

runner = CliRunner()

PLUGIN_V1 = 'export const VERSION = "0.1.0";\nexport const MOTOR = "abc1234";\n'
PLUGIN_V2 = 'export const VERSION = "0.2.0";\nexport const MOTOR = "def5678";\n'


def test_describir_plugin():
    assert describir_plugin(PLUGIN_V1) == "0.1.0 (dibu abc1234)"
    assert describir_plugin('export const VERSION = "0.3.0";\nexport const MOTOR = null;\n') == "0.3.0"
    assert describir_plugin("// vacio\n") == "?"


def test_asegurar_plugin_en_myst_yml_ya_presente():
    original = "version: 1\nproject:\n  plugins:\n    - plugins/dibu-myst.mjs\n"
    nuevo, mod = asegurar_plugin_en_myst_yml(original)
    assert not mod
    assert nuevo == original


def test_asegurar_plugin_en_myst_yml_reemplaza_remoto():
    original = (
        "version: 1\n"
        "project:\n"
        "  plugins:\n"
        "    - https://github.com/INGCOM-UNRN/dibu-myst/releases/latest/download/dibu-myst.mjs\n"
    )
    nuevo, mod = asegurar_plugin_en_myst_yml(original)
    assert mod
    assert "    - plugins/dibu-myst.mjs\n" in nuevo
    assert "https://" not in nuevo


def test_asegurar_plugin_en_myst_yml_agrega_a_lista_existente():
    original = "version: 1\nproject:\n  plugins:\n    - plugins/otro.mjs\n  toc:\n    - file: index.md\n"
    nuevo, mod = asegurar_plugin_en_myst_yml(original)
    assert mod
    assert "    - plugins/otro.mjs\n    - plugins/dibu-myst.mjs\n" in nuevo


def test_asegurar_plugin_en_myst_yml_lista_vacia():
    original = "version: 1\nproject:\n  plugins: []\n"
    nuevo, mod = asegurar_plugin_en_myst_yml(original)
    assert mod
    assert "  plugins:\n    - plugins/dibu-myst.mjs\n" in nuevo


def test_asegurar_plugin_en_myst_yml_sin_plugins_en_project():
    original = "version: 1\nproject:\n  title: Apunte\n"
    nuevo, mod = asegurar_plugin_en_myst_yml(original)
    assert mod
    assert "version: 1\nproject:\n  plugins:\n    - plugins/dibu-myst.mjs\n  title: Apunte\n" == nuevo


def test_asegurar_plugin_en_myst_yml_sin_project():
    original = "version: 1\n"
    nuevo, mod = asegurar_plugin_en_myst_yml(original)
    assert mod
    assert nuevo == "version: 1\nproject:\n  plugins:\n    - plugins/dibu-myst.mjs\n"


def test_descargar_release_verifica_sha256(monkeypatch):
    datos = PLUGIN_V1.encode("utf-8")
    digest = hashlib.sha256(datos).hexdigest()
    sums = f"{digest}  dibu-myst.mjs\n".encode("utf-8")

    def fake_leer(url: str) -> bytes:
        if url.endswith("/dibu-myst.mjs"):
            return datos
        if url.endswith("/SHA256SUMS"):
            return sums
        raise AssertionError(f"URL inesperada: {url}")

    monkeypatch.setattr("myst_tools.dibu_plugin._leer_url", fake_leer)
    res_bytes, origen = descargar_release("v0.1.0")
    assert res_bytes == datos
    assert origen == "release v0.1.0"


def test_descargar_release_falla_con_sha256_invalido(monkeypatch):
    def fake_leer(url: str) -> bytes:
        if url.endswith("/dibu-myst.mjs"):
            return PLUGIN_V1.encode("utf-8")
        return ("0" * 64 + "  dibu-myst.mjs\n").encode("utf-8")

    monkeypatch.setattr("myst_tools.dibu_plugin._leer_url", fake_leer)
    with pytest.raises(RuntimeError, match="SHA-256"):
        descargar_release("latest")


def test_integrar_actualizar_e_idempotencia_desde_local(tmp_path: Path):
    sitio = tmp_path / "sitio"
    sitio.mkdir()
    (sitio / "myst.yml").write_text("version: 1\nproject:\n  title: Test\n", encoding="utf-8")

    repo_dibu = tmp_path / "dibu-myst"
    (repo_dibu / "dist").mkdir(parents=True)
    mjs = repo_dibu / "dist" / "dibu-myst.mjs"
    mjs.write_text(PLUGIN_V1, encoding="utf-8")

    # 1. Integración inicial
    res1 = integrar_o_actualizar_dibu(sitio, desde=repo_dibu, probar=False)
    assert res1["estado"] == "integrado"
    assert res1["myst_yml_modificado"] is True
    assert res1["plugin_modificado"] is True
    assert (sitio / "plugins" / "dibu-myst.mjs").read_text(encoding="utf-8") == PLUGIN_V1
    assert "plugins/dibu-myst.mjs" in (sitio / "myst.yml").read_text(encoding="utf-8")

    # 2. Idempotente si no cambió
    res2 = integrar_o_actualizar_dibu(sitio, desde=mjs, probar=False)
    assert res2["estado"] == "sin_cambios"

    # 3. Actualización cuando cambia el plugin
    mjs.write_text(PLUGIN_V2, encoding="utf-8")
    res3 = integrar_o_actualizar_dibu(sitio, desde=mjs, probar=False)
    assert res3["estado"] == "actualizado"
    assert res3["version_anterior"] == "0.1.0 (dibu abc1234)"
    assert res3["version"] == "0.2.0 (dibu def5678)"
    assert (sitio / "plugins" / "dibu-myst.mjs").read_text(encoding="utf-8") == PLUGIN_V2


def test_rollback_si_myst_build_falla(tmp_path: Path, monkeypatch):
    sitio = tmp_path / "sitio"
    sitio.mkdir()
    myst_orig = "version: 1\nproject:\n  plugins:\n    - plugins/dibu-myst.mjs\n"
    (sitio / "myst.yml").write_text(myst_orig, encoding="utf-8")
    (sitio / "plugins").mkdir()
    (sitio / "plugins" / "dibu-myst.mjs").write_text(PLUGIN_V1, encoding="utf-8")

    nuevo = tmp_path / "nuevo.mjs"
    nuevo.write_text(PLUGIN_V2, encoding="utf-8")

    monkeypatch.setattr("myst_tools.dibu_plugin.shutil.which", lambda _: "/usr/bin/myst")
    monkeypatch.setattr(
        "myst_tools.dibu_plugin.verificar_sitio_con_myst",
        lambda _: "el plugin informó errores",
    )

    with pytest.raises(RuntimeError, match="se restauró la copia anterior"):
        integrar_o_actualizar_dibu(sitio, desde=nuevo, probar=True)

    assert (sitio / "plugins" / "dibu-myst.mjs").read_text(encoding="utf-8") == PLUGIN_V1


def test_commit_en_git(tmp_path: Path):
    sitio = tmp_path / "sitio"
    sitio.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=sitio, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=sitio, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=sitio, check=True)
    (sitio / "myst.yml").write_text("version: 1\nproject:\n  title: Test\n", encoding="utf-8")
    subprocess.run(["git", "add", "myst.yml"], cwd=sitio, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=sitio, check=True)

    mjs = tmp_path / "dibu-myst.mjs"
    mjs.write_text(PLUGIN_V1, encoding="utf-8")

    res = integrar_o_actualizar_dibu(sitio, desde=mjs, probar=False, commit=True)
    assert res["commit"] is not None
    log = subprocess.run(["git", "log", "-1", "--format=%s"], cwd=sitio, capture_output=True, text=True, check=True)
    assert "integrar dibu-myst a 0.1.0 (dibu abc1234)" in log.stdout


def test_cli_dibu_plugin_json_y_error_sin_myst_yml(tmp_path: Path):
    sitio_vacio = tmp_path / "vacio"
    sitio_vacio.mkdir()
    res_err = runner.invoke(app, ["dibu-plugin", str(sitio_vacio), "--sin-probar"])
    assert res_err.exit_code == 1

    sitio = tmp_path / "sitio"
    sitio.mkdir()
    (sitio / "myst.yml").write_text("version: 1\nproject:\n  title: Test\n", encoding="utf-8")
    mjs = tmp_path / "dibu-myst.mjs"
    mjs.write_text(PLUGIN_V1, encoding="utf-8")

    res_ok = runner.invoke(app, ["dibu-plugin", str(sitio), "--desde", str(mjs), "--sin-probar", "--json"])
    assert res_ok.exit_code == 0
    payload = json.loads(res_ok.output)
    assert payload["schema_version"] == "1.0.0"
    assert payload["comando"] == "dibu-plugin"
    assert payload["ok"] is True
    assert payload["estado"] == "integrado"
