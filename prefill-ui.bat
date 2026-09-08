@echo off
cd /d "%~dp0"
if not defined PLAYWRIGHT_BROWSERS_PATH (
  set "PLAYWRIGHT_BROWSERS_PATH=%LOCALAPPDATA%\ms-playwright"
)
echo Starting local page at http://127.0.0.1:8765/
echo Keep this window open. Then type a C id on that page.
python -m dh_vcta serve-prefill --dry-run --live-read --confirm-read-only-scan --confirm-partial-prefill --sheet "自動填表"
echo.
echo If the page did not open, copy any Refusing/error lines above.
pause
