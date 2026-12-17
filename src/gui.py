"""Interface graphique de FaaahBoard."""
import os
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox

import customtkinter as ctk

import audio_engine as ae
import config
import updater
from version import __version__, APP_NAME

try:
    import keyboard  # raccourcis globaux (marchent même quand Discord/un jeu a le focus)
except Exception:  # pragma: no cover
    keyboard = None

NONE_LABEL = "(aucune)"
VB_CABLE_URL = "https://vb-audio.com/Cable/"


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.title(f"{APP_NAME} v{__version__}")
        self.geometry("560x640")
        self.minsize(480, 560)

        self.cfg = config.load()
        self.engine = ae.AudioEngine()
        self.engine.mic_gain = self.cfg["mic_gain"]
        self.engine.sound_gain = self.cfg["sound_gain"]
        self.engine.monitor_gain = self.cfg["monitor_gain"]
        self.engine.mic_enabled = self.cfg["mic_enabled"]

        self._build_header()
        self._build_devices()
        self._build_volumes()
        self._build_sounds()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.refresh_devices(autostart=True)
        self._register_hotkeys()
        self.after(60, self._tick_meter)
        self.after(1500, lambda: self.check_updates(silent=True))

    # ================================================================ UI
    def _build_header(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(bar, text=APP_NAME, font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")
        ctk.CTkLabel(bar, text=f"v{__version__}", text_color="gray").pack(side="left", padx=8, pady=(6, 0))
        self.update_btn = ctk.CTkButton(bar, text="Vérifier les mises à jour", width=180,
                                        command=self.check_updates)
        self.update_btn.pack(side="right")

    def _build_devices(self):
        box = ctk.CTkFrame(self)
        box.pack(fill="x", padx=14, pady=6)
        box.grid_columnconfigure(1, weight=1)

        def row(r, label):
            ctk.CTkLabel(box, text=label, anchor="w").grid(row=r, column=0, sticky="w", padx=10, pady=4)
            cb = ctk.CTkComboBox(box, values=[], state="readonly")
            cb.grid(row=r, column=1, sticky="ew", padx=10, pady=4)
            return cb

        self.mic_cb = row(0, "Micro (entrée)")
        self.virt_cb = row(1, "Sortie virtuelle → Discord")
        self.mon_cb = row(2, "Écoute (ton casque)")

        btns = ctk.CTkFrame(box, fg_color="transparent")
        btns.grid(row=3, column=0, columnspan=2, sticky="ew", padx=10, pady=(4, 8))
        ctk.CTkButton(btns, text="Appliquer / Démarrer", command=self.start_audio).pack(side="left")
        ctk.CTkButton(btns, text="↻", width=36, command=self.refresh_devices).pack(side="left", padx=6)
        self.status = ctk.CTkLabel(btns, text="", anchor="w")
        self.status.pack(side="left", padx=8, fill="x", expand=True)

        self.cable_hint = ctk.CTkButton(
            box, text="VB-Cable non détecté : clique ici pour l'installer (gratuit)",
            fg_color="#8a5a00", hover_color="#a86e00",
            command=lambda: webbrowser.open(VB_CABLE_URL))

    def _build_volumes(self):
        box = ctk.CTkFrame(self)
        box.pack(fill="x", padx=14, pady=6)
        box.grid_columnconfigure(1, weight=1)

        def slider(r, label, key, attr):
            ctk.CTkLabel(box, text=label, anchor="w").grid(row=r, column=0, sticky="w", padx=10, pady=4)
            s = ctk.CTkSlider(box, from_=0, to=2 if key == "mic_gain" else 1,
                              command=lambda v: self._set_gain(key, attr, v))
            s.set(self.cfg[key])
            s.grid(row=r, column=1, sticky="ew", padx=10, pady=4)

        slider(0, "Volume micro", "mic_gain", "mic_gain")
        slider(1, "Volume des sons", "sound_gain", "sound_gain")
        slider(2, "Volume d'écoute", "monitor_gain", "monitor_gain")

        self.mic_switch = ctk.CTkSwitch(box, text="Micro actif", command=self._toggle_mic)
        if self.cfg["mic_enabled"]:
            self.mic_switch.select()
        self.mic_switch.grid(row=3, column=0, sticky="w", padx=10, pady=(4, 8))
        self.meter = ctk.CTkProgressBar(box)
        self.meter.set(0)
        self.meter.grid(row=3, column=1, sticky="ew", padx=10, pady=(4, 8))

    def _build_sounds(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(8, 0))
        ctk.CTkLabel(top, text="Sons", font=ctk.CTkFont(size=16, weight="bold")).pack(side="left")
        ctk.CTkButton(top, text="■ Stop", width=70, fg_color="#7a2a2a", hover_color="#963434",
                      command=self.engine.stop_sounds).pack(side="right")
        ctk.CTkButton(top, text="+ Ajouter un son", width=130,
                      command=self.add_sound).pack(side="right", padx=6)
        ctk.CTkLabel(self, text="Clic droit sur un son : renommer, raccourci, fichier, supprimer",
                     text_color="gray", font=ctk.CTkFont(size=11)).pack(anchor="w", padx=16)

        self.grid_frame = ctk.CTkScrollableFrame(self)
        self.grid_frame.pack(fill="both", expand=True, padx=14, pady=(4, 14))
        for c in range(3):
            self.grid_frame.grid_columnconfigure(c, weight=1)
        self.render_sounds()

    def render_sounds(self):
        for w in self.grid_frame.winfo_children():
            w.destroy()
        for i, s in enumerate(self.cfg["sounds"]):
            label = s["name"] + (f"\n[{s['hotkey'].upper()}]" if s.get("hotkey") else "")
            b = ctk.CTkButton(self.grid_frame, text=label, height=80,
                              font=ctk.CTkFont(size=15, weight="bold"),
                              command=lambda i=i: self.play(i))
            b.grid(row=i // 3, column=i % 3, padx=6, pady=6, sticky="nsew")
            b.bind("<Button-3>", lambda e, i=i: self._sound_menu(e, i))
            if s.get("file") and os.path.exists(s["file"]):
                threading.Thread(target=self._safe_preload, args=(s["file"],), daemon=True).start()

    # ================================================================ audio
    def refresh_devices(self, autostart=False):
        try:
            ins, outs = ae.list_devices()
        except Exception as e:
            self._set_status(f"Erreur audio : {e}", error=True)
            return
        self.mic_cb.configure(values=ins or [NONE_LABEL])
        self.virt_cb.configure(values=outs or [NONE_LABEL])
        self.mon_cb.configure(values=[NONE_LABEL] + outs)

        mic = self.cfg["mic_device"] if self.cfg["mic_device"] in ins else (ins[0] if ins else NONE_LABEL)
        virt = self.cfg["virtual_device"] if self.cfg["virtual_device"] in outs else ae.guess_virtual_output(outs)
        mon = self.cfg["monitor_device"] if self.cfg["monitor_device"] in outs else None
        if mon is None:
            mon = next((o for o in outs if "cable" not in o.lower()), NONE_LABEL)
        self.mic_cb.set(mic)
        self.virt_cb.set(virt or NONE_LABEL)
        self.mon_cb.set(mon)

        if ae.guess_virtual_output(outs) is None:
            self.cable_hint.grid(row=4, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 8))
        else:
            self.cable_hint.grid_remove()

        if autostart and virt:
            self.start_audio()
        elif autostart:
            self._set_status("Choisis une sortie virtuelle puis « Démarrer »", error=True)

    def start_audio(self):
        mic = self.mic_cb.get()
        virt = self.virt_cb.get()
        mon = self.mon_cb.get()
        mic = None if mic == NONE_LABEL else mic
        virt = None if virt == NONE_LABEL else virt
        mon = None if mon == NONE_LABEL else mon
        if virt and mon and virt == mon:
            self._set_status("L'écoute doit être différente de la sortie virtuelle.", error=True)
            return
        try:
            self.engine.start(mic, virt, mon)
        except Exception as e:
            self._set_status(str(e), error=True)
            return
        self.cfg.update(mic_device=mic, virtual_device=virt, monitor_device=mon)
        self._save()
        self._set_status("● En marche", error=False)

    def play(self, i):
        s = self.cfg["sounds"][i]
        if not s.get("file") or not os.path.exists(s["file"]):
            if not self._choose_file_for(i):
                return
            s = self.cfg["sounds"][i]
        if not self.engine.running:
            self._set_status("Audio arrêté : clique sur « Démarrer »", error=True)
            return
        try:
            self.engine.play(s["file"])
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Impossible de lire ce son :\n{e}")

    def _safe_preload(self, path):
        try:
            self.engine.preload(path)
        except Exception:
            pass

    def _set_gain(self, key, attr, value):
        setattr(self.engine, attr, float(value))
        self.cfg[key] = float(value)
        self._save_later()

    def _toggle_mic(self):
        self.engine.mic_enabled = bool(self.mic_switch.get())
        self.cfg["mic_enabled"] = self.engine.mic_enabled
        self._save()

    def _tick_meter(self):
        lvl = self.engine.mic_level * self.engine.mic_gain if self.engine.mic_enabled else 0
        self.meter.set(min(1.0, lvl))
        self.after(60, self._tick_meter)

    # ================================================================ gestion des sons
    def add_sound(self):
        path = self._ask_audio_file()
        if not path:
            return
        name = os.path.splitext(os.path.basename(path))[0][:24]
        self.cfg["sounds"].append({"name": name, "file": config.import_sound_file(path), "hotkey": ""})
        self._save()
        self.render_sounds()

    def _choose_file_for(self, i):
        path = self._ask_audio_file()
        if not path:
            return False
        old = self.cfg["sounds"][i].get("file")
        if old:
            self.engine.forget(old)
        self.cfg["sounds"][i]["file"] = config.import_sound_file(path)
        self._save()
        self.render_sounds()
        return True

    def _ask_audio_file(self):
        return filedialog.askopenfilename(
            title="Choisir un son",
            filetypes=[("Audio", "*.mp3 *.wav *.ogg *.flac"), ("Tous les fichiers", "*.*")])

    def _sound_menu(self, event, i):
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Renommer", command=lambda: self._rename(i))
        m.add_command(label="Définir un raccourci", command=lambda: self._set_hotkey(i))
        m.add_command(label="Changer le fichier", command=lambda: self._choose_file_for(i))
        m.add_separator()
        m.add_command(label="Supprimer", command=lambda: self._delete(i))
        m.tk_popup(event.x_root, event.y_root)

    def _rename(self, i):
        d = ctk.CTkInputDialog(title="Renommer", text="Nouveau nom :")
        name = d.get_input()
        if name:
            self.cfg["sounds"][i]["name"] = name.strip()[:24]
            self._save()
            self.render_sounds()

    def _set_hotkey(self, i):
        if keyboard is None:
            messagebox.showwarning(APP_NAME, "Les raccourcis globaux ne sont pas disponibles.")
            return
        d = ctk.CTkInputDialog(title="Raccourci",
                               text="Touche(s) : ex. f9, ctrl+shift+1, num 5\n(laisser vide pour retirer)")
        hk = d.get_input()
        if hk is None:
            return
        hk = hk.strip().lower()
        if hk:
            try:
                keyboard.parse_hotkey(hk)
            except Exception:
                messagebox.showerror(APP_NAME, f"Raccourci invalide : {hk}")
                return
        self.cfg["sounds"][i]["hotkey"] = hk
        self._save()
        self._register_hotkeys()
        self.render_sounds()

    def _delete(self, i):
        s = self.cfg["sounds"][i]
        if messagebox.askyesno(APP_NAME, f"Supprimer « {s['name']} » ?"):
            self.cfg["sounds"].pop(i)
            self._save()
            self._register_hotkeys()
            self.render_sounds()

    def _register_hotkeys(self):
        if keyboard is None:
            return
        try:
            keyboard.unhook_all_hotkeys()
        except Exception:
            pass
        for s in self.cfg["sounds"]:
            hk, path = s.get("hotkey"), s.get("file")
            if hk and path:
                try:
                    keyboard.add_hotkey(hk, lambda p=path: self.engine.play(p) if self.engine.running else None)
                except Exception:
                    pass

    # ================================================================ mises à jour
    def check_updates(self, silent=False):
        if not silent:
            self.update_btn.configure(state="disabled", text="Vérification…")

        def work():
            try:
                info = updater.check()
                self.after(0, lambda: self._on_update_info(info, silent))
            except Exception as e:
                self.after(0, lambda e=e: self._on_update_error(e, silent))

        threading.Thread(target=work, daemon=True).start()

    def _on_update_error(self, err, silent):
        self.update_btn.configure(state="normal", text="Vérifier les mises à jour")
        if not silent:
            messagebox.showerror(APP_NAME, f"Impossible de vérifier les mises à jour :\n{err}")

    def _on_update_info(self, info, silent):
        self.update_btn.configure(state="normal", text="Vérifier les mises à jour")
        if not info.newer:
            if not silent:
                messagebox.showinfo(APP_NAME, f"Tu as déjà la dernière version (v{__version__}).")
            return
        self.update_btn.configure(text=f"⬆ Mettre à jour (v{info.version})", fg_color="#2a7a3a",
                                  hover_color="#34963f", command=lambda: self._ask_update(info))
        if not silent:
            self._ask_update(info)

    def _ask_update(self, info):
        notes = ("\n\nNouveautés :\n" + info.notes[:600]) if info.notes.strip() else ""
        if not updater.is_frozen():
            messagebox.showinfo(APP_NAME, f"Version v{info.version} disponible.{notes}\n\n"
                                          "(Mode développement : mise à jour auto désactivée.)")
            return
        size = f" ({info.size / 1e6:.0f} Mo)" if info.size else ""
        if not messagebox.askyesno(APP_NAME, f"Nouvelle version v{info.version} disponible{size} "
                                             f"(tu as v{__version__}).{notes}\n\nMettre à jour maintenant ?"):
            return
        self._run_update(info)

    def _run_update(self, info):
        win = ctk.CTkToplevel(self)
        win.title("Mise à jour")
        win.geometry("340x110")
        win.transient(self)
        win.grab_set()
        ctk.CTkLabel(win, text=f"Téléchargement de la v{info.version}…").pack(pady=(16, 8))
        bar = ctk.CTkProgressBar(win, width=280)
        bar.set(0)
        bar.pack()

        def progress(f):
            self.after(0, lambda: bar.set(f))

        def work():
            try:
                new = updater.download(info, progress)
                self.after(0, lambda: self._finish_update(new))
            except Exception as e:
                self.after(0, lambda e=e: (win.destroy(),
                                           messagebox.showerror(APP_NAME, f"Échec de la mise à jour :\n{e}")))

        threading.Thread(target=work, daemon=True).start()

    def _finish_update(self, new_path):
        try:
            self.engine.stop()
            updater.apply_and_restart(new_path)
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Impossible d'installer la mise à jour :\n{e}\n\n"
                                           "Astuce : ne mets pas l'exe dans « Program Files ».")
            self.start_audio()
            return
        self._quit()

    # ================================================================ divers
    def _set_status(self, text, error=False):
        self.status.configure(text=text, text_color="#ff6b6b" if error else "#5fd47a")

    def _save(self):
        try:
            config.save(self.cfg)
        except OSError:
            pass

    def _save_later(self):
        if getattr(self, "_save_job", None):
            self.after_cancel(self._save_job)
        self._save_job = self.after(500, self._save)

    def _quit(self):
        if keyboard is not None:
            try:
                keyboard.unhook_all()
            except Exception:
                pass
        self.engine.stop()
        self.destroy()
        os._exit(0)

    def _on_close(self):
        self._save()
        self._quit()
