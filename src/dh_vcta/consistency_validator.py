"""Consistency checks for 自動填表 rows. Review-only; never mutates source."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

VCT_USER_HEADER = "測試及輔導服務(VCT)服務使用者［可選多項］"
GENDER_HEADER = "性別"
CANONICAL_MSM = "(a) 男男性接觸者 (MSM)"
MSM_WITHOUT_PREFIX = "男男性接觸者 (MSM)"
FORM_CONFIRMED_FEMALE = "女性"
FEMALE_VALUE_STATUS = "FORM_CONFIRMED_SOURCE_VALUE"

KNOWN_GENDER_VALUES = frozenset(
    {
        "男性",
        FORM_CONFIRMED_FEMALE,
        "跨性別女性［男=>女］",
        "跨性別男性［女=>男］",
        "其他",
    }
)

# Split only at lettered Google Form option starts so (f) internal commas stay intact.
OPTION_START = re.compile(r"(?=\([a-f]\))", re.IGNORECASE)
TRAILING_JOINERS = re.compile(r"[\s,;，、;；]+$")
LEADING_JOINERS = re.compile(r"^[\s,;，、;；]+")


@dataclass(frozen=True)
class ReviewFinding:
    record_id: str
    status: str
    reason_code: str
    fields: tuple[str, ...]


def normalize_text(value: object) -> str:
    text = "" if value is None else str(value)
    text = unicodedata.normalize("NFKC", text).strip()
    return re.sub(r"\s+", " ", text)


def _normalize_vct_token(token: str) -> str:
    cleaned = TRAILING_JOINERS.sub("", LEADING_JOINERS.sub("", token)).strip()
    cleaned = normalize_text(cleaned)
    if cleaned == MSM_WITHOUT_PREFIX:
        return CANONICAL_MSM
    return cleaned


def parse_vct_options(raw: object) -> tuple[str, ...]:
    text = normalize_text(raw)
    if not text:
        return ()
    if OPTION_START.search(text):
        parts = [part for part in OPTION_START.split(text) if part.strip()]
        return tuple(_normalize_vct_token(part) for part in parts if _normalize_vct_token(part))
    return (_normalize_vct_token(text),)


def has_canonical_msm(raw_vct: object) -> bool:
    return CANONICAL_MSM in parse_vct_options(raw_vct)


def check_msm_gender_consistency(
    *,
    record_id: object,
    vct_user_groups: object,
    gender: object,
) -> tuple[ReviewFinding, ...]:
    """Return review findings only. Never flags a row as invalid or submitted."""
    identifier = normalize_text(record_id)
    findings: list[ReviewFinding] = []
    gender_norm = normalize_text(gender)
    vct_blank = not parse_vct_options(vct_user_groups)

    if gender_norm and gender_norm not in KNOWN_GENDER_VALUES:
        findings.append(
            ReviewFinding(
                record_id=identifier,
                status="REVIEW_REQUIRED",
                reason_code="UNKNOWN_GENDER_VALUE_REVIEW_REQUIRED",
                fields=(GENDER_HEADER,),
            )
        )
        return tuple(findings)

    if vct_blank or not gender_norm:
        return tuple(findings)

    if has_canonical_msm(vct_user_groups) and gender_norm == FORM_CONFIRMED_FEMALE:
        findings.append(
            ReviewFinding(
                record_id=identifier,
                status="REVIEW_REQUIRED",
                reason_code="MSM_GENDER_CONSISTENCY",
                fields=(VCT_USER_HEADER, GENDER_HEADER),
            )
        )
    return tuple(findings)
