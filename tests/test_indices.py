import numpy as np

from borealwater.bloom import chlorophyll_a, ndci, risk_class
from borealwater.indices import normalized_difference
from borealwater.wetland import ndmi


def test_normalized_difference_basic_and_guard():
    out = normalized_difference(np.array([0.3, 0.0, np.nan]), np.array([0.1, 0.0, 0.2]))
    assert np.isclose(out[0], 0.5)
    assert np.isnan(out[1]) and np.isnan(out[2])


def test_ndmi_needs_some_signal():
    assert np.isnan(ndmi(np.array([0.01]), np.array([0.005])))[0]
    assert np.isclose(ndmi(np.array([0.4]), np.array([0.2]))[0], 1 / 3)


def test_chlorophyll_from_ndci_matches_mishra():
    assert np.isclose(chlorophyll_a(np.array([0.0]))[0], 14.039)
    x = 0.1
    assert np.isclose(
        chlorophyll_a(np.array([x]))[0], 14.039 + 86.115 * x + 194.325 * x * x
    )
    assert np.isclose(
        chlorophyll_a(np.array([1.0]))[0], chlorophyll_a(np.array([0.6]))[0]
    )


def test_ndci_and_risk_classes():
    assert np.isclose(ndci(np.array([0.06]), np.array([0.04]))[0], 0.2)
    assert [risk_class(v) for v in (5, 20, 49.9, 50, None, float("nan"))] == [
        "low",
        "moderate",
        "moderate",
        "elevated",
        None,
        None,
    ]
