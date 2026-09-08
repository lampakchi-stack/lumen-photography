from __future__ import annotations

import json
from io import BytesIO

from dh_vcta.prefill_ui import PAGE_HTML, PrefillUiApp, make_handler, parse_participant_id


def test_parse_participant_id_from_json() -> None:
    assert parse_participant_id('{"id":"G02113115"}') == "G02113115"


def test_parse_participant_id_rejects_blank() -> None:
    assert parse_participant_id("{}") == ""
    assert parse_participant_id("") == ""


def test_page_is_local_launcher_not_health_dump() -> None:
    assert "Fill form" in PAGE_HTML
    assert "CAPTCHA" in PAGE_HTML
    assert "Submit yourself" in PAGE_HTML
    assert "HIV" not in PAGE_HTML


def test_post_starts_prefill_without_sheet_payload() -> None:
    started: list[str] = []
    app = PrefillUiApp(
        spreadsheet_id="10PZ_7muOFYZQKnZ6pz3XzyDEpvWjNonesRuyvSzosuQ",
        list_ids=lambda: ["G02113115"],
        run_prefill=started.append,
    )
    handler_cls = make_handler(app)
    handler = handler_cls.__new__(handler_cls)
    handler.headers = {"Host": "127.0.0.1:8765", "Content-Length": "22"}
    handler.path = "/prefill"
    handler.rfile = BytesIO(b'{"id":"G02113115"}')
    handler.wfile = BytesIO()
    captured: list[int] = []

    def send_response(code: int) -> None:
        captured.append(code)

    handler.send_response = send_response  # type: ignore[method-assign]
    handler.send_header = lambda *args: None  # type: ignore[method-assign]
    handler.end_headers = lambda: None  # type: ignore[method-assign]
    handler.do_POST()
    assert captured == [202]
    body = json.loads(handler.wfile.getvalue().decode())
    assert body["id"] == "G02113115"
    assert body["submit"] is False
    assert started == ["G02113115"]
    app.start_prefill("G02113114")
    assert started == ["G02113115", "G02113114"]


def test_missing_id_is_400() -> None:
    app = PrefillUiApp(
        spreadsheet_id="10PZ_7muOFYZQKnZ6pz3XzyDEpvWjNonesRuyvSzosuQ",
        list_ids=lambda: [],
        run_prefill=lambda _id: None,
    )
    handler_cls = make_handler(app)
    handler = handler_cls.__new__(handler_cls)
    handler.headers = {"Host": "127.0.0.1:8765", "Content-Length": "2"}
    handler.path = "/prefill"
    handler.rfile = BytesIO(b"{}")
    handler.wfile = BytesIO()
    captured: list[int] = []
    handler.send_response = lambda code: captured.append(code)  # type: ignore[method-assign]
    handler.send_header = lambda *args: None  # type: ignore[method-assign]
    handler.end_headers = lambda: None  # type: ignore[method-assign]
    handler.do_POST()
    assert captured == [400]
