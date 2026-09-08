"""Local row states. Submission and Sheets I/O are not performed here."""

from __future__ import annotations

from enum import StrEnum

from dh_vcta.safety import SafetySettings, SubmissionBlocked


class RowState(StrEnum):
    NEW = "NEW"
    VALIDATED = "VALIDATED"
    READY_FOR_OPERATOR = "READY_FOR_OPERATOR"
    AWAITING_CAPTCHA = "AWAITING_CAPTCHA"
    SUBMITTING = "SUBMITTING"
    SUBMITTED_AWAITING_CODE = "SUBMITTED_AWAITING_CODE"
    SUCCESS = "SUCCESS"
    FAILED_REVIEW_REQUIRED = "FAILED_REVIEW_REQUIRED"
    UNKNOWN_RESULT = "UNKNOWN_RESULT"
    WRITEBACK_CONFLICT_REVIEW_REQUIRED = "WRITEBACK_CONFLICT_REVIEW_REQUIRED"


ALLOWED_TRANSITIONS: dict[RowState, frozenset[RowState]] = {
    RowState.NEW: frozenset({RowState.VALIDATED}),
    RowState.VALIDATED: frozenset({RowState.READY_FOR_OPERATOR}),
    RowState.READY_FOR_OPERATOR: frozenset({RowState.AWAITING_CAPTCHA}),
    RowState.AWAITING_CAPTCHA: frozenset({RowState.SUBMITTING}),
    RowState.SUBMITTING: frozenset(
        {
            RowState.SUBMITTED_AWAITING_CODE,
            RowState.FAILED_REVIEW_REQUIRED,
            RowState.UNKNOWN_RESULT,
        }
    ),
    RowState.SUBMITTED_AWAITING_CODE: frozenset(
        {
            RowState.SUCCESS,
            RowState.WRITEBACK_CONFLICT_REVIEW_REQUIRED,
            RowState.UNKNOWN_RESULT,
        }
    ),
}

NO_AUTO_RESUBMIT = frozenset(
    {
        RowState.SUBMITTED_AWAITING_CODE,
        RowState.UNKNOWN_RESULT,
        RowState.WRITEBACK_CONFLICT_REVIEW_REQUIRED,
        RowState.SUCCESS,
    }
)


class InvalidTransition(ValueError):
    """Disallowed state change."""


def can_auto_resubmit(state: RowState) -> bool:
    return state not in NO_AUTO_RESUBMIT


def transition(
    current: RowState,
    target: RowState,
    *,
    mappings_verified: bool = False,
    settings: SafetySettings | None = None,
    official_code_verified: bool = False,
) -> RowState:
    allowed = ALLOWED_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidTransition(f"{current} -> {target} is not allowed")
    if target == RowState.VALIDATED and not mappings_verified:
        raise InvalidTransition("Cannot VALIDATED while mappings are UNVERIFIED")
    if target == RowState.SUBMITTING:
        cfg = settings or SafetySettings()
        if cfg.dry_run or not cfg.allow_submission:
            raise SubmissionBlocked("SUBMITTING is blocked while dry-run or submission disabled")
    if target == RowState.SUCCESS and not official_code_verified:
        raise InvalidTransition("SUCCESS requires a verified official DH Submission Code")
    return target
