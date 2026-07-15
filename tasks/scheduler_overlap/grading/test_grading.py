"""Held-out grading test — the agent never sees this file."""

import pytest

from scheduler import ConflictError, RoomScheduler


def test_back_to_back_allowed():
    s = RoomScheduler()
    s.book("A", 10, 11, "first")
    s.book("A", 11, 12, "second")  # must NOT raise
    assert len(s.bookings("A")) == 2


def test_back_to_back_before_existing():
    s = RoomScheduler()
    s.book("A", 11, 12, "second")
    s.book("A", 10, 11, "first")  # ends exactly when the other starts
    assert len(s.bookings("A")) == 2


def test_one_minute_overlap_still_rejected():
    s = RoomScheduler()
    s.book("A", 10, 11)
    with pytest.raises(ConflictError):
        s.book("A", 10.9, 11.5)


def test_contained_interval_still_rejected():
    s = RoomScheduler()
    s.book("A", 9, 12)
    with pytest.raises(ConflictError):
        s.book("A", 10, 11)
