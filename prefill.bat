@echo off
cd /d "%~dp0"
if not defined DH_VCTA_SPREADSHEET_ID (
  echo Set DH_VCTA_SPREADSHEET_ID first.
  echo Example: set DH_VCTA_SPREADSHEET_ID=id-from-sheet-url
  exit /b 1
)
python -m dh_vcta prefill-dh-form --dry-run --from-sheet --sheet "自動填表" --live-read --confirm-read-only-scan --open-form --confirm-partial-prefill --pick
pause
