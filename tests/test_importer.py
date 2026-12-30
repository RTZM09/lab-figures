import datetime as dt
import math

import pytest

from conftest import COLS, well
from figuri.importer import ImportError_, list_sheets, parse_number, propose_mapping, read_table


@pytest.mark.parametrize("raw,expected", [
    ("0,25", 0.25), ("0.25", 0.25), (" 1 ", 1.0), (0.5, 0.5), (3, 3.0), ("1e-3", 0.001)])
def test_parse_number_accepts_comma_and_dot(raw, expected):
    assert parse_number(raw) == pytest.approx(expected)


@pytest.mark.parametrize("raw", ["", None, "abc", "1.234,5", "inf", float("nan"), dt.datetime(2026, 5, 1), True])
def test_parse_number_rejects_ambiguous_or_missing(raw):
    assert math.isnan(parse_number(raw))


def test_semicolon_csv_with_decimal_comma(write_csv):
    path = write_csv([("Dark", "0,5", "0,1", "0,25")], cols=["wavelength", "time_h", "OD600_t0", "OD600"], sep=";")
    table = read_table(path)
    assert parse_number(table.iloc[0]["OD600"]) == 0.25


def test_row_numbers_match_the_original_file(write_csv):
    table = read_table(write_csv([well("G1"), well("G2")]))
    assert list(table["_rand"]) == [2, 3]


def test_row_numbers_survive_blank_lines_in_csv(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text(",".join(COLS) + "\n\nEXP1,B1,G1,WT,none,Dark,24,0.1,0.2,0\n")
    assert list(read_table(p)["_rand"]) == [3]


def test_xlsx_sheet_with_data_is_found_automatically(write_xlsx):
    import openpyxl
    path = write_xlsx([well()])
    wb = openpyxl.load_workbook(path)
    wb.create_sheet("Instructiuni", 0)["A1"] = "Citeste-ma"
    wb.save(path)
    assert list_sheets(path) == ["Instructiuni", "Date"]
    assert read_table(path).iloc[0]["wavelength"] == "Dark"


def test_mapping_recognises_exact_and_romanian_names():
    m = propose_mapping(["Lungime de undă", "Timp (h)", "OD600 inițial", "OD600", "Godeu", "Experiment"])
    assert m["wavelength"] == "Lungime de undă"
    assert m["time_h"] == "Timp (h)"
    assert m["OD600_t0"] == "OD600 inițial"
    assert m["OD600"] == "OD600"
    assert m["technical_replicate_id"] == "Godeu"
    assert m["blank"] is None


def test_unreadable_file_gives_clear_message(tmp_path):
    p = tmp_path / "x.xlsx"
    p.write_text("nu e excel")
    with pytest.raises(ImportError_, match="nu poate fi citit"):
        read_table(p)


def test_empty_file_gives_clear_message(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("")
    with pytest.raises(ImportError_, match="gol"):
        read_table(p)
