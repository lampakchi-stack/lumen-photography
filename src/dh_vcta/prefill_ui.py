"""Localhost HTML launcher for DH prefill. Never submits. Never serves row health data."""

from __future__ import annotations

import json
import os
import queue
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from dh_vcta.google_oauth import (
    DEFAULT_CREDENTIALS_PATH,
    DEFAULT_TOKEN_PATH,
    build_readonly_sheets_client,
    is_placeholder_spreadsheet_id,
    load_desktop_credentials,
    redact_spreadsheet_id,
)
from dh_vcta.google_sheet_reader import READONLY_SCOPE, fetch_prefill_rows

PAGE_HTML = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>DH VCTA local prefill</title>
  <style>
    body { font-family: Segoe UI, sans-serif; max-width: 36rem; margin: 2rem auto; padding: 0 1rem; }
    input, button { font-size: 1rem; padding: 0.45rem 0.6rem; }
    input { width: 16rem; }
    .note { color: #444; line-height: 1.4; }
    #status { margin-top: 1rem; white-space: pre-wrap; }
    #ids { margin-top: 0.75rem; color: #333; }
  </style>
</head>
<body>
  <h1>Local DH prefill</h1>
  <p class="note">This page only runs on this computer. Type a column C id, then Chromium opens the official form and fills what it can. You still complete CAPTCHA and Submit yourself. You do not have to close the previous Chromium window first. Nothing is written back to the Sheet.</p>
  <p>
    <label>C id <input id="pid" list="known" autocomplete="off"></label>
    <button id="go" type="button">Fill form</button>
  </p>
  <datalist id="known"></datalist>
  <p id="ids"></p>
  <p id="status"></p>
  <script>
    async function loadIds() {
      const res = await fetch("/cases");
      const data = await res.json();
      const list = document.getElementById("known");
      list.innerHTML = "";
      (data.ids || []).forEach(id => {
        const opt = document.createElement("option");
        opt.value = id;
        list.appendChild(opt);
      });
      document.getElementById("ids").textContent = (data.ids || []).length
        ? ("Ids on 自動填表: " + data.ids.join(", "))
        : "No ids loaded.";
    }
    document.getElementById("go").onclick = async () => {
      const id = document.getElementById("pid").value.trim();
      const status = document.getElementById("status");
      status.textContent = "Starting…";
      const res = await fetch("/prefill", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({id})
      });
      const data = await res.json().catch(() => ({error: res.statusText}));
      status.textContent = data.error || data.message || JSON.stringify(data);
    };
    loadIds().catch(err => {
      document.getElementById("status").textContent = String(err);
    });
  </script>
</body>
</html>
"""


def parse_participant_id(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return ""
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        payload = parse_qs(text)
        values = payload.get("id") or payload.get("participant_id") or []
        return str(values[0]).strip() if values else ""
    if isinstance(payload, dict):
        return str(payload.get("id") or payload.get("participant_id") or "").strip()
    return ""


def _ensure_playwright_browsers_path() -> None:
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        return
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    if (local / "chromium-1234" / "chrome-win64" / "chrome.exe").is_file():
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(local)


class PrefillUiApp:
    def __init__(
        self,
        *,
        spreadsheet_id: str,
        sheet: str = "自動填表",
        mapping_csv: Path = Path("docs/source-to-target-mapping-template.csv"),
        preview: Path = Path("private_output/partial-prefill-preview.html"),
        run_prefill=None,
        list_ids=None,
    ) -> None:
        if not spreadsheet_id or is_placeholder_spreadsheet_id(spreadsheet_id):
            raise ValueError("spreadsheet id is empty or a placeholder")
        self.spreadsheet_id = spreadsheet_id
        self.sheet = sheet
        self.mapping_csv = mapping_csv
        self.preview = preview
        self._run_prefill = run_prefill
        self._list_ids = list_ids
        self._jobs: queue.Queue[str] = queue.Queue()

    def case_ids(self) -> list[str]:
        if self._list_ids is not None:
            return list(self._list_ids())
        credentials = load_desktop_credentials(
            credentials_path=DEFAULT_CREDENTIALS_PATH,
            token_path=DEFAULT_TOKEN_PATH,
            scopes=[READONLY_SCOPE],
            allow_interactive=not DEFAULT_TOKEN_PATH.is_file(),
        )
        values_client = build_readonly_sheets_client(credentials)
        records = fetch_prefill_rows(
            values_client=values_client,
            spreadsheet_id=self.spreadsheet_id,
            sheet_name=self.sheet,
            scopes=[READONLY_SCOPE],
        )
        return [row.get("C", "").strip() for row in records if row.get("C", "").strip()]

    def start_prefill(self, participant_id: str) -> str:
        wanted = participant_id.strip()
        if not wanted:
            raise ValueError("missing id")
        if self._run_prefill is not None:
            self._run_prefill(wanted)
            return wanted
        self._jobs.put(wanted)
        print(f"queued_id={wanted} queue_size={self._jobs.qsize()}", flush=True)
        return wanted

    def run_one(self, wanted: str) -> None:
        _ensure_playwright_browsers_path()
        from dh_vcta.__main__ import _cmd_prefill_dh_form

        code = _cmd_prefill_dh_form(
            True,
            self.mapping_csv,
            False,
            self.preview,
            True,
            True,
            from_sheet=True,
            spreadsheet_id=self.spreadsheet_id,
            sheet=self.sheet,
            live_read=True,
            confirm_read_only_scan=True,
            participant_id=[wanted],
            hold_browser_open=True,
            wait_for_operator=lambda: None,
        )
        if code != 0:
            print(f"prefill_ui_exit={code}", flush=True)

    def run_worker_forever(self) -> None:
        while True:
            wanted = self._jobs.get()
            print(f"worker_start={wanted}", flush=True)
            try:
                self.run_one(wanted)
            except Exception as exc:
                print(f"worker_error={type(exc).__name__}", flush=True)
            finally:
                print(f"worker_done={wanted}", flush=True)


def make_handler(app: PrefillUiApp):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))

        def _local(self) -> bool:
            host = (self.headers.get("Host") or "").split(":")[0]
            return host in {"127.0.0.1", "localhost"}

        def _send(self, code: int, body: bytes, content_type: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, payload: dict) -> None:
            self._send(code, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            if not self._local():
                self._send_json(403, {"error": "localhost only"})
                return
            path = urlparse(self.path).path
            if path in {"/", "/index.html"}:
                self._send(200, PAGE_HTML.encode("utf-8"), "text/html; charset=utf-8")
                return
            if path == "/cases":
                try:
                    ids = app.case_ids()
                except Exception as exc:
                    self._send_json(500, {"error": type(exc).__name__})
                    return
                self._send_json(
                    200,
                    {
                        "ids": ids,
                        "sheet": app.sheet,
                        "spreadsheet_id": redact_spreadsheet_id(app.spreadsheet_id),
                    },
                )
                return
            self._send_json(404, {"error": "not found"})

        def do_POST(self) -> None:
            if not self._local():
                self._send_json(403, {"error": "localhost only"})
                return
            if urlparse(self.path).path != "/prefill":
                self._send_json(404, {"error": "not found"})
                return
            length = int(self.headers.get("Content-Length") or "0")
            raw = self.rfile.read(length).decode("utf-8", errors="replace") if length else ""
            participant_id = parse_participant_id(raw)
            try:
                started = app.start_prefill(participant_id)
            except ValueError:
                self._send_json(400, {"error": "Type a column C id."})
                return
            self._send_json(
                202,
                {
                    "id": started,
                    "message": (
                        f"Queued {started}. Chromium will open or reuse the helper. "
                        "You do not need to close the previous window. "
                        "Complete CAPTCHA and Submit yourself."
                    ),
                    "submit": False,
                },
            )

    return Handler


def serve_prefill_ui(
    *,
    spreadsheet_id: str,
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
    app: PrefillUiApp | None = None,
) -> None:
    ui = app or PrefillUiApp(spreadsheet_id=spreadsheet_id)
    try:
        server = ThreadingHTTPServer((host, port), make_handler(ui))
    except OSError as exc:
        print(f"Refusing: cannot bind http://{host}:{port}/ ({exc})", flush=True)
        raise
    url = f"http://{host}:{port}/"
    print(f"prefill_ui={url}", flush=True)
    print("dh_submission=false", flush=True)
    print("Keep this process running. Open that URL if the browser did not.", flush=True)
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    threading.Thread(target=server.serve_forever, daemon=True, name="dh-prefill-http").start()
    ui.run_worker_forever()
