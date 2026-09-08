"""Read-only XLSX header inspection. Never reads rows below the header."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter


@dataclass(frozen=True)
class ColumnHeader:
    position: int
    letter: str
    name: str
    is_blank: bool


@dataclass(frozen=True)
class SheetHeaderInventory:
    name: str
    dimensions: str | None
    max_row: int | None
    max_column: int | None
    header_row_number: int | None
    columns: tuple[ColumnHeader, ...]
    blank_header_letters: tuple[str, ...]
    duplicate_header_names: tuple[str, ...]


@dataclass(frozen=True)
class WorkbookHeaderInventory:
    filename: str
    sheet_inventories: tuple[SheetHeaderInventory, ...]


def _is_filled(value: object) -> bool:
    if value is None:
        return False
    return str(value).strip() != ""


def _as_header_text(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def inspect_xlsx_headers(path: Path) -> WorkbookHeaderInventory:
    """Open read-only, data-only; stop after the first non-empty row per sheet."""
    workbook = load_workbook(filename=path, read_only=True, data_only=True)
    try:
        sheets: list[SheetHeaderInventory] = []
        for sheet_name in workbook.sheetnames:
            sheets.append(_inspect_sheet(workbook[sheet_name], sheet_name))
        return WorkbookHeaderInventory(
            filename=path.name,
            sheet_inventories=tuple(sheets),
        )
    finally:
        workbook.close()


def _inspect_sheet(worksheet, sheet_name: str) -> SheetHeaderInventory:
    header_row_number: int | None = None
    raw_headers: tuple[object, ...] = ()
    for row_number, row in enumerate(worksheet.iter_rows(values_only=True), start=1):
        if any(_is_filled(cell) for cell in row):
            header_row_number = row_number
            raw_headers = tuple(row)
            break

    columns: list[ColumnHeader] = []
    for index, value in enumerate(raw_headers, start=1):
        name = _as_header_text(value)
        columns.append(
            ColumnHeader(
                position=index,
                letter=get_column_letter(index),
                name=name,
                is_blank=name == "",
            )
        )

    names = [column.name for column in columns if not column.is_blank]
    duplicates = tuple(sorted({name for name, count in Counter(names).items() if count > 1}))
    blanks = tuple(column.letter for column in columns if column.is_blank)

    return SheetHeaderInventory(
        name=sheet_name,
        dimensions=getattr(worksheet, "dimensions", None),
        max_row=getattr(worksheet, "max_row", None),
        max_column=getattr(worksheet, "max_column", None),
        header_row_number=header_row_number,
        columns=tuple(columns),
        blank_header_letters=blanks,
        duplicate_header_names=duplicates,
    )


def render_inventory_markdown(
    inventory: WorkbookHeaderInventory,
    *,
    source_path_display: str,
) -> str:
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Source XLSX inventory (headers only)",
        "",
        f"- Generated (UTC): {generated}",
        f"- Workbook filename: `{inventory.filename}`",
        f"- Path provided (not copied): `{source_path_display}`",
        "- Mode: headers-only, `read_only=True`, `data_only=True`",
        "- Cell values below the header row were not read, printed, or written.",
        "",
        "## Sheets",
        "",
    ]
    for sheet in inventory.sheet_inventories:
        lines.extend(
            [
                f"### `{sheet.name}`",
                "",
                f"- Dimensions: `{sheet.dimensions}`",
                f"- max_row (workbook metadata): `{sheet.max_row}`",
                f"- max_column (workbook metadata): `{sheet.max_column}`",
                f"- Header row number: `{sheet.header_row_number}`",
                f"- Blank header cells: {list(sheet.blank_header_letters) or 'none'}",
                f"- Duplicate header names: {list(sheet.duplicate_header_names) or 'none'}",
                "",
                "| Position | Column | Header name | Blank |",
                "|---:|---|---|---|",
            ]
        )
        for column in sheet.columns:
            safe_name = column.name.replace("|", "\\|") if column.name else "*(blank)*"
            blank = "yes" if column.is_blank else "no"
            lines.append(f"| {column.position} | {column.letter} | {safe_name} | {blank} |")
        lines.append("")
    return "\n".join(lines) + "\n"


def write_inventory_markdown(
    inventory: WorkbookHeaderInventory, output_path: Path, source_path: Path
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        render_inventory_markdown(
            inventory, source_path_display=str(source_path).replace("\\", "/")
        ),
        encoding="utf-8",
    )
