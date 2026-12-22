import numpy as np
import pytest

from casefile.model.stats import Isotonic, average_precision, brier


def test_average_precision_hand_worked():
    label = np.array([1, 0, 1, 0])
    score = np.array([0.9, 0.8, 0.7, 0.1])
    assert average_precision(label, score) == pytest.approx(0.5 * 1 + 0.5 * 2 / 3)


def test_average_precision_treats_ties_as_one_step():
    assert average_precision(np.array([1, 0]), np.array([0.5, 0.5])) == pytest.approx(0.5)


def test_isotonic_pools_violators_and_clips():
    model = Isotonic().fit(np.array([1.0, 2.0, 3.0, 4.0]), np.array([0, 1, 0, 1]))
    assert model.predict(np.array([0.0, 1.0, 2.0, 3.0, 4.0, 9.0])).tolist() == [
        0.0,
        0.0,
        0.5,
        0.5,
        1.0,
        1.0,
    ]


def test_brier():
    assert brier(np.array([1, 0]), np.array([0.8, 0.4])) == pytest.approx(0.1)
