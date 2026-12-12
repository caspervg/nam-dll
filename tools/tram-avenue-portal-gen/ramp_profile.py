"""Depth of the tram ramp floor. build_ramp.py builds the model with it, and
generate_ramp.py writes the paths with it, so cars follow the painted road.

y runs along the road: 0 m at y = -24, then down to the tunnel at y = 24.
The tile edges are at -3, -7 and -10 m, as the NAM Road FLUP ramp.
"""

PROFILE = [(-24.0, 0.0), (-8.0, -3.0), (8.0, -7.0), (24.0, -10.0)]
END = 24.0


def depth(y, profile=PROFILE):
    """Floor height: a smooth curve through the profile, level at both ends."""
    ys = [p[0] for p in profile]
    zs = [p[1] for p in profile]
    y = max(ys[0], min(ys[-1], y))
    i = max(k for k in range(len(ys) - 1) if ys[k] <= y)
    i = min(i, len(ys) - 2)

    def slope(k):
        if k == 0 or k == len(ys) - 1:
            return 0.0
        return (zs[k + 1] - zs[k - 1]) / (ys[k + 1] - ys[k - 1])

    h = ys[i + 1] - ys[i]
    t = (y - ys[i]) / h
    h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
    h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
    return h00 * zs[i] + h10 * h * slope(i) + h01 * zs[i + 1] + h11 * h * slope(i + 1)
