"""Scan aligned C/D/AW columns. Review-only; never logs D or AW values."""

from __future__ import annotations

import csv
import logging
from collections import Counter
from pathlib import Path

from dh_vcta.consistency_validator import (
    ReviewFinding,
    check_msm_gender_consistency,
    normalize_text,
)
from dh_vcta.google_sheet_reader import ConsistencyColumns

LOGGER = logging.getLogger("dh_vcta.consistency_scan")

REVIEW_CSV_COLUMNS = ("participant_id", "status", "reason_code", "fields")
DEFAULT_REVIEW_CSV = Path("private_output/consistency-review.csv")


def _is_blank_row(record_id: str, vct: str, gender: str) -> bool:
    return not record_id and not normalize_text(vct) and not normalize_text(gender)


def scan_consistency_columns(columns: ConsistencyColumns) -> tuple[ReviewFinding, ...]:
    findings: list[ReviewFinding] = []
    stripped_ids = tuple(record_id.strip() for record_id in columns.participant_ids)
    id_counts = Counter(record_id for record_id in stripped_ids if record_id)
    for record_id, vct, gender in zip(
        stripped_ids, columns.vct_groups, columns.genders, strict=True
    ):
        if _is_blank_row(record_id, vct, gender):
            continue
        if not record_id:
            findings.append(
                ReviewFinding(
                    record_id="",
                    status="REVIEW_REQUIRED",
                    reason_code="INVALID_MISSING_ID",
                    fields=("參與者唯一識別碼：",),
                )
            )
            continue
        if id_counts[record_id] > 1:
            findings.append(
                ReviewFinding(
                    record_id=record_id,
                    status="REVIEW_REQUIRED",
                    reason_code="DUPLICATE_ID_REVIEW_REQUIRED",
                    fields=("參與者唯一識別碼：",),
                )
            )
        findings.extend(
            check_msm_gender_consistency(
                record_id=record_id,
                vct_user_groups=vct,
                gender=gender,
            )
        )
    LOGGER.info("consistency_scan complete findings=%s", len(findings))
    return tuple(findings)


def write_review_csv(findings: tuple[ReviewFinding, ...], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=REVIEW_CSV_COLUMNS)
        writer.writeheader()
        for finding in findings:
            writer.writerow(
                {
                    "participant_id": finding.record_id,
                    "status": finding.status,
                    "reason_code": finding.reason_code,
                    "fields": "|".join(finding.fields),
                }
            )
