"""Interfata, condusa ca de utilizatoare. Date SINTETICE."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from conftest import COLS, well
from figuri import template
from figuri.ui.window import MainWindow


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app, tmp_path):
    w = MainWindow(output_dir=tmp_path / "rezultate")
    w.show()
    yield w
    w.close()


def test_cannot_continue_without_a_file(win):
    assert win.step == 0 and not win.next_button.isEnabled()


def test_full_flow_from_file_to_saved_folder(win, tmp_path):
    path = tmp_path / "e.xlsx"
    template.write_example(path)
    win.open_file(path)
    assert win.step == 1 and win.next_button.isEnabled()
    win.next_button.click()
    assert win.step == 2 and not win.figure_page.preview.pixmap().isNull()
    win.next_button.click()
    assert win.step == 3
    win.save_page.save_button.click()
    assert (win.saved_folder / "figura1.svg").exists()


def test_errors_need_a_tick_before_continuing(win, write_csv):
    win.open_file(write_csv([well("G1"), well("G2", od="")]))
    assert not win.next_button.isEnabled()
    assert "rândul 3" in win.check_page.problems_text().lower()
    win.check_page.exclude_box.click()
    assert win.next_button.isEnabled()


def test_missing_blank_asks_a_question_with_no_default(win, write_csv):
    win.open_file(write_csv([well()[:-1]], cols=COLS[:-1]))
    page = win.check_page
    assert page.blank_group.isVisible() and not win.next_button.isEnabled()
    assert not page.blank_done.isChecked() and not page.blank_none.isChecked()
    page.blank_done.click()
    assert win.next_button.isEnabled() and win.settings.blank_mode == "deja_scazut"


def test_multiple_strains_ask_for_one(win, write_csv):
    win.open_file(write_csv([well(strain="WT"), well(strain="M1", od=.4)]))
    page = win.check_page
    assert page.subset_group.isVisible() and not win.next_button.isEnabled()
    page.subset_box.setCurrentIndex(2)
    assert win.next_button.isEnabled() and win.settings.subset["strain"] == "M1"


def test_unknown_column_can_be_mapped_by_hand(win, write_csv):
    win.open_file(write_csv([well()], cols=[*COLS[:8], "valoare citita", "blank"]))
    page = win.check_page
    assert page.mapping_group.isVisible() and not win.next_button.isEnabled()
    page.mapping_boxes["OD600"].setCurrentText("valoare citita")
    assert win.next_button.isEnabled()


def test_bad_file_shows_message_and_stays_on_first_step(win, tmp_path):
    p = tmp_path / "x.xlsx"
    p.write_text("nu")
    win.open_file(p)
    assert win.step == 0 and "nu poate fi citit" in win.start_page.message.text()


def test_opening_another_file_forgets_previous_answers(win, write_csv):
    win.open_file(write_csv([well("G1"), well("G2", od="")], name="a.csv"))
    win.check_page.exclude_box.click()
    win.open_file(write_csv([well("G1"), well("G2", od="")], name="b.csv"))
    assert not win.settings.exclude_errors and not win.next_button.isEnabled()


def test_saved_project_reopens_with_its_settings(win, write_csv):
    win.open_file(write_csv([well("G1"), well("G2", od="")]))
    win.check_page.exclude_box.click()
    win.next_button.click()
    win.figure_page.title_edit.setText("Titlu")
    win.next_button.click()
    win.save_page.save_button.click()
    folder = win.saved_folder
    win.open_project(folder)
    assert win.settings.exclude_errors and win.settings.figure["title"] == "Titlu"
    assert win.figure_page.title_edit.text() == "Titlu" and win.next_button.isEnabled()


def test_autotest_command_exports(app, tmp_path):
    from figuri.__main__ import autotest
    assert autotest(tmp_path / "t") == 0
    assert (tmp_path / "t" / "rezultat.txt").read_text(encoding="utf-8").startswith("OK")


def test_autotest_reports_errors_raised_inside_buttons(app, tmp_path, monkeypatch):
    from figuri import project
    from figuri.__main__ import autotest

    def boom(*_):
        raise RuntimeError("modul lipsa")
    monkeypatch.setattr(project, "save", boom)
    assert autotest(tmp_path / "t") == 1
    assert "modul lipsa" in (tmp_path / "t" / "rezultat.txt").read_text(encoding="utf-8")


def test_anova_needs_the_independence_tick(win, tmp_path):
    path = tmp_path / "e.xlsx"
    template.write_example(path, experiments=3)
    win.open_file(path)
    page = win.check_page
    assert page.anova_group.isVisible() and page.independent_box.isEnabled()
    assert not page.independent_box.isChecked() and win.analysis.stats is None
    page.independent_box.click()
    assert win.analysis.stats is not None
    win.next_button.click()
    assert "p =" in win.figure_page.note.text() or "p <" in win.figure_page.note.text()


def test_anova_tick_is_locked_for_a_single_experiment(win, tmp_path):
    path = tmp_path / "e.xlsx"
    template.write_example(path)
    win.open_file(path)
    assert not win.check_page.independent_box.isEnabled()
    assert "pseudoreplicare" in win.check_page.anova_label.text()
