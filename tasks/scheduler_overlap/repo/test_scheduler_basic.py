import pytest

from scheduler import ConflictError, RoomScheduler


def test_simple_booking():
    s = RoomScheduler()
    s.book("A", 9, 10, "standup")
    assert len(s.bookings("A")) == 1


def test_real_overlap_rejected():
    s = RoomScheduler()
    s.book("A", 9, 11, "planning")
    with pytest.raises(ConflictError):
        s.book("A", 10, 12, "review")


def test_different_rooms_independent():
    s = RoomScheduler()
    s.book("A", 9, 10)
    s.book("B", 9, 10)
    assert len(s.bookings("B")) == 1
