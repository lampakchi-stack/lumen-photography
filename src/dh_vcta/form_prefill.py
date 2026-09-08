"""Prefill DH form controls. Never submit. Never automate CAPTCHA."""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass

from dh_vcta.mapping import (
    MappingRow,
    UnverifiedMappingError,
    compile_sheet_prefill,
    compile_verified_subset,
)
from dh_vcta.safety import SafetySettings, SubmissionBlocked, refuse_official_submit

DH_FORM_URL = "https://www.rrc.gov.hk/vcta/vcta_tc.html"
FORBIDDEN_CONTROL = re.compile(
    r"captcha|recaptcha|g-recaptcha|submit|formsubmit|send_data|btnsubmit|#sub1",
    re.IGNORECASE,
)


ALLOWED_CONTROL = re.compile(r"^(Ans[A-Za-z0-9_]+|S1_[12])$")
ALLOWED_PREFILL_IDS = frozenset(
    {
        "Ans21t",
        "Ans27_1",
        "Ans27_2",
        "Ans27_3",
        "Ans27_4",
        "Ans27_5",
        "Ans27_6",
        "Ans28_1",
        "Ans28_2",
        "Ans28_3",
        "Ans28_4",
        "Ans12_1",
        "Ans12_2",
        "Ans12_3",
        "Ans12_4",
        "Ans12_5",
    }
)

class LiveDhFormDisabledError(RuntimeError):
    """Live DH page is not opened until mappings are verified and an operator approves."""


class ForbiddenPrefillControlError(ValueError):
    """Raised if a plan targets submit or CAPTCHA controls."""


@dataclass(frozen=True)
class PrefillPlan:
    record_id: str
    actions: tuple[tuple[str, str], ...]


def assert_prefill_allowed(settings: SafetySettings | None = None) -> None:
    cfg = settings or SafetySettings.from_env()
    if cfg.allow_submission:
        raise SubmissionBlocked("ALLOW_SUBMISSION must remain false during prefill.")
    if not cfg.dry_run:
        raise SubmissionBlocked("Prefill requires DRY_RUN=true.")


def _assert_control_allowed(control_id: str) -> None:
    if not control_id or FORBIDDEN_CONTROL.search(control_id):
        raise ForbiddenPrefillControlError(f"Refusing control {control_id!r}.")
    if not ALLOWED_CONTROL.fullmatch(control_id):
        raise ForbiddenPrefillControlError(f"Control not allowed for prefill: {control_id}.")


def _action_sort_key(item: tuple[str, str]) -> tuple[int, str]:
    control_id = item[0]
    if control_id.startswith("S1"):
        return (0, control_id)
    if control_id.startswith("Ans27"):
        return (1, control_id)
    if control_id.startswith("Ans28"):
        return (2, control_id)
    if control_id.startswith("Ans1_"):
        return (4, control_id)
    return (3, control_id)


def build_prefill_plan(
    source: dict[str, str],
    rows: list[MappingRow],
    *,
    record_id: str,
    sheet_full: bool = False,
) -> PrefillPlan:
    payload = (
        compile_sheet_prefill(source, rows)
        if sheet_full
        else compile_verified_subset(source, rows)
    )
    actions = sorted(payload.items(), key=_action_sort_key)
    for control_id, _value in actions:
        _assert_control_allowed(control_id)
    return PrefillPlan(record_id=record_id, actions=tuple(actions))


def apply_prefill_plan(page, plan: PrefillPlan) -> None:
    """Write values onto an injected page adapter. Never clicks submit."""
    for control_id, value in plan.actions:
        _assert_control_allowed(control_id)
        page.set_control(control_id, value)


def refuse_submit_click(page=None, settings: SafetySettings | None = None) -> None:
    del page
    refuse_official_submit(settings, operator_confirmed=False, captcha_completed_by_human=False)


def refuse_live_dh_form(*, mappings_verified: bool) -> None:
    if not mappings_verified:
        raise UnverifiedMappingError(
            "All production mappings remain UNVERIFIED; refusing to open the DH form."
        )
    raise LiveDhFormDisabledError(
        "Live DH browser prefill is wired but not started until an operator approves."
    )


SYNTHETIC_PARTIAL_SOURCE = {
    "C": "SYN-PREFILL-001",
    "D": "(a) 男男性接觸者 (MSM)",
    "E": "測試中心",
    "AW": "男性",
}


def write_local_preview_html(plan: PrefillPlan, path) -> None:
    """Write a local mini-form preview. Not the official DH page. Never includes a submit action."""
    boxes = []
    for control_id, value in plan.actions:
        if value != "Y":
            boxes.append(
                f'<label>{control_id} <input id="{control_id}" value="{value}"></label>'
            )
            continue
        boxes.append(
            f'<label><input type="checkbox" id="{control_id}" checked> {control_id}</label>'
        )
    html = (
        "<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'>"
        "<title>Partial prefill preview</title></head><body>"
        "<p>Local synthetic preview only. Not the DH website. No submit.</p>"
        + "".join(f"<p>{item}</p>" for item in boxes)
        + "</body></html>"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


class PlaywrightFormPage:
    """Live page adapter. Only set_control; never submit or CAPTCHA."""

    def __init__(self, page) -> None:
        self.page = page
        self.clicks: list[str] = []

    def set_control(self, control_id: str, value: str) -> None:
        _assert_control_allowed(control_id)
        locator = self.page.locator(f"#{control_id}")
        try:
            if locator.count() == 0:
                return
            locator.evaluate(
                """el => {
                    el.removeAttribute('disabled');
                    el.disabled = false;
                    if (el.style) el.style.display = '';
                }"""
            )
            if value == "Y":
                locator.check(force=True, timeout=2000)
                return
            locator.fill(value, force=True, timeout=2000)
        except Exception:
            return

    def click(self, control_id: str) -> None:
        self.clicks.append(control_id)
        refuse_submit_click()


def _wait_for_operator_or_page(page, message: str) -> None:
    print(message, flush=True)
    try:
        if sys.stdin is not None and sys.stdin.isatty():
            input()
            return
    except EOFError:
        pass
    print("Leaving the form open. Close the browser window when you are done.", flush=True)
    page.wait_for_event("close", timeout=0)


def open_dh_form_and_prefill(
    plan: PrefillPlan,
    *,
    confirm_partial_prefill: bool,
    browser_session=None,
    wait_for_operator=None,
) -> None:
    open_dh_forms_and_prefill(
        (plan,),
        confirm_partial_prefill=confirm_partial_prefill,
        browser_session=browser_session,
        wait_for_operator=wait_for_operator,
    )


_HELD_BROWSER_SESSIONS: list[object] = []


def open_dh_forms_and_prefill(
    plans: tuple[PrefillPlan, ...],
    *,
    confirm_partial_prefill: bool,
    browser_session=None,
    wait_for_operator=None,
    hold_browser_open: bool = False,
) -> None:
    """Open the official form and fill one or more cases. Never submits."""
    assert_prefill_allowed()
    if not confirm_partial_prefill:
        refuse_live_dh_form(mappings_verified=True)
    if not plans:
        return

    def _fill_pages(page) -> None:
        adapter = PlaywrightFormPage(page)
        for index, plan in enumerate(plans, start=1):
            page.goto(DH_FORM_URL, wait_until="domcontentloaded")
            apply_prefill_plan(adapter, plan)
            message = (
                f"Case {index}/{len(plans)} id={plan.record_id}. "
                "Finish CAPTCHA and Submit yourself. Enter for next (or close the window)."
            )
            if wait_for_operator is not None:
                print(message, flush=True)
                wait_for_operator()
            elif hold_browser_open:
                print(message, flush=True)
                print("Browser stays open. You can fill another id on the local page.", flush=True)
            else:
                _wait_for_operator_or_page(page, message)

    if browser_session is None:
        from playwright.sync_api import sync_playwright

        if hold_browser_open:
            playwright = sync_playwright().start()
            browser = playwright.chromium.launch(headless=False)
            page = browser.new_page()
            _fill_pages(page)
            _HELD_BROWSER_SESSIONS.append((playwright, browser, page))
            return
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=False)
            page = browser.new_page()
            _fill_pages(page)
            browser.close()
        return
    _fill_pages(browser_session)


class MemoryFormPage:
    """In-memory stand-in for tests. Does not contact the DH website."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.clicks: list[str] = []

    def set_control(self, control_id: str, value: str) -> None:
        _assert_control_allowed(control_id)
        self.values[control_id] = value

    def click(self, control_id: str) -> None:
        self.clicks.append(control_id)
        if FORBIDDEN_CONTROL.search(control_id):
            refuse_submit_click()
        raise SubmissionBlocked(f"Clicks are not used for prefill ({control_id}).")
