"""Safety flags. Submission to the official DH form is disabled."""

from __future__ import annotations

import os
from dataclasses import dataclass


class SubmissionBlocked(RuntimeError):
    """Raised when any submit path is invoked while gated off."""


@dataclass(frozen=True)
class SafetySettings:
    dry_run: bool = True
    allow_submission: bool = False
    allow_live_sheet_reads: bool = False
    data_mode: str = "synthetic"

    @classmethod
    def from_env(cls) -> SafetySettings:
        def flag(name: str, default: str) -> bool:
            return os.environ.get(name, default).strip().lower() in {"1", "true", "yes"}

        return cls(
            dry_run=flag("DRY_RUN", "true"),
            allow_submission=flag("ALLOW_SUBMISSION", "false"),
            allow_live_sheet_reads=flag("ALLOW_LIVE_SHEET_READS", "false"),
            data_mode=os.environ.get("DATA_MODE", "synthetic").strip() or "synthetic",
        )

    def assert_can_submit(self) -> None:
        if self.dry_run or not self.allow_submission:
            raise SubmissionBlocked(
                "Official DH submission is blocked "
                f"(DRY_RUN={self.dry_run}, ALLOW_SUBMISSION={self.allow_submission})."
            )


DEFAULT_SAFETY = SafetySettings()


def refuse_official_submit(
    settings: SafetySettings | None = None,
    *,
    operator_confirmed: bool = False,
    captcha_completed_by_human: bool = False,
) -> None:
    """Single gate for any future browser/network submit helper."""
    cfg = settings or SafetySettings.from_env()
    cfg.assert_can_submit()
    if not operator_confirmed:
        raise SubmissionBlocked("Operator did not confirm submission.")
    if not captcha_completed_by_human:
        raise SubmissionBlocked("CAPTCHA must be completed by a human.")
