"""Test helpers (geometry with shapely)."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "plugins"))

from shapely.geometry import LineString, Polygon, Point as SPoint  # noqa: E402
from shapely import affinity  # noqa: E402

import rebaba_core as rc  # noqa: E402

MM = 1_000_000


def rect(cx, cy, w, h, angle_deg=0.0):
    p = Polygon([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)])
    p = affinity.rotate(p, angle_deg, origin=(0, 0))
    p = affinity.translate(p, cx, cy)
    return list(p.exterior.coords)[:-1]


def roundrect(cx, cy, w, h, rad, angle_deg=0.0):
    core = Polygon([(-w / 2 + rad, -h / 2 + rad), (w / 2 - rad, -h / 2 + rad),
                    (w / 2 - rad, h / 2 - rad), (-w / 2 + rad, h / 2 - rad)])
    p = core.buffer(rad, quad_segs=16)
    p = affinity.rotate(p, angle_deg, origin=(0, 0))
    p = affinity.translate(p, cx, cy)
    return list(p.exterior.coords)[:-1]


def circle(cx, cy, rad):
    p = SPoint(cx, cy).buffer(rad, quad_segs=32)
    return list(p.exterior.coords)[:-1]


def oval(cx, cy, w, h, angle_deg=0.0):
    rad = min(w, h) / 2
    if w >= h:
        p = LineString([(-w / 2 + rad, 0), (w / 2 - rad, 0)]).buffer(rad, quad_segs=32)
    else:
        p = LineString([(0, -h / 2 + rad), (0, h / 2 - rad)]).buffer(rad, quad_segs=32)
    p = affinity.rotate(p, angle_deg, origin=(0, 0))
    p = affinity.translate(p, cx, cy)
    return list(p.exterior.coords)[:-1]


def capsule(s, e, width):
    return LineString([s, e]).buffer(width / 2, quad_segs=64)


def cap_overflow(s, e, width, pad):
    """How far the cap sticks out PAST the pad (nm), measured with shapely.
    Only lateral lines that reach past the pad center count; the ones that
    leave earlier pass beside the pad (track body, not cap)."""
    padp = Polygon(pad)
    dx, dy = e[0] - s[0], e[1] - s[1]
    L = math.hypot(dx, dy)
    d = (dx / L, dy / L)
    n = (-d[1], d[0])
    r = width / 2
    cen = padp.centroid
    uc = (cen.x - s[0]) * d[0] + (cen.y - s[1]) * d[1]
    far = 50 * MM
    worst = 0.0
    for k in range(-400, 401):
        v = r * k / 400 * 0.9999
        a0 = (s[0] - d[0] * far + n[0] * v, s[1] - d[1] * far + n[1] * v)
        a1 = (s[0] + d[0] * far + n[0] * v, s[1] + d[1] * far + n[1] * v)
        inter = LineString([a0, a1]).intersection(padp)
        if inter.is_empty:
            continue
        spans = []
        for g in getattr(inter, "geoms", [inter]):
            us = [((x - s[0]) * d[0] + (y - s[1]) * d[1]) for x, y in g.coords]
            spans.append((min(us), max(us)))
        spans.sort(key=lambda ab: 0 if ab[0] <= uc <= ab[1] else min(abs(uc - ab[0]), abs(uc - ab[1])))
        F = spans[0][1]
        if F < uc - 1:
            continue
        h = math.sqrt(max(0, r * r - v * v))
        tip = L + h
        worst = max(worst, tip - F)
    return worst


def run_case(name, s, e, width, pad, expect_change=True, expect_point=None, tol=5.0):
    padp = Polygon(pad)
    end_inside = rc.point_in_polygon(pad, e)
    start_inside = padp.buffer(1).contains(SPoint(s))
    ov_before = cap_overflow(s, e, width, pad) if end_inside else 0.0
    should = end_inside and not start_inside and ov_before > rc.NO_CHANGE_TOL_NM + 1
    assert should == expect_change, (
        f"{name}: not the intended scenario (measured burr {ov_before/1000:.2f} um)")
    res = rc.solve_trim(s, e, width, pad)
    new = res.point if res else None
    if not should:
        assert new is None, f"{name}: expected no change, got {new}"
        print(f"OK  {name}: no change (measured burr {ov_before/1000:.2f} um)")
        return None
    assert new is not None, f"{name}: expected a trim (burr {ov_before/1000:.1f} um)"
    # Connection as KiCad 10 judges it: end closer than width/2 to the pad
    # (dangling track DRC) and overlapping copper (CN_VISITOR).
    dist = rc.dist_point_polygon(pad, new)
    assert dist <= width / 2 - rc.MIN_OVERLAP_NM + 2, f"{name}: end too far from the pad ({dist} nm)"
    assert capsule(s, new, width).intersection(padp).area > 0, f"{name}: no copper overlap"
    before = math.hypot(e[0] - s[0], e[1] - s[1])
    after = math.hypot(new[0] - s[0], new[1] - s[1])
    assert after < before
    cross = (e[0] - s[0]) * (new[1] - s[1]) - (e[1] - s[1]) * (new[0] - s[0])
    assert abs(cross) / before < 1.0, f"{name}: left the axis"
    ov_after = cap_overflow(s, new, width, pad)
    assert not res.limited, f"{name}: ended up limited"
    again = rc.solve_trim(s, (round(new[0]), round(new[1])), width, pad)
    assert again is None, f"{name}: second pass changed it again -> {again}"
    if expect_point is not None:
        err = math.hypot(new[0] - expect_point[0], new[1] - expect_point[1])
        assert err <= tol, f"{name}: expected {expect_point}, got {new} (err {err:.1f} nm)"
    print(f"OK  {name}: burr {ov_before/1000:8.1f} um -> {ov_after/1000:6.2f} um, "
          f"track {before/MM:.3f} -> {after/MM:.3f} mm")
    return new, ov_after



