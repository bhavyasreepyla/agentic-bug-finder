def mean(xs):
    return sum(xs) / len(xs)


def median(xs):
    s = sorted(xs)
    n = len(s)
    # BUG: for even-length lists this returns the upper-middle element
    # instead of the average of the two middle elements.
    return s[n // 2]
