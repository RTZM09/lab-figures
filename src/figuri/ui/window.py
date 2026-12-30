from __future__ import annotations

import tempfile
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import __version__, importer, project, template
from ..pipeline import AnalysisBlocked, Settings, analyze, require_ready
from ..plot_fig1 import FigureOptions
from .pages import CheckPage, FigurePage, SavePage, StartPage

STEPS = ["1. Alege fișierul", "2. Verifică datele", "3. Figura", "4. Salvează"]

STYLE = """
* { font-size: 14px; color: #1f2933; }
QMainWindow, QWidget#root, QScrollArea, QScrollArea > QWidget > QWidget { background: #f6f7f9; }
QLabel { background: transparent; }
QLabel#big { font-size: 22px; font-weight: 600; }
QLabel#section { font-weight: 600; }
QLabel#muted { color: #5b6774; }
QLabel#error { color: #a3221a; background: #fdeceb; border-radius: 6px; padding: 12px; }
QLabel#note { color: #5a4300; background: #fff6dc; border-radius: 6px; padding: 10px; font-size: 13px; }
QLabel#status { background: #fff6dc; border-radius: 6px; padding: 12px; font-weight: 600; }
QLabel#status[ok="true"] { background: #e3f4e8; color: #14532d; }
QLabel#step { color: #7a8794; padding: 8px 14px; border-radius: 6px; }
QLabel#step[current="true"] { background: #1d4f91; color: white; font-weight: 600; }
QLabel#preview { background: white; border: 1px solid #d5dae0; border-radius: 6px; }
QFrame#drop { background: white; border: 2px dashed #9fb3c8; border-radius: 12px; }
QGroupBox { background: white; border: 1px solid #d5dae0; border-radius: 8px; margin-top: 12px; padding: 14px 10px 10px 10px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; }
QGroupBox QLabel, QGroupBox QCheckBox, QGroupBox QRadioButton { font-weight: 400; }
QPushButton { background: white; border: 1px solid #b6c1cc; border-radius: 6px; padding: 9px 16px; }
QPushButton:hover { background: #eef3f8; }
QPushButton:focus { border: 2px solid #1d4f91; }
QPushButton#primary { background: #1d4f91; color: white; border-color: #1d4f91; font-weight: 600; padding: 11px 26px; }
QPushButton#primary:hover { background: #173f75; }
QPushButton:disabled, QPushButton#primary:disabled { background: #dfe4e9; color: #7a8794; border-color: #dfe4e9; }
QPushButton#link { border: none; background: transparent; color: #1d4f91; text-decoration: underline; padding: 4px; }
QLineEdit { background: white; border: 1px solid #b6c1cc; border-radius: 5px; padding: 6px; }
QTableWidget { background: white; border: 1px solid #d5dae0; }
"""


class MainWindow(QMainWindow):
    def __init__(self, output_dir=None):
        super().__init__()
        self.setWindowTitle(f"Figuri OD600 {__version__}")
        self.resize(1120, 760)
        self.setStyleSheet(STYLE)
        documents = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or str(Path.home())
        self.documents = Path(documents)
        self.output_dir = Path(output_dir) if output_dir else self.documents / "Figuri OD600"
        self.source: Path | None = None
        self.sheets: list[str] = []
        self.settings = Settings()
        self.analysis = None
        self.blocked = "Alege un fișier."
        self.saved_folder: Path | None = None
        self._temp = tempfile.TemporaryDirectory(prefix="figuri-od600-", ignore_cleanup_errors=True)

        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 18, 24, 18)
        header = QHBoxLayout()
        self.step_labels = [QLabel(text, objectName="step") for text in STEPS]
        for item in self.step_labels:
            header.addWidget(item)
        header.addStretch()
        layout.addLayout(header)
        layout.addSpacing(8)

        self.start_page, self.check_page, self.figure_page, self.save_page = StartPage(), CheckPage(), FigurePage(), SavePage()
        self.stack = QStackedWidget()
        for page in (self.start_page, self.check_page, self.figure_page, self.save_page):
            self.stack.addWidget(page)
        layout.addWidget(self.stack, 1)

        footer = QHBoxLayout()
        self.back_button = QPushButton("Înapoi")
        self.next_button = QPushButton("Continuă", objectName="primary")
        self.back_button.clicked.connect(lambda: self.go(self.step - 1))
        self.next_button.clicked.connect(lambda: self.go(self.step + 1))
        footer.addWidget(self.back_button)
        footer.addStretch()
        footer.addWidget(self.next_button)
        layout.addLayout(footer)

        self.start_page.choose.connect(self.choose_file)
        self.start_page.dropped.connect(self.open_file)
        self.start_page.make_template.connect(self.create_template)
        self.start_page.example.connect(self.open_example)
        self.start_page.open_project.connect(self.choose_project)
        self.check_page.changed.connect(self.update_settings)
        self.figure_page.changed.connect(self.update_figure)
        self.save_page.save.connect(self.save)
        self.save_page.change_folder.connect(self.choose_output)
        self.save_page.open_folder.connect(lambda: self._show(self.saved_folder))
        self.save_page.restart.connect(self.restart)
        self.go(0)

    @property
    def step(self) -> int:
        return self.stack.currentIndex()

    def go(self, step: int) -> None:
        if self.step == 2:
            self.settings.figure = self.figure_page.options()
        self.stack.setCurrentIndex(max(0, min(step, 3)))
        if self.step == 2:
            self.figure_page.draw(self.analysis)
        if self.step == 3:
            self.save_page.where.setText(f"Se salvează în: {self.output_dir}")
            self.save_page.show_result("", False)
        self._refresh()

    def _refresh(self) -> None:
        for i, item in enumerate(self.step_labels):
            item.setProperty("current", i == self.step)
            item.style().polish(item)
        self.back_button.setVisible(self.step > 0)
        self.next_button.setVisible(self.step < 3)
        self.next_button.setEnabled(not self.blocked)

    # --- fisiere ---
    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Alege fișierul cu măsurătorile", str(self.documents), "Excel sau CSV (*.xlsx *.csv)")
        if path:
            self.open_file(path)

    def choose_project(self):
        start = self.output_dir if self.output_dir.is_dir() else self.documents
        path = QFileDialog.getExistingDirectory(self, "Alege folderul salvat anterior", str(start))
        if path:
            self.open_project(path)

    def choose_output(self):
        path = QFileDialog.getExistingDirectory(self, "Unde salvez rezultatele?", str(self.documents))
        if path:
            self.output_dir = Path(path)
            self.save_page.where.setText(f"Se salvează în: {self.output_dir}")

    def create_template(self):
        path, _ = QFileDialog.getSaveFileName(self, "Unde salvez tabelul?", str(self.documents / "Date Figura 1.xlsx"), "Excel (*.xlsx)")
        if path:
            path = Path(path).with_suffix(".xlsx")
            try:
                template.write_template(path)
            except OSError as exc:
                self.start_page.show_message(f"Nu am putut salva tabelul. Dacă este deschis în Excel, închide-l. ({exc})")
                return
            self._show(path)

    def open_example(self):
        path = Path(self._temp.name) / "exemplu_sintetic.xlsx"
        template.write_example(path)
        self.open_file(path)

    def open_project(self, folder):
        try:
            source, settings = project.load(folder)
        except project.ProjectError as exc:
            self.start_page.show_message(str(exc))
            return
        self.open_file(source, settings)

    def open_file(self, path, settings: Settings | None = None):
        path, settings = Path(path), settings or Settings()
        try:
            sheets = importer.list_sheets(path)
            analysis = analyze(path, settings)
        except (importer.ImportError_, OSError) as exc:
            message = str(exc) if isinstance(exc, importer.ImportError_) else f"Fișierul nu poate fi deschis. ({exc})"
            self.start_page.show_message(message)
            self.blocked = message
            self.go(0)
            return
        self.start_page.show_message("")
        self.source, self.sheets, self.settings, self.saved_folder = path, sheets, settings, None
        self.figure_page.set_options(settings.figure or FigureOptions().__dict__)
        self._show_analysis(analysis, new_file=True)
        self.go(1)

    # --- setari ---
    def update_settings(self, changes: dict):
        settings = replace(self.settings, **changes)
        try:
            analysis = analyze(self.source, settings)
        except (importer.ImportError_, OSError) as exc:
            self.start_page.show_message(str(exc))
            self.blocked = str(exc)
            self.go(0)
            return
        self.settings = settings
        self._show_analysis(analysis)
        self._refresh()

    def _show_analysis(self, analysis, new_file=False):
        self.analysis = analysis
        try:
            require_ready(analysis)
            self.blocked = ""
        except AnalysisBlocked as exc:
            self.blocked = str(exc)
        self.check_page.show_analysis(analysis, self.sheets, self.blocked, new_file)

    def update_figure(self, options: dict):
        self.settings.figure = options
        if self.step == 2:
            self.figure_page.draw(self.analysis)

    # --- salvare ---
    def save(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.saved_folder = project.save(self.source, self.settings, self.output_dir, self.save_page.name_edit.text())
            self.save_page.show_result(f"Gata! Totul este salvat în: {self.saved_folder}", True)
        except (OSError, AnalysisBlocked, importer.ImportError_, project.ProjectError) as exc:
            self.save_page.show_result(f"Nu am putut salva: {exc}", False)
        finally:
            QApplication.restoreOverrideCursor()

    def _show(self, path):
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def restart(self):
        self.source, self.analysis, self.saved_folder = None, None, None
        self.settings, self.blocked = Settings(), "Alege un fișier."
        self.go(0)

    def closeEvent(self, event):
        self._temp.cleanup()
        super().closeEvent(event)
