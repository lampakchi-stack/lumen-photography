from pathlib import Path

import pytest

from dh_vcta.__main__ import _cmd_prefill_dh_form, main
from dh_vcta.form_prefill import (
    DH_FORM_URL,
    FORBIDDEN_CONTROL,
    ForbiddenPrefillControlError,
    MemoryFormPage,
    apply_prefill_plan,
    assert_prefill_allowed,
    build_prefill_plan,
    open_dh_form_and_prefill,
    refuse_live_dh_form,
    refuse_submit_click,
)
from dh_vcta.mapping import MappingRow, UnverifiedMappingError, compile_record
from dh_vcta.safety import SafetySettings, SubmissionBlocked

VERIFIED_ROWS = [
    MappingRow(
        source_column="C",
        source_value="",
        target_control_id="Ans21t",
        mapping_status="VERIFIED",
        notes="synthetic",
        target_value="text",
        control_type="text",
    ),
    MappingRow(
        source_column="D",
        source_value="(a) 男男性接觸者 (MSM)",
        target_control_id="Ans27_1",
        mapping_status="VERIFIED",
        notes="synthetic",
        target_value="Y",
        control_type="checkbox",
    ),
]


def test_compile_verified_synthetic_only() -> None:
    payload = compile_record(
        {"C": "SYN-PREFILL", "D": "(a) 男男性接觸者 (MSM)"},
        VERIFIED_ROWS,
    )
    assert payload == {"Ans21t": "SYN-PREFILL", "Ans27_1": "Y"}


def test_prefill_applies_to_memory_form_not_submit() -> None:
    plan = build_prefill_plan(
        {"C": "SYN-PREFILL", "D": "(a) 男男性接觸者 (MSM)"},
        VERIFIED_ROWS,
        record_id="SYN-PREFILL",
    )
    page = MemoryFormPage()
    apply_prefill_plan(page, plan)
    assert page.values["Ans21t"] == "SYN-PREFILL"
    assert page.clicks == []
    with pytest.raises(SubmissionBlocked):
        page.click("btnSubmit")
    with pytest.raises(SubmissionBlocked):
        refuse_submit_click()


def test_prefill_refuses_captcha_control() -> None:
    bad = [
        MappingRow(
            source_column="C",
            source_value="",
            target_control_id="g-recaptcha-response",
            mapping_status="VERIFIED",
            notes="",
            target_value="x",
            control_type="text",
        )
    ]
    with pytest.raises(ForbiddenPrefillControlError):
        build_prefill_plan({"C": "SYN-PREFILL"}, bad, record_id="SYN-PREFILL")
    assert FORBIDDEN_CONTROL.search("send_data.php")


def test_live_form_blocked_while_unverified() -> None:
    with pytest.raises(UnverifiedMappingError):
        refuse_live_dh_form(mappings_verified=False)
    assert_prefill_allowed(SafetySettings(dry_run=True, allow_submission=False))
    with pytest.raises(SubmissionBlocked):
        assert_prefill_allowed(SafetySettings(dry_run=True, allow_submission=True))


def test_cli_prefill_requires_synthetic(capsys) -> None:
    code = main(["prefill-dh-form", "--dry-run"])
    captured = capsys.readouterr()
    assert code == 2
    assert "synthetic" in captured.err.lower() or "from-sheet" in captured.err.lower()


def test_cli_prefill_spreadsheet_id_flag_without_value(capsys, monkeypatch) -> None:
    monkeypatch.delenv("DH_VCTA_SPREADSHEET_ID", raising=False)
    code = main(
        [
            "prefill-dh-form",
            "--dry-run",
            "--from-sheet",
            "--spreadsheet-id",
            "--sheet",
            "自動填表",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "placeholder" in captured.err.lower() or "empty" in captured.err.lower()
    assert "argument --spreadsheet-id" not in captured.err


def test_cli_partial_synthetic_prefill(tmp_path, capsys) -> None:
    preview = tmp_path / "partial-prefill-preview.html"
    code = main(
        [
            "prefill-dh-form",
            "--dry-run",
            "--synthetic",
            "--preview",
            str(preview),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "Ans21t" in captured.out
    assert "Ans27_1" in captured.out
    assert "Ans28_1" in captured.out
    assert "Ans12_1" in captured.out
    assert "live_dh_open=refused" in captured.out
    assert "dh_submission=false" in captured.out
    assert preview.is_file()
    html = preview.read_text(encoding="utf-8")
    assert "Ans21t" in html
    assert "btnSubmit" not in html
    assert "send_data" not in html


def test_open_form_fills_injected_page_without_submit() -> None:
    class Locator:
        def __init__(self, store: dict, control_id: str) -> None:
            self.store = store
            self.control_id = control_id

        def fill(self, value: str, **kwargs) -> None:
            del kwargs
            self.store[self.control_id] = value

        def check(self, **kwargs) -> None:
            del kwargs
            self.store[self.control_id] = "Y"

        def count(self) -> int:
            return 1

        def evaluate(self, expression: str) -> None:
            del expression

    class FakePage:
        def __init__(self) -> None:
            self.store: dict[str, str] = {}
            self.urls: list[str] = []

        def goto(self, url: str, **kwargs) -> None:
            del kwargs
            self.urls.append(url)

        def locator(self, selector: str) -> Locator:
            return Locator(self.store, selector.removeprefix("#"))

    plan = build_prefill_plan(
        {"C": "SYN-PREFILL", "D": "(a) 男男性接觸者 (MSM)"},
        VERIFIED_ROWS,
        record_id="SYN-PREFILL",
    )
    page = FakePage()
    open_dh_form_and_prefill(
        plan,
        confirm_partial_prefill=True,
        browser_session=page,
        wait_for_operator=lambda: None,
    )
    assert page.urls == [DH_FORM_URL]
    assert page.store["Ans21t"] == "SYN-PREFILL"
    assert page.store["Ans27_1"] == "Y"


def test_cli_open_form_uses_injected_opener(tmp_path, capsys) -> None:
    seen: dict = {}

    def fake_open(plan, *, confirm_partial_prefill, wait_for_operator=None, browser_session=None):
        del wait_for_operator, browser_session
        seen["confirm"] = confirm_partial_prefill
        seen["controls"] = [item[0] for item in plan.actions]

    code = _cmd_prefill_dh_form(
        True,
        Path("docs/source-to-target-mapping-template.csv"),
        True,
        tmp_path / "preview.html",
        True,
        True,
        form_opener=fake_open,
    )
    captured = capsys.readouterr()
    assert code == 0
    assert seen["confirm"] is True
    assert "Ans21t" in seen["controls"]
    assert "prefill_applied=true" in captured.out
    assert "submit=not_clicked" in captured.out


def test_cli_from_sheet_uses_injected_fetch(tmp_path, capsys) -> None:
    seen: dict = {}

    def fake_open(plan, *, confirm_partial_prefill, wait_for_operator=None, browser_session=None):
        del wait_for_operator, browser_session
        seen["controls"] = [item[0] for item in plan.actions]
        seen["count"] = len(plan.actions)

    def fake_fetch(**kwargs):
        del kwargs
        return (
            {
                "C": "SYN-SHEET-001",
                "D": "(a) 男男性接觸者 (MSM)",
                "E": "測試中心",
                "G": "不是",
                "AW": "男性",
                "AT": "0430",
                "AU": "1234",
            },
        )

    code = _cmd_prefill_dh_form(
        True,
        Path("docs/source-to-target-mapping-template.csv"),
        False,
        tmp_path / "preview.html",
        True,
        True,
        from_sheet=True,
        spreadsheet_id="synthetic-spreadsheet",
        sheet="自動填表",
        live_read=True,
        confirm_read_only_scan=True,
        participant_id="SYN-SHEET-001",
        form_opener=fake_open,
        authorize=lambda **kwargs: object(),
        build_client=lambda credentials: object(),
        fetch_rows=fake_fetch,
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "Ans2a_2" in seen["controls"]
    assert "Ans11t" not in seen["controls"]
    assert seen["count"] > 4
    assert "prefill_mode=sheet_auto_fill" in captured.out
    assert "submit=not_clicked" in captured.out


def test_parse_pick_line() -> None:
    from dh_vcta.__main__ import parse_pick_line

    ids = ("A01", "B02", "C03")
    assert parse_pick_line("1,3", ids) == ["A01", "C03"]
    assert parse_pick_line("B02", ids) == ["B02"]
    assert parse_pick_line("all", ids) == ["A01", "B02", "C03"]


def test_cli_from_sheet_pick_two_cases(tmp_path, capsys) -> None:
    seen: list[str] = []

    def fake_open(plan, *, confirm_partial_prefill, wait_for_operator=None, browser_session=None):
        del confirm_partial_prefill, wait_for_operator, browser_session
        seen.append(plan.record_id)

    def fake_fetch(**kwargs):
        del kwargs
        return (
            {"C": "CASE-A", "D": "(a) 男男性接觸者 (MSM)", "E": "測試中心", "AW": "男性"},
            {"C": "CASE-B", "D": "(a) 男男性接觸者 (MSM)", "E": "測試中心", "AW": "男性"},
        )

    code = _cmd_prefill_dh_form(
        True,
        Path("docs/source-to-target-mapping-template.csv"),
        False,
        tmp_path / "preview.html",
        True,
        True,
        from_sheet=True,
        spreadsheet_id="synthetic-spreadsheet",
        sheet="自動填表",
        live_read=True,
        confirm_read_only_scan=True,
        pick=True,
        pick_input=lambda: "1,2",
        form_opener=fake_open,
        authorize=lambda **kwargs: object(),
        build_client=lambda credentials: object(),
        fetch_rows=fake_fetch,
    )
    captured = capsys.readouterr()
    assert code == 0
    assert seen == ["CASE-A", "CASE-B"]
    assert "selected_id=CASE-A,CASE-B" in captured.out
