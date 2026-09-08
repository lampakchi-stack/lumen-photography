import pytest

from dh_vcta.row_state import (
    InvalidTransition,
    RowState,
    can_auto_resubmit,
    transition,
)
from dh_vcta.safety import SafetySettings, SubmissionBlocked


def test_happy_path_stops_at_awaiting_code_without_official_code() -> None:
    open_submit = SafetySettings(dry_run=False, allow_submission=True)
    state = RowState.NEW
    state = transition(state, RowState.VALIDATED, mappings_verified=True)
    state = transition(state, RowState.READY_FOR_OPERATOR)
    state = transition(state, RowState.AWAITING_CAPTCHA)
    state = transition(state, RowState.SUBMITTING, settings=open_submit)
    state = transition(state, RowState.SUBMITTED_AWAITING_CODE)
    assert state == RowState.SUBMITTED_AWAITING_CODE
    with pytest.raises(InvalidTransition, match="official"):
        transition(state, RowState.SUCCESS, official_code_verified=False)
    assert can_auto_resubmit(state) is False


def test_success_after_verified_code() -> None:
    state = transition(
        RowState.SUBMITTED_AWAITING_CODE,
        RowState.SUCCESS,
        official_code_verified=True,
    )
    assert state == RowState.SUCCESS
    assert can_auto_resubmit(state) is False


def test_submitting_blocked_when_dry_run() -> None:
    with pytest.raises(SubmissionBlocked):
        transition(
            RowState.AWAITING_CAPTCHA,
            RowState.SUBMITTING,
            settings=SafetySettings(dry_run=True, allow_submission=False),
        )


def test_validated_blocked_when_mappings_unverified() -> None:
    with pytest.raises(InvalidTransition, match="UNVERIFIED"):
        transition(RowState.NEW, RowState.VALIDATED, mappings_verified=False)


def test_unknown_result_not_resubmitted() -> None:
    open_submit = SafetySettings(dry_run=False, allow_submission=True)
    state = transition(
        RowState.SUBMITTING,
        RowState.UNKNOWN_RESULT,
        settings=open_submit,
    )
    assert can_auto_resubmit(state) is False
    with pytest.raises(InvalidTransition):
        transition(state, RowState.SUBMITTING, settings=open_submit)


def test_submitting_cannot_skip_to_success() -> None:
    open_submit = SafetySettings(dry_run=False, allow_submission=True)
    with pytest.raises(InvalidTransition):
        transition(
            RowState.SUBMITTING,
            RowState.SUCCESS,
            settings=open_submit,
            official_code_verified=True,
        )
