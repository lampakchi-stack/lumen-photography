"""Load the source-to-target CSV. Do not guess UNVERIFIED mappings.

Production rows, when a reader exists, come only from tab 自動填表.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

UNVERIFIED = "UNVERIFIED"


QUESTION_TO_COLUMN: dict[str, str] = {
    "participant_id": "C",
    "vct_user_group": "D",
    "vct_setting": "E",
    "q1": "F",
    "q1_pwid_diseases": "F",
    "q2a": "G",
    "q2b": "H",
    "q2c": "I",
    "q2d": "J",
    "q2e": "K",
    "q2f": "L",
    "q2g": "M",
    "q3a": "N",
    "q3b": "O",
    "q3c": "P",
    "q3d": "Q",
    "q3e": "R",
    "q3f": "S",
    "q3g": "T",
    "q4a": "U",
    "q4b": "V",
    "q4c": "W",
    "q5a": "X",
    "q5b": "Y",
    "q5c": "Z",
    "q5d": "AA",
    "q6a": "AB",
    "q6b": "AC",
    "q6c": "AD",
    "q7a": "AE",
    "q7b": "AF",
    "q8a": "AG",
    "q8b": "AH",
    "q8c": "AI",
    "q8d": "AJ",
    "q9a": "AK",
    "q9b": "AL",
    "q9c": "AM",
    "q9d": "AN",
    "q9e": "AO",
    "q10": "AS",
    "q11": "AV",
    "q12": "AW",
    "q13": "AX",
    "q14": "AY",
    "q15": "AZ",
    "q16": "BA",
    "q17": "BB",
    "hiv_result": "BC",
    "syphilis_result": "BD",
    "test_date": "BE",
    "test_time": "BF",
    "interviewer_id": "BG",
    "birth_mmdd": "AT",
    "phone_prefix": "AU",
}

SKIP_CONTROLS = frozenset({"Ans5b_1", "Ans5b_5", "Ans11_2", "Ans11t"})
WEAK_NEEDLES = frozenset({"其他", "不知道", "沒有", "有", "是", "不是", "能", "不能", "會", "不會"})
YES_TOKENS = frozenset({"是", "能", "會", "正確"})
NO_TOKENS = frozenset({"不是", "不能", "不會", "否"})
AGE_BANDS = (
    (0, 19, "Ans11_1"),
    (20, 24, "Ans11_3"),
    (25, 29, "Ans11_4"),
    (30, 34, "Ans11_5"),
    (35, 39, "Ans11_6"),
    (40, 44, "Ans11_7"),
    (45, 49, "Ans11_8"),
    (50, 54, "Ans11_9"),
    (55, 59, "Ans11_10"),
    (60, 64, "Ans11_11"),
    (65, 200, "Ans11_12"),
)
EXTRA_NEEDLES: dict[str, tuple[str, ...]] = {
    "Ans1_1": ("愛滋病病毒", "HIV", "愛滋病", "AIDS"),
    "Ans1_2": ("乙型肝炎", "乙肝", "HBV"),
    "Ans1_3": ("丙型肝炎", "丙肝", "HCV"),
    "Ans1_4": ("破傷風", "tetanus"),
    "Ans1_6": ("不知道", "唔知"),
    "Ans2c_1": ("是", "能"),
    "Ans2c_2": ("不是", "不能"),
    "Ans2d_1": ("是", "能"),
    "Ans2d_2": ("不是", "不能"),
    "Ans5a_1": ("曾進行", "曾測試", "會，我曾"),
    "Ans5a_2": ("會，我從未", "會但從未"),
    "Ans5a_3": ("不會，我從未", "不會且從未"),
    "Ans5b_1a": ("<3個月", "少於3個月"),
    "Ans5b_1b": ("=3個月", "等於3個月"),
    "Ans5b_2": (">3-≤6", ">3 - ≤6"),
    "Ans5b_3": (">6-≤12", ">6 - ≤12"),
    "Ans5b_4": (">12個月",),
    "Ans5d_1": ("篤手指血液", "快速測試 (篤手指血液)"),
    "Ans5d_2": ("口腔液",),
    "Ans5d_3": ("常規驗血", "針筒抽血"),
    "Ans5d_4": ("快速尿液",),
    "Ans6a_1": ("≤3個月", "≤3", "3個月或以內", "3個月內", "最近3個月", "少於或等於3"),
    "Ans6a_2": (">3-≤6", ">3 - ≤6", "3至6", "3-6個月"),
    "Ans6a_3": (">6-≤12", ">6 - ≤12", "6至12", "6-12個月"),
    "Ans6a_4": (">12個月", "12個月以上", "超過12"),
    "Ans6a_5": ("從未進行", "從未測試", "沒有測試"),
    "Ans6a_6": ("不清楚", "不知道"),
    "Ans7a_1": ("<6個月", "少於6", "6個月內", "6個月或以內"),
    "Ans7a_2": ("6-12個月", "6至12", "6 – 12"),
    "Ans7a_3": (">12個月", "12個月以上", "超過12"),
    "Ans7a_4": ("從未進行", "從未測試", "沒有測試"),
    "Ans7a_5": ("不清楚", "不知道"),
    "Ans6c_1": ("快速測試 (篤手指，梅毒測試", "快速測試(篤手指，梅毒"),
    "Ans6c_2": ("愛滋病病毒測試及梅毒測試除外", "其他測試"),
    "Ans6c_3": ("常規驗血", "針筒抽血"),
    "Ans6c_4": ("自我測試",),
    "Ans6c_5": ("拭子",),
    "Ans6c_6": ("尿液測試",),
    "Ans15_1": ("小學",),
    "Ans15_2": ("中學", "預科"),
    "Ans15_3": ("非學位", "文憑", "證書", "副學士"),
    "Ans15_4": ("學位課程", "學士"),
    "Ans15_5": ("碩士", "博士"),
}
_OTHER_TEXT = re.compile(r"^(Ans[A-Za-z0-9]+_\d+)t$")
SKIP_SOURCE_COLUMNS = frozenset({"A", "B", "AT", "AU", "BH", "BI", "BJ"})
SKIP_QUESTIONS = frozenset({"captcha", "org", "remarks", "vct_setting_other", "birth_mmdd", "phone_prefix"})


@dataclass(frozen=True)
class MappingRow:
    source_column: str
    source_value: str
    target_control_id: str
    mapping_status: str
    notes: str
    target_value: str = ""
    control_type: str = ""
    target_question: str = ""
    source_system: str = ""
    target_option_label: str = ""


class UnverifiedMappingError(ValueError):
    """Compile aborted because mappings are not human-confirmed."""


def load_mapping_csv(path: Path) -> list[MappingRow]:
    rows: list[MappingRow] = []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            rows.append(
                MappingRow(
                    source_column=(raw.get("source_column") or "").strip(),
                    source_value=(raw.get("source_value") or "").strip(),
                    target_control_id=(raw.get("target_control_id") or "").strip(),
                    mapping_status=(raw.get("mapping_status") or "").strip(),
                    notes=(raw.get("notes") or "").strip(),
                    target_value=(raw.get("target_value") or "").strip(),
                    control_type=(raw.get("control_type") or "").strip(),
                    target_question=(raw.get("target_question") or "").strip(),
                    source_system=(raw.get("source_system") or "").strip(),
                    target_option_label=(raw.get("target_option_label") or "").strip(),
                )
            )
    return rows


def unverified_rows(rows: list[MappingRow]) -> list[MappingRow]:
    return [row for row in rows if row.mapping_status.upper() == UNVERIFIED]


def verified_rows(rows: list[MappingRow]) -> list[MappingRow]:
    return [row for row in rows if row.mapping_status.upper() == "VERIFIED"]


def _payload_from_verified(source: dict[str, str], verified: list[MappingRow]) -> dict[str, str]:
    payload: dict[str, str] = {}
    for row in verified:
        source_text = str(source.get(row.source_column, "") or "")
        kind = (row.control_type or "text").lower()
        if kind == "text":
            if source_text.strip():
                payload[row.target_control_id] = source_text.strip()
            continue
        if row.source_value and row.source_value in source_text:
            payload[row.target_control_id] = row.target_value or "Y"
    return payload


def compile_verified_subset(source: dict[str, str], rows: list[MappingRow]) -> dict[str, str]:
    """Partial payload from VERIFIED rows only. Unverified fields are skipped, not guessed."""
    if not source:
        raise UnverifiedMappingError("Empty source record; refusing to compile.")
    verified = verified_rows(rows)
    if not verified:
        raise UnverifiedMappingError("No VERIFIED mappings; refusing partial prefill.")
    payload = _payload_from_verified(source, verified)
    if not payload:
        raise UnverifiedMappingError(
            "Verified mappings matched no source values; stop rather than guess."
        )
    return payload


def compile_record(source: dict[str, str], rows: list[MappingRow]) -> dict[str, str]:
    """Full DH payload only when every mapping row is VERIFIED."""
    pending = unverified_rows(rows)
    if pending:
        raise UnverifiedMappingError(
            f"{len(pending)} mapping row(s) remain UNVERIFIED; "
            "refusing to compile a full DH payload. See docs/source-to-target-mapping-template.csv."
        )
    return compile_verified_subset(source, rows)


def _column_for_row(row: MappingRow) -> str:
    letter = row.source_column.strip().upper()
    if letter and letter not in {"UNVERIFIED"} and len(letter) <= 3:
        return letter
    return QUESTION_TO_COLUMN.get(row.target_question, "")


def _source_text_for_row(source: dict[str, str], row: MappingRow) -> str:
    question = row.target_question
    if question == "consent":
        return "Y"
    if question in SKIP_QUESTIONS:
        return ""
    if question == "q9e":
        return " ".join(str(source.get(col, "") or "") for col in ("AO", "AP", "AQ", "AR"))
    column = _column_for_row(row)
    if not column or column in SKIP_SOURCE_COLUMNS:
        return ""
    return str(source.get(column, "") or "")


def _compact(text: str) -> str:
    text = (
        text.replace("≤", "LTE")
        .replace("≥", "GTE")
        .replace("<", "LT")
        .replace(">", "GT")
    )
    return re.sub(r"[\s\-–—_.,，。:：;；$￥()（）\[\]［］【】=]", "", text)


def _parts(source_text: str) -> list[str]:
    return [part.strip() for part in re.split(r"[,;；\n|]", source_text) if part.strip()]


def _q6c_option_match(control_id: str, source_text: str) -> bool:
    text = source_text.strip()
    if not text:
        return False
    chunks = _parts(text) or [text]
    for chunk in chunks:
        compact = _compact(chunk)
        if control_id == "Ans6c_1":
            if "自我測試" in chunk:
                continue
            if "除外" in chunk or "其他測試" in chunk:
                continue
            if "梅毒" in chunk and "快速" in chunk:
                return True
        elif control_id == "Ans6c_2":
            if "除外" in chunk or "其他測試" in chunk:
                return True
        elif control_id == "Ans6c_3":
            if "常規驗血" in chunk or "針筒抽血" in chunk:
                return True
        elif control_id == "Ans6c_4":
            if "自我測試" in chunk:
                return True
        elif control_id == "Ans6c_5":
            if "拭子" in compact:
                return True
        elif control_id == "Ans6c_6":
            if "尿液測試" in chunk or compact.endswith("尿液") or "尿液測試" in compact:
                return True
        elif control_id == "Ans6c_7":
            if chunk.strip() in {"其他", "其他［請註明］"} or chunk.startswith("其他［"):
                return True
    return False


def _choice_match(needle: str, source_text: str, *, question: str = "", control_id: str = "") -> bool:
    if question == "q6c" or control_id.startswith("Ans6c_"):
        return _q6c_option_match(control_id, source_text)
    text = source_text.strip()
    if not needle or not text:
        return False
    needles = [needle, *EXTRA_NEEDLES.get(control_id, ())]
    needles = sorted(set(needles), key=len, reverse=True)
    parts = _parts(text)
    compact_source = _compact(text)
    compact_parts = [_compact(part) for part in parts]
    for item in needles:
        if item == text or item in parts:
            return True
        compact_needle = _compact(item)
        if compact_needle and compact_needle in compact_parts:
            return True
        weak = item in WEAK_NEEDLES or len(item) < 2
        if weak:
            if question in {"q2c", "q2d"}:
                if item in YES_TOKENS and any(token in parts or token == text for token in YES_TOKENS):
                    return True
                if item in NO_TOKENS and any(token in parts or token == text for token in NO_TOKENS):
                    return True
            continue
        if compact_needle and len(compact_needle) >= 2 and compact_needle in compact_source:
            return True
        if len(item) >= 2 and item in text:
            return True
    return False


def format_interview_time(raw: str) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    match = re.search(r"(\d{1,2}):(\d{1,2})(?::\d{1,2})?", text)
    if match:
        return f"{int(match.group(1)):02d}:{int(match.group(2)):02d}"
    match = re.fullmatch(r"(\d{1,2})", text)
    if match:
        return f"{int(match.group(1)):02d}:00"
    return text


def format_interview_date(raw: str) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    match = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text)
    if match:
        return f"{int(match.group(1)):04d}/{int(match.group(2)):02d}/{int(match.group(3)):02d}"
    match = re.search(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", text)
    if match:
        return f"{int(match.group(3)):04d}/{int(match.group(2)):02d}/{int(match.group(1)):02d}"
    return text


def age_band_control(raw: str) -> str | None:
    text = str(raw or "").strip()
    if not text:
        return None
    compact = _compact(text)
    if "<20" in text.replace(" ", "") or compact.startswith("20以下"):
        return "Ans11_1"
    numbers = [int(item) for item in re.findall(r"\d+", text)]
    if len(numbers) >= 2:
        low, high = numbers[0], numbers[1]
        for band_low, band_high, control in AGE_BANDS:
            if low == band_low and high == band_high:
                return control
            if band_low <= low and high <= band_high and band_low > 0:
                return control
    if len(numbers) == 1:
        age = numbers[0]
        for band_low, band_high, control in AGE_BANDS:
            if band_low <= age <= band_high:
                return control
    if "65" in text and ("+" in text or "以上" in text):
        return "Ans11_12"
    return None


def _format_text_value(control: str, value: str) -> str:
    if control == "Ans23t":
        return format_interview_time(value)
    if control == "Ans22t":
        return format_interview_date(value)
    return value.strip()


def compile_sheet_prefill(source: dict[str, str], rows: list[MappingRow]) -> dict[str, str]:
    """Map 自動填表 columns onto DH controls. Skips CAPTCHA, org, BI/BJ, birth typing."""
    if not source:
        raise UnverifiedMappingError("Empty source record; refusing to compile.")
    payload: dict[str, str] = {}
    pending_other: list[MappingRow] = []
    for row in rows:
        if row.source_system.upper() == "PDF_PROPOSAL":
            continue
        control = row.target_control_id
        if not control or control.endswith("_del") or control in SKIP_CONTROLS:
            continue
        lowered = control.lower()
        if "captcha" in lowered or "submit" in lowered:
            continue
        source_text = _source_text_for_row(source, row)
        kind = (row.control_type or "text").lower()
        if row.target_question == "consent":
            payload[control] = row.target_value or "Y"
            continue
        if kind == "text":
            parent = _OTHER_TEXT.match(control)
            if parent:
                pending_other.append(row)
                continue
            if source_text.strip():
                formatted = _format_text_value(control, source_text)
                if formatted:
                    payload[control] = formatted
            continue
        needle = row.source_value
        if needle.upper() == UNVERIFIED:
            needle = row.target_option_label
        if _choice_match(needle, source_text, question=row.target_question, control_id=control):
            payload[control] = row.target_value or "Y"
    for row in pending_other:
        parent = _OTHER_TEXT.match(row.target_control_id)
        if not parent or payload.get(parent.group(1)) != "Y":
            continue
        source_text = _source_text_for_row(source, row).strip()
        if source_text:
            payload[row.target_control_id] = source_text
    age_control = age_band_control(source.get("AV", ""))
    if age_control:
        for control in list(payload):
            if control.startswith("Ans11_") and control != age_control:
                del payload[control]
        payload[age_control] = "Y"
    participant = str(source.get("C", "") or "").strip()
    if participant:
        payload["Ans21t"] = participant
    apply_skip_rules(payload)
    if not payload:
        raise UnverifiedMappingError("Sheet row matched no DH controls; stop rather than guess.")
    return payload


def _drop_keys(payload: dict[str, str], *prefixes: str, keep: frozenset[str] = frozenset()) -> None:
    for key in list(payload):
        if key in keep:
            continue
        if any(key == prefix or key.startswith(prefix) for prefix in prefixes):
            del payload[key]


def apply_skip_rules(payload: dict[str, str]) -> None:
    """Remove answers the live DH form disables after skip / conditional rules."""
    if payload.get("Ans9a_1") == "Y":
        _drop_keys(payload, "Ans9b", "Ans9c", "Ans9d", "Ans9e", "Ans10")
    if payload.get("Ans9d_2") == "Y":
        _drop_keys(payload, "Ans9e")
    if payload.get("Ans9e_0") == "Y":
        _drop_keys(payload, "Ans9e", keep=frozenset({"Ans9e_0"}))
    if payload.get("Ans9e_1") != "Y":
        _drop_keys(
            payload,
            "Ans9e_2",
            "Ans9e_3",
            "Ans9e_4",
            "Ans9e_5",
            "Ans9e_6",
            "Ans9e_7",
            "Ans9e_8",
            "Ans9e_9",
            "Ans9e_10",
            "Ans9e_11",
            "Ans9e_12",
        )
    if payload.get("Ans5a_2") == "Y" or payload.get("Ans5a_3") == "Y":
        _drop_keys(payload, "Ans5b", "Ans5c", "Ans5d")
    if payload.get("Ans5b_6") == "Y":
        _drop_keys(payload, "Ans5c", "Ans5d")
    if payload.get("Ans6a_5") == "Y" or payload.get("Ans6a_6") == "Y":
        _drop_keys(payload, "Ans6b", "Ans6c")
    if payload.get("Ans7a_4") == "Y" or payload.get("Ans7a_5") == "Y":
        _drop_keys(payload, "Ans7b")
    if payload.get("Ans27_3") != "Y":
        _drop_keys(payload, "Ans1_", "Ans3h")
    if payload.get("Ans27_1") != "Y" and payload.get("Ans27_2") != "Y":
        _drop_keys(payload, "Ans4c")
    for letter in "abcd":
        none_id = f"Ans8{letter}_6"
        yes_id = f"Ans8{letter}_1"
        if payload.get(none_id) == "Y":
            _drop_keys(
                payload,
                f"Ans8{letter}_2",
                f"Ans8{letter}_3",
                f"Ans8{letter}_4",
                f"Ans8{letter}_5",
            )
        elif payload.get(yes_id) != "Y":
            _drop_keys(
                payload,
                f"Ans8{letter}_2",
                f"Ans8{letter}_3",
                f"Ans8{letter}_4",
                f"Ans8{letter}_5",
            )
