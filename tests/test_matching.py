import numpy as np

from silentsos.logic.matching import identify, majority, user_score


def unit(seed):
    v = np.random.default_rng(seed).normal(size=128)
    return v / np.linalg.norm(v)


def test_same_person_scores_high_and_stranger_low():
    samples = np.vstack([unit(1) + 0.02 * np.random.default_rng(i).normal(size=128) for i in range(5)])
    assert user_score(unit(1), samples) > 0.9
    assert user_score(unit(2), samples) < 0.3


def test_identify_picks_right_user():
    gallery = {7: np.vstack([unit(1)] * 3), 9: np.vstack([unit(2)] * 3)}
    assert identify(unit(2), gallery)[0] == 9


def test_identify_rejects_unknown_and_empty_gallery():
    gallery = {7: np.vstack([unit(1)] * 3)}
    assert identify(unit(5), gallery)[0] is None
    assert identify(unit(1), {})[0] is None


def test_majority():
    assert majority([3, 3, 3, None, None], 3) == 3
    assert majority([3, 3, None, None, 4], 3) is None
    assert majority([None] * 5, 3) is None
    assert majority([], 3) is None
