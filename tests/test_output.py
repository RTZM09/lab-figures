"""Figura, sablon, proiect si raport, pe date SINTETICE."""
import hashlib
import re

import openpyxl
import pytest
from PIL import Image

from conftest import well
from figuri import project, report, template
from figuri.pipeline import AnalysisBlocked, Settings, analyze
from figuri.plot_fig1 import FigureOptions, build


@pytest.fixture
def example(tmp_path):
    path = tmp_path / "exemplu.xlsx"
    template.write_example(path)
    return path


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_template_has_one_row_per_condition_with_wells_side_by_side(tmp_path):
    path = tmp_path / "sablon.xlsx"
    template.write_template(path)
    ws = openpyxl.load_workbook(path)["Date"]
    head = [c.value for c in ws[1]]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    assert len(rows) == 15
    for name in ("OD600_t0 G1", "OD600_t0 G2", "OD600_t0 G3", "OD600 G1", "OD600 G2", "OD600 G3", "blank"):
        assert all(r[head.index(name)] is None for r in rows)
    a = analyze(path, Settings())
    assert a.missing_columns == [] and a.points.empty


def test_example_is_synthetic_and_complete(example):
    a = analyze(example, Settings())
    assert a.synthetic and not a.errors and len(a.summary) == 15
    assert "t0_identic" not in [p.code for p in a.problems]


def _bars(fig):
    return [p for c in fig.axes[0].containers if hasattr(c, "patches") for p in c.patches]


def test_bar_heights_and_error_bars_equal_the_summary(example):
    a = analyze(example, Settings())
    fig = build(a, FigureOptions())
    assert sorted(b.get_height() for b in _bars(fig)) == pytest.approx(sorted(a.summary.medie))
    lengths = sorted((s[1][1] - s[0][1]) / 2 for c in fig.axes[0].collections
                     if hasattr(c, "get_segments") for s in c.get_segments())
    assert lengths == pytest.approx(sorted(a.summary.sd))


def test_every_well_is_drawn_and_can_be_hidden(example):
    a = analyze(example, Settings())
    def dots(o):
        return sum(len(c.get_offsets()) for c in build(a, o).axes[0].collections if c.get_gid() == "puncte")
    assert dots(FigureOptions()) == 45
    assert dots(FigureOptions(show_points=False)) == 0


def test_synthetic_watermark_only_on_synthetic_data(example, write_csv):
    def texts(a):
        return " ".join(t.get_text() for t in build(a, FigureOptions()).texts)
    assert "SYNTHETIC" in texts(analyze(example, Settings()))
    assert "SYNTHETIC" not in texts(analyze(write_csv([well()]), Settings()))


def test_save_writes_everything_and_keeps_original_untouched(example, tmp_path):
    before = sha(example)
    folder = project.save(example, Settings(), tmp_path / "rezultate", "Figura 1")
    names = {p.name for p in folder.iterdir()}
    assert {"figura1.svg", "figura1.pdf", "figura1.png", "tabele.xlsx", "rezumat.csv", "godeuri.csv",
            "raport_metode.md", "legenda_figura.txt", "proiect.json", "original"} <= names
    copy = folder / "original" / example.name
    assert sha(example) == before == sha(copy)
    assert not copy.stat().st_mode & 0o222


def test_svg_text_stays_text_and_png_is_600_dpi(example, tmp_path):
    folder = project.save(example, Settings(), tmp_path, "x")
    svg = (folder / "figura1.svg").read_text(encoding="utf-8")
    assert re.search(r"<text[^>]*>[^<]*Time \(h\)", svg)
    assert "Arial" in svg
    assert Image.open(folder / "figura1.png").info["dpi"][0] == pytest.approx(600, abs=1)
    pdf = (folder / "figura1.pdf").read_bytes()
    assert b"/Type3" not in pdf


def test_second_save_never_overwrites(example, tmp_path):
    assert project.save(example, Settings(), tmp_path, "x") != project.save(example, Settings(), tmp_path, "x")


def test_reopened_project_reproduces_values_and_files(example, tmp_path):
    s = Settings(blank_mode="coloana", figure={"width_mm": 120, "textures": True})
    one = project.save(example, s, tmp_path / "a", "x")
    source, settings = project.load(one)
    assert settings == s
    two = project.save(source, settings, tmp_path / "b", "x")
    for name in ("figura1.svg", "figura1.png", "rezumat.csv", "godeuri.csv"):
        assert (one / name).read_bytes() == (two / name).read_bytes()


def test_changed_original_is_detected(example, tmp_path):
    folder = project.save(example, Settings(), tmp_path, "x")
    copy = folder / "original" / example.name
    copy.chmod(0o644)
    copy.write_bytes(copy.read_bytes() + b"x")
    with pytest.raises(project.ProjectError, match="modificat"):
        project.load(folder)


def test_blocked_analysis_leaves_no_folder(write_csv, tmp_path):
    out = tmp_path / "out"
    with pytest.raises(AnalysisBlocked):
        project.save(write_csv([well("G1"), well("G2", od="")]), Settings(), out, "x")
    assert not out.exists() or not any(out.iterdir())


def test_report_explains_missing_inference_and_lists_exclusions(write_csv):
    a = analyze(write_csv([well("G1"), well("G2", od="")]), Settings(exclude_errors=True))
    text = report.methods(a, "date.csv", "abc")
    for part in ("pseudoreplicare", "SD tehnic", "rândul 3", "NU % din controlul Dark", "100 ×"):
        assert part in text
    assert "SINTETICE" not in text


def test_legend_names_error_bars_and_n(write_csv):
    one = report.legend(analyze(write_csv([well("G1"), well("G2", od=.3)]), Settings()))
    assert "2 technical wells" in one and "single experiment" in one
    many = report.legend(analyze(write_csv([well(), well(exp="EXP2", od=.3)]), Settings()))
    assert "2 independent experiments" in many


def test_failed_save_leaves_no_partial_folder(example, tmp_path, monkeypatch):
    from figuri import plot_fig1

    def boom(*_):
        raise OSError("disc plin")
    monkeypatch.setattr(plot_fig1, "export", boom)
    with pytest.raises(OSError, match="disc plin"):
        project.save(example, Settings(), tmp_path / "out", "x")
    assert not any((tmp_path / "out").iterdir())


def test_report_and_legend_describe_the_anova(tmp_path):
    path = tmp_path / "e.xlsx"
    template.write_example(path, experiments=3)
    a = analyze(path, Settings(independent_confirmed=True))
    text = report.methods(a, "e.xlsx", "abc")
    for part in ("măsurători repetate", "Holm", "statsmodels", "Blue / Dark", "F(8, 16)", "sfericitate"):
        assert part in text
    assert "No statistical inference" not in report.legend(a)
    assert "repeated-measures ANOVA" in report.legend(a)
    folder = project.save(path, a.settings, tmp_path / "r", "x")
    assert (folder / "diagnostic_anova.png").exists()
    assert {"ANOVA", "Comparatii"} <= set(openpyxl.load_workbook(folder / "tabele.xlsx").sheetnames)


def test_no_anova_files_without_anova(example, tmp_path):
    folder = project.save(example, Settings(), tmp_path, "x")
    assert not (folder / "diagnostic_anova.png").exists()
    assert "ANOVA" not in openpyxl.load_workbook(folder / "tabele.xlsx").sheetnames


def test_projects_saved_by_first_version_still_open(example, tmp_path):
    import json
    folder = project.save(example, Settings(), tmp_path, "x")
    record = json.loads((folder / "proiect.json").read_text(encoding="utf-8"))
    del record["setari"]["independent_confirmed"]
    (folder / "proiect.json").write_text(json.dumps(record), encoding="utf-8")
    assert project.load(folder)[1] == Settings()
