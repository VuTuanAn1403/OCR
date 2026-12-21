"""Only the verified initial 001 layout permits two absent nulls."""

from report_app.reconciliation.exports import _LEGACY_BUILDS, _legacy_layout, _summary_matches


def test_legacy_summary_scope():
    code = next(iter(_LEGACY_BUILDS))
    payload = {"code_hash": code}
    old = {"id": "a", "count": 0}
    expected = dict(old, company_name=None, industry_source=None)
    assert _legacy_layout([old], 0, code)
    assert _summary_matches(old, expected, payload, True, code)
    assert not _summary_matches(old, expected, payload, False, code)
    assert not _legacy_layout([old], 1, code)
    assert not _legacy_layout([old], 0, "other")
    assert not _summary_matches(old, expected, payload, True, "other")
    for key in ("company_name", "industry_source", "provenance"):
        assert not _legacy_layout([old, dict(old, **{key: None})], 0, code)
    for key in ("company_name", "industry_source", "count"):
        assert not _summary_matches(old, dict(expected, **{key: "changed"}), payload, True, code)
    assert old == {"id": "a", "count": 0}
