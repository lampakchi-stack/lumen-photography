from pathlib import Path

from dh_vcta.__main__ import _cmd_scan_google_sheet, main
from dh_vcta.consistency_scan import scan_consistency_columns, write_review_csv
from dh_vcta.consistency_validator import CANONICAL_MSM, FORM_CONFIRMED_FEMALE
from dh_vcta.google_oauth import redact_spreadsheet_id, text_contains_secret_payload
from dh_vcta.google_sheet_reader import (
    HEADER_AW,
    HEADER_C,
    HEADER_D,
    READONLY_SCOPE,
    ConsistencyColumns,
)


def _columns(rows: list[tuple[str, str, str]]) -> ConsistencyColumns:
    return ConsistencyColumns(
        participant_ids=tuple(row[0] for row in rows),
        vct_groups=tuple(row[1] for row in rows),
        genders=tuple(row[2] for row in rows),
    )


def _codes(findings) -> list[str]:
    return [finding.reason_code for finding in findings]


def test_skip_completely_blank_rows() -> None:
    findings = scan_consistency_columns(
        _columns(
            [
                ("", "", ""),
                ("SYN-OK", CANONICAL_MSM, "男性"),
                ("  ", "  ", "  "),
            ]
        )
    )
    assert _codes(findings) == []


def test_blank_c_missing_id_does_not_expose_d_or_aw() -> None:
    findings = scan_consistency_columns(
        _columns([("", CANONICAL_MSM, FORM_CONFIRMED_FEMALE)])
    )
    assert len(findings) == 1
    finding = findings[0]
    assert finding.reason_code == "INVALID_MISSING_ID"
    assert finding.record_id == ""
    assert finding.fields == ("參與者唯一識別碼：",)
    dumped = str(finding)
    assert CANONICAL_MSM not in dumped
    assert FORM_CONFIRMED_FEMALE not in dumped


def test_duplicate_c_review_required() -> None:
    findings = scan_consistency_columns(
        _columns(
            [
                ("SYN-DUP", CANONICAL_MSM, "男性"),
                ("SYN-DUP", CANONICAL_MSM, "男性"),
            ]
        )
    )
    assert _codes(findings) == [
        "DUPLICATE_ID_REVIEW_REQUIRED",
        "DUPLICATE_ID_REVIEW_REQUIRED",
    ]


def test_msm_female_review_without_values_in_csv(tmp_path: Path) -> None:
    findings = scan_consistency_columns(
        _columns([("SYN-RV", CANONICAL_MSM, FORM_CONFIRMED_FEMALE)])
    )
    assert _codes(findings) == ["MSM_GENDER_CONSISTENCY"]
    path = tmp_path / "consistency-review.csv"
    write_review_csv(findings, path)
    text = path.read_text(encoding="utf-8")
    assert "SYN-RV" in text
    assert "participant_id" in text.splitlines()[0]
    assert "MSM_GENDER_CONSISTENCY" in text
    assert CANONICAL_MSM not in text
    assert FORM_CONFIRMED_FEMALE not in text
    assert "男性" not in text


def test_cli_scan_google_sheet_dry_run_refuses_live(capsys) -> None:
    code = main(
        [
            "scan-google-sheet",
            "--spreadsheet-id",
            "PLACEHOLDER_NOT_LIVE",
            "--sheet",
            "自動填表",
            "--dry-run",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "https://www.googleapis.com/auth/spreadsheets.readonly" in captured.out
    assert "自動填表!C:C" in captured.out
    assert "自動填表!D:D" in captured.out
    assert "自動填表!AW:AW" in captured.out
    assert "C:AW" not in captured.out.replace("自動填表!C:C", "")
    assert "oauth=not_started" in captured.out
    assert "live_google_api=disabled" in captured.out
    assert "live_read=false" in captured.out
    assert "write_methods=unavailable" in captured.out
    assert redact_spreadsheet_id("PLACEHOLDER_NOT_LIVE") in captured.out
    assert "PLACEHOLDER_NOT_LIVE" not in captured.out
    assert not text_contains_secret_payload(captured.out)


def test_cli_scan_requires_dry_run() -> None:
    code = main(
        [
            "scan-google-sheet",
            "--spreadsheet-id",
            "PLACEHOLDER_NOT_LIVE",
            "--sheet",
            "自動填表",
        ]
    )
    assert code == 2


def test_cli_live_read_required_for_network(capsys) -> None:
    code = main(
        [
            "scan-google-sheet",
            "--spreadsheet-id",
            "SYN1SHEETIDFORTESTS99",
            "--sheet",
            "自動填表",
            "--dry-run",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "Pass --live-read" in captured.out


def test_cli_live_read_without_confirm_does_not_start_oauth(capsys) -> None:
    code = main(
        [
            "scan-google-sheet",
            "--spreadsheet-id",
            "SYN1SHEETIDFORTESTS99",
            "--sheet",
            "自動填表",
            "--dry-run",
            "--live-read",
        ]
    )
    captured = capsys.readouterr()
    combined = captured.out + captured.err
    assert code == 0
    assert f"oauth_scope={READONLY_SCOPE}" in captured.out
    assert "自動填表!C:C" in captured.out
    assert "write_methods=unavailable" in captured.out
    assert "confirm_read_only_scan=false" in captured.out
    assert "oauth=not_started" in captured.out
    assert "SYN1SHEETIDFORTESTS99" not in combined


def test_injected_live_read_writes_review_without_oauth(tmp_path, capsys) -> None:
    class FakeInner:
        def spreadsheets(self):
            return self

        def values(self):
            return self

        def batchGet(self, **kwargs):
            self.kwargs = kwargs
            return self

        def execute(self):
            return {
                "valueRanges": [
                    {"range": "自動填表!C1:C2", "values": [[HEADER_C], ["SYN-CLI"]]},
                    {"range": "自動填表!D1:D2", "values": [[HEADER_D], [CANONICAL_MSM]]},
                    {
                        "range": "自動填表!AW1:AW2",
                        "values": [[HEADER_AW], [FORM_CONFIRMED_FEMALE]],
                    },
                ]
            }

    output = tmp_path / "consistency-review.csv"
    code = _cmd_scan_google_sheet(
        "SYN1SHEETIDFORTESTS99",
        "自動填表",
        True,
        True,
        output,
        confirm_read_only_scan=True,
        authorize=lambda **kwargs: object(),
        build_client=lambda _creds: FakeInner(),
    )
    captured = capsys.readouterr()
    assert code == 0
    assert output.is_file()
    text = output.read_text(encoding="utf-8")
    assert "SYN-CLI" in text
    assert CANONICAL_MSM not in text
    assert FORM_CONFIRMED_FEMALE not in captured.out
    assert CANONICAL_MSM not in captured.out


def _fake_values_client(value_ranges: list[dict], captured: dict):
    class FakeInner:
        def spreadsheets(self):
            return self

        def values(self):
            return self

        def batchGet(self, **kwargs):
            captured["batch_get"] = kwargs
            return self

        def execute(self):
            return {"valueRanges": value_ranges}

        def update(self, *args, **kwargs):
            raise AssertionError("update must not be called")

    return FakeInner()


def test_main_wired_confirm_path_is_mocked(monkeypatch, tmp_path, capsys) -> None:
    captured: dict = {}
    value_ranges = [
        {"range": "自動填表!C1:C2", "values": [[HEADER_C], ["SYN-WIRED"]]},
        {"range": "自動填表!D1:D2", "values": [[HEADER_D], [CANONICAL_MSM]]},
        {"range": "自動填表!AW1:AW2", "values": [[HEADER_AW], [FORM_CONFIRMED_FEMALE]]},
    ]
    token = tmp_path / "token.json"
    token.write_text("{}", encoding="utf-8")
    monkeypatch.setattr("dh_vcta.__main__.DEFAULT_TOKEN_PATH", token)

    def fake_load(**kwargs):
        captured["auth"] = kwargs
        return object()

    def fake_build(_creds):
        return _fake_values_client(value_ranges, captured)

    monkeypatch.setattr("dh_vcta.__main__.load_desktop_credentials", fake_load)
    monkeypatch.setattr("dh_vcta.__main__.build_readonly_sheets_client", fake_build)
    output = tmp_path / "consistency-review.csv"
    code = main(
        [
            "scan-google-sheet",
            "--spreadsheet-id",
            "SYN1SHEETIDFORTESTS99",
            "--sheet",
            "自動填表",
            "--dry-run",
            "--live-read",
            "--confirm-read-only-scan",
            "--output",
            str(output),
        ]
    )
    captured_io = capsys.readouterr()
    assert code == 0
    assert captured["auth"]["scopes"] == [READONLY_SCOPE]
    assert captured["auth"]["allow_interactive"] is False
    assert captured["batch_get"]["ranges"] == [
        "自動填表!C:C",
        "自動填表!D:D",
        "自動填表!AW:AW",
    ]
    assert "C:AW" not in "".join(captured["batch_get"]["ranges"])
    text = output.read_text(encoding="utf-8")
    assert text.startswith("participant_id,status,reason_code,fields")
    assert "SYN-WIRED" in text
    assert CANONICAL_MSM not in text
    assert FORM_CONFIRMED_FEMALE not in captured_io.out
    assert "SYN1SHEETIDFORTESTS99" not in captured_io.out + captured_io.err


def test_schema_mismatch_writes_no_review_queue(tmp_path, capsys) -> None:
    value_ranges = [
        {"range": "自動填表!C1:C2", "values": [[HEADER_C], ["SYN-BAD"]]},
        {"range": "自動填表!D1:D2", "values": [[HEADER_D], ["x"]]},
        {"range": "自動填表!AW1:AW2", "values": [["性別（其他）"], ["y"]]},
    ]
    output = tmp_path / "consistency-review.csv"
    code = _cmd_scan_google_sheet(
        "SYN1SHEETIDFORTESTS99",
        "自動填表",
        True,
        True,
        output,
        confirm_read_only_scan=True,
        authorize=lambda **kwargs: object(),
        build_client=lambda _creds: _fake_values_client(value_ranges, {}),
    )
    captured = capsys.readouterr()
    assert code == 2
    assert not output.exists()
    assert "SOURCE_SCHEMA_MISMATCH" in captured.err
    assert "性別（其他）" not in captured.out + captured.err
    assert "SYN-BAD" not in captured.out + captured.err

