import pytest

from dh_vcta.source_policy import (
    DO_NOT_READ_IN_PRODUCTION,
    PRODUCTION_SOURCE_SHEET,
    UPSTREAM_FORM_RESPONSE_SHEET,
    ForbiddenSourceError,
    assert_production_source_sheet,
)


def test_production_source_is_auto_fill_tab() -> None:
    assert PRODUCTION_SOURCE_SHEET == "自動填表"
    assert assert_production_source_sheet("自動填表") == "自動填表"


def test_upstream_form_tab_is_forbidden() -> None:
    assert UPSTREAM_FORM_RESPONSE_SHEET in DO_NOT_READ_IN_PRODUCTION
    with pytest.raises(ForbiddenSourceError):
        assert_production_source_sheet("表單回覆 1")


@pytest.mark.parametrize(
    "sheet",
    [
        "「Client List」",
        "7月通知",
        "填Consent",
        "DH Success Log",
        "Control Queue Draft",
        "DH Literal Mapping",
    ],
)
def test_other_tabs_are_forbidden(sheet: str) -> None:
    with pytest.raises(ForbiddenSourceError):
        assert_production_source_sheet(sheet)
