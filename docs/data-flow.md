# Data flow (confirmed identifiers and writeback columns)

Production Python **reads eligible rows only from** `自動填表`.

```text
[Google Form submit]
        |
        v
[Spreadsheet formulas/processes]
        |
        v
[自動填表]
  C  = permanent unique identifier (source)
  BI = blank at stage 1  (DH submission-date OUTPUT)
  BJ = blank at stage 1  (official DH Submission Code OUTPUT; not source input)
        |
        | Python: validate + prepare DH form
        | DRY_RUN=true  ALLOW_SUBMISSION=false  (this stage)
        | mappings UNVERIFIED => no DH payload
        v
[Operator reviews + human CAPTCHA]
        |
        v
[DH server submission]   -- not success until official code is verified
        |
        +-- accepted, no verified code yet --> local SUBMITTED_AWAITING_CODE
        |     store submitted_at locally; do not write BI/BJ; do not resubmit
        |
        +-- official DH Submission Code validated --> re-read row
              C still matches; BI and BJ still blank
              batch write BI=submitted_at date, BJ=official code
              SUCCESS only after writeback verified
```

## Confirmed column roles (`自動填表`)

| Col | Header | Role |
|---|---|---|
| C | 參與者唯一識別碼： | Permanent unique identifier (source). Not worksheet row number. |
| BI | 輸入DH網上問卷日期 | DH **submission-date output**. Blank before success writeback is normal. |
| BJ | Submission Code | Official DH Submission Code **output only**. Not source input. Blank before DH success is **normal**. |

BJ is **excluded** from source completeness validation. Python **never** generates a Submission Code. `#sub1` and client UUIDs are **not** BJ.

## What is not success

- Browser-fill complete
- Submit button clicked
- A generic success-looking page without verified official-code evidence
- `#sub1` / `uuid` from `vcta.js` `submitSuccess()` (client UUID)

Exact DH message channel, response field, and code format: **TECHNICALLY_UNVERIFIED** (not inspected this stage).

## Production read rules (unchanged)

Only tab `自動填表`. Do not read `表單回覆 1`, Client List, 7月通知, 填Consent, logs, queues, or mapping tabs.

## Safety

- `dry_run: true`, `allow_submission: false`
- Never overwrite formula cells
- Never auto-resubmit `SUBMITTED_AWAITING_CODE` or `UNKNOWN_RESULT`
- No Google Sheets / DH website / extraction implementation in this increment

See `docs/row-processing-contract.md`, `docs/state-machine.md`, `docs/writeback-safety.md`.
