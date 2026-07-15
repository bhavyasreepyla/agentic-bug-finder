def overlaps(start_a, end_a, start_b, end_b):
    """Whether two half-open time intervals [start, end) overlap.

    BUG: uses inclusive comparisons, so an interval ending exactly when the
    other starts (back-to-back) is wrongly reported as an overlap.
    """
    return start_a <= end_b and start_b <= end_a
