def overlaps(start_a, end_a, start_b, end_b):
    """Whether two half-open time intervals [start, end) overlap."""
    return start_a < end_b and start_b < end_a
