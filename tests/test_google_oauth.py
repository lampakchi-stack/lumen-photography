from pathlib import Path
from types import SimpleNamespace

import pytest

from dh_vcta.google_oauth import (
    DEFAULT_CREDENTIALS_PATH,
    DEFAULT_TOKEN_PATH,
    LOCAL_OAUTH_PORT,
    ForbiddenSheetsWriteError,
    InteractiveOAuthDisabledError,
    MissingCredentialsError,
    ReadOnlySheetsValuesClient,
    load_desktop_credentials,
    redact_spreadsheet_id,
    text_contains_secret_payload,
    is_placeholder_spreadsheet_id,
)
from dh_vcta.google_sheet_reader import READONLY_SCOPE, WRITE_SCOPE, ForbiddenSheetsScopeError

SYN_SHEET_ID = "SYN1SHEETIDFORTESTS99"


class FakeCreds:
    def __init__(
        self,
        *,
        valid: bool = True,
        expired: bool = False,
        refresh_token: str | None = "synthetic-refresh-token-value",
        scopes: list[str] | None = None,
    ) -> None:
        self.valid = valid
        self.expired = expired
        self.refresh_token = refresh_token
        self.scopes = scopes if scopes is not None else [READONLY_SCOPE]
        self.refresh_calls = 0

    def refresh(self, request) -> None:
        del request
        self.refresh_calls += 1
        self.valid = True
        self.expired = False

    def to_json(self) -> str:
        return (
            '{"token":"synthetic-access-token-value",'
            '"refresh_token":"synthetic-refresh-token-value",'
            '"client_secret":"synthetic-client-secret-value"}'
        )


class ForbiddenFlow:
    def run_local_server(self, **kwargs):
        raise AssertionError(f"OAuth must not start in tests: {kwargs}")


def test_credential_paths_are_local() -> None:
    assert DEFAULT_CREDENTIALS_PATH.as_posix() == "private_credentials/credentials.json"
    assert DEFAULT_TOKEN_PATH.as_posix() == "private_credentials/token.json"
    assert LOCAL_OAUTH_PORT == 0


def test_missing_credentials(tmp_path: Path) -> None:
    missing = tmp_path / "credentials.json"
    with pytest.raises(MissingCredentialsError):
        load_desktop_credentials(credentials_path=missing, token_path=tmp_path / "token.json")


def test_write_scope_on_token_rejected(tmp_path: Path) -> None:
    secrets = tmp_path / "credentials.json"
    secrets.write_text("{}", encoding="utf-8")
    token = tmp_path / "token.json"
    token.write_text("{}", encoding="utf-8")

    def from_file(path, scopes):
        del path, scopes
        return FakeCreds(scopes=[WRITE_SCOPE])

    with pytest.raises(ForbiddenSheetsScopeError):
        load_desktop_credentials(
            credentials_path=secrets,
            token_path=token,
            credentials_from_file=from_file,
            flow_from_secrets=lambda *_: ForbiddenFlow(),
        )


def test_token_refresh_does_not_start_oauth(tmp_path: Path) -> None:
    secrets = tmp_path / "credentials.json"
    secrets.write_text("{}", encoding="utf-8")
    token = tmp_path / "token.json"
    token.write_text("{}", encoding="utf-8")
    creds = FakeCreds(valid=False, expired=True)

    def from_file(path, scopes):
        del path, scopes
        return creds

    loaded = load_desktop_credentials(
        credentials_path=secrets,
        token_path=token,
        credentials_from_file=from_file,
        refresh_request_factory=lambda: object(),
        flow_from_secrets=lambda *_: ForbiddenFlow(),
        allow_interactive=False,
    )
    assert loaded is creds
    assert creds.refresh_calls == 1
    saved = token.read_text(encoding="utf-8")
    assert "synthetic-refresh-token-value" in saved


def test_interactive_mock_uses_port_zero(tmp_path: Path) -> None:
    secrets = tmp_path / "credentials.json"
    secrets.write_text("{}", encoding="utf-8")
    token = tmp_path / "token.json"
    flow = SimpleNamespace(kwargs=None)

    def run_local_server(**kwargs):
        flow.kwargs = kwargs
        return FakeCreds()

    flow.run_local_server = run_local_server

    loaded = load_desktop_credentials(
        credentials_path=secrets,
        token_path=token,
        allow_interactive=True,
        flow_from_secrets=lambda *_: flow,
    )
    assert loaded.scopes == [READONLY_SCOPE]
    assert flow.kwargs == {"port": 0}


def test_interactive_oauth_disabled_without_flag(tmp_path: Path) -> None:
    secrets = tmp_path / "credentials.json"
    secrets.write_text("{}", encoding="utf-8")
    with pytest.raises(InteractiveOAuthDisabledError):
        load_desktop_credentials(
            credentials_path=secrets,
            token_path=tmp_path / "missing-token.json",
            flow_from_secrets=lambda *_: ForbiddenFlow(),
        )


def test_redact_spreadsheet_id_and_secrets() -> None:
    redacted = redact_spreadsheet_id(SYN_SHEET_ID)
    assert SYN_SHEET_ID not in redacted
    assert redacted.startswith("SYN1")
    assert text_contains_secret_payload(
        '{"refresh_token":"synthetic-refresh-token-value"}',
        "synthetic-refresh-token-value",
    )
    assert is_placeholder_spreadsheet_id("paste-your-spreadsheet-id-here")
    assert not is_placeholder_spreadsheet_id(SYN_SHEET_ID)


def test_resolve_spreadsheet_id_from_local_config(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("DH_VCTA_SPREADSHEET_ID", raising=False)
    config = tmp_path / "config.local.yaml"
    config.write_text(
        'google_sheets:\n  spreadsheet_id: "10PZ_7muOFYZQKnZ6pz3XzyDEpvWjNonesRuyvSzosuQ"\n',
        encoding="utf-8",
    )
    from dh_vcta.google_oauth import resolve_spreadsheet_id

    assert resolve_spreadsheet_id(config_path=config) == (
        "10PZ_7muOFYZQKnZ6pz3XzyDEpvWjNonesRuyvSzosuQ"
    )


def test_readonly_client_refuses_writes() -> None:
    client = ReadOnlySheetsValuesClient(SimpleNamespace())
    with pytest.raises(ForbiddenSheetsWriteError):
        client.update()
    with pytest.raises(ForbiddenSheetsWriteError):
        client.batchUpdate()
    with pytest.raises(ForbiddenSheetsWriteError):
        client.append()
    with pytest.raises(ForbiddenSheetsWriteError):
        client.clear()
    with pytest.raises(ForbiddenSheetsWriteError):
        client.create()
