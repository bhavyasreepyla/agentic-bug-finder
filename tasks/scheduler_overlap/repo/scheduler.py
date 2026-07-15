from intervals import overlaps


class ConflictError(Exception):
    pass


class RoomScheduler:
    """Books half-open [start, end) slots per room; rejects overlapping bookings."""

    def __init__(self):
        self._bookings = {}  # room -> list of (start, end, title)

    def book(self, room, start, end, title=""):
        if start >= end:
            raise ValueError("start must be before end")
        for s, e, t in self._bookings.get(room, []):
            if overlaps(start, end, s, e):
                raise ConflictError(f"conflicts with '{t}' ({s}-{e})")
        self._bookings.setdefault(room, []).append((start, end, title))

    def bookings(self, room):
        return sorted(self._bookings.get(room, []))
