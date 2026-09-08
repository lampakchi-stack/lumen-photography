from pathlib import Path

import pytest

from dh_vcta.mapping import (
    UnverifiedMappingError,
    compile_record,
    compile_sheet_prefill,
    compile_verified_subset,
    load_mapping_csv,
    unverified_rows,
)

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "docs" / "source-to-target-mapping-template.csv"


def test_mapping_csv_exists_and_loads() -> None:
    rows = load_mapping_csv(CSV_PATH)
    assert len(rows) > 50
    assert unverified_rows(rows)
    verified = [row for row in rows if row.mapping_status.upper() == "VERIFIED"]
    assert any(row.target_control_id == "Ans21t" for row in verified)
    assert any(row.source_column == "D" for row in verified)
    assert any(row.source_column == "AW" for row in verified)


def test_compile_refuses_unverified_mappings() -> None:
    rows = load_mapping_csv(CSV_PATH)
    with pytest.raises(UnverifiedMappingError, match="UNVERIFIED"):
        compile_record({"participant_code": "TEST01"}, rows)


def test_partial_verified_subset_from_sheet_columns() -> None:
    rows = load_mapping_csv(CSV_PATH)
    payload = compile_verified_subset(
        {
            "C": "SYN-PREFILL-001",
            "D": "(a) 男男性接觸者 (MSM)",
            "E": "測試中心",
            "AW": "男性",
        },
        rows,
    )
    assert payload["Ans21t"] == "SYN-PREFILL-001"
    assert payload["Ans27_1"] == "Y"
    assert payload["Ans28_1"] == "Y"
    assert payload["Ans12_1"] == "Y"
    assert "g-recaptcha" not in payload
    assert "Ans20_1" not in payload


def test_compile_sheet_prefill_maps_beyond_four_fields() -> None:
    rows = load_mapping_csv(CSV_PATH)
    payload = compile_sheet_prefill(
        {
            "C": "G02113115",
            "D": "(a) 男男性接觸者 (MSM), (c) 注射毒品人士 (PWID)",
            "E": "測試中心",
            "F": "愛滋病病毒(HIV), 丙型肝炎",
            "G": "不是",
            "I": "是",
            "J": "能",
            "X": "會，我曾進行愛滋病病毒測試",
            "Y": ">3 - ≤6個月前",
            "AA": "快速測試 (篤手指血液)",
            "AB": "≤3個月前",
            "AD": "拭子測試 (如咽喉拭子、直腸拭子、陰道拭子等測試)",
            "AW": "男性",
            "AV": "25 - 29",
            "AZ": "小學程度或以下",
            "BB": "$10,000 - $19,999",
            "BF": "14:00:00",
            "AT": "0430",
            "AU": "1234",
        },
        rows,
    )
    assert payload["Ans21t"] == "G02113115"
    assert "Ans11t" not in payload
    assert payload["Ans11_4"] == "Y"
    assert payload["Ans1_1"] == "Y"
    assert payload["Ans1_3"] == "Y"
    assert "Ans1_5t" not in payload
    assert payload["Ans2c_1"] == "Y"
    assert payload["Ans2d_1"] == "Y"
    assert payload["Ans5a_1"] == "Y"
    assert payload["Ans5b_2"] == "Y"
    assert payload["Ans5d_1"] == "Y"
    assert "Ans5d_5t" not in payload
    assert payload["Ans6a_1"] == "Y"
    assert payload["Ans6c_5"] == "Y"
    assert payload["Ans15_1"] == "Y"
    assert payload["Ans17_2"] == "Y"
    assert payload["Ans23t"] == "14:00"
    assert payload["Ans27_1"] == "Y"


def test_compile_q1_6a_7a_google_form_wording() -> None:
    rows = load_mapping_csv(CSV_PATH)
    payload = compile_sheet_prefill(
        {
            "C": "SYN-001",
            "D": "(c) 注射毒品人士 (PWID)",
            "F": "愛滋病，丙肝",
            "AB": "從未進行過測試",
            "AE": "6個月或以內",
        },
        rows,
    )
    assert payload["Ans1_1"] == "Y"
    assert payload["Ans1_3"] == "Y"
    assert payload["Ans6a_5"] == "Y"
    assert payload["Ans7a_1"] == "Y"


def test_compile_6c_syphilis_rapid_is_not_self_test() -> None:
    rows = load_mapping_csv(CSV_PATH)
    payload = compile_sheet_prefill(
        {
            "C": "SYN-001",
            "D": "(a) 男男性接觸者 (MSM)",
            "AD": "快速測試 (篤手指，梅毒測試",
        },
        rows,
    )
    assert payload.get("Ans6c_1") == "Y"
    assert "Ans6c_4" not in payload
    assert "Ans6c_2" not in payload
    assert "Ans6c_7" not in payload
    assert "Ans6c_7t" not in payload


def test_compile_sheet_prefill_keeps_c_when_phone_and_birth_present() -> None:
    rows = load_mapping_csv(CSV_PATH)
    payload = compile_sheet_prefill(
        {
            "C": "SYN-SHEET-001",
            "D": "(a) 男男性接觸者 (MSM)",
            "AT": "430",
            "AU": "1234.0",
            "AV": "28",
        },
        rows,
    )
    assert payload["Ans21t"] == "SYN-SHEET-001"
    assert "Ans11t" not in payload
    assert payload["Ans11_4"] == "Y"


def test_skip_rules_drop_9b_to_10_when_9a_never() -> None:
    rows = load_mapping_csv(CSV_PATH)
    payload = compile_sheet_prefill(
        {
            "C": "SYN-001",
            "D": "(a) 男男性接觸者 (MSM)",
            "AK": "從來沒有",
            "AL": "大麻",
            "AM": "有",
            "AN": "有",
            "AO": "有共用",
            "AS": "冰",
        },
        rows,
    )
    assert payload.get("Ans9a_1") == "Y"
    assert not any(key.startswith("Ans9b") for key in payload)
    assert not any(key.startswith("Ans9c") for key in payload)
    assert not any(key.startswith("Ans9d") for key in payload)
    assert not any(key.startswith("Ans9e") for key in payload)
    assert not any(key.startswith("Ans10") for key in payload)


def test_skip_rules_drop_6c_when_6a_never_tested() -> None:
    rows = load_mapping_csv(CSV_PATH)
    payload = compile_sheet_prefill(
        {
            "C": "SYN-001",
            "D": "(a) 男男性接觸者 (MSM)",
            "AB": "從未進行過測試",
            "AD": "快速測試 (篤手指，梅毒測試",
        },
        rows,
    )
    assert payload.get("Ans6a_5") == "Y"
    assert "Ans6c_1" not in payload


def test_skip_rules_drop_q1_when_not_pwid() -> None:
    rows = load_mapping_csv(CSV_PATH)
    payload = compile_sheet_prefill(
        {
            "C": "SYN-001",
            "D": "(a) 男男性接觸者 (MSM)",
            "F": "愛滋病病毒(HIV)",
        },
        rows,
    )
    assert payload.get("Ans27_1") == "Y"
    assert "Ans1_1" not in payload


def test_synthetic_fixture_is_not_health_payload() -> None:
    fixture = ROOT / "tests" / "fixtures" / "synthetic_row.json"
    text = fixture.read_text(encoding="utf-8")
    assert "SYNTH-001" in text
    assert "Synthetic" in text
