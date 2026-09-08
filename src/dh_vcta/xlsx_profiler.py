"""Column-level profile for 自動填表 only. No full rows, no DH payload."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from dh_vcta.source_policy import assert_production_source_sheet

CATEGORICAL_UNIQUE_LIMIT = 40
ALWAYS_SUPPRESS_UNIQUE_LETTERS = frozenset({"A", "C", "BI", "BJ"})
SENSITIVE_HEADER_MARKERS = (
    "時間戳記",
    "識別碼",
    "手機號碼",
    "頭4個數字",
    "聯絡號碼",
    "submission code",
    "出生",
    "email",
    "姓名",
    "client id",
    "client number",
    "訪問日期",
    "訪問時間",
    "輸入dh網上問卷日期",
    "timestamp",
    "unique identifier",
)


@dataclass
class ColumnProfile:
    letter: str
    position: int
    header: str
    inferred_type: str
    blank_count: int = 0
    nonblank_count: int = 0
    unique_count: int = 0
    formula_count: int = 0
    identifier_risk: str = "unverified"
    unique_values_suppressed: bool = True
    safe_categories: tuple[str, ...] = ()
    cell_kind: str = "unknown"
    notes: str = ""


@dataclass
class SheetProfile:
    filename: str
    sheet_name: str
    header_row_number: int
    data_row_count: int
    columns: tuple[ColumnProfile, ...]
    warnings: tuple[str, ...] = ()


def _filled(value: object) -> bool:
    if value is None:
        return False
    return str(value).strip() != ""


def _norm(value: object) -> str:
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, date | time):
        return value.isoformat()
    return str(value).strip()


def _header_is_sensitive(header: str) -> bool:
    lowered = header.strip().lower()
    return any(marker in lowered for marker in SENSITIVE_HEADER_MARKERS)


def _infer_type(values: list[object]) -> str:
    kinds: set[str] = set()
    for value in values:
        if not _filled(value):
            continue
        if isinstance(value, bool):
            kinds.add("boolean")
        elif isinstance(value, datetime):
            kinds.add("datetime")
        elif isinstance(value, date):
            kinds.add("date")
        elif isinstance(value, time):
            kinds.add("time")
        elif isinstance(value, int | float):
            kinds.add("number")
        else:
            kinds.add("text")
    if not kinds:
        return "empty"
    if len(kinds) == 1:
        return next(iter(kinds))
    return "mixed:" + ",".join(sorted(kinds))


def _identifier_risk(letter: str, header: str, unique_count: int, nonblank: int) -> str:
    if letter in ALWAYS_SUPPRESS_UNIQUE_LETTERS or _header_is_sensitive(header):
        return "high"
    if nonblank and unique_count == nonblank and unique_count >= 3:
        return "medium"
    return "low"


def _should_suppress_uniques(
    letter: str, header: str, unique_count: int, inferred_type: str
) -> bool:
    if letter in ALWAYS_SUPPRESS_UNIQUE_LETTERS:
        return True
    if _header_is_sensitive(header):
        return True
    if inferred_type.startswith("date") or inferred_type in {"datetime", "time"}:
        return True
    if unique_count > CATEGORICAL_UNIQUE_LIMIT:
        return True
    return False


def _is_formula_cell(cell) -> bool:
    if getattr(cell, "data_type", None) == "f":
        return True
    value = getattr(cell, "value", None)
    return isinstance(value, str) and value.startswith("=")


def profile_auto_fill_sheet(path: Path, sheet_name: str) -> SheetProfile:
    name = assert_production_source_sheet(sheet_name)
    formula_counts = _count_formulas(path, name)
    return _profile_values(path, name, formula_counts)


def _iter_sheet_rows(path: Path, sheet_name: str, *, data_only: bool):
    workbook = load_workbook(filename=path, read_only=True, data_only=data_only)
    try:
        if sheet_name not in workbook.sheetnames:
            raise ValueError(f"Sheet {sheet_name!r} not found")
        worksheet = workbook[sheet_name]
        yield from worksheet.iter_rows()
    finally:
        workbook.close()


def _count_formulas(path: Path, sheet_name: str) -> dict[int, int]:
    counts: dict[int, int] = defaultdict(int)
    header_done = False
    for row in _iter_sheet_rows(path, sheet_name, data_only=False):
        if not header_done:
            header_done = True
            continue
        for index, cell in enumerate(row, start=1):
            if _is_formula_cell(cell):
                counts[index] += 1
    return counts


def _profile_values(path: Path, sheet_name: str, formula_counts: dict[int, int]) -> SheetProfile:
    columns_values: dict[int, list[object]] = defaultdict(list)
    headers: dict[int, str] = {}
    header_row_number = 1
    data_row_count = 0
    for row_index, row in enumerate(_iter_sheet_rows(path, sheet_name, data_only=True), start=1):
        if row_index == 1 or not headers:
            if any(_filled(cell.value) for cell in row):
                for index, cell in enumerate(row, start=1):
                    headers[index] = str(cell.value).strip() if _filled(cell.value) else ""
                header_row_number = row_index
                continue
            continue
        data_row_count += 1
        for index, cell in enumerate(row, start=1):
            columns_values[index].append(cell.value)

    columns: list[ColumnProfile] = []
    warnings: list[str] = []
    max_index = max(headers, default=0)
    for index in range(1, max_index + 1):
        letter = get_column_letter(index)
        header = headers.get(index, "")
        series = columns_values.get(index, [])
        nonblanks = [value for value in series if _filled(value)]
        unique_norms = {_norm(value) for value in nonblanks}
        inferred = _infer_type(nonblanks)
        unique_count = len(unique_norms)
        suppress = _should_suppress_uniques(letter, header, unique_count, inferred)
        formula_count = formula_counts.get(index, 0)
        nonblank_count = len(nonblanks)
        blank_count = len(series) - nonblank_count
        if formula_count and formula_count == nonblank_count and nonblank_count:
            cell_kind = "formulas_only"
        elif formula_count and nonblank_count:
            cell_kind = "mixed_formula_and_values"
        elif formula_count and not nonblank_count:
            cell_kind = "formulas_uncached_or_blank"
        elif nonblank_count:
            cell_kind = "constants_or_cached_values"
        else:
            cell_kind = "all_blank"

        risk = _identifier_risk(letter, header, unique_count, nonblank_count)
        notes = ""
        if letter in ALWAYS_SUPPRESS_UNIQUE_LETTERS:
            notes = "Unique values suppressed (possible id/timestamp/result; not assumed)."
        elif suppress:
            notes = (
                "Unique values suppressed (sensitive header, temporal type, or high cardinality)."
            )

        safe_categories: tuple[str, ...] = ()
        if not suppress and unique_norms:
            safe_categories = tuple(sorted(unique_norms, key=str.lower))

        if letter == "BI" and cell_kind == "all_blank":
            warnings.append("BI is all blank in this file; processed-date role UNRESOLVED.")
        if letter == "BJ" and cell_kind == "all_blank":
            warnings.append("BJ is all blank in this file; submission-result role UNRESOLVED.")

        columns.append(
            ColumnProfile(
                letter=letter,
                position=index,
                header=header,
                inferred_type=inferred,
                blank_count=blank_count,
                nonblank_count=nonblank_count,
                unique_count=unique_count,
                formula_count=formula_count,
                identifier_risk=risk,
                unique_values_suppressed=suppress,
                safe_categories=safe_categories,
                cell_kind=cell_kind,
                notes=notes,
            )
        )

    if data_row_count == 0:
        warnings.append("No data rows below the header.")
    warnings.append("All DH mappings remain UNVERIFIED. DRY_RUN=true ALLOW_SUBMISSION=false.")
    return SheetProfile(
        filename=path.name,
        sheet_name=sheet_name,
        header_row_number=header_row_number,
        data_row_count=data_row_count,
        columns=tuple(columns),
        warnings=tuple(warnings),
    )


def render_profile_markdown(profile: SheetProfile) -> str:
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# 自動填表 column profile",
        "",
        f"- Generated (UTC): {generated}",
        f"- Workbook filename: `{profile.filename}`",
        f"- Sheet: `{profile.sheet_name}` (sole worksheet profiled)",
        f"- Header row: {profile.header_row_number}",
        f"- Data rows scanned for aggregates: {profile.data_row_count}",
        "- Complete rows were not written. Values are not joined across columns.",
        "- Unique values omitted for identifier/timestamp/result/high-cardinality columns.",
        "- Formula count is reported; formula text is not.",
        "- DH mappings: UNVERIFIED. DRY_RUN=true. ALLOW_SUBMISSION=false.",
        "",
        "## Columns",
        "",
        "| Col | Header | Type | Blank | Nonblank | Unique | Formulas | Kind | Risk | List |",
        "|---|---|---|---:|---:|---:|---:|---|---|---|",
    ]
    for column in profile.columns:
        listed = "no" if column.unique_values_suppressed else "yes (categories only)"
        header = column.header.replace("|", "\\|")
        lines.append(
            f"| {column.letter} | {header} | {column.inferred_type} | "
            f"{column.blank_count} | {column.nonblank_count} | {column.unique_count} | "
            f"{column.formula_count} | {column.cell_kind} | {column.identifier_risk} | {listed} |"
        )
    lines.extend(["", "## Safe categorical options (no counts, no row ids)", ""])
    for column in profile.columns:
        if column.unique_values_suppressed:
            continue
        lines.append(f"### {column.letter} — {column.header}")
        lines.append("")
        for option in column.safe_categories:
            lines.append(f"- {option}")
        lines.append("")
    lines.extend(["## Identifier-risk and writeback candidates", ""])
    for column in profile.columns:
        if column.letter in ALWAYS_SUPPRESS_UNIQUE_LETTERS or column.identifier_risk == "high":
            lines.append(
                f"- **{column.letter}** `{column.header}`: risk={column.identifier_risk}; "
                f"kind={column.cell_kind}; formulas={column.formula_count}. {column.notes}"
            )
    lines.extend(
        [
            "",
            "Candidate roles remain UNRESOLVED: unique row id; eligibility/status; "
            "processed date (BI name-only); DH result (BJ name-only); "
            "error column; formula vs constant; writeback tab.",
            "",
            "## Data-quality warnings",
            "",
        ]
    )
    for warning in profile.warnings:
        lines.append(f"- {warning}")
    lines.extend(
        ["", "## Unresolved decisions", "", "- See `docs/auto-fill-source-contract.md`.", ""]
    )
    return "\n".join(lines)


def write_profile_markdown(profile: SheetProfile, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_profile_markdown(profile), encoding="utf-8")
