# Row state machine

Local status only until writeback. Google Sheets is not updated on most transitions.

## States

| State | Meaning |
|---|---|
| `NEW` | Row on `自動填表` with C set; BI/BJ blank |
| `VALIDATED` | Source completeness (excluding BJ) and mapping checks passed |
| `READY_FOR_OPERATOR` | Prepared for human review (no submit) |
| `AWAITING_CAPTCHA` | Operator is solving CAPTCHA; Python does not type it |
| `SUBMITTING` | Submit requested after operator confirmation (blocked while `ALLOW_SUBMISSION=false`) |
| `SUBMITTED_AWAITING_CODE` | DH appears to have accepted; **no verified official code yet** |
| `SUCCESS` | Official code written to BJ, date to BI, writeback verified |
| `FAILED_REVIEW_REQUIRED` | Submit path failed; human review |
| `UNKNOWN_RESULT` | Cannot tell if DH accepted; **no auto-resubmit** |
| `WRITEBACK_CONFLICT_REVIEW_REQUIRED` | Live BI/BJ changed before writeback |

## Allowed transitions

```text
NEW -> VALIDATED -> READY_FOR_OPERATOR -> AWAITING_CAPTCHA -> SUBMITTING

SUBMITTING -> SUBMITTED_AWAITING_CODE -> SUCCESS
SUBMITTING -> FAILED_REVIEW_REQUIRED
SUBMITTING -> UNKNOWN_RESULT

SUBMITTED_AWAITING_CODE -> SUCCESS
SUBMITTED_AWAITING_CODE -> WRITEBACK_CONFLICT_REVIEW_REQUIRED
SUBMITTED_AWAITING_CODE -> UNKNOWN_RESULT

(any writeback attempt with live BI/BJ already set)
  -> WRITEBACK_CONFLICT_REVIEW_REQUIRED
```

`VALIDATED` cannot be entered while mappings are `UNVERIFIED` (current project).  
`SUBMITTING` cannot be entered while `DRY_RUN=true` or `ALLOW_SUBMISSION=false`.

## Forbidden

- Auto-resubmit from `SUBMITTED_AWAITING_CODE` or `UNKNOWN_RESULT`
- `SUBMITTING` -> `SUCCESS` without a verified official DH code
- Treating fill-complete, button-click, or unverified page as `SUCCESS`
- Using `#sub1` / UUID as the code that advances to `SUCCESS`

## SUBMITTED_AWAITING_CODE

When DH accepts but official code is not verified:

- Keep `submitted_at` locally
- Do not write BI or BJ
- Do not automatically resubmit
- Wait for verified official code, then writeback gates (see `docs/writeback-safety.md`)
