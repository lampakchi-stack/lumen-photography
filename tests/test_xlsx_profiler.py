from pathlib import Path

from openpyxl import Workbook

from dh_vcta.__main__ import main
from dh_vcta.source_policy import PRODUCTION_SOURCE_SHEET
from dh_vcta.xlsx_profiler import profile_auto_fill_sheet, write_profile_markdown


def _write_profile_workbook(path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.title = PRODUCTION_SOURCE_SHEET
    sheet.append(
        [
            "時間戳記",
            "性別",
            "參與者唯一識別碼：",
            "輸入DH網上問卷日期",
            "Submission Code",
        ]
    )
    sheet["A2"] = "SECRET_TS_111"
    sheet["B2"] = "男性"
    sheet["C2"] = "SECRET_ID_AAA"
    sheet["D2"] = "=TODAY()"
    sheet["E2"] = None
    sheet["A3"] = "SECRET_TS_222"
    sheet["B3"] = "女性"
    sheet["C3"] = "SECRET_ID_BBB"
    sheet["D3"] = "=TODAY()"
    sheet["E3"] = None
    leak = workbook.create_sheet("表單回覆 1")
    leak.append(["leak"])
    leak.append(["MUST_NOT_APPEAR_OTHER_SHEET"])
    workbook.save(path)


def test_profile_hides_identifiers_and_other_sheets(tmp_path: Path) -> None:
    source = tmp_path / "synthetic.xlsx"
    _write_profile_workbook(source)
    profile = profile_auto_fill_sheet(source, PRODUCTION_SOURCE_SHEET)
    assert profile.sheet_name == PRODUCTION_SOURCE_SHEET
    text = write_and_read(tmp_path, profile)
    assert "SECRET_" not in text
    assert "MUST_NOT_APPEAR_OTHER_SHEET" not in text
    assert "男性" in text
    assert "女性" in text
    gender = next(column for column in profile.columns if column.letter == "B")
    assert gender.unique_values_suppressed is False
    ident = next(column for column in profile.columns if column.letter == "C")
    assert ident.unique_values_suppressed is True
    assert ident.unique_count == 2
    bi = next(column for column in profile.columns if column.letter == "D")
    assert bi.formula_count == 2


def write_and_read(tmp_path: Path, profile) -> str:
    output = tmp_path / "profile.md"
    write_profile_markdown(profile, output)
    return output.read_text(encoding="utf-8")


def test_cli_refuses_other_sheet(tmp_path: Path) -> None:
    source = tmp_path / "synthetic.xlsx"
    _write_profile_workbook(source)
    code = main(
        [
            "profile-xlsx",
            str(source),
            "--sheet",
            "表單回覆 1",
            "--output",
            str(tmp_path / "x.md"),
        ]
    )
    assert code == 2


def test_cli_profile_auto_fill(tmp_path: Path) -> None:
    source = tmp_path / "synthetic.xlsx"
    _write_profile_workbook(source)
    out = tmp_path / "out.md"
    assert (
        main(
            [
                "profile-xlsx",
                str(source),
                "--sheet",
                PRODUCTION_SOURCE_SHEET,
                "--output",
                str(out),
            ]
        )
        == 0
    )
    assert out.is_file()
