"""Numerical examples from V3 and the corrections in section 4.2 of its review."""

import pytest
from dti_engine.weighting import objective


def rows(*cols):
    return [list(items) + [1] * (18 - len(cols)) for items in zip(*cols, strict=True)]


def test_entropy_ratios_and_degenerate_critic():
    c = [0] * 5 + [1] * 5
    d = [2] * 5 + [3] * 5
    b = [1, 1, 2, 2, 2, 2, 3, 3, 3, 3]
    r1 = [1] + [0] * 9
    r3 = [3] + [0] * 9
    e = objective(rows(r1, b, c, d, r3))
    assert e[2] / e[3] == pytest.approx(5.53107, abs=0.00001)
    assert e[4] / e[1] == pytest.approx(5.73695, abs=0.00001)
    demo = objective(rows(r1, b, c, d, r3), "original", 0.0001)
    assert demo[0] / demo[1] == pytest.approx(31.00256, abs=0.00001)
    with pytest.raises(ValueError):
        objective(rows(c, d), "critic")
    w = objective(rows(c, d, b), "critic")
    assert w[0] == pytest.approx(w[1]) and w[0] > 0
    altered = objective(rows(c, d[::-1], b), "critic")
    assert altered[0] != pytest.approx(altered[1])
