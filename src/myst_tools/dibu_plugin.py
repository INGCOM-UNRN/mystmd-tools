"""Integración y actualización del plugin dibu-myst en un sitio MyST."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional, Tuple

REPO_DIBU_MYST = "INGCOM-UNRN/dibu-myst"
ARCHIVO_PLUGIN = "dibu-myst.mjs"
RUTA_PLUGIN_REL = f"plugins/{ARCHIVO_PLUGIN}"

_RE_VERSION = re.compile(r'^export const VERSION = "([^"]+)";', re.MULTILINE)
_RE_MOTOR = re.compile(r'^export const MOTOR = "([^"]+)";', re.MULTILINE)
_RE_PLUGIN_LOCAL = re.compile(r"^\s*-\s*['\"]?(\./)?plugins/dibu-myst\.mjs['\"]?\s*(?:#.*)?$")
_RE_PLUGIN_REMOTO = re.compile(
    r"^(\s*-\s*)['\"]?https?://[^'\"\s]+/dibu-myst\.mjs['\"]?\s*(#.*)?$"
)
_RE_ERRORES_LOG = re.compile(r"dibu: |dibu-myst:|plugins/dibu-myst\.mjs")


def describir_plugin(contenido: str) -> str:
    """Extrae versión y commit de motor de `dibu-myst.mjs`."""
    m_ver = _RE_VERSION.search(contenido)
    m_mot = _RE_MOTOR.search(contenido)
    ver = m_ver.group(1) if m_ver else "?"
    mot = m_mot.group(1) if m_mot else ""
    return f"{ver} (dibu {mot})" if mot else ver


def asegurar_plugin_en_myst_yml(texto: str) -> Tuple[str, bool]:
    """Asegura que `project.plugins` en `myst.yml` incluya `plugins/dibu-myst.mjs`.

    Preserva comentarios y formato existente. Devuelve `(nuevo_texto, modificado)`.
    """
    lineas = texto.splitlines(keepends=True)
    salto = "\n"
    for ln in lineas:
        if ln.endswith("\r\n"):
            salto = "\r\n"
            break

    for ln in lineas:
        if _RE_PLUGIN_LOCAL.match(ln.rstrip("\r\n")):
            return texto, False

    # Si había una referencia remota a dibu-myst.mjs, reemplazarla por la copia local.
    for i, ln in enumerate(lineas):
        sin_nl = ln.rstrip("\r\n")
        m_rem = _RE_PLUGIN_REMOTO.match(sin_nl)
        if m_rem:
            comentario = f" {m_rem.group(2)}" if m_rem.group(2) else ""
            nl = ln[len(sin_nl):] or salto
            lineas[i] = f"{m_rem.group(1)}{RUTA_PLUGIN_REL}{comentario}{nl}"
            return "".join(lineas), True

    # Buscar bloque `project:` a nivel raíz.
    idx_project: Optional[int] = None
    for i, ln in enumerate(lineas):
        if re.match(r"^project:\s*(?:#.*)?$", ln.rstrip("\r\n")):
            idx_project = i
            break

    if idx_project is None:
        prefijo = "" if (not texto or texto.endswith(("\n", "\r\n"))) else salto
        bloque = f"{prefijo}project:{salto}  plugins:{salto}    - {RUTA_PLUGIN_REL}{salto}"
        return texto + bloque, True

    # Determinar fin e indentación de hijos de `project:`.
    fin_project = len(lineas)
    indent_hijo = "  "
    idx_plugins: Optional[int] = None
    indent_plugins = ""

    for i in range(idx_project + 1, len(lineas)):
        sin_nl = lineas[i].rstrip("\r\n")
        if not sin_nl.strip() or sin_nl.lstrip().startswith("#"):
            continue
        indent = len(sin_nl) - len(sin_nl.lstrip(" "))
        if indent == 0:
            fin_project = i
            break
        if indent_hijo == "  ":
            indent_hijo = " " * indent
        if re.match(r"^\s+plugins:\s*(?:\[\s*\])?\s*(?:#.*)?$", sin_nl):
            idx_plugins = i
            indent_plugins = " " * indent
            break

    if idx_plugins is not None:
        linea_plugins = lineas[idx_plugins].rstrip("\r\n")
        if re.match(r"^\s+plugins:\s*\[\s*\]\s*(?:#.*)?$", linea_plugins):
            nl = lineas[idx_plugins][len(linea_plugins):] or salto
            lineas[idx_plugins] = f"{indent_plugins}plugins:{nl}{indent_plugins}  - {RUTA_PLUGIN_REL}{nl}"
            return "".join(lineas), True

        # Insertar al final de la lista `plugins:`.
        pos_insercion = idx_plugins + 1
        indent_item = indent_plugins + "  "
        for j in range(idx_plugins + 1, fin_project):
            sin_nl = lineas[j].rstrip("\r\n")
            if not sin_nl.strip() or sin_nl.lstrip().startswith("#"):
                continue
            indent = len(sin_nl) - len(sin_nl.lstrip(" "))
            if indent <= len(indent_plugins) and not sin_nl.lstrip().startswith("-"):
                break
            if sin_nl.lstrip().startswith("-"):
                indent_item = " " * indent
            pos_insercion = j + 1
        lineas.insert(pos_insercion, f"{indent_item}- {RUTA_PLUGIN_REL}{salto}")
        return "".join(lineas), True

    # `project:` existe pero no tiene `plugins:`: insertarlo justo debajo de `project:`.
    nueva_seccion = (
        f"{indent_hijo}plugins:{salto}"
        f"{indent_hijo}  - {RUTA_PLUGIN_REL}{salto}"
    )
    lineas.insert(idx_project + 1, nueva_seccion)
    return "".join(lineas), True


def resolver_origen_local(desde: Path) -> Path:
    """Resuelve la ruta local a `dibu-myst.mjs` desde un archivo o repositorio `dibu-myst`."""
    if desde.is_file():
        return desde
    if desde.is_dir():
        for candidato in (desde / "dist" / ARCHIVO_PLUGIN, desde / ARCHIVO_PLUGIN):
            if candidato.is_file():
                return candidato
    raise FileNotFoundError(
        f"No se encontró {ARCHIVO_PLUGIN} en {desde} (esperado archivo .mjs o directorio con dist/{ARCHIVO_PLUGIN})."
    )


def _leer_url(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "myst-tools"})
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
        return resp.read()


def descargar_release(release: str = "latest") -> Tuple[bytes, str]:
    """Descarga `dibu-myst.mjs` desde un release de GitHub y verifica su `SHA256SUMS`."""
    if release == "latest":
        base = f"https://github.com/{REPO_DIBU_MYST}/releases/latest/download"
    else:
        base = f"https://github.com/{REPO_DIBU_MYST}/releases/download/{release}"

    try:
        plugin_bytes = _leer_url(f"{base}/{ARCHIVO_PLUGIN}")
        sums_bytes = _leer_url(f"{base}/SHA256SUMS")
    except urllib.error.URLError as exc:
        raise RuntimeError(f"No se pudo descargar {ARCHIVO_PLUGIN} desde {base}: {exc}") from exc

    esperado: Optional[str] = None
    for linea in sums_bytes.decode("utf-8", errors="replace").splitlines():
        partes = linea.strip().split()
        if len(partes) >= 2 and partes[-1].lstrip("*") == ARCHIVO_PLUGIN:
            esperado = partes[0].lower()
            break

    if not esperado:
        raise RuntimeError(f"SHA256SUMS de {base} no contiene entrada para {ARCHIVO_PLUGIN}.")

    actual = hashlib.sha256(plugin_bytes).hexdigest().lower()
    if actual != esperado:
        raise RuntimeError(
            f"El SHA-256 de {ARCHIVO_PLUGIN} no coincide (esperado {esperado}, obtenido {actual})."
        )

    return plugin_bytes, f"release {release}"


def verificar_sitio_con_myst(sitio: Path) -> Optional[str]:
    """Ejecuta `myst build --site` en `sitio` y valida que el plugin cargue sin errores.

    Devuelve `None` si todo está bien, o un mensaje de error si falló.
    """
    proc = subprocess.run(
        ["myst", "build", "--site"],
        cwd=sitio,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    salida = (proc.stdout or "") + (proc.stderr or "")
    lineas = salida.splitlines()

    problema: Optional[str] = None
    if proc.returncode != 0:
        problema = "myst terminó con error (puede no deberse al plugin: revisá el log)"
    elif not any("🔌" in ln and RUTA_PLUGIN_REL in ln for ln in lineas):
        problema = f"myst no cargó {RUTA_PLUGIN_REL}"
    elif any("🔌" not in ln and _RE_ERRORES_LOG.search(ln) for ln in lineas):
        problema = "el plugin informó errores"

    if problema is not None:
        build_dir = sitio / "_build"
        if build_dir.is_dir():
            (build_dir / "actualizar-plugin.log").write_text(salida, encoding="utf-8")
    return problema


def integrar_o_actualizar_dibu(
    sitio: Path,
    *,
    release: str = "latest",
    desde: Optional[Path] = None,
    probar: bool = True,
    commit: bool = False,
) -> dict:
    """Integra o actualiza `plugins/dibu-myst.mjs` y `myst.yml` en `sitio`."""
    myst_yml = sitio / "myst.yml"
    if not myst_yml.is_file():
        raise FileNotFoundError(f"No se encontró myst.yml en {sitio}.")

    if desde is not None:
        archivo_origen = resolver_origen_local(desde)
        plugin_bytes = archivo_origen.read_bytes()
        origen = str(archivo_origen)
    else:
        plugin_bytes, origen = descargar_release(release)

    version_nueva = describir_plugin(plugin_bytes.decode("utf-8", errors="replace"))

    myst_yml_anterior = myst_yml.read_text(encoding="utf-8")
    myst_yml_nuevo, myst_yml_modificado = asegurar_plugin_en_myst_yml(myst_yml_anterior)

    destino = sitio / RUTA_PLUGIN_REL
    plugin_anterior: Optional[bytes] = destino.read_bytes() if destino.is_file() else None
    version_anterior = (
        describir_plugin(plugin_anterior.decode("utf-8", errors="replace"))
        if plugin_anterior is not None
        else None
    )
    plugin_modificado = plugin_anterior != plugin_bytes

    if not myst_yml_modificado and not plugin_modificado:
        return {
            "sitio": str(sitio),
            "estado": "sin_cambios",
            "version": version_nueva,
            "version_anterior": version_anterior,
            "origen": origen,
            "myst_yml_modificado": False,
            "plugin_modificado": False,
            "verificado": False,
            "myst_disponible": bool(shutil.which("myst")),
            "commit": None,
        }

    if myst_yml_modificado:
        myst_yml.write_text(myst_yml_nuevo, encoding="utf-8")
    if plugin_modificado:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(plugin_bytes)

    verificado = False
    myst_disponible = bool(shutil.which("myst"))
    if probar and myst_disponible:
        problema = verificar_sitio_con_myst(sitio)
        if problema is not None:
            # Restaurar estado anterior.
            if myst_yml_modificado:
                myst_yml.write_text(myst_yml_anterior, encoding="utf-8")
            if plugin_modificado:
                if plugin_anterior is not None:
                    destino.write_bytes(plugin_anterior)
                elif destino.exists():
                    destino.unlink()
            raise RuntimeError(f"{problema}; se restauró la copia anterior.")
        verificado = True

    commit_hash: Optional[str] = None
    if commit:
        archivos_git = []
        if plugin_modificado:
            archivos_git.append(RUTA_PLUGIN_REL)
        if myst_yml_modificado:
            archivos_git.append("myst.yml")
        if archivos_git:
            accion = "integrar" if plugin_anterior is None else "actualizar"
            subprocess.run(["git", "-C", str(sitio), "add", "--", *archivos_git], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(sitio),
                    "commit",
                    "-q",
                    "-m",
                    f"build(myst): {accion} dibu-myst a {version_nueva}",
                    "-m",
                    f"Copia de {RUTA_PLUGIN_REL} tomada de {origen}.",
                    "--",
                    *archivos_git,
                ],
                check=True,
            )
            res_hash = subprocess.run(
                ["git", "-C", str(sitio), "log", "-1", "--format=%h"],
                capture_output=True,
                text=True,
                check=True,
            )
            commit_hash = res_hash.stdout.strip()

    estado = "integrado" if plugin_anterior is None else "actualizado"
    return {
        "sitio": str(sitio),
        "estado": estado,
        "version": version_nueva,
        "version_anterior": version_anterior,
        "origen": origen,
        "myst_yml_modificado": myst_yml_modificado,
        "plugin_modificado": plugin_modificado,
        "verificado": verificado,
        "myst_disponible": myst_disponible,
        "commit": commit_hash,
    }
