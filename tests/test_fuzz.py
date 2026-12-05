import math
import random
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "plugins"))


from shapely.geometry import Polygon, Point as SPoint  # noqa: E402

import rebaba_core as rc  # noqa: E402
from helpers import MM, rect, roundrect, circle, oval, capsule, cap_overflow  # noqa: E402

random.seed(13022005)
N = 4000
stats = {"recortadas": 0, "sin_rebaba": 0, "limitadas": 0, "extremo_fuera_del_pad": 0}
limited_ratios = []
worst_after = 0.0

for i in range(N):
    kind = random.choice(["rect", "rect", "roundrect", "circle", "oval"])
    w = random.uniform(0.2, 3.0) * MM
    h = random.uniform(0.2, 3.0) * MM
    ang = random.uniform(0, 180)
    if kind == "rect":
        pad = rect(0, 0, w, h, ang)
    elif kind == "roundrect":
        pad = roundrect(0, 0, w, h, min(w, h) * random.uniform(0.05, 0.5), ang)
    elif kind == "circle":
        pad = circle(0, 0, w / 2)
    else:
        pad = oval(0, 0, w, h, ang)
    padp = Polygon(pad)

    # extremo dentro del pad, el otro lejos
    minx, miny, maxx, maxy = padp.bounds
    while True:
        e = (random.uniform(minx, maxx), random.uniform(miny, maxy))
        if padp.contains(SPoint(e)):
            break
    th = random.uniform(0, 2 * math.pi)
    dist = random.uniform(3, 8) * MM
    s = (e[0] + dist * math.cos(th), e[1] + dist * math.sin(th))
    width = random.uniform(0.1, 3.5) * MM

    before = cap_overflow(s, e, width, pad)
    res = rc.solve_trim(s, e, width, pad)

    if res is None:
        # Solo se permite no hacer nada si no habia rebaba relevante.
        assert before <= rc.NO_CHANGE_TOL_NM + 50, f"caso {i}: habia {before:.0f} nm y no recorto"
        stats["sin_rebaba"] += 1
        continue

    new = res.point
    stats["recortadas"] += 1
    after = cap_overflow(s, new, width, pad)
    assert after < before + 1, f"caso {i}: empeoro"
    if res.limited:
        stats["limitadas"] += 1
        limited_ratios.append(width / min(w, h))
    else:
        worst_after = max(worst_after, after)
        # tolerancia: los pads curvos llegan como poligonos
        assert after <= 50, f"caso {i} ({kind}): quedo rebaba {after:.0f} nm"
    d = rc.dist_point_polygon(pad, new)
    if d > 0:
        stats["extremo_fuera_del_pad"] += 1
    assert d <= width / 2 - rc.MIN_OVERLAP_NM + 2, f"caso {i}: extremo muy lejos ({d:.0f} nm)"
    assert capsule(s, new, width).intersection(padp).area > 0, f"caso {i}: sin traslape"
    assert math.hypot(new[0] - s[0], new[1] - s[1]) < math.hypot(e[0] - s[0], e[1] - s[1])
    again = rc.solve_trim(s, (round(new[0]), round(new[1])), width, pad)
    assert again is None, f"caso {i}: no es idempotente"

print(f"{N} casos aleatorios OK -> {stats}")
print(f"peor rebaba restante (no limitadas): {worst_after:.2f} nm")
if limited_ratios:
    print(f"limitadas: ancho de pista / lado menor del pad = min {min(limited_ratios):.1f}x, "
          f"mediana {sorted(limited_ratios)[len(limited_ratios)//2]:.1f}x")
