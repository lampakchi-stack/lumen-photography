from dh_vcta.safety import (
    DEFAULT_SAFETY,
    SafetySettings,
    SubmissionBlocked,
    refuse_official_submit,
)


def test_defaults_block_submission() -> None:
    assert DEFAULT_SAFETY.dry_run is True
    assert DEFAULT_SAFETY.allow_submission is False
    assert DEFAULT_SAFETY.data_mode == "synthetic"


def test_from_env_defaults_are_safe(monkeypatch) -> None:
    monkeypatch.delenv("DRY_RUN", raising=False)
    monkeypatch.delenv("ALLOW_SUBMISSION", raising=False)
    settings = SafetySettings.from_env()
    assert settings.dry_run is True
    assert settings.allow_submission is False


def test_refuse_submit_when_dry_run() -> None:
    settings = SafetySettings(dry_run=True, allow_submission=True)
    try:
        refuse_official_submit(
            settings,
            operator_confirmed=True,
            captcha_completed_by_human=True,
        )
        raise AssertionError("expected SubmissionBlocked")
    except SubmissionBlocked:
        pass


def test_refuse_submit_without_operator_even_if_flags_open() -> None:
    settings = SafetySettings(dry_run=False, allow_submission=True)
    try:
        refuse_official_submit(
            settings,
            operator_confirmed=False,
            captcha_completed_by_human=True,
        )
        raise AssertionError("expected SubmissionBlocked")
    except SubmissionBlocked as exc:
        assert "Operator" in str(exc)


def test_refuse_submit_without_human_captcha() -> None:
    settings = SafetySettings(dry_run=False, allow_submission=True)
    try:
        refuse_official_submit(
            settings,
            operator_confirmed=True,
            captcha_completed_by_human=False,
        )
        raise AssertionError("expected SubmissionBlocked")
    except SubmissionBlocked as exc:
        assert "CAPTCHA" in str(exc)
