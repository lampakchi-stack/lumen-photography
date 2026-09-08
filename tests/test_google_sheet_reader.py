from types import SimpleNamespace

import pytest

from dh_vcta.google_sheet_reader import (
    HEADER_AW,
    HEADER_C,
    HEADER_D,
    HEADER_E,
    READONLY_SCOPE,
    WRITE_SCOPE,
    ConsistencyColumns,
    ForbiddenSheetsScopeError,
    LiveSheetsDisabledError,
    SheetsApiError,
    SourceSchemaMismatch,
    assert_readonly_scopes,
    fetch_consistency_columns,
    letter_to_index,
    parse_batch_get_value_ranges,
    parse_prefill_grid,
    refuse_live_google_client,
    requested_prefill_range,
    requested_ranges,
)
from dh_vcta.source_policy import ForbiddenSourceError

SHEET = "自動填表"


def _vr(range_a1: str, values: list) -> dict:
    return {"range": range_a1, "values": values}


def _headers_and(*data_rows: tuple[str, str, str]) -> list[dict]:
    col_c = [[HEADER_C]] + [[row[0]] for row in data_rows]
    col_d = [[HEADER_D]] + [[row[1]] for row in data_rows]
    col_aw = [[HEADER_AW]] + [[row[2]] for row in data_rows]
    return [
        _vr(f"{SHEET}!C1:C{len(col_c)}", col_c),
        _vr(f"{SHEET}!D1:D{len(col_d)}", col_d),
        _vr(f"{SHEET}!AW1:AW{len(col_aw)}", col_aw),
    ]


class FakeValuesClient:
    def __init__(self, payload: dict, error: BaseException | None = None) -> None:
        self.payload = payload
        self.error = error
        self.batch_get_kwargs: dict | None = None

    def spreadsheets(self) -> "FakeValuesClient":
        return self

    def values(self) -> "FakeValuesClient":
        return self

    def batchGet(self, **kwargs):
        self.batch_get_kwargs = kwargs
        return self

    def execute(self) -> dict:
        if self.error is not None:
            raise self.error
        return self.payload


def test_readonly_scope_only() -> None:
    assert_readonly_scopes([READONLY_SCOPE])
    with pytest.raises(ForbiddenSheetsScopeError):
        assert_readonly_scopes([WRITE_SCOPE])
    with pytest.raises(ForbiddenSheetsScopeError):
        assert_readonly_scopes([READONLY_SCOPE, WRITE_SCOPE])


def test_requested_ranges_are_three_single_columns() -> None:
    ranges = requested_ranges(SHEET)
    assert ranges == (f"{SHEET}!C:C", f"{SHEET}!D:D", f"{SHEET}!AW:AW")
    joined = "".join(ranges)
    assert "C:AW" not in joined


def test_requested_ranges_refuse_other_sheet() -> None:
    with pytest.raises(ForbiddenSourceError):
        requested_ranges("表單回覆 1")


def test_parse_pads_omitted_trailing_cells() -> None:
    value_ranges = [
        _vr(f"{SHEET}!C1:C3", [[HEADER_C], ["SYN-001"], ["SYN-002"]]),
        _vr(f"{SHEET}!D1:D4", [[HEADER_D], ["opt-d-1"], ["opt-d-2"], ["opt-d-3"]]),
        _vr(f"{SHEET}!AW1:AW2", [[HEADER_AW], ["g-1"]]),
    ]
    columns = parse_batch_get_value_ranges(value_ranges, SHEET)
    assert columns.participant_ids == ("SYN-001", "SYN-002", "")
    assert len(columns.vct_groups) == 3
    assert columns.genders == ("g-1", "", "")


def test_header_mismatch_stops() -> None:
    value_ranges = _headers_and(("SYN-001", "x", "y"))
    value_ranges[2]["values"][0] = ["性別（其他）"]
    with pytest.raises(SourceSchemaMismatch, match="SOURCE_SCHEMA_MISMATCH"):
        parse_batch_get_value_ranges(value_ranges, SHEET)


def test_continuous_range_rejected() -> None:
    value_ranges = [
        _vr(f"{SHEET}!C:AW", [[HEADER_C]]),
        _vr(f"{SHEET}!D:D", [[HEADER_D]]),
        _vr(f"{SHEET}!AW:AW", [[HEADER_AW]]),
    ]
    with pytest.raises(SourceSchemaMismatch, match="C:AW"):
        parse_batch_get_value_ranges(value_ranges, SHEET)


def test_fetch_uses_batch_get_exact_ranges() -> None:
    payload = {"valueRanges": _headers_and(("SYN-010", "", ""))}
    client = FakeValuesClient(payload)
    columns = fetch_consistency_columns(
        values_client=client,
        spreadsheet_id="synthetic-spreadsheet",
        sheet_name=SHEET,
        scopes=[READONLY_SCOPE],
    )
    assert isinstance(columns, ConsistencyColumns)
    assert client.batch_get_kwargs is not None
    assert client.batch_get_kwargs["spreadsheetId"] == "synthetic-spreadsheet"
    assert client.batch_get_kwargs["ranges"] == [
        f"{SHEET}!C:C",
        f"{SHEET}!D:D",
        f"{SHEET}!AW:AW",
    ]
    assert client.batch_get_kwargs["majorDimension"] == "ROWS"


def test_refuse_live_google_client() -> None:
    with pytest.raises(LiveSheetsDisabledError):
        refuse_live_google_client()


def _http_error(status: int, reason: str) -> Exception:
    exc = Exception(reason)
    exc.resp = SimpleNamespace(status=status)
    exc.reason = reason
    return exc


def test_permission_denied_mapped() -> None:
    client = FakeValuesClient({}, error=_http_error(403, "forbidden"))
    with pytest.raises(SheetsApiError, match="SHEETS_PERMISSION_DENIED"):
        fetch_consistency_columns(
            values_client=client,
            spreadsheet_id="synthetic-spreadsheet",
            sheet_name=SHEET,
            scopes=[READONLY_SCOPE],
        )


def test_spreadsheet_not_found_mapped() -> None:
    client = FakeValuesClient({}, error=_http_error(404, "not found"))
    with pytest.raises(SheetsApiError, match="SPREADSHEET_NOT_FOUND"):
        fetch_consistency_columns(
            values_client=client,
            spreadsheet_id="synthetic-spreadsheet",
            sheet_name=SHEET,
            scopes=[READONLY_SCOPE],
        )


def test_rate_limit_mapped() -> None:
    client = FakeValuesClient({}, error=_http_error(429, "rateLimitExceeded"))
    with pytest.raises(SheetsApiError, match="SHEETS_RATE_LIMITED"):
        fetch_consistency_columns(
            values_client=client,
            spreadsheet_id="synthetic-spreadsheet",
            sheet_name=SHEET,
            scopes=[READONLY_SCOPE],
        )


def test_generic_google_api_error_mapped() -> None:
    client = FakeValuesClient({}, error=_http_error(500, "backendError"))
    with pytest.raises(SheetsApiError, match="SHEETS_API_ERROR"):
        fetch_consistency_columns(
            values_client=client,
            spreadsheet_id="synthetic-spreadsheet",
            sheet_name=SHEET,
            scopes=[READONLY_SCOPE],
        )


def test_prefill_range_is_a_to_bg() -> None:
    assert requested_prefill_range(SHEET) == f"{SHEET}!A:BG"


def test_parse_prefill_grid_maps_letters() -> None:
    aw = letter_to_index("AW")
    header = [""] * (aw + 1)
    header[2] = HEADER_C
    header[3] = HEADER_D
    header[4] = HEADER_E
    header[aw] = HEADER_AW
    data = [""] * (aw + 1)
    data[2] = "SYN-010"
    data[3] = "msm-opt"
    data[4] = "venue-opt"
    data[aw] = "gender-opt"
    records = parse_prefill_grid(
        [{"range": f"{SHEET}!A1:BG3", "values": [header, data]}],
        SHEET,
    )
    assert len(records) == 1
    assert records[0]["C"] == "SYN-010"
    assert records[0]["D"] == "msm-opt"
    assert records[0]["AW"] == "gender-opt"
