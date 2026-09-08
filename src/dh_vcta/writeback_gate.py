"""Writeback gates for BI/BJ. No Sheets I/O and no DH extraction."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

REJECTED_CODE_SOURCES = frozenset(
    {
        "sub1",
        "uuid",
        "client_uuid",
        "generated",
        "python_uuid",
        "page_guess",
        "fill_complete",
        "submit_click",
    }
)
OFFICIAL_CODE_SOURCE = "dh_official_verified"


@dataclass(frozen=True)
class LiveRow:
    participant_id: str
    bi_blank: bool
    bj_blank: bool
    bi_is_formula: bool = False
    bj_is_formula: bool = False


@dataclass(frozen=True)
class WritebackDecision:
    allowed: bool
    status: str
    bi_value: str | None = None
    bj_value: str | None = None
    reason: str = ""


def source_completeness_excludes_bj(required_source_blank: dict[str, bool]) -> bool:
    """BJ must not be in the required-source map."""
    return "BJ" not in required_source_blank and "Submission Code" not in required_source_blank


def official_code_acceptable(source: str, value: str) -> bool:
    if source in REJECTED_CODE_SOURCES:
        return False
    if source != OFFICIAL_CODE_SOURCE:
        return False
    return bool(value.strip())


def plan_writeback(
    *,
    expected_c: str,
    live: LiveRow,
    submitted_at: date,
    code_source: str,
    code_value: str,
) -> WritebackDecision:
    if live.participant_id != expected_c:
        return WritebackDecision(
            allowed=False,
            status="WRITEBACK_CONFLICT_REVIEW_REQUIRED",
            reason="C mismatch on re-read",
        )
    if live.bi_is_formula or live.bj_is_formula:
        return WritebackDecision(
            allowed=False,
            status="WRITEBACK_CONFLICT_REVIEW_REQUIRED",
            reason="Refusing to overwrite formula cells",
        )
    if not live.bi_blank or not live.bj_blank:
        return WritebackDecision(
            allowed=False,
            status="WRITEBACK_CONFLICT_REVIEW_REQUIRED",
            reason="BI or BJ already nonblank",
        )
    if not official_code_acceptable(code_source, code_value):
        return WritebackDecision(
            allowed=False,
            status="SUBMITTED_AWAITING_CODE",
            reason="No verified official DH Submission Code; do not write BI/BJ",
        )
    return WritebackDecision(
        allowed=True,
        status="SUCCESS",
        bi_value=submitted_at.isoformat(),
        bj_value=code_value.strip(),
        reason="batch BI+BJ write allowed after gates pass (Sheets not called)",
    )
