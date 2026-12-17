"""Mise à jour intégrée via les Releases GitHub.

Principe : sous Windows on ne peut pas écraser un .exe en cours d'exécution,
mais on PEUT le renommer. Donc :
  1. on télécharge la nouvelle version à côté (FaaahBoard.exe.new)
  2. on renomme l'exe actuel en FaaahBoard.exe.old
  3. on met le nouveau à sa place, on le lance, et on quitte
  4. au démarrage suivant, on supprime le .old
"""
import json
import os
import subprocess
import sys
import urllib.request
from dataclasses import dataclass

from version import __version__, GITHUB_REPO, ASSET_NAME, APP_NAME


@dataclass
class UpdateInfo:
    version: str
    url: str
    size: int
    notes: str
    newer: bool


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def parse_version(v: str):
    parts = []
    for p in v.strip().lstrip("vV").split("."):
        digits = ""
        for ch in p:
            if not ch.isdigit():
                break
            digits += ch
        parts.append(int(digits or 0))
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def _request(url):
    return urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{APP_NAME}/{__version__}",
    })


def check() -> UpdateInfo:
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    try:
        with urllib.request.urlopen(_request(url), timeout=10) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise RuntimeError("Aucune release trouvée (vérifie GITHUB_REPO et que le dépôt est public).")
        raise
    tag = data.get("tag_name", "0")
    asset = next((a for a in data.get("assets", []) if a["name"].lower() == ASSET_NAME.lower()), None)
    if asset is None:
        raise RuntimeError(f"La release {tag} ne contient pas {ASSET_NAME}.")
    return UpdateInfo(
        version=tag.lstrip("vV"),
        url=asset["browser_download_url"],
        size=int(asset.get("size", 0)),
        notes=data.get("body") or "",
        newer=parse_version(tag) > parse_version(__version__),
    )


def download(info: UpdateInfo, progress=None) -> str:
    """Télécharge le nouvel exe à côté de l'actuel. progress(fraction 0..1)."""
    target = sys.executable + ".new"
    done = 0
    with urllib.request.urlopen(_request(info.url), timeout=30) as r, open(target, "wb") as f:
        total = int(r.headers.get("Content-Length") or info.size or 0)
        while True:
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress and total:
                progress(done / total)
    with open(target, "rb") as f:
        if f.read(2) != b"MZ":
            os.remove(target)
            raise RuntimeError("Le fichier téléchargé n'est pas un exécutable valide.")
    if info.size and done != info.size:
        os.remove(target)
        raise RuntimeError("Téléchargement incomplet, réessaie.")
    return target


def apply_and_restart(new_path: str) -> None:
    exe = sys.executable
    old = exe + ".old"
    if os.path.exists(old):
        os.remove(old)
    os.replace(exe, old)          # renommer l'exe en cours : autorisé sous Windows
    try:
        os.replace(new_path, exe)
    except OSError:
        os.replace(old, exe)      # on remet tout comme avant
        raise

    env = os.environ.copy()
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"   # le nouvel exe repart de zéro
    for k in list(env):
        if k.startswith("_PYI") or k == "_MEIPASS2":
            env.pop(k)
    flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen([exe], env=env, creationflags=flags, close_fds=True,
                     cwd=os.path.dirname(exe))


def cleanup_old() -> None:
    if not is_frozen():
        return
    for suffix in (".old", ".new"):
        p = sys.executable + suffix
        try:
            if os.path.exists(p):
                os.remove(p)
        except OSError:
            pass
