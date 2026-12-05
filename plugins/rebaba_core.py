"""
Rebaba Zero - geometry core (no KiCad dependencies).

Problem: a straight track ends inside a pad, but its round end cap
(radius = width/2) sticks out of the far side of the pad.  That "rebaba"
(Spanish for burr) is copper that should not be there.

Solution: pull the track end back along its own axis just enough for the
cap to stay inside the pad, without losing contact with the pad.

Local track frame:
    u = distance along the track, measured from the end that does NOT
        move (S) toward the end inside the pad (E)
    v = lateral (perpendicular) distance from the axis

For every lateral offset v within the track width, the cap reaches
u_E + sqrt(r^2 - v^2).  If the pad ends at F(v) on that same lateral line,
we need:

        u_E <= F(v) - sqrt(r^2 - v^2)      for every v

The new end is the minimum of that bound, taken only over the lateral lines
that reach past the pad center (F(v) >= u_center).  The other lines pass
beside the pad: if the track is wider than the pad, or runs along one of its
edges, that copper belongs to the track body, not to the cap, and trimming
it would wreck the connection.  Since the pad center does not change when
the end moves, trimming twice changes nothing.

Connection: in KiCad 10 a track connects to a pad when their copper touches
(CN_VISITOR uses shape collision), and the "dangling track" DRC accepts an
end closer than width/2 to the pad.  So if the track is so wide that the cap
does not fit even with the end on the pad edge, the end may sit slightly
before the edge: the round tip reaches exactly the far side and the track
stays connected.

Safety limit: along the axis, the cap always overlaps the pad by at least
half of the pad length along the track, or half the radius if the pad is
longer.  This keeps the copper "neck" between track and pad at ~87% of the
track width or more.  Only in extreme geometries (a track many times wider
than a rotated pad) does this limit win, leaving a minimal burr; the result
is flagged as `limited`.

Works with any pad shape that arrives as a polygon (rect, roundrect, circle,
oval, chamfered, trapezoid, custom) and any angle.
All units are nanometers (KiCad's).
"""

from __future__ import annotations

import math
from typing import List, NamedTuple, Optional, Sequence, Tuple

Point = Tuple[float, float]


class TrimResult(NamedTuple):
    point: Point      # new end point
    limited: bool     # True if the connection limit prevented removing the whole burr

# Absolute minimum copper overlap between cap and pad (along the axis).
MIN_OVERLAP_NM = 10_000

# Minimum length a track is left with.
MIN_LENGTH_NM = 1_000

# Below this there is nothing to trim (0.1 um).
# Avoids micro-moves caused by rounding to KiCad's 1 nm grid.
NO_CHANGE_TOL_NM = 100.0

# Extra lateral samples (besides vertices and exact critical points).
LATERAL_SAMPLES = 96



def _sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def _dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def to_local(poly: Sequence[Point], origin: Point, d: Point) -> List[Point]:
    """Convert a polygon to the track's (u, v) coordinates."""
    n = (-d[1], d[0])
    out = []
    for p in poly:
        q = _sub(p, origin)
        out.append((_dot(q, d), _dot(q, n)))
    return out


def line_intervals(local_poly: Sequence[Point], v: float) -> List[Tuple[float, float]]:
    """Spans [u_in, u_out] where lateral line v lies inside the polygon."""
    xs = []
    m = len(local_poly)
    for i in range(m):
        u0, v0 = local_poly[i]
        u1, v1 = local_poly[(i + 1) % m]
        if v0 == v1:
            continue
        # Half-open rule so a vertex is not counted twice.
        if (v0 <= v < v1) or (v1 <= v < v0):
            t = (v - v0) / (v1 - v0)
            xs.append(u0 + t * (u1 - u0))
    xs.sort()
    return [(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2)]


def _pick_interval(intervals, u_ref: float, tol: float = 1.0):
    """The span containing u_ref; if none does, the closest one."""
    best = None
    best_dist = math.inf
    for a, b in intervals:
        if a - tol <= u_ref <= b + tol:
            return (a, b)
        dist = min(abs(u_ref - a), abs(u_ref - b))
        if dist < best_dist:
            best, best_dist = (a, b), dist
    return best


def _merge(intervals):
    out = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1] + 1e-6:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def point_in_polygon(poly: Sequence[Point], p: Point, tol: float = 1.0) -> bool:
    """Point inside the polygon (or on its edge, within tolerance)."""
    # Horizontal line through p in global coordinates == frame with d = (1, 0).
    local = to_local(poly, p, (1.0, 0.0))
    for a, b in line_intervals(local, 0.0):
        if a - tol <= 0.0 <= b + tol:
            return True
    return False


def polygon_centroid(poly: Sequence[Point]) -> Point:
    a = cx = cy = 0.0
    m = len(poly)
    for i in range(m):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % m]
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    if abs(a) < 1e-9:
        return (sum(p[0] for p in poly) / m, sum(p[1] for p in poly) / m)
    return (cx / (3.0 * a), cy / (3.0 * a))


def _critical_vs(local_poly: Sequence[Point], r: float, u_center: float) -> List[float]:
    """Values of v where the minimum of F(v) - sqrt(r^2 - v^2) can occur."""
    vs = {0.0, -r, r}
    m = len(local_poly)
    for i in range(m):
        u0, v0 = local_poly[i]
        u1, v1 = local_poly[(i + 1) % m]
        for vv in (v0, v1):
            if -r <= vv <= r:
                vs.add(vv)
        if v0 == v1:
            continue
        # Along a straight edge F(v) = a + b*v; the minimum of
        # a + b*v - sqrt(r^2 - v^2) is at v = -b*r / sqrt(1 + b^2).
        b = (u1 - u0) / (v1 - v0)
        vs_crit = -b * r / math.sqrt(1.0 + b * b)
        lo, hi = min(v0, v1), max(v0, v1)
        if lo <= vs_crit <= hi:
            vs.add(vs_crit)
        # Where the edge crosses u_center (boundary of the line filter).
        if (u0 - u_center) * (u1 - u_center) <= 0 and u0 != u1:
            vc = v0 + (u_center - u0) / (u1 - u0) * (v1 - v0)
            if -r <= vc <= r:
                vs.add(vc)
    for k in range(LATERAL_SAMPLES + 1):
        vs.add(-r + 2.0 * r * k / LATERAL_SAMPLES)
    return sorted(vs)


def solve_trim(
    start: Point,
    end: Point,
    width: float,
    pad_poly: Sequence[Point],
) -> Optional[TrimResult]:
    """
    Compute the new position for `end` (the end inside the pad).

    start    -- end that stays put
    end      -- end inside the pad
    width    -- track width
    pad_poly -- pad outline (list of points, first one not repeated)

    Returns a TrimResult, or None if there is no burr or it does not apply.
    """
    if len(pad_poly) < 3 or width <= 0:
        return None

    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if length < 1.0:
        return None
    d = (dx / length, dy / length)
    r = width / 2.0

    local = to_local(pad_poly, start, d)
    u_end = length

    # Axis span that contains the current end (the end must be in the pad).
    axis = line_intervals(local, 0.0)
    hit = None
    for a, b in axis:
        if a - 1.0 <= u_end <= b + 1.0:
            hit = (a, b)
            break
    if hit is None:
        return None
    u_entry = hit[0]

    # If the other end is also inside this pad, the whole track lives
    # inside the pad: leave it alone.
    if u_entry <= 0.0:
        return None

    # Vertices at their exact v: at a corner the lateral line only touches one
    # point and the half-open rule misses it; add it as a zero-length span.
    # Same for edges parallel to the axis: the line runs along the edge.
    vertex_us = {}
    nloc = len(local)
    for k in range(nloc):
        uu, vv = local[k]
        u2, v2 = local[(k + 1) % nloc]
        if -r <= vv <= r:
            vertex_us.setdefault(vv, []).append((uu, uu))
            if v2 == vv:
                vertex_us[vv].append((min(uu, u2), max(uu, u2)))

    # Pad center projected on the axis (does not depend on the end).
    c = polygon_centroid(local)
    u_center = c[0]

    # Cap bound.
    u_cap = math.inf
    for v in _critical_vs(local, r, u_center):
        h = math.sqrt(max(0.0, r * r - v * v))
        ints = line_intervals(local, v)
        if v in vertex_us:
            ints = _merge(ints + vertex_us[v])
        if not ints:
            continue  # the track is wider than the pad on this line
        a_b = _pick_interval(ints, u_center)
        if a_b is None:
            continue
        if a_b[1] < u_center - 1.0:
            continue  # line leaves the pad before its center: beside the pad
        u_cap = min(u_cap, a_b[1] - h)

    u_new = min(u_end, u_cap)

    # Guaranteed connection (see safety limit above).
    axial_len = hit[1] - u_entry
    overlap = max(MIN_OVERLAP_NM, 0.5 * min(axial_len, r))
    u_floor = max(u_entry - r + overlap, MIN_LENGTH_NM)
    if u_floor >= u_end:
        return None
    limited = False
    if u_new < u_floor:
        u_new = u_floor
        limited = True

    if u_end - u_new <= NO_CHANGE_TOL_NM:
        return None

    return TrimResult((start[0] + d[0] * u_new, start[1] + d[1] * u_new), limited)


def arc_points(start: Point, mid: Point, end: Point, max_seg_nm: float = 5_000) -> List[Point]:
    """Discretize an arc (start, mid, end) into points; includes start, excludes end."""
    ax, ay = start
    bx, by = mid
    cx, cy = end
    den = 2.0 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(den) < 1e-9:
        return [start, mid]
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay)
          + (cx * cx + cy * cy) * (ay - by)) / den
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx)
          + (cx * cx + cy * cy) * (bx - ax)) / den
    rad = math.hypot(ax - ux, ay - uy)
    a0 = math.atan2(ay - uy, ax - ux)
    am = math.atan2(by - uy, bx - ux)
    a1 = math.atan2(cy - uy, cx - ux)

    def norm(a):
        while a < 0:
            a += 2 * math.pi
        while a >= 2 * math.pi:
            a -= 2 * math.pi
        return a

    sweep = norm(a1 - a0)
    if norm(am - a0) > sweep:  # mid is not in the CCW sweep: it goes CW
        sweep -= 2 * math.pi
    steps = max(2, int(abs(sweep) * rad / max_seg_nm) + 1)
    return [(ux + rad * math.cos(a0 + sweep * k / steps),
             uy + rad * math.sin(a0 + sweep * k / steps)) for k in range(steps)]


def dist_point_polygon(poly: Sequence[Point], p: Point) -> float:
    """0 if p is inside; otherwise the distance to the outline."""
    if point_in_polygon(poly, p, tol=0.0):
        return 0.0
    m = len(poly)
    return min(dist_point_segment(p, poly[i], poly[(i + 1) % m]) for i in range(m))


def dist_point_segment(p: Point, a: Point, b: Point) -> float:
    abx, aby = b[0] - a[0], b[1] - a[1]
    apx, apy = p[0] - a[0], p[1] - a[1]
    l2 = abx * abx + aby * aby
    if l2 == 0:
        return math.hypot(apx, apy)
    t = max(0.0, min(1.0, (apx * abx + apy * aby) / l2))
    return math.hypot(apx - t * abx, apy - t * aby)
