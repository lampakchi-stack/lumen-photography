# DH VCTA local assistant

Dry-run scaffold only. It does **not** submit to the Department of Health form.

Official form (read-only inventory): https://www.rrc.gov.hk/vcta/vcta_tc.html

## Safety defaults

- `DRY_RUN=true`
- `ALLOW_SUBMISSION=false`
- Synthetic fixtures only
- CAPTCHA is never automated

See `docs/data-flow.md` and `docs/auto-fill-source-contract.md`.

Production Python input is **only** tab `自動填表`. `表單回覆 1` is not read in production.

## Status

All 62 `自動填表` headers map to DH as `UNVERIFIED`. Writeback columns are UNRESOLVED. `ALLOW_SUBMISSION` stays false.

## Setup

```text
python -m venv .venv
python -m pip install -e ".[dev,sheets]"
python -m dh_vcta oauth-preflight
.venv\Scripts\pytest
.venv\Scripts\ruff check src tests
```

Copy `config.example.yaml` to `config.local.yaml` (gitignored) after a human confirms sheet IDs. Do not store credentials in git.

`private_credentials/credentials.json` and `private_credentials/token.json` stay local and gitignored. Never use a write-enabled Sheets scope. Never paste credentials into chat.

## Google Sheets consistency scan

Default command is **offline**. It does not start OAuth or call Google unless `--live-read` is also passed.

- Scope: `https://www.googleapis.com/auth/spreadsheets.readonly`
- Desktop OAuth: `google_auth_oauthlib.flow.InstalledAppFlow` with `run_local_server(port=0)`
- Method: `spreadsheets.values.batchGet`
- Ranges only: `自動填表!C:C`, `自動填表!D:D`, `自動填表!AW:AW`
- Review file: `private_output/consistency-review.csv` (gitignored)

Offline dry-run (no network):

```text
python -m dh_vcta scan-google-sheet --spreadsheet-id "$env:DH_VCTA_SPREADSHEET_ID" --sheet "自動填表" --dry-run
```

Proposed later authorized read (do not run until OAuth start is approved):

```text
python -m dh_vcta scan-google-sheet --spreadsheet-id "$env:DH_VCTA_SPREADSHEET_ID" --sheet "自動填表" --live-read --dry-run --confirm-read-only-scan
```

`--dry-run` still means: Google write off, BI/BJ write off, no DH browser, no DH submission. Google **read** requires `--live-read` and `--confirm-read-only-scan` together. InstalledAppFlow runs only if `private_credentials/token.json` is absent.

Place the Desktop OAuth client JSON at `private_credentials/credentials.json` yourself. This increment does not start the browser flow.

## DH form prefill (partial)

Prefill **does not submit** and does **not** automate CAPTCHA. Confirmed columns: C→`Ans21t`, D→`Ans27_*`, E→`Ans28_*`, AW→`Ans12_*`.

Local preview only:

```text
python -m dh_vcta prefill-dh-form --dry-run --synthetic
```

Fill those fields on the official page (browser stays open for you to finish and submit):

```text
python -m pip install playwright
python -m playwright install chromium
python -m dh_vcta prefill-dh-form --dry-run --synthetic --open-form --confirm-partial-prefill
```

This uses synthetic data (`SYN-PREFILL-001`), not a live Sheet row. Tick consent yourself, fill remaining questions, complete CAPTCHA, and click Submit yourself.

## Status

Mappings in `docs/source-to-target-mapping-template.csv` and the auto-fill contract are all `UNVERIFIED`. Compile refuses to emit a DH payload until a human confirms mappings and writeback.
