"""Production source tab policy. No other sheet may supply data rows."""

from __future__ import annotations

PRODUCTION_SOURCE_SHEET = "自動填表"
PRODUCTION_SOURCE_ROLE = "PRODUCTION_SOURCE_CANDIDATE"

UPSTREAM_FORM_RESPONSE_SHEET = "表單回覆 1"
UPSTREAM_FORM_RESPONSE_ROLE = "UPSTREAM_GOOGLE_FORM_RESPONSE"

DO_NOT_READ_IN_PRODUCTION = frozenset(
    {
        UPSTREAM_FORM_RESPONSE_SHEET,
        "「Client List」",
        "7月通知",
        "填Consent",
        "DropDown",
        "UI@2026",
        "核對測試日期",
        "手動觸發",
        "Avaliable Date FYI",
        "Data Mapping Draft",
        "DH Literal Mapping",
        "Control Queue Draft",
        "DH Field Definition",
        "DH Mapping Contract",
        "DH Operational Constants",
        "DH Success Log",
        "DH Failure Log",
        "DH Error & Solution Log",
        "DH Worker Checkpoint",
    }
)


class ForbiddenSourceError(ValueError):
    """Raised when production code is asked to read a non-source tab."""


def assert_production_source_sheet(sheet_name: str) -> str:
    name = sheet_name.strip()
    if name != PRODUCTION_SOURCE_SHEET:
        raise ForbiddenSourceError(
            f"Production reader may only use {PRODUCTION_SOURCE_SHEET!r}; "
            f"refusing {name!r} ({UPSTREAM_FORM_RESPONSE_ROLE} / DO_NOT_READ_IN_PRODUCTION)."
        )
    return name
