"""Cei patru pasi. Paginile doar afiseaza si emit semnale; calculele sunt in pipeline."""
from __future__ import annotations

import io

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QRadioButton, QScrollArea, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..importer import COLUMNS, LABELS, REQUIRED, ROW, is_empty
from ..plot_fig1 import FigureOptions, build
from ..stats import format_p
from ..validation import ERROR


def label(text="", name="", wrap=True) -> QLabel:
    widget = QLabel(text)
    widget.setWordWrap(wrap)
    if name:
        widget.setObjectName(name)
    return widget


class StartPage(QWidget):
    choose, make_template, example, open_project = Signal(), Signal(), Signal(), Signal()
    dropped = Signal(str)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        layout = QVBoxLayout(self)
        layout.addStretch()
        box = QFrame(objectName="drop")
        inner = QVBoxLayout(box)
        inner.setContentsMargins(40, 36, 40, 36)
        inner.setSpacing(14)
        inner.addWidget(label("Alege fișierul Excel cu măsurătorile", "big", wrap=False), alignment=Qt.AlignCenter)
        inner.addWidget(label("sau trage-l cu mouse-ul aici (.xlsx sau .csv)", "muted", wrap=False), alignment=Qt.AlignCenter)
        button = QPushButton("Alege fișierul…", objectName="primary")
        button.clicked.connect(self.choose)
        inner.addWidget(button, alignment=Qt.AlignCenter)
        inner.addWidget(label("Fișierul tău este doar citit. Nu va fi modificat.", "muted", wrap=False), alignment=Qt.AlignCenter)
        layout.addWidget(box)
        self.message = label("", "error")
        self.message.hide()
        layout.addWidget(self.message)
        layout.addSpacing(18)
        layout.addWidget(label("Folosești programul prima dată?", "section", wrap=False), alignment=Qt.AlignCenter)
        row = QHBoxLayout()
        row.addStretch()
        for text, signal in (("Creează un tabel Excel de completat", self.make_template), ("Vezi un exemplu", self.example),
                             ("Deschide un rezultat salvat", self.open_project)):
            b = QPushButton(text)
            b.clicked.connect(signal)
            row.addWidget(b)
        row.addStretch()
        layout.addLayout(row)
        layout.addStretch()

    def show_message(self, text: str) -> None:
        self.message.setText(text)
        self.message.setVisible(bool(text))

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].toLocalFile().lower().endswith((".xlsx", ".csv")):
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.dropped.emit(event.mimeData().urls()[0].toLocalFile())


class CheckPage(QWidget):
    changed = Signal(dict)  # setarile modificate

    def __init__(self):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        outer.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setSpacing(12)
        self.status = label("", "status")
        layout.addWidget(self.status)

        self.sheet_row = QWidget()
        row = QHBoxLayout(self.sheet_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("Foaia din Excel:"))
        self.sheet_box = QComboBox()
        self.sheet_box.activated.connect(lambda: self.changed.emit({"sheet": self.sheet_box.currentText(), "mapping": None, "subset": None,
                                                                    "blank_mode": None, "exclude_errors": False, "independent_confirmed": False}))
        row.addWidget(self.sheet_box)
        row.addStretch()
        layout.addWidget(self.sheet_row)

        self.mapping_group = QGroupBox("Spune-mi ce conține fiecare coloană")
        form = QFormLayout(self.mapping_group)
        self.mapping_boxes = {}
        for name in COLUMNS:
            box = QComboBox()
            box.currentIndexChanged.connect(self._mapping_changed)
            self.mapping_boxes[name] = box
            form.addRow(LABELS[name] + (" *" if name in REQUIRED else ""), box)
        form.addRow(label("Câmpurile cu * sunt obligatorii.", "muted"))

        self.blank_group = QGroupBox("Fișierul nu conține valori de blank. Cum sunt valorile OD600?")
        col = QVBoxLayout(self.blank_group)
        self.blank_done = QRadioButton("Blank-ul a fost deja scăzut din toate valorile")
        self.blank_none = QRadioButton("Blank-ul nu a fost scăzut; continuă fără corecție (va fi scris în raport)")
        self.blank_done.clicked.connect(lambda: self.changed.emit({"blank_mode": "deja_scazut"}))
        self.blank_none.clicked.connect(lambda: self.changed.emit({"blank_mode": "fara_corectie"}))
        col.addWidget(self.blank_done)
        col.addWidget(self.blank_none)

        self.subset_group = QGroupBox("Ce date intră în această figură?")
        col = QVBoxLayout(self.subset_group)
        self.subset_box = QComboBox()
        self.subset_box.currentIndexChanged.connect(lambda: self.changed.emit({"subset": self.subset_box.currentData(), "independent_confirmed": False}))
        col.addWidget(self.subset_box)

        self.problem_group = QGroupBox("Ce am observat în date")
        col = QVBoxLayout(self.problem_group)
        self.problem_label = label("", "problems")
        self.problem_label.setTextFormat(Qt.PlainText)
        self.problem_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        col.addWidget(self.problem_label)
        self.exclude_box = QCheckBox("Am înțeles. Continuă fără rândurile cu erori")
        self.exclude_box.clicked.connect(lambda on: self.changed.emit({"exclude_errors": on}))
        col.addWidget(self.exclude_box)

        self.anova_group = QGroupBox("Test statistic: ANOVA cu doi factori (lumină × timp)")
        col = QVBoxLayout(self.anova_group)
        self.anova_label = label("")
        col.addWidget(self.anova_label)
        self.independent_box = QCheckBox("Confirm: fiecare experiment a fost refăcut separat, cu altă cultură de pornire")
        self.independent_box.clicked.connect(lambda on: self.changed.emit({"independent_confirmed": on}))
        col.addWidget(self.independent_box)

        for group in (self.mapping_group, self.blank_group, self.subset_group, self.problem_group, self.anova_group):
            layout.addWidget(group)

        layout.addWidget(label("Datele din fișier (rândurile cu erori sunt colorate)", "section"))
        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setMinimumHeight(260)
        layout.addWidget(self.table, 1)
        self.columns_button = QPushButton("Schimbă coloanele recunoscute", objectName="link")
        self.columns_button.clicked.connect(lambda: self.mapping_group.setVisible(not self.mapping_group.isVisible()))
        layout.addWidget(self.columns_button, alignment=Qt.AlignLeft)

    def problems_text(self) -> str:
        return self.problem_label.text()

    def _mapping_changed(self):
        self.changed.emit({"mapping": {n: b.currentData() for n, b in self.mapping_boxes.items()}, "subset": None,
                           "blank_mode": None, "exclude_errors": False, "independent_confirmed": False})

    def show_analysis(self, a, sheets: list[str], blocked: str, new_file: bool) -> None:
        widgets = [self.sheet_box, self.subset_box, *self.mapping_boxes.values()]
        for w in widgets:
            w.blockSignals(True)

        self.sheet_row.setVisible(len(sheets) > 1)
        if new_file:
            self.sheet_box.clear()
            self.sheet_box.addItems(sheets)
        if a.settings.sheet:
            self.sheet_box.setCurrentText(a.settings.sheet)
        columns = [c for c in a.table.columns if c != ROW]
        self.anova_group.setVisible(not blocked)
        if a.design:
            self.anova_label.setText(a.design.reason)
            self.independent_box.setEnabled(a.design.can_test)
        self.independent_box.setChecked(a.settings.independent_confirmed)
        for name, box in self.mapping_boxes.items():
            box.clear()
            box.addItem("(nu există)", None)
            for c in columns:
                box.addItem(c, c)
            box.setCurrentIndex(max(0, box.findData(a.mapping.get(name))))
        if new_file or a.missing_columns:
            self.mapping_group.setVisible(bool(a.missing_columns))

        self.blank_group.setVisible(not a.missing_columns and (a.needs_blank_choice or a.settings.blank_mode in ("deja_scazut", "fara_corectie")))
        for button, mode in ((self.blank_done, "deja_scazut"), (self.blank_none, "fara_corectie")):
            button.setAutoExclusive(False)
            button.setChecked(a.settings.blank_mode == mode)
            button.setAutoExclusive(True)

        self.subset_group.setVisible(len(a.subsets) > 1)
        self.subset_box.clear()
        self.subset_box.addItem("Alege…", None)
        for s in a.subsets:
            self.subset_box.addItem("  ·  ".join(v for v in s.values() if v) or "(fără tulpină / tratament)", s)
            if s == a.settings.subset:
                self.subset_box.setCurrentIndex(self.subset_box.count() - 1)

        errors = a.errors
        ordered = errors + [p for p in a.problems if p.level != ERROR]
        lines = [("✖ " if p.level == ERROR else "⚠ ") + (f"Rândul {p.row}: " if p.row else "") + p.message for p in ordered]
        if len(lines) > 30:
            lines = lines[:30] + [f"… și încă {len(ordered) - 30}. Lista completă va fi în raport."]
        self.problem_label.setText("\n".join(lines))
        self.problem_group.setVisible(bool(lines))
        self.exclude_box.setVisible(bool(errors) and not a.points.empty)
        self.exclude_box.setChecked(a.settings.exclude_errors)

        if blocked:
            self.status.setText(blocked)
        else:
            n = a.design.n_experiments
            self.status.setText(f"Datele sunt gata: {len(a.points)} godeuri, "
                                + ("un experiment." if n == 1 else f"{n} experimente.") + " Apasă „Continuă”.")
        self.status.setProperty("ok", not blocked)
        self.status.style().polish(self.status)
        self._fill_table(a, {p.row for p in errors})
        for w in widgets:
            w.blockSignals(False)

    def _fill_table(self, a, bad_rows):
        view = a.view.head(2000)
        columns = [c for c in view.columns if c != ROW]
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(columns)
        self.table.setRowCount(len(view))
        self.table.setVerticalHeaderLabels([str(r) for r in view[ROW]])
        for i, (row, record) in enumerate(zip(view[ROW], view[columns].itertuples(index=False))):
            for j, value in enumerate(record):
                item = QTableWidgetItem("" if is_empty(value) else str(value))
                if row in bad_rows:
                    item.setBackground(QColor("#fbdcd9"))
                self.table.setItem(i, j, item)
        self.table.resizeColumnsToContents()


class FigurePage(QWidget):
    changed = Signal(dict)

    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        side = QWidget()
        side.setFixedWidth(290)
        form = QVBoxLayout(side)
        form.setContentsMargins(0, 0, 0, 0)
        defaults = FigureOptions()
        self.title_edit, self.x_edit, self.y_edit = QLineEdit(), QLineEdit(), QLineEdit()
        self.title_edit.setPlaceholderText("fără titlu")
        for text, edit in (("Titlu", self.title_edit), ("Text sub axa orizontală", self.x_edit), ("Text pe axa verticală", self.y_edit)):
            form.addWidget(label(text, "section"))
            form.addWidget(edit)
            edit.textChanged.connect(self._later)
        self.points_box = QCheckBox("Arată punctele individuale")
        self.texture_box = QCheckBox("Modele pe bare (alb-negru)")
        for box in (self.points_box, self.texture_box):
            form.addWidget(box)
            box.toggled.connect(self._later)
        form.addWidget(label("Dimensiune (mm): lățime × înălțime", "section"))
        row = QHBoxLayout()
        self.width_box, self.height_box = QDoubleSpinBox(), QDoubleSpinBox()
        for box, low, high in ((self.width_box, 80, 300), (self.height_box, 50, 250)):
            box.setRange(low, high)
            box.setDecimals(0)
            box.valueChanged.connect(self._later)
            row.addWidget(box)
        form.addLayout(row)
        form.addSpacing(10)
        self.note = label("", "note")
        form.addWidget(self.note)
        form.addStretch()
        layout.addWidget(side)
        self.preview = QLabel(alignment=Qt.AlignCenter, objectName="preview")
        self.preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        layout.addWidget(self.preview, 1)
        self._pixmap = QPixmap()
        self._timer = QTimer(self, singleShot=True, interval=300)
        self._timer.timeout.connect(lambda: self.changed.emit(self.options()))
        self.set_options(defaults.__dict__)

    def _later(self):
        self._timer.start()

    def set_options(self, values: dict) -> None:
        o = FigureOptions(**values)
        widgets = (self.title_edit, self.x_edit, self.y_edit, self.points_box, self.texture_box, self.width_box, self.height_box)
        for w in widgets:
            w.blockSignals(True)
        self.title_edit.setText(o.title)
        self.x_edit.setText(o.x_label)
        self.y_edit.setText(o.y_label)
        self.points_box.setChecked(o.show_points)
        self.texture_box.setChecked(o.textures)
        self.width_box.setValue(o.width_mm)
        self.height_box.setValue(o.height_mm)
        for w in widgets:
            w.blockSignals(False)

    def options(self) -> dict:
        return {"title": self.title_edit.text(), "x_label": self.x_edit.text(), "y_label": self.y_edit.text(),
                "show_points": self.points_box.isChecked(), "textures": self.texture_box.isChecked(),
                "width_mm": self.width_box.value(), "height_mm": self.height_box.value()}

    def draw(self, analysis) -> None:
        buffer = io.BytesIO()
        build(analysis, FigureOptions(**self.options())).savefig(buffer, format="png", dpi=200, facecolor="white")
        self._pixmap.loadFromData(buffer.getvalue())
        self.note.setText(self._summary(analysis))
        self._fit()

    @staticmethod
    def _summary(a) -> str:
        if not a.stats:
            return a.design.reason
        lines = [f"ANOVA, {a.stats.n_experiments} experimente:"]
        lines += [f"{r.efect}: F({r.df1}, {r.df2}) = {r.F:.1f}, {format_p(r.p)}" for r in a.stats.anova.itertuples()]
        return "\n".join(lines) + "\n\nComparațiile cu Dark, intervalele de încredere și verificările sunt în raportul salvat."

    def _fit(self):
        if not self._pixmap.isNull():
            self.preview.setPixmap(self._pixmap.scaled(self.preview.size() * 0.97, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()


class SavePage(QWidget):
    save, open_folder, change_folder, restart = Signal(), Signal(), Signal(), Signal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.addWidget(label("Salvează rezultatele", "big"))
        layout.addWidget(label("Numele folderului", "section"))
        self.name_edit = QLineEdit("Figura 1")
        layout.addWidget(self.name_edit)
        row = QHBoxLayout()
        self.where = label("", "muted")
        row.addWidget(self.where, 1)
        change = QPushButton("Schimbă locul…")
        change.clicked.connect(self.change_folder)
        row.addWidget(change)
        layout.addLayout(row)
        self.save_button = QPushButton("Salvează tot", objectName="primary")
        self.save_button.clicked.connect(self.save)
        layout.addWidget(self.save_button, alignment=Qt.AlignLeft)
        layout.addWidget(label(
            "Vei primi:\n"
            "•  figura1.svg și figura1.pdf: figura editabilă (Illustrator, Inkscape, PowerPoint)\n"
            "•  figura1.png: imagine la 600 dpi\n"
            "•  legenda_figura.txt: propunere de legendă în engleză\n"
            "•  raport_metode.md: ce s-a calculat și rezultatele ANOVA sau motivul pentru care lipsesc\n"
            "•  tabele.xlsx: medii, SD, n și toate godeurile\n"
            "•  original: o copie neschimbată a fișierului tău"))
        self.result = label("", "status")
        self.result.hide()
        layout.addWidget(self.result)
        row = QHBoxLayout()
        self.open_button = QPushButton("Deschide folderul", objectName="primary")
        self.open_button.clicked.connect(self.open_folder)
        self.again_button = QPushButton("Începe o figură nouă")
        self.again_button.clicked.connect(self.restart)
        for b in (self.open_button, self.again_button):
            b.hide()
            row.addWidget(b)
        row.addStretch()
        layout.addLayout(row)
        layout.addStretch()

    def show_result(self, text: str, ok: bool) -> None:
        self.result.setText(text)
        self.result.setProperty("ok", ok)
        self.result.style().polish(self.result)
        self.result.setVisible(bool(text))
        self.open_button.setVisible(ok and bool(text))
        self.again_button.setVisible(ok and bool(text))
