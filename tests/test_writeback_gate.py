from datetime import date

from dh_vcta.writeback_gate import (
    LiveRow,
    official_code_acceptable,
    plan_writeback,
    source_completeness_excludes_bj,
)


def test_completeness_must_not_include_bj() -> None:
    assert source_completeness_excludes_bj({"C": False, "BE": False}) is True
    assert source_completeness_excludes_bj({"C": False, "BJ": True}) is False


def test_reject_sub1_and_uuid_as_official_code() -> None:
    assert official_code_acceptable("sub1", "any") is False
    assert official_code_acceptable("uuid", "f116fb21-79f2-4ec0-8a81-85b5837ea0f3") is False
    assert official_code_acceptable("python_uuid", "x") is False
    assert official_code_acceptable("dh_official_verified", "") is False
    assert official_code_acceptable("dh_official_verified", "DH-CODE-TEST") is True


def test_awaiting_code_does_not_write_bi_bj() -> None:
    live = LiveRow(participant_id="PID1", bi_blank=True, bj_blank=True)
    decision = plan_writeback(
        expected_c="PID1",
        live=live,
        submitted_at=date(2026, 8, 31),
        code_source="sub1",
        code_value="client-uuid",
    )
    assert decision.allowed is False
    assert decision.status == "SUBMITTED_AWAITING_CODE"
    assert decision.bi_value is None
    assert decision.bj_value is None


def test_writeback_when_official_code_and_blanks() -> None:
    live = LiveRow(participant_id="PID1", bi_blank=True, bj_blank=True)
    decision = plan_writeback(
        expected_c="PID1",
        live=live,
        submitted_at=date(2026, 8, 31),
        code_source="dh_official_verified",
        code_value="OFFICIAL-1",
    )
    assert decision.allowed is True
    assert decision.status == "SUCCESS"
    assert decision.bi_value == "2026-08-31"
    assert decision.bj_value == "OFFICIAL-1"


def test_conflict_if_bj_already_set() -> None:
    live = LiveRow(participant_id="PID1", bi_blank=True, bj_blank=False)
    decision = plan_writeback(
        expected_c="PID1",
        live=live,
        submitted_at=date(2026, 8, 31),
        code_source="dh_official_verified",
        code_value="OFFICIAL-1",
    )
    assert decision.allowed is False
    assert decision.status == "WRITEBACK_CONFLICT_REVIEW_REQUIRED"


def test_conflict_if_c_changed() -> None:
    live = LiveRow(participant_id="OTHER", bi_blank=True, bj_blank=True)
    decision = plan_writeback(
        expected_c="PID1",
        live=live,
        submitted_at=date(2026, 8, 31),
        code_source="dh_official_verified",
        code_value="OFFICIAL-1",
    )
    assert decision.allowed is False
    assert decision.status == "WRITEBACK_CONFLICT_REVIEW_REQUIRED"


def test_never_overwrite_formulas() -> None:
    live = LiveRow(
        participant_id="PID1",
        bi_blank=True,
        bj_blank=True,
        bj_is_formula=True,
    )
    decision = plan_writeback(
        expected_c="PID1",
        live=live,
        submitted_at=date(2026, 8, 31),
        code_source="dh_official_verified",
        code_value="OFFICIAL-1",
    )
    assert decision.allowed is False
    assert decision.status == "WRITEBACK_CONFLICT_REVIEW_REQUIRED"
