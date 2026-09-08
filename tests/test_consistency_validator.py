from dh_vcta.consistency_validator import (
    CANONICAL_MSM,
    FORM_CONFIRMED_FEMALE,
    GENDER_HEADER,
    VCT_USER_HEADER,
    check_msm_gender_consistency,
    has_canonical_msm,
    parse_vct_options,
)

TG = "(b) 跨性別人士 (TG)"
HIGHER_RISK = "(f) 曾有較高暴露風險的人士，例如性工作者的顧客、擁有多位性伴侶的人士"
MALE = "男性"


def _ids(findings) -> list[str]:
    return [finding.reason_code for finding in findings]


def test_msm_plus_male_no_consistency_flag() -> None:
    findings = check_msm_gender_consistency(
        record_id="PID-M",
        vct_user_groups=CANONICAL_MSM,
        gender=MALE,
    )
    assert "MSM_GENDER_CONSISTENCY" not in _ids(findings)


def test_msm_plus_female_review_required() -> None:
    findings = check_msm_gender_consistency(
        record_id="PID-F",
        vct_user_groups=CANONICAL_MSM,
        gender=FORM_CONFIRMED_FEMALE,
    )
    assert len(findings) == 1
    finding = findings[0]
    assert finding.record_id == "PID-F"
    assert finding.status == "REVIEW_REQUIRED"
    assert finding.reason_code == "MSM_GENDER_CONSISTENCY"
    assert finding.fields == (VCT_USER_HEADER, GENDER_HEADER)
    assert finding.record_id == "PID-F"


def test_msm_with_other_group_and_female_review_required() -> None:
    combined = f"{CANONICAL_MSM}, {HIGHER_RISK}"
    findings = check_msm_gender_consistency(
        record_id="PID-MULTI",
        vct_user_groups=combined,
        gender=FORM_CONFIRMED_FEMALE,
    )
    assert _ids(findings) == ["MSM_GENDER_CONSISTENCY"]
    assert has_canonical_msm(combined)


def test_female_without_msm_no_flag() -> None:
    findings = check_msm_gender_consistency(
        record_id="PID-FEM",
        vct_user_groups=HIGHER_RISK,
        gender=FORM_CONFIRMED_FEMALE,
    )
    assert _ids(findings) == []


def test_tg_plus_female_without_msm_no_flag() -> None:
    findings = check_msm_gender_consistency(
        record_id="PID-TG",
        vct_user_groups=TG,
        gender=FORM_CONFIRMED_FEMALE,
    )
    assert "MSM_GENDER_CONSISTENCY" not in _ids(findings)


def test_blank_service_user_does_not_trigger() -> None:
    findings = check_msm_gender_consistency(
        record_id="PID-BLANK-D",
        vct_user_groups="  ",
        gender=FORM_CONFIRMED_FEMALE,
    )
    assert _ids(findings) == []


def test_blank_gender_does_not_trigger_this_rule() -> None:
    findings = check_msm_gender_consistency(
        record_id="PID-BLANK-G",
        vct_user_groups=CANONICAL_MSM,
        gender="",
    )
    assert _ids(findings) == []


def test_unrecognized_gender_review() -> None:
    findings = check_msm_gender_consistency(
        record_id="PID-UNK",
        vct_user_groups=CANONICAL_MSM,
        gender="不明選項",
    )
    assert _ids(findings) == ["UNKNOWN_GENDER_VALUE_REVIEW_REQUIRED"]
    assert findings[0].fields == (GENDER_HEADER,)
    assert "MSM_GENDER_CONSISTENCY" not in _ids(findings)


def test_loose_msm_substring_does_not_match() -> None:
    assert has_canonical_msm("random MSM text") is False
    assert has_canonical_msm("男") is False
    findings = check_msm_gender_consistency(
        record_id="PID-SUB",
        vct_user_groups="MSM",
        gender=FORM_CONFIRMED_FEMALE,
    )
    assert "MSM_GENDER_CONSISTENCY" not in _ids(findings)


def test_msm_without_prefix_normalizes() -> None:
    assert parse_vct_options("男男性接觸者 (MSM)") == (CANONICAL_MSM,)
    findings = check_msm_gender_consistency(
        record_id="PID-NOPFX",
        vct_user_groups="男男性接觸者 (MSM)",
        gender=FORM_CONFIRMED_FEMALE,
    )
    assert _ids(findings) == ["MSM_GENDER_CONSISTENCY"]


def test_option_f_commas_do_not_break_msm_parse() -> None:
    raw = f"{CANONICAL_MSM}, {HIGHER_RISK}"
    options = parse_vct_options(raw)
    assert CANONICAL_MSM in options
    assert len(options) == 2
    assert options[1].startswith("(f)")
