"""Interface graphique de FaaahBoard — mise en page bento grid."""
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

# ---------------------------------------------------------------- palette
BG = "#0c0e13"
CARD = "#151922"
CARD_2 = "#1c212c"
BORDER = "#242a37"
TEXT = "#eef1f7"
MUTED = "#8a93a6"
ACCENT = "#7c5cff"
ACCENT_HOVER = "#6849f0"
SUCCESS = "#3ddc84"
DANGER = "#ff5d6c"
WARN = "#ffb547"
PAD_COLORS = [("#7c5cff", "#6849f0"), ("#ff6b5a", "#ea5645"), ("#19c2a0", "#12a98b"),
              ("#ffb547", "#eb9f2f"), ("#4c8dff", "#3876ea"), ("#ff5fa8", "#ea4893")]
RADIUS = 18
GAP = 6


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title(f"{APP_NAME} v{__version__}")
        self.geometry("1000x700")
        self.minsize(880, 620)
        self.configure(fg_color=BG)

        self.cfg = config.load()
        self.engine = ae.AudioEngine()
        self.engine.mic_gain = self.cfg["mic_gain"]
        self.engine.sound_gain = self.cfg["sound_gain"]
        self.engine.monitor_gain = self.cfg["monitor_gain"]
        self.engine.mic_enabled = self.cfg["mic_enabled"]

        self.f_title = ctk.CTkFont(family="Segoe UI", size=26, weight="bold")
        self.f_label = ctk.CTkFont(family="Segoe UI", size=11, weight="bold")
        self.f_body = ctk.CTkFont(family="Segoe UI", size=13)
        self.f_small = ctk.CTkFont(family="Segoe UI", size=11)
        self.f_pad = ctk.CTkFont(family="Segoe UI", size=15, weight="bold")
        self.f_hero = ctk.CTkFont(family="Segoe UI", size=30, weight="bold")

        self.grid_root = ctk.CTkFrame(self, fg_color="transparent")
        self.grid_root.pack(fill="both", expand=True, padx=12, pady=12)
        for c in range(4):
            self.grid_root.grid_columnconfigure(c, weight=1, uniform="col")
        self.grid_root.grid_rowconfigure(0, weight=0)
        self.grid_root.grid_rowconfigure(1, weight=0)
        self.grid_root.grid_rowconfigure(2, weight=1)

        self._build_header()   # ligne 0, colonnes 0-2
        self._build_update()   # ligne 0, colonne 3
        self._build_mic()      # ligne 1, colonnes 0-1
        self._build_outputs()  # ligne 1, colonnes 2-3
        self._build_sounds()   # ligne 2, colonnes 0-2
        self._build_mix()      # ligne 2, colonne 3

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.refresh_devices(autostart=True)
        self._register_hotkeys()
        self.after(60, self._tick_meter)
        self.after(1500, lambda: self.check_updates(silent=True))

    # ================================================================ helpers UI
    def _card(self, row, col, colspan=1, rowspan=1, title=None):
        f = ctk.CTkFrame(self.grid_root, fg_color=CARD, corner_radius=RADIUS,
                         border_width=1, border_color=BORDER)
        f.grid(row=row, column=col, columnspan=colspan, rowspan=rowspan,
               sticky="nsew", padx=GAP, pady=GAP)
        if title:
            ctk.CTkLabel(f, text=title.upper(), font=self.f_label, text_color=MUTED,
                         anchor="w").pack(fill="x", padx=18, pady=(14, 6))
        return f

    def _combo(self, parent):
        return ctk.CTkComboBox(parent, values=[], state="readonly", height=34,
                               corner_radius=10, border_width=1, border_color=BORDER,
                               fg_color=CARD_2, button_color=CARD_2, button_hover_color=BORDER,
                               dropdown_fg_color=CARD_2, font=self.f_body)

    def _slider(self, parent, key, to=1.0):
        s = ctk.CTkSlider(parent, from_=0, to=to, height=16, button_color=ACCENT,
                          button_hover_color=ACCENT_HOVER, progress_color=ACCENT,
                          fg_color=CARD_2, command=lambda v: self._set_gain(key, v))
        s.set(self.cfg[key])
        return s

    # ================================================================ cartes
    def _build_header(self):
        card = self._card(0, 0, colspan=3)
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=20, pady=16)
        left = ctk.CTkFrame(inner, fg_color="transparent")
        left.pack(side="left", fill="y")
        ctk.CTkLabel(left, text=APP_NAME, font=self.f_title, text_color=TEXT,
                     anchor="w").pack(anchor="w")
        ctk.CTkLabel(left, text="Micro + sons → Discord", font=self.f_body,
                     text_color=MUTED, anchor="w").pack(anchor="w")
        self.discord_hint = ctk.CTkLabel(left, text="", font=self.f_small, text_color="#5b6375",
                                         anchor="w", justify="left")
        self.discord_hint.pack(anchor="w", pady=(10, 0))
        self.status = ctk.CTkLabel(inner, text="  ○  Arrêté  ", font=self.f_label,
                                   fg_color=CARD_2, corner_radius=12, text_color=MUTED, height=28)
        self.status.pack(side="right")

    def _build_update(self):
        card = self._card(0, 3, title="Version")
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18)
        ctk.CTkLabel(row, text=f"v{__version__}", font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
                     text_color=TEXT).pack(side="left")
        self.update_info = ctk.CTkLabel(row, text="", font=self.f_small, text_color=MUTED)
        self.update_info.pack(side="right")
        self.update_btn = ctk.CTkButton(card, text="Vérifier les mises à jour", height=32,
                                        corner_radius=10, fg_color=CARD_2, hover_color=BORDER,
                                        font=self.f_body, command=self.check_updates)
        self.update_btn.pack(fill="x", padx=18, pady=(8, 16))

    def _build_mic(self):
        card = self._card(1, 0, colspan=2, title="Micro")
        self.mic_cb = self._combo(card)
        self.mic_cb.pack(fill="x", padx=18)

        meter_row = ctk.CTkFrame(card, fg_color="transparent")
        meter_row.pack(fill="x", padx=18, pady=(14, 4))
        self.mic_switch = ctk.CTkSwitch(meter_row, text="Actif", font=self.f_body,
                                        progress_color=ACCENT, command=self._toggle_mic)
        if self.cfg["mic_enabled"]:
            self.mic_switch.select()
        self.mic_switch.pack(side="left")
        self.meter = ctk.CTkProgressBar(meter_row, height=10, corner_radius=5,
                                        fg_color=CARD_2, progress_color=SUCCESS)
        self.meter.set(0)
        self.meter.pack(side="left", fill="x", expand=True, padx=(14, 0))

        gain_row = ctk.CTkFrame(card, fg_color="transparent")
        gain_row.pack(fill="x", padx=18, pady=(8, 16))
        ctk.CTkLabel(gain_row, text="Gain", font=self.f_small, text_color=MUTED,
                     width=50, anchor="w").pack(side="left")
        self._slider(gain_row, "mic_gain", to=2.0).pack(side="left", fill="x", expand=True)

    def _build_outputs(self):
        card = self._card(1, 2, colspan=2, title="Sorties")
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x", padx=18)
        grid.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(grid, text="Discord", font=self.f_small, text_color=MUTED,
                     width=60, anchor="w").grid(row=0, column=0, sticky="w")
        self.virt_cb = self._combo(grid)
        self.virt_cb.grid(row=0, column=1, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(grid, text="Écoute", font=self.f_small, text_color=MUTED,
                     width=60, anchor="w").grid(row=1, column=0, sticky="w")
        self.mon_cb = self._combo(grid)
        self.mon_cb.grid(row=1, column=1, sticky="ew")

        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.pack(fill="x", padx=18, pady=(12, 16))
        ctk.CTkButton(btns, text="Démarrer", height=34, corner_radius=10, fg_color=ACCENT,
                      hover_color=ACCENT_HOVER, font=self.f_body,
                      command=self.start_audio).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(btns, text="↻", width=40, height=34, corner_radius=10, fg_color=CARD_2,
                      hover_color=BORDER, command=self.refresh_devices).pack(side="left", padx=(8, 0))
        self.cable_hint = ctk.CTkButton(
            card, text="Sortie virtuelle introuvable — installer VB-Cable", height=30,
            corner_radius=10, fg_color="#3a2a10", hover_color="#4a3614", text_color=WARN,
            font=self.f_small, command=lambda: webbrowser.open(VB_CABLE_URL))

    def _build_sounds(self):
        card = self._card(2, 0, colspan=3)
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(14, 6))
        ctk.CTkLabel(top, text="SONS", font=self.f_label, text_color=MUTED).pack(side="left")
        ctk.CTkLabel(top, text="  clic droit pour modifier", font=self.f_small,
                     text_color="#5b6375").pack(side="left")
        ctk.CTkButton(top, text="+ Ajouter", width=90, height=28, corner_radius=8,
                      fg_color=CARD_2, hover_color=BORDER, font=self.f_small,
                      command=self.add_sound).pack(side="right")

        self.pads = ctk.CTkScrollableFrame(card, fg_color="transparent",
                                           scrollbar_button_color=CARD_2)
        self.pads.pack(fill="both", expand=True, padx=10, pady=(0, 12))
        for c in range(4):
            self.pads.grid_columnconfigure(c, weight=1, uniform="pad")
        self.render_sounds()

    def _build_mix(self):
        card = self._card(2, 3, title="Mix")
        for label, key in (("Volume des sons", "sound_gain"), ("Volume d'écoute", "monitor_gain")):
            ctk.CTkLabel(card, text=label, font=self.f_small, text_color=MUTED,
                         anchor="w").pack(fill="x", padx=18, pady=(6, 2))
            self._slider(card, key).pack(fill="x", padx=18, pady=(0, 8))

        ctk.CTkButton(card, text="■  Stop tous les sons", height=44, corner_radius=12,
                      fg_color="#2a1519", hover_color="#3a1c22", text_color=DANGER,
                      border_width=1, border_color="#4a2229", font=self.f_body,
                      command=self.engine.stop_sounds).pack(side="bottom", fill="x", padx=18, pady=(0, 16))

    def render_sounds(self):
        for w in self.pads.winfo_children():
            w.destroy()
        # Bento : le 1er son est une grande tuile 2×2, les autres remplissent autour.
        occupied = set()
        cols = 4

        def place(r, c, rs, cs):
            for i in range(rs):
                for j in range(cs):
                    occupied.add((r + i, c + j))

        def next_free():
            r = 0
            while True:
                for c in range(cols):
                    if (r, c) not in occupied:
                        return r, c
                r += 1

        for i, s in enumerate(self.cfg["sounds"]):
            color, hover = PAD_COLORS[i % len(PAD_COLORS)]
            hero = i == 0
            missing = not s.get("file") or not os.path.exists(s["file"])
            text = s["name"]
            if s.get("hotkey"):
                text += f"\n{s['hotkey'].upper()}"
            if missing:
                text += "\n+ choisir le fichier"
            b = ctk.CTkButton(self.pads, text=text, corner_radius=16,
                              height=176 if hero else 82,
                              fg_color=color, hover_color=hover, text_color="#ffffff",
                              font=self.f_hero if hero and not missing else self.f_pad,
                              command=lambda i=i: self.play(i))
            if hero:
                r, c = 0, 0
                place(0, 0, 2, 2)
                b.grid(row=0, column=0, rowspan=2, columnspan=2, padx=6, pady=6, sticky="nsew")
            else:
                r, c = next_free()
                place(r, c, 1, 1)
                b.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")
            b.bind("<Button-3>", lambda e, i=i: self._sound_menu(e, i))
            if not missing:
                threading.Thread(target=self._safe_preload, args=(s["file"],), daemon=True).start()

        # Tuile « + » pour ajouter un son
        r, c = next_free()
        ctk.CTkButton(self.pads, text="+", height=82, corner_radius=16, fg_color=CARD_2,
                      hover_color=BORDER, border_width=1, border_color=BORDER,
                      text_color=MUTED, font=self.f_hero,
                      command=self.add_sound).grid(row=r, column=c, padx=6, pady=6, sticky="nsew")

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
            self.cable_hint.pack(fill="x", padx=18, pady=(0, 16))
        else:
            self.cable_hint.pack_forget()

        if autostart and virt:
            self.start_audio()
        elif autostart:
            self._set_status("Choisis une sortie Discord", error=True)

    def start_audio(self):
        mic, virt, mon = self.mic_cb.get(), self.virt_cb.get(), self.mon_cb.get()
        mic = None if mic == NONE_LABEL else mic
        virt = None if virt == NONE_LABEL else virt
        mon = None if mon == NONE_LABEL else mon
        if virt and mon and virt == mon:
            self._set_status("Écoute = sortie Discord ?", error=True)
            return
        try:
            self.engine.start(mic, virt, mon)
        except Exception as e:
            self._set_status("Erreur", error=True)
            messagebox.showerror(APP_NAME, str(e))
            return
        self.cfg.update(mic_device=mic, virtual_device=virt, monitor_device=mon)
        self._save()
        self._set_status("En marche", error=False)
        target = virt.replace("Input", "Output").split(" (")[0] if virt else "?"
        self.discord_hint.configure(
            text=f"Dans Discord › Voix et vidéo › Périphérique d'entrée : « {target} »")

    def play(self, i):
        s = self.cfg["sounds"][i]
        if not s.get("file") or not os.path.exists(s["file"]):
            if not self._choose_file_for(i):
                return
            s = self.cfg["sounds"][i]
        if not self.engine.running:
            self._set_status("Audio arrêté", error=True)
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

    def _set_gain(self, key, value):
        setattr(self.engine, key, float(value))
        self.cfg[key] = float(value)
        self._save_later()

    def _toggle_mic(self):
        self.engine.mic_enabled = bool(self.mic_switch.get())
        self.cfg["mic_enabled"] = self.engine.mic_enabled
        self._save()

    def _tick_meter(self):
        lvl = self.engine.mic_level * self.engine.mic_gain if self.engine.mic_enabled else 0
        self.meter.set(min(1.0, lvl))
        self.meter.configure(progress_color=DANGER if lvl >= 0.98 else SUCCESS)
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
        self._register_hotkeys()
        self.render_sounds()
        return True

    def _ask_audio_file(self):
        return filedialog.askopenfilename(
            title="Choisir un son",
            filetypes=[("Audio", "*.mp3 *.wav *.ogg *.flac"), ("Tous les fichiers", "*.*")])

    def _sound_menu(self, event, i):
        m = tk.Menu(self, tearoff=0, bg=CARD_2, fg=TEXT, activebackground=ACCENT,
                    activeforeground="#ffffff", bd=0)
        m.add_command(label="Renommer", command=lambda: self._rename(i))
        m.add_command(label="Définir un raccourci", command=lambda: self._set_hotkey(i))
        m.add_command(label="Changer le fichier", command=lambda: self._choose_file_for(i))
        if i > 0:
            m.add_command(label="Mettre en grand", command=lambda: self._make_hero(i))
        m.add_separator()
        m.add_command(label="Supprimer", command=lambda: self._delete(i))
        m.tk_popup(event.x_root, event.y_root)

    def _make_hero(self, i):
        self.cfg["sounds"].insert(0, self.cfg["sounds"].pop(i))
        self._save()
        self.render_sounds()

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
            self.update_info.configure(text="à jour ✓", text_color=SUCCESS)
            if not silent:
                messagebox.showinfo(APP_NAME, f"Tu as déjà la dernière version (v{__version__}).")
            return
        self.update_info.configure(text=f"v{info.version} dispo", text_color=WARN)
        self.update_btn.configure(text=f"Installer la v{info.version}", fg_color=ACCENT,
                                  hover_color=ACCENT_HOVER, command=lambda: self._ask_update(info))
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
        win.geometry("360x120")
        win.configure(fg_color=CARD)
        win.transient(self)
        win.grab_set()
        ctk.CTkLabel(win, text=f"Téléchargement de la v{info.version}…", font=self.f_body).pack(pady=(20, 10))
        bar = ctk.CTkProgressBar(win, width=300, progress_color=ACCENT, fg_color=CARD_2)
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
        color = DANGER if error else SUCCESS
        dot = "●" if not error else "!"
        self.status.configure(text=f"  {dot}  {text}  ", text_color=color)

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
