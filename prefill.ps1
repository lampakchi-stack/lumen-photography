# Double-click or: .\prefill.ps1
# Lists 自動填表 cases, then you pick 1,3 or an id or all.
# Never submits. Never fills CAPTCHA.

Set-Location $PSScriptRoot
if (-not $env:DH_VCTA_SPREADSHEET_ID) {
    Write-Host "Set the spreadsheet id first:"
    Write-Host '  $env:DH_VCTA_SPREADSHEET_ID = "id-from-sheet-url-between-d-and-edit"'
    exit 1
}
python -m dh_vcta prefill-dh-form --dry-run --from-sheet --sheet "自動填表" --live-read --confirm-read-only-scan --open-form --confirm-partial-prefill --pick
