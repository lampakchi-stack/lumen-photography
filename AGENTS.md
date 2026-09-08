# Agent rules — DH VCTA assistant

## Production source

- Sole Python production tab: `自動填表` (`PRODUCTION_SOURCE_CANDIDATE`).
- `表單回覆 1` is `UPSTREAM_GOOGLE_FORM_RESPONSE` / `DO_NOT_READ_IN_PRODUCTION`.
- Do not read data rows from Client List, 7月通知, 填Consent, logs, queues, or mapping tabs.
- See `docs/data-flow.md` and `docs/auto-fill-source-contract.md`.

## Safety

- Default `DRY_RUN=true` and `ALLOW_SUBMISSION=false`.
- Synthetic or authorized sanitized local files only until confirmed.
- Do not submit to the official DH form. Do not automate CAPTCHA.
- All `Ans*` mappings remain `UNVERIFIED` until a human confirms them.
- C is the permanent unique identifier. BI/BJ are outputs (date / official DH code).
- Blank BJ at stage 1 is normal; never generate a code; never use `#sub1`/UUID.
- `SUBMITTED_AWAITING_CODE` and `UNKNOWN_RESULT` are never auto-resubmitted.
- See `docs/state-machine.md` and `docs/writeback-safety.md`.
- Never commit `credentials.json`, `token.json`, `private_data/`, `*.xlsx`, payloads, or health data.
