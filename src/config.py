"""Chargement / sauvegarde des réglages dans %APPDATA%/FaaahBoard."""
import json
import os
import shutil
import sys

from version import APP_NAME


def app_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, APP_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def sounds_dir() -> str:
    path = os.path.join(app_dir(), "sounds")
    os.makedirs(path, exist_ok=True)
    return path


def bundled_sounds_dir() -> str:
    """Dossier 'sounds' embarqué dans l'exe (ou à côté du code en mode dev)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, "sounds")


CONFIG_PATH = os.path.join(app_dir(), "config.json")
AUDIO_EXT = (".mp3", ".wav", ".ogg", ".flac")

DEFAULTS = {
    "mic_device": None,
    "virtual_device": None,
    "monitor_device": None,
    "mic_gain": 1.0,
    "sound_gain": 0.8,
    "monitor_gain": 0.5,
    "mic_enabled": True,
    "sounds": [],
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    _install_bundled_sounds(cfg)
    return cfg


def save(cfg: dict) -> None:
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, CONFIG_PATH)


def import_sound_file(src: str) -> str:
    """Copie un fichier audio dans le dossier de l'app et renvoie le nouveau chemin."""
    name = os.path.basename(src)
    dst = os.path.join(sounds_dir(), name)
    root, ext = os.path.splitext(name)
    i = 1
    while os.path.exists(dst) and os.path.abspath(dst) != os.path.abspath(src):
        dst = os.path.join(sounds_dir(), f"{root}_{i}{ext}")
        i += 1
    if os.path.abspath(dst) != os.path.abspath(src):
        shutil.copy2(src, dst)
    return dst


def _install_bundled_sounds(cfg: dict) -> None:
    """Au premier lancement : ajoute les sons fournis avec l'exe (ex: faaah.mp3)."""
    known = {os.path.basename(s.get("file") or "").lower() for s in cfg["sounds"]}
    bundled = bundled_sounds_dir()
    if os.path.isdir(bundled):
        for fn in sorted(os.listdir(bundled)):
            if fn.lower().endswith(AUDIO_EXT) and fn.lower() not in known:
                path = import_sound_file(os.path.join(bundled, fn))
                cfg["sounds"].append({
                    "name": os.path.splitext(fn)[0].capitalize(),
                    "file": path,
                    "hotkey": "f9" if not cfg["sounds"] else "",
                })
    if not cfg["sounds"]:
        # Pas de fichier fourni : bouton "Faaah" vide, on demandera le fichier au clic.
        cfg["sounds"].append({"name": "Faaah", "file": None, "hotkey": "f9"})
