"""Held-out grading test — the agent never sees this file. It only runs after
the agent finishes, to check the bug is actually fixed."""

from calc import median


def test_median_even():
    assert median([1, 2, 3, 4]) == 2.5


def test_median_even_unsorted():
    assert median([4, 1, 3, 2]) == 2.5


def test_median_odd_still_works():
    assert median([3, 1, 2]) == 2
