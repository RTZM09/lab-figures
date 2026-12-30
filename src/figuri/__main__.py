from __future__ import annotations

import sys
import traceback
from pathlib import Path


def _friendly_errors(kind, value, trace):
    from PySide6.QtWidgets import QMessageBox
    box = QMessageBox(QMessageBox.Warning, "Figuri OD600", "A apărut o problemă neașteptată. Fișierul tău original nu a fost modificat.\n"
                      "Încearcă din nou; dacă se repetă, trimite textul din „Show Details”.")
    box.setDetailedText("".join(traceback.format_exception(kind, value, trace)))
    box.exec()


def create_app():
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)  # culorile interfetei sunt gandite pe fundal deschis
    return app


def autotest(folder) -> int:
    """Parcurge toti pasii cu date sintetice; folosit pentru verificarea fisierului .exe."""
    from figuri import template
    from figuri.ui.window import MainWindow

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    app = create_app()
    raised = []
    previous, sys.excepthook = sys.excepthook, lambda *error: raised.append("".join(traceback.format_exception(*error)))
    try:
        window = MainWindow(output_dir=folder / "rezultate")
        window.show()

        def shot(name):
            app.processEvents()
            window.grab().save(str(folder / name))

        shot("pas1.png")
        window.open_example()
        shot("pas2.png")
        window.next_button.click()
        shot("pas3.png")
        window.next_button.click()
        window.save_page.save_button.click()
        shot("pas4.png")
        saved = window.saved_folder
        ok = not raised and saved is not None and all((saved / f"figura1.{e}").stat().st_size > 1000 for e in ("svg", "pdf", "png"))
        text = f"OK {saved}" if ok else "\n".join(["ESEC", window.save_page.result.text(), *raised])

        # al doilea parcurs: trei experimente sintetice si ANOVA
        path = folder / "exemplu_3_experimente.xlsx"
        template.write_example(path, experiments=3)
        window.open_file(path)
        window.check_page.independent_box.click()
        shot("anova_pas2.png")
        window.next_button.click()
        shot("anova_pas3.png")
        window.next_button.click()
        window.save_page.save_button.click()
        saved = window.saved_folder
        if ok and (raised or saved is None or not (saved / "diagnostic_anova.png").exists()):
            ok, text = False, "\n".join(["ESEC la ANOVA", window.save_page.result.text(), *raised])
        window.close()
    except Exception:
        ok, text = False, "ESEC\n" + traceback.format_exc()
    finally:
        sys.excepthook = previous
    (folder / "rezultat.txt").write_text(text, encoding="utf-8")
    return 0 if ok else 1


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--autotest":
        return autotest(sys.argv[2])
    from figuri.ui.window import MainWindow

    app = create_app()
    sys.excepthook = _friendly_errors
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
