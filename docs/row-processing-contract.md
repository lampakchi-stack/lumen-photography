# Row processing contract (`自動填表`)

## Confirmed

- **C** is the permanent unique identifier. Stage 1 eligibility requires C nonblank. Worksheet row number is not the id.
- **BI** is DH submission-date **output**. Blank BI at stage 1 is normal.
- **BJ** is official DH Submission Code **output**. Blank BJ at stage 1 is normal and **must not** fail completeness.
- BJ is **not** source input and is **not** available during stage 1 prepare/validate.
- Python never invents a Submission Code.
- Python never copies `#sub1` or a client-generated UUID into BJ.

## Stage 1 (prepare) — completeness

Include C and other source answers as required (answer required-set still **UNVERIFIED** for DH mapping).

**Exclude from completeness:** BJ. Optionally also exclude BI (output-only; blank is expected).

Do **not** process:

- blank/incomplete **source** rows (C missing, or required source fields UNVERIFIED)
- rows already SUCCESS (verified BI+BJ written)
- rows in `SUBMITTED_AWAITING_CODE`, `UNKNOWN_RESULT`, or `WRITEBACK_CONFLICT_REVIEW_REQUIRED` (no auto-resubmit)

## After DH accepts (no verified code yet)

Local only:

- `submitted_at` stored locally
- status `SUBMITTED_AWAITING_CODE`
- **do not write BI**
- **do not write BJ**
- **do not resubmit**

## After official DH Submission Code is validated

1. Re-read the live `自動填表` row keyed by **C**.
2. Verify C still matches.
3. Verify BI and BJ are still blank.
4. Write BI = original `submitted_at` date (date portion; format UNVERIFIED vs DH `YYYY/MM/DD`).
5. Write BJ = official DH Submission Code only.
6. Prefer one Google Sheets `batchUpdate` for BI and BJ together (Sheets access not implemented yet).
7. Set local status `SUCCESS` only after writeback is verified.

If BI or BJ is already nonblank at writeback time: **do not overwrite** → `WRITEBACK_CONFLICT_REVIEW_REQUIRED`.

## Still UNVERIFIED / TECHNICALLY_UNVERIFIED

- Mapping of source columns D–BH to live `Ans*`
- Which source columns besides C are required for VALIDATED
- DH Submission Code extraction method, message channel, field, format
- BI date format for writeback
- Whether BI/BJ cells are formulas in production (never overwrite formulas)
- Org `Ans20_*`, consent `S1_*`, `Ans26t`, CAPTCHA (no matching source headers)

`DRY_RUN=true`. `ALLOW_SUBMISSION=false`.
