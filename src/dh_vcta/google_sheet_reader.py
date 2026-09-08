"""Read-only Google Sheets fetch for consistency columns only.

Live OAuth/API calls are disabled in this increment. Tests inject mock responses.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from dh_vcta.source_policy import assert_production_source_sheet

READONLY_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"
WRITE_SCOPE = "https://www.googleapis.com/auth/spreadsheets"

HEADER_C = "參與者唯一識別碼："
HEADER_D = "測試及輔導服務(VCT)服務使用者［可選多項］"
HEADER_E = "測試及輔導服務 (VCT) 場地"
HEADER_AW = "性別"

COLUMN_RANGES = ("C:C", "D:D", "AW:AW")
PREFILL_RANGE = "A:BG"


class ForbiddenSheetsScopeError(ValueError):
    """Raised if a write-enabled or extra Sheets scope is requested."""


class SourceSchemaMismatch(ValueError):
    """Raised when C/D/AW headers do not match the source contract."""


class LiveSheetsDisabledError(RuntimeError):
    """Raised when live Google access is not authorized by CLI flags."""


class SheetsApiError(RuntimeError):
    """Mapped Google API failure. Message must not include cell values."""

    def __init__(self, code: str, detail: str) -> None:
        self.code = code
        super().__init__(f"{code}: {detail}")


@dataclass(frozen=True)
class ConsistencyColumns:
    participant_ids: tuple[str, ...]
    vct_groups: tuple[str, ...]
    genders: tuple[str, ...]


def assert_readonly_scopes(scopes: list[str] | tuple[str, ...]) -> None:
    normalized = [scope.strip() for scope in scopes]
    if WRITE_SCOPE in normalized:
        raise ForbiddenSheetsScopeError("Write-enabled Sheets scope is forbidden.")
    if normalized != [READONLY_SCOPE]:
        raise ForbiddenSheetsScopeError("Only the spreadsheets.readonly scope is allowed.")


def requested_ranges(sheet_name: str) -> tuple[str, str, str]:
    name = assert_production_source_sheet(sheet_name)
    c_range, d_range, aw_range = (f"{name}!{suffix}" for suffix in COLUMN_RANGES)
    return (c_range, d_range, aw_range)


def _cell(column: list, row_index: int) -> str:
    if row_index >= len(column):
        return ""
    row = column[row_index]
    if not row:
        return ""
    value = row[0]
    if value is None:
        return ""
    return str(value)


_A1_RANGE = re.compile(
    r"!([A-Z]+)(?:\d+)?:([A-Z]+)(?:\d+)?$",
    re.IGNORECASE,
)


def _assert_range_column(reported: str, column_a1: str, position: int) -> None:
    expected_col = column_a1.split(":")[0]
    compact = reported.replace("'", "").replace(" ", "")
    if "C:AW" in compact.upper():
        raise SourceSchemaMismatch("Continuous range C:AW is forbidden.")
    match = _A1_RANGE.search(compact)
    if match:
        start_col, end_col = match.group(1).upper(), match.group(2).upper()
        if start_col != expected_col or end_col != expected_col:
            raise SourceSchemaMismatch(f"Unexpected range at position {position}: {reported!r}")
        return
    if column_a1.upper() not in compact.upper():
        raise SourceSchemaMismatch(f"Unexpected range at position {position}: {reported!r}")


def parse_batch_get_value_ranges(value_ranges: list[dict], sheet_name: str) -> ConsistencyColumns:
    assert_production_source_sheet(sheet_name)
    if len(value_ranges) != 3:
        raise SourceSchemaMismatch("batchGet must return exactly three ranges (C, D, AW).")
    for index, column_a1 in enumerate(COLUMN_RANGES):
        reported = str(value_ranges[index].get("range") or column_a1)
        _assert_range_column(reported, column_a1, index)

    col_c = list(value_ranges[0].get("values") or [])
    col_d = list(value_ranges[1].get("values") or [])
    col_aw = list(value_ranges[2].get("values") or [])
    if not col_c or not col_d or not col_aw:
        raise SourceSchemaMismatch("Missing header row in C, D, or AW.")

    header_c = _cell(col_c, 0).strip()
    header_d = _cell(col_d, 0).strip()
    header_aw = _cell(col_aw, 0).strip()
    if header_c != HEADER_C or header_d != HEADER_D or header_aw != HEADER_AW:
        raise SourceSchemaMismatch("SOURCE_SCHEMA_MISMATCH")

    data_len = max(len(col_c), len(col_d), len(col_aw)) - 1
    ids: list[str] = []
    groups: list[str] = []
    genders: list[str] = []
    for offset in range(data_len):
        row_index = offset + 1
        ids.append(_cell(col_c, row_index).strip())
        groups.append(_cell(col_d, row_index))
        genders.append(_cell(col_aw, row_index))
    return ConsistencyColumns(tuple(ids), tuple(groups), tuple(genders))


def classify_google_http_error(exc: BaseException) -> SheetsApiError:
    status = getattr(getattr(exc, "resp", None), "status", None)
    if status is None:
        status = getattr(exc, "status_code", None)
    if status is None:
        status = getattr(exc, "status", None)
    try:
        status_int = int(status) if status is not None else None
    except (TypeError, ValueError):
        status_int = None
    reason = str(getattr(exc, "reason", "") or getattr(exc, "error_details", "") or "")
    lowered = f"{exc} {reason}".lower()
    if status_int == 403 or "permission" in lowered or "forbidden" in lowered:
        return SheetsApiError("SHEETS_PERMISSION_DENIED", "Caller cannot read this spreadsheet.")
    if status_int == 404 or "not found" in lowered:
        return SheetsApiError("SPREADSHEET_NOT_FOUND", "Spreadsheet ID was not found.")
    if status_int == 429 or "rate" in lowered or "quota" in lowered:
        return SheetsApiError("SHEETS_RATE_LIMITED", "Sheets API rate limit or quota exceeded.")
    return SheetsApiError("SHEETS_API_ERROR", "Google Sheets API request failed.")


def col_index_to_letter(index: int) -> str:
    n = index + 1
    letters: list[str] = []
    while n:
        n, rem = divmod(n - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def letter_to_index(letter: str) -> int:
    n = 0
    for ch in letter.upper():
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def requested_prefill_range(sheet_name: str) -> str:
    name = assert_production_source_sheet(sheet_name)
    return f"{name}!{PREFILL_RANGE}"


def _assert_prefill_range(reported: str) -> None:
    compact = reported.replace("'", "").replace(" ", "").upper()
    if "C:AW" in compact:
        raise SourceSchemaMismatch("Continuous range C:AW is forbidden.")
    match = _A1_RANGE.search(compact)
    if match:
        start_col, end_col = match.group(1).upper(), match.group(2).upper()
        if start_col != "A" or end_col != "BG":
            raise SourceSchemaMismatch("Prefill range must be A:BG.")
        return
    if "A:BG" not in compact:
        raise SourceSchemaMismatch(f"Unexpected prefill range: {reported!r}")


def parse_prefill_grid(value_ranges: list[dict], sheet_name: str) -> tuple[dict[str, str], ...]:
    assert_production_source_sheet(sheet_name)
    if len(value_ranges) != 1:
        raise SourceSchemaMismatch("Prefill batchGet must return exactly one range (A:BG).")
    reported = str(value_ranges[0].get("range") or PREFILL_RANGE)
    _assert_prefill_range(reported)
    grid = list(value_ranges[0].get("values") or [])
    if not grid:
        raise SourceSchemaMismatch("Missing header row in A:BG.")
    header = [str(cell).strip() if cell is not None else "" for cell in grid[0]]
    while len(header) < 3:
        header.append("")

    def _header_at(letter: str, expected: str) -> None:
        idx = letter_to_index(letter)
        actual = header[idx] if idx < len(header) else ""
        if actual != expected:
            raise SourceSchemaMismatch("SOURCE_SCHEMA_MISMATCH")

    _header_at("C", HEADER_C)
    _header_at("D", HEADER_D)
    _header_at("E", HEADER_E)
    _header_at("AW", HEADER_AW)

    records: list[dict[str, str]] = []
    for row in grid[1:]:
        record: dict[str, str] = {}
        for index, cell in enumerate(row):
            record[col_index_to_letter(index)] = "" if cell is None else str(cell)
        if not record.get("C", "").strip():
            continue
        records.append(record)
    return tuple(records)


def fetch_prefill_rows(
    *,
    values_client,
    spreadsheet_id: str,
    sheet_name: str,
    scopes: list[str],
) -> tuple[dict[str, str], ...]:
    assert_readonly_scopes(scopes)
    ranges = [requested_prefill_range(sheet_name)]
    try:
        response = (
            values_client.spreadsheets()
            .values()
            .batchGet(spreadsheetId=spreadsheet_id, ranges=ranges, majorDimension="ROWS")
            .execute()
        )
    except Exception as exc:
        raise classify_google_http_error(exc) from exc
    return parse_prefill_grid(response.get("valueRanges", []), sheet_name)


def fetch_consistency_columns(
    *,
    values_client,
    spreadsheet_id: str,
    sheet_name: str,
    scopes: list[str],
) -> ConsistencyColumns:
    assert_readonly_scopes(scopes)
    ranges = list(requested_ranges(sheet_name))
    try:
        response = (
            values_client.spreadsheets()
            .values()
            .batchGet(spreadsheetId=spreadsheet_id, ranges=ranges, majorDimension="ROWS")
            .execute()
        )
    except Exception as exc:
        raise classify_google_http_error(exc) from exc
    return parse_batch_get_value_ranges(response.get("valueRanges", []), sheet_name)


def refuse_live_google_client() -> None:
    raise LiveSheetsDisabledError(
        "Live Google Sheets OAuth/API is disabled until an authorized dry-run is approved."
    )
