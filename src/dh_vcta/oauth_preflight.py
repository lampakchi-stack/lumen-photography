"""Local OAuth environment preflight. Never prints secrets or spreadsheet IDs."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from dh_vcta.google_oauth import DEFAULT_CREDENTIALS_PATH

REQUIRED_PACKAGES = (
    "google.auth",
    "google_auth_oauthlib",
    "googleapiclient",
)
SPREADSHEET_ENV_NAME = "DH_VCTA_SPREADSHEET_ID"
CREDENTIALS_DIR = Path("private_credentials")
OUTPUT_DIR = Path("private_output")
IGNORE_PROBE_PATHS = (
    Path("private_credentials/credentials.json"),
    Path("private_credentials/token.json"),
    Path("private_output/consistency-review.csv"),
)
TRACKED_NAME_FRAGMENTS = (
    "credentials.json",
    "token.json",
    "private_output/",
    "private_credentials/",
    ".xlsx",
    ".xls",
)
TRACKED_ENV_NAMES = (".env", ".env.local")


@dataclass(frozen=True)
class PreflightResult:
    packages: str
    credential_file: str
    oauth_client_type: str
    spreadsheet_env: str
    git_ignore: str
    credentials_missing: bool

    @property
    def setup_code(self) -> str | None:
        if self.credentials_missing:
            return "MANUAL_GOOGLE_CLOUD_SETUP_REQUIRED"
        return None


def _pass_fail(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def packages_installed() -> bool:
    for name in REQUIRED_PACKAGES:
        try:
            __import__(name)
        except ImportError:
            return False
    return True


def classify_desktop_oauth_client(credentials_path: Path) -> str:
    if not credentials_path.is_file():
        return "Invalid"
    try:
        payload = json.loads(credentials_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return "Invalid"
    if not isinstance(payload, dict):
        return "Invalid"
    if payload.get("type") == "service_account":
        return "Invalid"
    if "web" in payload and "installed" not in payload:
        return "Invalid"
    installed = payload.get("installed")
    if not isinstance(installed, dict):
        return "Invalid"
    has_id = bool(str(installed.get("client_id") or "").strip())
    has_secret = bool(str(installed.get("client_secret") or "").strip())
    has_auth = bool(str(installed.get("auth_uri") or "").strip())
    has_token = bool(str(installed.get("token_uri") or "").strip())
    if has_id and has_secret and has_auth and has_token:
        return "Desktop"
    return "Invalid"


def _git_check_ignore(path: Path, cwd: Path) -> bool:
    completed = subprocess.run(
        ["git", "check-ignore", "-q", str(path)],
        cwd=cwd,
        check=False,
        capture_output=True,
        text=True,
    )
    return completed.returncode == 0


def _gitignore_has_required_entries(repo_root: Path) -> bool:
    gitignore = (repo_root / ".gitignore").read_text(encoding="utf-8")
    required = (
        "private_credentials/",
        "private_output/",
        "credentials.json",
        "token.json",
        ".env",
        ".env.local",
    )
    return all(entry in gitignore for entry in required)


def _no_sensitive_tracked_files(repo_root: Path) -> bool:
    completed = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=repo_root,
        check=False,
        capture_output=True,
    )
    if completed.returncode != 0:
        return False
    tracked = [
        item.decode("utf-8", errors="replace")
        for item in completed.stdout.split(b"\0")
        if item
    ]
    for path in tracked:
        name = Path(path).name
        lowered = path.replace("\\", "/").lower()
        env_file = name in TRACKED_ENV_NAMES
        env_suffix = lowered.endswith("/.env") or lowered.endswith("/.env.local")
        if env_file or env_suffix:
            return False
        if any(fragment in lowered for fragment in TRACKED_NAME_FRAGMENTS):
            return False
    return True


def run_preflight(
    *,
    repo_root: Path | None = None,
    credentials_path: Path = DEFAULT_CREDENTIALS_PATH,
    credentials_dir: Path = CREDENTIALS_DIR,
    output_dir: Path = OUTPUT_DIR,
    environ: dict[str, str] | None = None,
) -> PreflightResult:
    root = repo_root or Path.cwd()
    env = environ if environ is not None else dict(os.environ)
    cred_file = credentials_path if credentials_path.is_absolute() else root / credentials_path
    cred_dir = credentials_dir if credentials_dir.is_absolute() else root / credentials_dir
    out_dir = output_dir if output_dir.is_absolute() else root / output_dir

    packages = _pass_fail(packages_installed())
    credential_exists = cred_file.is_file()
    dirs_ok = cred_dir.is_dir() and out_dir.is_dir()
    credential_file = _pass_fail(credential_exists and dirs_ok)
    oauth_client_type = classify_desktop_oauth_client(cred_file)
    spreadsheet_env = _pass_fail(bool(str(env.get(SPREADSHEET_ENV_NAME, "")).strip()))
    ignore_ok = _gitignore_has_required_entries(root) and _no_sensitive_tracked_files(root)
    if ignore_ok:
        ignore_ok = all(_git_check_ignore(path, root) for path in IGNORE_PROBE_PATHS)
    git_ignore = _pass_fail(ignore_ok)
    return PreflightResult(
        packages=packages,
        credential_file=credential_file,
        oauth_client_type=oauth_client_type,
        spreadsheet_env=spreadsheet_env,
        git_ignore=git_ignore,
        credentials_missing=not credential_exists,
    )


def format_preflight(result: PreflightResult) -> str:
    lines = [
        f"package installation: {result.packages}",
        f"credential file exists: {result.credential_file}",
        f"OAuth client type: {result.oauth_client_type}",
        f"spreadsheet environment variable exists: {result.spreadsheet_env}",
        f"Git ignore checks: {result.git_ignore}",
    ]
    if result.setup_code:
        lines.append(result.setup_code)
    return "\n".join(lines) + "\n"
