"""CLI: safety status, local XLSX inspection, and gated Sheets scan. No DH submit."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from dh_vcta.consistency_scan import (
    DEFAULT_REVIEW_CSV,
    scan_consistency_columns,
    write_review_csv,
)
from dh_vcta.form_prefill import (
    DH_FORM_URL,
    SYNTHETIC_PARTIAL_SOURCE,
    LiveDhFormDisabledError,
    MemoryFormPage,
    apply_prefill_plan,
    build_prefill_plan,
    open_dh_forms_and_prefill,
    refuse_live_dh_form,
    write_local_preview_html,
)
from dh_vcta.google_oauth import (
    DEFAULT_CREDENTIALS_PATH,
    DEFAULT_TOKEN_PATH,
    ForbiddenSheetsWriteError,
    InteractiveOAuthDisabledError,
    MissingCredentialsError,
    build_readonly_sheets_client,
    is_placeholder_spreadsheet_id,
    load_desktop_credentials,
    redact_spreadsheet_id,
    resolve_spreadsheet_id,
)
from dh_vcta.google_sheet_reader import (
    READONLY_SCOPE,
    ForbiddenSheetsScopeError,
    LiveSheetsDisabledError,
    SheetsApiError,
    SourceSchemaMismatch,
    fetch_consistency_columns,
    fetch_prefill_rows,
    requested_prefill_range,
    requested_ranges,
)
from dh_vcta.mapping import UnverifiedMappingError, load_mapping_csv, unverified_rows, verified_rows
from dh_vcta.oauth_preflight import format_preflight, run_preflight
from dh_vcta.safety import SafetySettings, SubmissionBlocked, refuse_official_submit
from dh_vcta.source_policy import ForbiddenSourceError
from dh_vcta.xlsx_inspector import inspect_xlsx_headers, write_inventory_markdown
from dh_vcta.xlsx_profiler import profile_auto_fill_sheet, write_profile_markdown

DEFAULT_INVENTORY = Path("docs/source-xlsx-inventory.md")
DEFAULT_PROFILE = Path("docs/auto-fill-data-profile.md")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dh-vcta")
    sub = parser.add_subparsers(dest="command")

    inspect_xlsx = sub.add_parser(
        "inspect-xlsx",
        help="Read-only header inventory of a local workbook.",
    )
    inspect_xlsx.add_argument("workbook", type=Path)
    inspect_xlsx.add_argument(
        "--headers-only",
        action="store_true",
        help="Required. Inspect filename, sheets, dimensions, and header row only.",
    )
    inspect_xlsx.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_INVENTORY,
        help="Markdown path for structural results (default: docs/source-xlsx-inventory.md).",
    )

    profile_xlsx = sub.add_parser(
        "profile-xlsx",
        help="Column aggregates for 自動填表 only. No complete rows.",
    )
    profile_xlsx.add_argument("workbook", type=Path)
    profile_xlsx.add_argument("--sheet", required=True)
    profile_xlsx.add_argument("--output", type=Path, default=DEFAULT_PROFILE)

    scan = sub.add_parser(
        "scan-google-sheet",
        help="Read-only C/D/AW scan. --dry-run required; network needs --live-read.",
    )
    scan.add_argument("--spreadsheet-id", required=True)
    scan.add_argument("--sheet", required=True)
    scan.add_argument(
        "--dry-run",
        action="store_true",
        help="Required. Allows Google read only with --live-read. Never writes Sheets or DH.",
    )
    scan.add_argument(
        "--live-read",
        action="store_true",
        help="Permit local Desktop OAuth and a read-only batchGet. Off by default.",
    )
    scan.add_argument(
        "--confirm-read-only-scan",
        action="store_true",
        help="Required with --live-read and --dry-run before any Google read.",
    )
    scan.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_REVIEW_CSV,
        help="Local review CSV (default: private_output/consistency-review.csv).",
    )

    sub.add_parser(
        "oauth-preflight",
        help="Local OAuth environment checks. No network, no secrets printed.",
    )

    serve = sub.add_parser(
        "serve-prefill",
        help="Local HTML page: type a C id to open Playwright prefill. Never submits.",
    )
    serve.add_argument("--dry-run", action="store_true")
    serve.add_argument("--live-read", action="store_true")
    serve.add_argument("--confirm-read-only-scan", action="store_true")
    serve.add_argument("--confirm-partial-prefill", action="store_true")
    serve.add_argument("--spreadsheet-id", nargs="?", const="", default="")
    serve.add_argument("--sheet", default="自動填表")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument(
        "--mapping-csv",
        type=Path,
        default=Path("docs/source-to-target-mapping-template.csv"),
    )
    serve.add_argument(
        "--preview",
        type=Path,
        default=Path("private_output/partial-prefill-preview.html"),
    )

    prefill = sub.add_parser(
        "prefill-dh-form",
        help="Plan DH field prefill. Never submits. Blocked while mappings UNVERIFIED.",
    )
    prefill.add_argument(
        "--dry-run",
        action="store_true",
        help="Required. No submit, no CAPTCHA automation, no live DH page this increment.",
    )
    prefill.add_argument(
        "--mapping-csv",
        type=Path,
        default=Path("docs/source-to-target-mapping-template.csv"),
    )
    prefill.add_argument(
        "--synthetic",
        action="store_true",
        help="Use synthetic C/D/E/AW values only.",
    )
    prefill.add_argument(
        "--from-sheet",
        action="store_true",
        help="Read 自動填表 A:BG (read-only) and prefill mapped DH controls.",
    )
    prefill.add_argument(
        "--spreadsheet-id",
        nargs="?",
        const="",
        default="",
        help="Spreadsheet ID. Optional; empty or omitted uses DH_VCTA_SPREADSHEET_ID.",
    )
    prefill.add_argument("--sheet", default="自動填表")
    prefill.add_argument(
        "--live-read",
        action="store_true",
        help="Permit Desktop OAuth and a read-only A:BG batchGet.",
    )
    prefill.add_argument(
        "--confirm-read-only-scan",
        action="store_true",
        help="Required with --from-sheet --live-read before any Google read.",
    )
    prefill.add_argument(
        "--participant-id",
        action="append",
        dest="participant_ids",
        default=None,
        help="Column C id. Repeat to fill several cases, one after another.",
    )
    prefill.add_argument(
        "--list",
        action="store_true",
        help="Print numbered column-C ids from 自動填表 and stop.",
    )
    prefill.add_argument(
        "--pick",
        action="store_true",
        help="Print numbered ids, then type 1,3 or an id or all.",
    )
    prefill.add_argument(
        "--all-rows",
        action="store_true",
        help="Prefill every row that has a C value, one after another.",
    )
    prefill.add_argument(
        "--first",
        action="store_true",
        help="Use the first row with a C value.",
    )
    prefill.add_argument(
        "--preview",
        type=Path,
        default=Path("private_output/partial-prefill-preview.html"),
        help="Local HTML preview path (gitignored). Not the DH website.",
    )
    prefill.add_argument(
        "--open-form",
        action="store_true",
        help="Open the official DH page and fill mapped controls. Never submits.",
    )
    prefill.add_argument(
        "--confirm-partial-prefill",
        action="store_true",
        help="Required with --open-form. Confirms no submit and no CAPTCHA automation.",
    )
    return parser


def _cmd_status() -> int:
    settings = SafetySettings.from_env()
    print("DH VCTA assistant")
    print(f"  DRY_RUN={settings.dry_run}")
    print(f"  ALLOW_SUBMISSION={settings.allow_submission}")
    print(f"  DATA_MODE={settings.data_mode}")
    print("Official submission is not implemented.")
    try:
        refuse_official_submit(settings)
    except SubmissionBlocked as exc:
        print(f"  submit_gate: blocked ({exc})")
        return 0
    print("  submit_gate: unexpectedly open")
    return 1


def _cmd_inspect_xlsx(workbook: Path, headers_only: bool, output: Path) -> int:
    if not headers_only:
        print(
            "Refusing to inspect: pass --headers-only (data rows are never read).",
            file=sys.stderr,
        )
        return 2
    if not workbook.is_file():
        print(f"Workbook not found: {workbook}", file=sys.stderr)
        return 2
    inventory = inspect_xlsx_headers(workbook)
    write_inventory_markdown(inventory, output, workbook)
    print(f"Wrote header inventory: {output}")
    print(f"Workbook filename: {inventory.filename}")
    print(f"Sheets: {len(inventory.sheet_inventories)}")
    for sheet in inventory.sheet_inventories:
        print(
            f"  - {sheet.name}: header_row={sheet.header_row_number} "
            f"columns={len(sheet.columns)} duplicates={len(sheet.duplicate_header_names)}"
        )
    return 0


def _cmd_profile_xlsx(workbook: Path, sheet: str, output: Path) -> int:
    if not workbook.is_file():
        print(f"Workbook not found: {workbook}", file=sys.stderr)
        return 2
    try:
        profile = profile_auto_fill_sheet(workbook, sheet)
    except ForbiddenSourceError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    write_profile_markdown(profile, output)
    print(f"Wrote column profile: {output}")
    print(f"Sheet: {profile.sheet_name}")
    print(f"Columns: {len(profile.columns)}")
    print(f"Data rows aggregated: {profile.data_row_count}")
    return 0


def _print_live_read_preflight(
    spreadsheet_id: str,
    sheet: str,
    ranges: tuple[str, str, str],
    output: Path,
) -> None:
    print(f"oauth_scope={READONLY_SCOPE}")
    print(f"spreadsheet_id={redact_spreadsheet_id(spreadsheet_id)}")
    print(f"sheet={sheet}")
    print("ranges=")
    for item in ranges:
        print(f"  {item}")
    print(f"output={output.as_posix()}")
    print("write_methods=unavailable")
    print("google_write=false")
    print("bi_bj_write=false")
    print("dh_browser=false")
    print("dh_submission=false")
    print(f"credentials_path={DEFAULT_CREDENTIALS_PATH.as_posix()}")
    print(f"token_path={DEFAULT_TOKEN_PATH.as_posix()}")


def _cmd_scan_google_sheet(
    spreadsheet_id: str,
    sheet: str,
    dry_run: bool,
    live_read: bool,
    output: Path,
    *,
    confirm_read_only_scan: bool = False,
    authorize=None,
    build_client=None,
) -> int:
    if not dry_run:
        print(
            "Refusing: pass --dry-run (no Google write, no BI/BJ write, no DH browser, no submit).",
            file=sys.stderr,
        )
        return 2
    settings = SafetySettings.from_env()
    if settings.allow_submission:
        print("Refusing: ALLOW_SUBMISSION must remain false.", file=sys.stderr)
        return 2
    try:
        ranges = requested_ranges(sheet)
    except ForbiddenSourceError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if not live_read:
        print(f"oauth_scope={READONLY_SCOPE}")
        print(f"spreadsheet_id={redact_spreadsheet_id(spreadsheet_id)}")
        print(f"sheet={sheet}")
        print("ranges=")
        for item in ranges:
            print(f"  {item}")
        print(f"output={output.as_posix()}")
        print("write_methods=unavailable")
        print("live_read=false")
        print("oauth=not_started")
        print("live_google_api=disabled")
        print("Pass --live-read and --confirm-read-only-scan to permit a read-only batchGet.")
        return 0

    if not confirm_read_only_scan:
        _print_live_read_preflight(spreadsheet_id, sheet, ranges, output)
        print("confirm_read_only_scan=false")
        print("oauth=not_started")
        print("live_google_api=disabled")
        print("Pass --confirm-read-only-scan with --live-read and --dry-run to continue.")
        return 0

    _print_live_read_preflight(spreadsheet_id, sheet, ranges, output)
    print("confirm_read_only_scan=true")
    print("sheets_method=spreadsheets.values.batchGet")
    if authorize is None:
        authorize = load_desktop_credentials
    if build_client is None:
        build_client = build_readonly_sheets_client

    try:
        credentials = authorize(
            credentials_path=DEFAULT_CREDENTIALS_PATH,
            token_path=DEFAULT_TOKEN_PATH,
            scopes=[READONLY_SCOPE],
            allow_interactive=not DEFAULT_TOKEN_PATH.is_file(),
        )
        values_client = build_client(credentials)
        columns = fetch_consistency_columns(
            values_client=values_client,
            spreadsheet_id=spreadsheet_id,
            sheet_name=sheet,
            scopes=[READONLY_SCOPE],
        )
    except SourceSchemaMismatch:
        print("SOURCE_SCHEMA_MISMATCH", file=sys.stderr)
        return 2
    except SheetsApiError as exc:
        print(exc.code, file=sys.stderr)
        return 2
    except (
        MissingCredentialsError,
        InteractiveOAuthDisabledError,
        ForbiddenSheetsScopeError,
        ForbiddenSheetsWriteError,
        ForbiddenSourceError,
        LiveSheetsDisabledError,
    ) as exc:
        print(type(exc).__name__, file=sys.stderr)
        return 2

    findings = scan_consistency_columns(columns)
    write_review_csv(findings, output)
    print(f"review_records={len(findings)}")
    print(f"wrote={output.as_posix()}")
    return 0


def _row_ids(records: tuple[dict[str, str], ...]) -> tuple[str, ...]:
    return tuple(record.get("C", "").strip() for record in records if record.get("C", "").strip())


def _print_id_list(ids: tuple[str, ...]) -> None:
    print("cases=")
    for index, item in enumerate(ids, start=1):
        print(f"  {index}. {item}")


def parse_pick_line(line: str, ids: tuple[str, ...]) -> list[str]:
    text = line.strip()
    if not text:
        return []
    if text.lower() in {"all", "*"}:
        return list(ids)
    chosen: list[str] = []
    seen: set[str] = set()
    for token in re.split(r"[,\s]+", text):
        if not token:
            continue
        picked = ""
        if token.isdigit():
            index = int(token) - 1
            if 0 <= index < len(ids):
                picked = ids[index]
        elif token in ids:
            picked = token
        if picked and picked not in seen:
            seen.add(picked)
            chosen.append(picked)
    return chosen


def _records_for_ids(
    records: tuple[dict[str, str], ...], wanted: list[str]
) -> list[dict[str, str]]:
    by_id = {record.get("C", "").strip(): record for record in records if record.get("C", "").strip()}
    selected: list[dict[str, str]] = []
    for item in wanted:
        row = by_id.get(item)
        if row is not None:
            selected.append(row)
    return selected


def _select_prefill_row(
    records: tuple[dict[str, str], ...],
    participant_id: str,
) -> dict[str, str] | None:
    wanted = participant_id.strip()
    if wanted:
        for record in records:
            if record.get("C", "").strip() == wanted:
                return record
        return None
    return records[0] if records else None


def _cmd_prefill_dh_form(
    dry_run: bool,
    mapping_csv: Path,
    synthetic: bool,
    preview: Path,
    open_form: bool,
    confirm_partial_prefill: bool,
    *,
    from_sheet: bool = False,
    spreadsheet_id: str = "",
    sheet: str = "自動填表",
    live_read: bool = False,
    confirm_read_only_scan: bool = False,
    participant_id: str | list[str] | None = "",
    list_ids: bool = False,
    pick: bool = False,
    all_rows: bool = False,
    first: bool = False,
    pick_input=None,
    form_opener=None,
    authorize=None,
    build_client=None,
    fetch_rows=None,
    hold_browser_open: bool = False,
    wait_for_operator=None,
) -> int:
    if not dry_run:
        print("Refusing: pass --dry-run (no DH submit, no CAPTCHA automation).", file=sys.stderr)
        return 2
    settings = SafetySettings.from_env()
    if settings.allow_submission or not settings.dry_run:
        print("Refusing: DRY_RUN must be true and ALLOW_SUBMISSION false.", file=sys.stderr)
        return 2
    if from_sheet and synthetic:
        print("Refusing: use either --synthetic or --from-sheet, not both.", file=sys.stderr)
        return 2
    if not synthetic and not from_sheet:
        print("Refusing: pass --synthetic or --from-sheet.", file=sys.stderr)
        return 2
    rows = load_mapping_csv(mapping_csv)
    pending = unverified_rows(rows)
    confirmed = verified_rows(rows)
    source = SYNTHETIC_PARTIAL_SOURCE
    sheet_full = False
    record_id = SYNTHETIC_PARTIAL_SOURCE["C"]
    if from_sheet:
        sheet_full = True
        sid = resolve_spreadsheet_id(spreadsheet_id)
        if not sid or is_placeholder_spreadsheet_id(sid):
            print(
                "Refusing: spreadsheet id is empty or a placeholder "
                "(for example paste-your-spreadsheet-id-here).\n"
                "Copy the real id from the Sheet URL between /d/ and /edit, then:\n"
                "  $env:DH_VCTA_SPREADSHEET_ID = 'the-id-from-the-url'\n"
                "  python -m dh_vcta prefill-dh-form --dry-run --from-sheet "
                "--sheet \"自動填表\" --live-read --confirm-read-only-scan",
                file=sys.stderr,
            )
            return 2
        try:
            prefill_range = requested_prefill_range(sheet)
        except ForbiddenSourceError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print("prefill_mode=sheet_auto_fill")
        print(f"spreadsheet_id={redact_spreadsheet_id(sid)}")
        print(f"sheet={sheet}")
        print(f"range={prefill_range}")
        print("google_write=false")
        print("bi_bj_write=false")
        if not live_read:
            print("live_read=false")
            print("Pass --live-read and --confirm-read-only-scan to read 自動填表.")
            return 0
        if not confirm_read_only_scan:
            print("confirm_read_only_scan=false")
            print("Pass --confirm-read-only-scan with --live-read to continue.")
            return 0
        if authorize is None:
            authorize = load_desktop_credentials
        if build_client is None:
            build_client = build_readonly_sheets_client
        if fetch_rows is None:
            fetch_rows = fetch_prefill_rows
        try:
            credentials = authorize(
                credentials_path=DEFAULT_CREDENTIALS_PATH,
                token_path=DEFAULT_TOKEN_PATH,
                scopes=[READONLY_SCOPE],
                allow_interactive=not DEFAULT_TOKEN_PATH.is_file(),
            )
            values_client = build_client(credentials)
            records = fetch_rows(
                values_client=values_client,
                spreadsheet_id=sid,
                sheet_name=sheet,
                scopes=[READONLY_SCOPE],
            )
        except SourceSchemaMismatch:
            print("SOURCE_SCHEMA_MISMATCH", file=sys.stderr)
            return 2
        except SheetsApiError as exc:
            print(exc.code, file=sys.stderr)
            return 2
        except (
            MissingCredentialsError,
            InteractiveOAuthDisabledError,
            ForbiddenSheetsScopeError,
            ForbiddenSheetsWriteError,
            ForbiddenSourceError,
            LiveSheetsDisabledError,
        ) as exc:
            print(type(exc).__name__, file=sys.stderr)
            return 2
        ids = _row_ids(records)
        print(f"rows_with_id={len(ids)}")
        _print_id_list(ids)
        if list_ids and not pick and not all_rows and not first and not participant_id:
            return 0
        wanted: list[str] = []
        if isinstance(participant_id, str) and participant_id.strip():
            wanted = [participant_id.strip()]
        elif isinstance(participant_id, list):
            wanted = [item.strip() for item in participant_id if str(item).strip()]
        if all_rows:
            wanted = list(ids)
        elif first and not wanted:
            wanted = list(ids[:1])
        elif pick:
            prompt = "Pick cases (e.g. 1,3 or G02113115 or all): "
            raw = pick_input() if pick_input is not None else input(prompt)
            wanted = parse_pick_line(str(raw), ids)
        if not wanted:
            print(
                "No case selected. Re-run with --pick, --all-rows, --first, "
                "or --participant-id ID (repeatable).",
                file=sys.stderr,
            )
            return 2
        selected_rows = _records_for_ids(records, wanted)
        if not selected_rows:
            print("NO_MATCHING_ROW", file=sys.stderr)
            return 2
        print("selected_id=" + ",".join(row.get("C", "").strip() for row in selected_rows))
        sources = selected_rows
    else:
        print("prefill_mode=partial_verified_subset")
        sources = [source]
    print(f"mapping_rows={len(rows)}")
    print(f"mappings_verified={len(confirmed)}")
    print(f"mappings_unverified={len(pending)}")
    print("dh_submission=false")
    print("captcha_automation=false")
    print(f"live_dh_browser={str(open_form).lower()}")
    print(f"form_url_known={DH_FORM_URL}")
    plans = []
    try:
        for item in sources:
            record_id = item.get("C", "").strip() if from_sheet else record_id
            plan = build_prefill_plan(
                item,
                rows,
                record_id=record_id,
                sheet_full=sheet_full,
            )
            page = MemoryFormPage()
            apply_prefill_plan(page, plan)
            plans.append(plan)
        write_local_preview_html(plans[-1], preview)
    except UnverifiedMappingError as exc:
        print(type(exc).__name__, file=sys.stderr)
        return 2
    for plan in plans:
        print(f"case={plan.record_id}")
        print("controls=" + ",".join(control_id for control_id, _value in plan.actions))
        print(f"control_count={len(plan.actions)}")
    print(f"preview={preview.as_posix()}")
    print("operator_must_review_then_submit_manually=true")
    if not open_form:
        if from_sheet:
            print("live_dh_open=skipped")
            return 0
        try:
            refuse_live_dh_form(mappings_verified=bool(confirmed))
        except UnverifiedMappingError:
            print("PREFILL_BLOCKED_UNVERIFIED_MAPPINGS", file=sys.stderr)
            return 2
        except LiveDhFormDisabledError:
            print("live_dh_open=refused")
            return 0
        return 0
    if not confirm_partial_prefill:
        print("Refusing: pass --confirm-partial-prefill with --open-form.", file=sys.stderr)
        return 2
    try:
        if form_opener is not None:
            for plan in plans:
                form_opener(plan, confirm_partial_prefill=True, wait_for_operator=lambda: None)
        else:
            open_dh_forms_and_prefill(
                tuple(plans),
                confirm_partial_prefill=True,
                wait_for_operator=wait_for_operator,
                hold_browser_open=hold_browser_open,
            )
    except ImportError:
        print(
            "Install Playwright: pip install playwright && playwright install chromium",
            file=sys.stderr,
        )
        return 2
    print("prefill_applied=true")
    print("submit=not_clicked")
    return 0


def _cmd_serve_prefill(args) -> int:
    if not args.dry_run or not args.live_read or not args.confirm_read_only_scan:
        print(
            "Refusing: pass --dry-run --live-read --confirm-read-only-scan.",
            file=sys.stderr,
        )
        return 2
    if not args.confirm_partial_prefill:
        print("Refusing: pass --confirm-partial-prefill.", file=sys.stderr)
        return 2
    if args.sheet != "自動填表":
        print("Refusing: HTML launcher only reads 自動填表.", file=sys.stderr)
        return 2
    settings = SafetySettings.from_env()
    if settings.allow_submission or not settings.dry_run:
        print("Refusing: DRY_RUN must be true and ALLOW_SUBMISSION false.", file=sys.stderr)
        return 2
    if args.host not in {"127.0.0.1", "localhost"}:
        print("Refusing: bind 127.0.0.1 only.", file=sys.stderr)
        return 2
    sid = resolve_spreadsheet_id(args.spreadsheet_id or "")
    if not sid or is_placeholder_spreadsheet_id(sid):
        print(
            "Refusing: no spreadsheet id. Double-click still works if "
            "config.local.yaml has google_sheets.spreadsheet_id, or set "
            "DH_VCTA_SPREADSHEET_ID.",
            file=sys.stderr,
        )
        return 2
    from dh_vcta.prefill_ui import PrefillUiApp, serve_prefill_ui

    app = PrefillUiApp(
        spreadsheet_id=sid,
        sheet=args.sheet,
        mapping_csv=args.mapping_csv,
        preview=args.preview,
    )
    serve_prefill_ui(spreadsheet_id=sid, host=args.host, port=args.port, app=app)
    return 0


def _cmd_oauth_preflight() -> int:
    result = run_preflight()
    print(format_preflight(result), end="")
    return 0 if result.packages == "PASS" and result.git_ignore == "PASS" else 1


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        return _cmd_status()
    if args.command == "inspect-xlsx":
        return _cmd_inspect_xlsx(args.workbook, args.headers_only, args.output)
    if args.command == "profile-xlsx":
        return _cmd_profile_xlsx(args.workbook, args.sheet, args.output)
    if args.command == "scan-google-sheet":
        return _cmd_scan_google_sheet(
            args.spreadsheet_id,
            args.sheet,
            args.dry_run,
            args.live_read,
            args.output,
            confirm_read_only_scan=args.confirm_read_only_scan,
        )
    if args.command == "oauth-preflight":
        return _cmd_oauth_preflight()
    if args.command == "serve-prefill":
        return _cmd_serve_prefill(args)
    if args.command == "prefill-dh-form":
        return _cmd_prefill_dh_form(
            args.dry_run,
            args.mapping_csv,
            args.synthetic,
            args.preview,
            args.open_form,
            args.confirm_partial_prefill,
            from_sheet=args.from_sheet,
            spreadsheet_id=args.spreadsheet_id,
            sheet=args.sheet,
            live_read=args.live_read,
            confirm_read_only_scan=args.confirm_read_only_scan,
            participant_id=args.participant_ids,
            list_ids=args.list,
            pick=args.pick,
            all_rows=args.all_rows,
            first=args.first,
        )
    parser.error(f"unknown command {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
