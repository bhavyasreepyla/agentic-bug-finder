from calc import mean, median


def test_mean():
    assert mean([2, 4]) == 3


def test_median_odd():
    assert median([3, 1, 2]) == 2
