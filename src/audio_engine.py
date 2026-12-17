"""Moteur audio : micro + sons mixés vers une sortie virtuelle (VB-Cable),
et sons seuls vers une sortie d'écoute (ton casque)."""
import threading

import numpy as np
import sounddevice as sd
import soundfile as sf

SR = 48000          # fréquence d'échantillonnage interne
BLOCK = 480         # 10 ms par bloc
PREFILL = BLOCK * 3  # tampon micro minimal avant lecture (évite les craquements)
MAX_BUF = SR // 5    # au-delà de 200 ms de retard, on jette le surplus


# ---------------------------------------------------------------- périphériques
def _preferred_hostapi() -> int:
    for i, h in enumerate(sd.query_hostapis()):
        if h["name"] == "MME":  # le plus compatible sous Windows (rééchantillonne tout seul)
            return i
    return sd.default.hostapi


def list_devices():
    """Renvoie (entrées, sorties) : listes de noms de périphériques."""
    api = _preferred_hostapi()
    ins, outs = [], []
    for d in sd.query_devices():
        if d["hostapi"] != api:
            continue
        if d["max_input_channels"] > 0 and d["name"] not in ins:
            ins.append(d["name"])
        if d["max_output_channels"] > 0 and d["name"] not in outs:
            outs.append(d["name"])
    return ins, outs


def find_device(name, kind):
    if not name:
        return None
    api = _preferred_hostapi()
    key = "max_input_channels" if kind == "input" else "max_output_channels"
    for i, d in enumerate(sd.query_devices()):
        if d["hostapi"] == api and d["name"] == name and d[key] > 0:
            return i, d
    return None


def guess_virtual_output(outputs):
    for n in outputs:
        if "cable input" in n.lower():
            return n
    for n in outputs:
        if "virtual" in n.lower() or "voicemeeter" in n.lower():
            return n
    return None


# ---------------------------------------------------------------- sons
def load_sound(path: str) -> np.ndarray:
    data, sr = sf.read(path, dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    else:
        data = data[:, :2]
    if sr != SR and len(data) > 1:
        n = int(round(len(data) * SR / sr))
        x_old = np.arange(len(data))
        x_new = np.linspace(0, len(data) - 1, n)
        data = np.stack([np.interp(x_new, x_old, data[:, c]) for c in range(2)], axis=1)
    return np.ascontiguousarray(data, dtype=np.float32)


class Mixer:
    """Mélange plusieurs sons qui jouent en même temps."""

    def __init__(self):
        self._voices = []  # [données, position]
        self._lock = threading.Lock()

    def add(self, data):
        with self._lock:
            self._voices.append([data, 0])

    def clear(self):
        with self._lock:
            self._voices.clear()

    def mix(self, frames):
        out = np.zeros((frames, 2), dtype=np.float32)
        with self._lock:
            alive = []
            for v in self._voices:
                data, pos = v
                chunk = data[pos:pos + frames]
                out[:len(chunk)] += chunk
                v[1] = pos + frames
                if v[1] < len(data):
                    alive.append(v)
            self._voices = alive
        return out


# ---------------------------------------------------------------- moteur
class AudioEngine:
    def __init__(self):
        self.mic_gain = 1.0
        self.sound_gain = 0.8
        self.monitor_gain = 0.5
        self.mic_enabled = True
        self.mic_level = 0.0

        self._virt_mix = Mixer()
        self._mon_mix = Mixer()
        self._mic_buf = np.zeros(0, dtype=np.float32)
        self._mic_lock = threading.Lock()
        self._prefilling = True
        self._streams = []
        self._cache = {}

    # -- lecture
    def preload(self, path):
        if path and path not in self._cache:
            self._cache[path] = load_sound(path)
        return self._cache.get(path)

    def forget(self, path):
        self._cache.pop(path, None)

    def play(self, path):
        data = self.preload(path)
        if data is None:
            return
        self._virt_mix.add(data)
        self._mon_mix.add(data)

    def stop_sounds(self):
        self._virt_mix.clear()
        self._mon_mix.clear()

    @property
    def running(self):
        return bool(self._streams)

    # -- démarrage / arrêt
    def start(self, mic_name, virtual_name, monitor_name):
        self.stop()
        virt = find_device(virtual_name, "output")
        if virt is None:
            raise RuntimeError("Sortie virtuelle introuvable. Installe VB-Cable puis choisis « CABLE Input ».")
        mic = find_device(mic_name, "input")
        mon = find_device(monitor_name, "output") if monitor_name else None

        with self._mic_lock:
            self._mic_buf = np.zeros(0, dtype=np.float32)
            self._prefilling = True

        try:
            if mic is not None:
                s = sd.InputStream(device=mic[0], samplerate=SR, channels=1, dtype="float32",
                                   blocksize=BLOCK, latency="low", callback=self._on_mic)
                self._streams.append(s)

            ch = min(2, virt[1]["max_output_channels"])
            s = sd.OutputStream(device=virt[0], samplerate=SR, channels=ch, dtype="float32",
                                blocksize=BLOCK, latency="low", callback=self._make_virtual_cb(ch))
            self._streams.append(s)

            if mon is not None:
                ch_m = min(2, mon[1]["max_output_channels"])
                s = sd.OutputStream(device=mon[0], samplerate=SR, channels=ch_m, dtype="float32",
                                    blocksize=BLOCK, latency="low", callback=self._make_monitor_cb(ch_m))
                self._streams.append(s)

            for s in self._streams:
                s.start()
        except Exception:
            self.stop()
            raise

    def stop(self):
        for s in self._streams:
            try:
                s.stop()
                s.close()
            except Exception:
                pass
        self._streams = []
        self.mic_level = 0.0

    # -- callbacks audio (thread temps réel)
    def _on_mic(self, indata, frames, time, status):
        mono = indata[:, 0]
        self.mic_level = float(np.abs(mono).max()) if frames else 0.0
        with self._mic_lock:
            buf = np.concatenate((self._mic_buf, mono))
            if len(buf) > MAX_BUF:
                buf = buf[-PREFILL:]
            self._mic_buf = buf

    def _take_mic(self, frames):
        mic = np.zeros(frames, dtype=np.float32)
        with self._mic_lock:
            if self._prefilling:
                if len(self._mic_buf) >= PREFILL:
                    self._prefilling = False
                else:
                    return mic
            n = min(frames, len(self._mic_buf))
            mic[:n] = self._mic_buf[:n]
            self._mic_buf = self._mic_buf[n:]
            if n < frames:
                self._prefilling = True
        return mic

    def _make_virtual_cb(self, channels):
        def cb(outdata, frames, time, status):
            mic = self._take_mic(frames) * (self.mic_gain if self.mic_enabled else 0.0)
            out = self._virt_mix.mix(frames) * self.sound_gain
            out += mic[:, None]
            _write(outdata, out, channels)
        return cb

    def _make_monitor_cb(self, channels):
        def cb(outdata, frames, time, status):
            out = self._mon_mix.mix(frames) * (self.sound_gain * self.monitor_gain)
            _write(outdata, out, channels)
        return cb


def _write(outdata, stereo, channels):
    np.clip(stereo, -1.0, 1.0, out=stereo)
    if channels == 1:
        outdata[:, 0] = stereo.mean(axis=1)
    else:
        outdata[:] = stereo
