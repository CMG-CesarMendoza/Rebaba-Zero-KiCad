"""Generates the README images from the geometry core itself.

Usage:   pip install -r tests/requirements-dev.txt
         python tools/make_docs_images.py
Output:  assets/before-after.png and assets/how-it-works.png
"""
import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "plugins"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from shapely.geometry import LineString, Polygon  # noqa: E402

import rebaba_core as rc  # noqa: E402
from helpers import MM, rect  # noqa: E402

for f in ("/usr/share/fonts/opentype/inter/Inter-Regular.otf",
          "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"):
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = ["Inter", "DejaVu Sans"]

BG = "#0B1424"
PAD = "#8E2A2A"
TRK = "#FF6B5E"
EDGE = "#E8E84A"
GHOST = "#9AA4B5"
TEXT = "#E6EBF2"
MUTED = "#AEB8C8"
OUT = os.path.join(ROOT, "assets")


def style(ax, xlim, ylim):
    ax.set_facecolor(BG)
    ax.set_aspect("equal")
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)


def fill(ax, geom, **kw):
    for g in getattr(geom, "geoms", [geom]):
        if g.is_empty:
            continue
        x, y = g.exterior.xy
        ax.fill(x, y, **kw)


def before_after():
    pad = rect(0, 0, 1.4 * MM, 3.3 * MM)
    padp = Polygon(pad)
    s, e = (6 * MM, 0), (0, 0)
    panels = [("Before", 2.8 * MM, False, None),
              ("After", 2.8 * MM, True, "the end sits on the pad edge;\nthe tip reaches exactly the far side"),
              ("After, track wider than the pad", 3.0 * MM, True,
               "the end sits 0.1 mm before the pad;\nthe tip touches the far side and stays connected")]
    fig, axes = plt.subplots(1, 3, figsize=(13, 5.2), facecolor=BG)
    for ax, (title, w, trim, note) in zip(axes, panels):
        old = LineString([s, e]).buffer(w / 2, quad_segs=64)
        endp, trk = e, old
        if trim:
            endp = rc.solve_trim(s, e, w, pad).point
            trk = LineString([s, endp]).buffer(w / 2, quad_segs=64)
            gone = old.difference(trk).difference(padp)
            for g in getattr(gone, "geoms", [gone]):
                if g.area > 1e6:
                    x, y = g.exterior.xy
                    ax.plot(x, y, "--", color=GHOST, lw=1.1)
            ax.text(-1.08 * MM, 0, "burr\nremoved", color=GHOST, fontsize=8.5, ha="center", va="center")
        fill(ax, padp, color=PAD)
        fill(ax, trk, color=TRK, alpha=0.82)
        x, y = padp.exterior.xy
        ax.plot(x, y, color=EDGE, lw=1.6)
        ax.plot(*endp, "o", color="white", ms=4)
        if not trim:
            ax.text(-1.0 * MM, 0, "burr", color="white", fontsize=10, ha="center", va="center")
        if note:
            ax.text(0.6 * MM, -2.15 * MM, note, color=MUTED, fontsize=9, ha="center", va="top")
        style(ax, (-1.6 * MM, 2.8 * MM), (-2.9 * MM, 2.0 * MM))
        ax.set_title(title, color=TEXT, fontsize=12)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "before-after.png"), dpi=110, facecolor=BG)
    plt.close(fig)


def how_it_works():
    pad = rect(0, 0, 1.6 * MM, 3.0 * MM)
    padp = Polygon(pad)
    s, e = (6 * MM, 0.15 * MM), (-0.3 * MM, 0.15 * MM)
    w = 2.2 * MM
    r = w / 2
    new = rc.solve_trim(s, e, w, pad).point

    fig, ax = plt.subplots(figsize=(11, 5.6), facecolor=BG)
    fill(ax, padp, color=PAD)
    trk = LineString([s, new]).buffer(r, quad_segs=64)
    fill(ax, trk, color=TRK, alpha=0.78)
    old_cap = LineString([s, e]).buffer(r, quad_segs=64).difference(trk)
    for g in getattr(old_cap, "geoms", [old_cap]):
        if g.area > 1e6:
            x, y = g.exterior.xy
            ax.plot(x, y, "--", color=GHOST, lw=1.0)
    x, y = padp.exterior.xy
    ax.plot(x, y, color=EDGE, lw=1.6)

    # track axis
    ax.plot([new[0], 4.6 * MM], [new[1], new[1]], color="white", lw=0.8, ls=(0, (4, 4)), alpha=0.7)
    # lateral lines: cap tip vs pad edge on each one
    far = -0.8 * MM
    for v in (-0.9, -0.55, 0.0, 0.55, 0.9):
        vv = v * MM
        h = math.sqrt(r * r - vv * vv)
        y0 = new[1] + vv
        tip = new[0] - h
        ax.plot([new[0], tip], [y0, y0], color="white", lw=1.0, alpha=0.9)
        ax.plot(tip, y0, "o", color="white", ms=3)
        ax.plot([far, far], [y0 - 0.06 * MM, y0 + 0.06 * MM], color=EDGE, lw=2)
    ax.plot(*new, "o", color="white", ms=6)
    ax.plot(*e, "o", color=GHOST, ms=5)

    ann = dict(color=TEXT, fontsize=10.5)
    ax.annotate("E  (old end)", xy=e, xytext=(-2.6 * MM, 1.6 * MM), color=GHOST, fontsize=10,
                arrowprops=dict(arrowstyle="-", color=GHOST, lw=0.8))
    ax.annotate("E'  (new end)", xy=new, xytext=(1.6 * MM, 1.85 * MM), **ann,
                arrowprops=dict(arrowstyle="-", color=TEXT, lw=0.8))
    ax.text(-0.8 * MM, -1.85 * MM, "F(v): where the pad ends\non each lateral line", color=EDGE,
            fontsize=10, ha="center", va="top")
    ax.text(2.2 * MM, -1.55 * MM, "on each lateral line v, the tip reaches\nu(E') + √(r² − v²)  ≤  F(v)",
            color=TEXT, fontsize=11, ha="left", va="top")
    ax.text(2.2 * MM, -2.35 * MM, "E' is the farthest point that meets it on every line,\n"
            "without losing copper contact with the pad.", color=MUTED, fontsize=9.5, ha="left", va="top")
    ax.text(4.7 * MM, new[1], "  track axis", color=MUTED, fontsize=9, va="center")
    style(ax, (-3.2 * MM, 6.6 * MM), (-3.0 * MM, 2.3 * MM))
    ax.set_title("How the trim is computed", color=TEXT, fontsize=13)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "how-it-works.png"), dpi=110, facecolor=BG)
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    before_after()
    how_it_works()
    print("ok")
