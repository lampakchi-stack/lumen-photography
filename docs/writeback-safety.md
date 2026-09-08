# Writeback safety (BI / BJ)

Writeback target: `自動填表` columns **BI** (date) and **BJ** (official DH Submission Code).  
Not implemented against Google Sheets in this increment.

## Never

- Generate a Submission Code
- Write `#sub1`, `uuid`, or any client-generated token to BJ
- Treat browser fill, submit click, or a generic success page as evidence
- Write BI or BJ on `SUBMITTED_AWAITING_CODE` (no code yet)
- Overwrite nonblank BI or BJ
- Overwrite formula cells
- Auto-resubmit `SUBMITTED_AWAITING_CODE` or `UNKNOWN_RESULT`

## Gate before write

Re-read live row by **C**:

1. C matches the in-memory identifier
2. BI is blank
3. BJ is blank
4. Code source is `dh_official_verified` (extraction method still **TECHNICALLY_UNVERIFIED** — not implemented)
5. Code value is nonblank

If 2 or 3 fail → `WRITEBACK_CONFLICT_REVIEW_REQUIRED`, no write.

## Write

Prefer a single Sheets `batchUpdate` of BI and BJ:

- BI = original local `submitted_at` date (not “now” at writeback time)
- BJ = official DH Submission Code only

Local status becomes `SUCCESS` only after writeback verification.

## Evidence that is insufficient (do not write BJ)

| Claimed source | Allowed as BJ |
|---|---|
| `sub1` DOM text | No |
| `uuid` / `generateUUIDv4()` | No |
| Python `uuid4()` | No |
| Operator-typed guess | No |
| Unspecified page text | No |
| `dh_official_verified` | Yes, once extraction is observed and specified |

Channel, field, and format of the official code remain **TECHNICALLY_UNVERIFIED**. Do not inspect DH messages in this increment.
