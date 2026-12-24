import pytest

from borealwater.wetland import period_mean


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
