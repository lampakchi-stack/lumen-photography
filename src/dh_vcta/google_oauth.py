"""Desktop OAuth for read-only Sheets. Interactive flow is never used in tests."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Sequence
from pathlib import Path

from dh_vcta.google_sheet_reader import (
    READONLY_SCOPE,
    WRITE_SCOPE,
    ForbiddenSheetsScopeError,
    assert_readonly_scopes,
)

DEFAULT_CREDENTIALS_PATH = Path("private_credentials/credentials.json")
DEFAULT_TOKEN_PATH = Path("private_credentials/token.json")
LOCAL_OAUTH_PORT = 0

_SECRET_FIELD_NAMES = frozenset(
    {
        "token",
        "access_token",
        "refresh_token",
        "id_token",
        "client_secret",
        "client_id",
        "authorization_code",
    }
)


class MissingCredentialsError(FileNotFoundError):
    """Raised when private_credentials/credentials.json is absent."""


class InteractiveOAuthDisabledError(RuntimeError):
    """Raised when a browser/OAuth local server would be required."""


class ForbiddenSheetsWriteError(RuntimeError):
    """Raised if any Sheets write method is invoked."""


def redact_spreadsheet_id(spreadsheet_id: str) -> str:
    text = spreadsheet_id.strip()
    if not text:
        return "(empty)"
    if len(text) <= 8:
        return "********"
    return f"{text[:4]}…{text[-4:]}"


def is_placeholder_spreadsheet_id(spreadsheet_id: str) -> bool:
    text = spreadsheet_id.strip().lower()
    if not text:
        return True
    needles = (
        "paste-your",
        "your-spreadsheet-id",
        "replace_with",
        "example",
        "xxxxx",
    )
    if any(needle in text for needle in needles):
        return True
    return text in {"here", "id", "spreadsheet-id"}


def resolve_spreadsheet_id(
    explicit: str = "",
    *,
    config_path: Path | None = None,
) -> str:
    """CLI flag, then env, then gitignored config.local.yaml."""
    candidates = [
        explicit,
        os.environ.get("DH_VCTA_SPREADSHEET_ID", ""),
    ]
    path = config_path if config_path is not None else Path("config.local.yaml")
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        match = re.search(r"spreadsheet_id:\s*[\"']?([A-Za-z0-9_-]+)", text)
        if match:
            candidates.append(match.group(1))
    for raw in candidates:
        sid = str(raw or "").strip()
        if sid and not is_placeholder_spreadsheet_id(sid):
            return sid
    return ""


def text_contains_secret_payload(text: str, *extra_needles: str) -> bool:
    lowered = text.lower()
    if any(needle and needle in text for needle in extra_needles if needle):
        return True
    sensitive = _SECRET_FIELD_NAMES - {"token", "client_id"}
    return any(field in lowered for field in sensitive)


def _token_scopes(credentials) -> list[str]:
    raw = getattr(credentials, "scopes", None) or getattr(credentials, "granted_scopes", None) or []
    return [str(scope).strip() for scope in raw if str(scope).strip()]


def assert_credentials_readonly(credentials) -> None:
    scopes = _token_scopes(credentials)
    if not scopes:
        return
    if WRITE_SCOPE in scopes:
        raise ForbiddenSheetsScopeError("Write-enabled Sheets scope is forbidden.")
    if list(scopes) != [READONLY_SCOPE]:
        raise ForbiddenSheetsScopeError("Only the spreadsheets.readonly scope is allowed.")


def _write_token_file(credentials, token_path: Path) -> None:
    token_path.parent.mkdir(parents=True, exist_ok=True)
    payload = credentials.to_json() if hasattr(credentials, "to_json") else json.dumps({})
    token_path.write_text(payload, encoding="utf-8")


def load_desktop_credentials(
    *,
    credentials_path: Path = DEFAULT_CREDENTIALS_PATH,
    token_path: Path = DEFAULT_TOKEN_PATH,
    scopes: Sequence[str] = (READONLY_SCOPE,),
    allow_interactive: bool = False,
    credentials_from_file: Callable | None = None,
    refresh_request_factory: Callable | None = None,
    flow_from_secrets: Callable | None = None,
) -> object:
    """Load or refresh a desktop token. Interactive OAuth only if allow_interactive."""
    assert_readonly_scopes(list(scopes))
    if not credentials_path.is_file():
        raise MissingCredentialsError(
            f"Missing desktop client file at {credentials_path.as_posix()}. "
            "Place Google Desktop OAuth client JSON there locally; do not paste it into chat."
        )

    credentials = None
    if token_path.is_file():
        if credentials_from_file is None:
            from google.oauth2.credentials import Credentials

            credentials_from_file = Credentials.from_authorized_user_file
        credentials = credentials_from_file(str(token_path), list(scopes))
        assert_credentials_readonly(credentials)
        valid = bool(getattr(credentials, "valid", False))
        expired = bool(getattr(credentials, "expired", False))
        refresh_token = getattr(credentials, "refresh_token", None)
        if not valid and expired and refresh_token:
            if refresh_request_factory is None:
                from google.auth.transport.requests import Request

                refresh_request_factory = Request
            credentials.refresh(refresh_request_factory())
            _write_token_file(credentials, token_path)
            return credentials
        if valid:
            return credentials

    if not allow_interactive:
        raise InteractiveOAuthDisabledError(
            "Interactive desktop OAuth is disabled (tests and default CLI). "
            "Pass --live-read only when an operator is ready to authorize locally."
        )

    if flow_from_secrets is None:
        from google_auth_oauthlib.flow import InstalledAppFlow

        def flow_from_secrets(secrets_path: str, requested_scopes: list[str]):
            return InstalledAppFlow.from_client_secrets_file(secrets_path, requested_scopes)

    flow = flow_from_secrets(str(credentials_path), list(scopes))
    credentials = flow.run_local_server(port=LOCAL_OAUTH_PORT)
    assert_credentials_readonly(credentials)
    _write_token_file(credentials, token_path)
    return credentials


class ReadOnlySheetsValuesClient:
    """Exposes batchGet only; write methods are hard-refused."""

    def __init__(self, inner) -> None:
        self._inner = inner

    def spreadsheets(self) -> ReadOnlySheetsValuesClient:
        return self

    def values(self) -> ReadOnlySheetsValuesClient:
        return self

    def batchGet(self, **kwargs):
        return self._inner.spreadsheets().values().batchGet(**kwargs)

    def update(self, *args, **kwargs):
        raise ForbiddenSheetsWriteError("Sheets update is not available.")

    def batchUpdate(self, *args, **kwargs):
        raise ForbiddenSheetsWriteError("Sheets batchUpdate is not available.")

    def append(self, *args, **kwargs):
        raise ForbiddenSheetsWriteError("Sheets append is not available.")

    def clear(self, *args, **kwargs):
        raise ForbiddenSheetsWriteError("Sheets clear is not available.")

    def create(self, *args, **kwargs):
        raise ForbiddenSheetsWriteError("Sheets create is not available.")

    def values_batchUpdate(self, *args, **kwargs):
        raise ForbiddenSheetsWriteError("Sheets values.batchUpdate is not available.")


def build_readonly_sheets_client(credentials, *, discovery_build: Callable | None = None):
    if discovery_build is None:
        from googleapiclient.discovery import build

        discovery_build = build
    inner = discovery_build("sheets", "v4", credentials=credentials, cache_discovery=False)
    return ReadOnlySheetsValuesClient(inner)
