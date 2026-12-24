import pytest

from borealwater.wetland import baci_effect, classify_effect, period_mean


def test_period_mean_with_years_and_dates():
    series = [
        {"year": 2017, "v": 0.1},
        {"year": "2018-07", "v": 0.3},
        {"year": 2022, "v": 0.5},
        {"year": 2023, "v": None},
    ]
    assert period_mean(series, "v", (2017, 2018)) == pytest.approx(0.2)
    assert period_mean(series, "v", (2022, 2025)) == pytest.approx(0.5)
    assert period_mean(series, "v", (2030, 2031)) is None


def test_baci_effect_cancels_shared_weather():
    r = baci_effect(
        site_before=0.20, site_after=0.28, reference_before=0.22, reference_after=0.26
    )
    assert r.site_change == pytest.approx(0.08)
    assert r.reference_change == pytest.approx(0.04)
    assert r.effect == pytest.approx(0.04)
    assert classify_effect(r.effect) == "clear"
    assert [classify_effect(v) for v in (0.02, 0.0, None)] == ["weak", "none", None]


def test_baci_uncertainty_interval_and_permutation():
    from borealwater.wetland import baci_uncertainty, yearly_differences

    series = [
        {"year": y, "s": s, "r": r}
        for y, s, r in [
            (2017, 0.20, 0.10),
            (2018, 0.10, 0.05),
            (2022, 0.30, 0.10),
            (2023, 0.28, 0.10),
        ]
    ]
    b = yearly_differences(series, "s", "r", (2017, 2018))
    a = yearly_differences(series, "s", "r", (2022, 2025))
    assert b == pytest.approx([0.10, 0.05]) and a == pytest.approx([0.20, 0.18])
    u = baci_uncertainty(b, a, n_boot=2000)
    assert u.effect == pytest.approx(0.115)
    assert u.low <= u.effect <= u.high
    assert u.n_permutations == 6 and u.p_value == pytest.approx(1 / 6)
    with pytest.raises(ValueError):
        baci_uncertainty([], a)
