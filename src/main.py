import sys
import traceback


def main():
    import updater
    updater.cleanup_old()  # supprime l'ancienne version après une mise à jour

    from gui import App
    App().mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # En mode --noconsole on ne verrait rien : on affiche l'erreur dans une boîte.
        err = traceback.format_exc()
        try:
            import tkinter.messagebox as mb
            mb.showerror("FaaahBoard - erreur", err)
        except Exception:
            print(err, file=sys.stderr)
        sys.exit(1)
