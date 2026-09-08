from pathlib import Path

from dh_vcta.oauth_preflight import classify_desktop_oauth_client, format_preflight, run_preflight

SYN_CLIENT_ID = "synthetic.apps.googleusercontent.com"
SYN_CLIENT_SECRET = "synthetic-desktop-client-secret"
SYN_SHEET_ID = "SYN1SHEETIDFORTESTS99"


def _desktop_json() -> str:
    return (
        '{"installed":{"client_id":"'
        + SYN_CLIENT_ID
        + '","client_secret":"'
        + SYN_CLIENT_SECRET
        + '","auth_uri":"https://accounts.google.com/o/oauth2/auth",'
        + '"token_uri":"https://oauth2.googleapis.com/token"}}'
    )


def test_classify_desktop_and_invalid(tmp_path: Path) -> None:
    desktop = tmp_path / "credentials.json"
    desktop.write_text(_desktop_json(), encoding="utf-8")
    assert classify_desktop_oauth_client(desktop) == "Desktop"
    web = tmp_path / "web.json"
    web.write_text('{"web":{"client_id":"synthetic-web-client"}}', encoding="utf-8")
    assert classify_desktop_oauth_client(web) == "Invalid"
    missing = tmp_path / "absent.json"
    assert classify_desktop_oauth_client(missing) == "Invalid"


def test_format_preflight_never_prints_secrets() -> None:
    from dh_vcta.oauth_preflight import PreflightResult

    text = format_preflight(
        PreflightResult(
            packages="PASS",
            credential_file="FAIL",
            oauth_client_type="Invalid",
            spreadsheet_env="FAIL",
            git_ignore="PASS",
            credentials_missing=True,
        )
    )
    assert "MANUAL_GOOGLE_CLOUD_SETUP_REQUIRED" in text
    assert SYN_CLIENT_ID not in text
    assert SYN_CLIENT_SECRET not in text
    assert SYN_SHEET_ID not in text
    assert "client_id" not in text
    assert "client_secret" not in text
    assert "refresh_token" not in text


def test_run_preflight_missing_credentials_uses_tmp(tmp_path: Path) -> None:
    repo = Path(__file__).resolve().parents[1]
    cred_dir = tmp_path / "private_credentials"
    out_dir = tmp_path / "private_output"
    cred_dir.mkdir()
    out_dir.mkdir()
    result = run_preflight(
        repo_root=repo,
        credentials_path=cred_dir / "credentials.json",
        credentials_dir=cred_dir,
        output_dir=out_dir,
        environ={},
    )
    assert result.credential_file == "FAIL"
    assert result.oauth_client_type == "Invalid"
    assert result.spreadsheet_env == "FAIL"
    assert result.credentials_missing is True
    rendered = format_preflight(result)
    assert "MANUAL_GOOGLE_CLOUD_SETUP_REQUIRED" in rendered
    assert SYN_SHEET_ID not in rendered
