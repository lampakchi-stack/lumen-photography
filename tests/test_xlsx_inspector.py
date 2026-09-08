from pathlib import Path

from openpyxl import Workbook, load_workbook

from dh_vcta.xlsx_inspector import inspect_xlsx_headers, write_inventory_markdown


def _write_synthetic(path: Path) -> None:
    workbook = Workbook()
    first = workbook.active
    assert first is not None
    first.title = "Responses"
    first.append(["Name", "Status", "Name", ""])
    first.append(["MUST_NOT_APPEAR_ALICE", "open", "dup", "x"])
    first.append(["MUST_NOT_APPEAR_BOB", "closed", "dup", "y"])
    extra = workbook.create_sheet("Lookup")
    extra.append([])
    extra.append(["Code", "Label"])
    extra.append(["MUST_NOT_APPEAR_CODE", "MUST_NOT_APPEAR_LABEL"])
    workbook.save(path)


def test_headers_only_skips_data_rows(tmp_path: Path) -> None:
    source = tmp_path / "synthetic.xlsx"
    _write_synthetic(source)
    inventory = inspect_xlsx_headers(source)
    assert inventory.filename == "synthetic.xlsx"
    assert [sheet.name for sheet in inventory.sheet_inventories] == ["Responses", "Lookup"]

    responses = inventory.sheet_inventories[0]
    assert responses.header_row_number == 1
    assert [column.name for column in responses.columns] == ["Name", "Status", "Name", ""]
    assert responses.duplicate_header_names == ("Name",)
    assert responses.blank_header_letters == ("D",)

    lookup = inventory.sheet_inventories[1]
    assert lookup.header_row_number == 2
    assert [column.name for column in lookup.columns] == ["Code", "Label"]

    output = tmp_path / "inventory.md"
    write_inventory_markdown(inventory, output, source)
    text = output.read_text(encoding="utf-8")
    assert "MUST_NOT_APPEAR" not in text
    assert "synthetic.xlsx" in text
    assert "Responses" in text
    assert "Lookup" in text
    assert "Duplicate header names" in text


def test_inspect_does_not_modify_workbook(tmp_path: Path) -> None:
    source = tmp_path / "synthetic.xlsx"
    _write_synthetic(source)
    before = source.read_bytes()
    inspect_xlsx_headers(source)
    assert source.read_bytes() == before


def test_cli_requires_headers_only(tmp_path: Path) -> None:
    from dh_vcta.__main__ import main

    source = tmp_path / "synthetic.xlsx"
    _write_synthetic(source)
    assert main(["inspect-xlsx", str(source)]) == 2
    assert (
        main(["inspect-xlsx", str(source), "--headers-only", "--output", str(tmp_path / "out.md")])
        == 0
    )
    assert (tmp_path / "out.md").is_file()


def test_load_workbook_uses_read_only_and_data_only(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "synthetic.xlsx"
    _write_synthetic(source)
    captured: dict[str, object] = {}
    real_load = load_workbook

    def wrapped(*args, **kwargs):
        captured.update(kwargs)
        return real_load(*args, **kwargs)

    monkeypatch.setattr("dh_vcta.xlsx_inspector.load_workbook", wrapped)
    inspect_xlsx_headers(source)
    assert captured.get("read_only") is True
    assert captured.get("data_only") is True
