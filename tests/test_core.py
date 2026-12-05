"""Fixed geometry cases for the trim."""
import math
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "plugins"))
import rebaba_core as rc  # noqa: E402
from helpers import *  # noqa: E402,F401,F403

results = {}

# --- The original screenshot case: narrow tall pad, wide track entering from the right
pad_img = rect(0, 0, 1.4 * MM, 3.3 * MM)
r = run_case("screenshot (pad 1.4x3.3, track 2.8 mm)", (6 * MM, 0), (0, 0), 2.8 * MM, pad_img,
             expect_point=(0.7 * MM, 0))
assert r[1] <= 5

# --- thin track: must not be touched
run_case("0.25 mm track to the center", (6 * MM, 0), (0, 0), 0.25 * MM, pad_img, expect_change=False)

# --- medium track that goes past the center
run_case("1.0 mm track reaching almost the edge", (6 * MM, 0), (-0.5 * MM, 0), 1.0 * MM, pad_img,
         expect_point=(-0.2 * MM, 0))

# --- at 45 degrees into a rectangular pad
pad_q = rect(0, 0, 1.5 * MM, 1.5 * MM)
run_case("45 degrees, no burr", (3 * MM, 3 * MM), (0, 0), 1.2 * MM, pad_q, expect_change=False)
run_case("45 degrees into 1.5x1.5 pad, 1.7 track", (3 * MM, 3 * MM), (0, 0), 1.7 * MM, pad_q)

# --- pad rotated 30 degrees, horizontal track
pad_rot = rect(0, 0, 1.0 * MM, 2.0 * MM, 30)
run_case("pad rotated 30 degrees", (4 * MM, 0.2 * MM), (-0.2 * MM, 0.2 * MM), 0.9 * MM, pad_rot)

# --- circular pad, wide track
run_case("circular pad D=1.0, 0.8 track to the center", (3 * MM, 0), (0, 0), 0.8 * MM, circle(0, 0, 0.5 * MM), expect_change=False)
run_case("circular pad D=1.0, 0.8 track past center", (3 * MM, 0), (-0.3 * MM, 0), 0.8 * MM, circle(0, 0, 0.5 * MM))

# --- track wider than the circular pad
r = run_case("track wider than the circular pad", (3 * MM, 0), (0, 0), 1.6 * MM,
             circle(0, 0, 0.5 * MM))

# --- roundrect
run_case("roundrect 1.2x0.6 r=0.15, 0.5 track", (0, 3 * MM), (0.1 * MM, -0.15 * MM),
         0.5 * MM, roundrect(0, 0, 1.2 * MM, 0.6 * MM, 0.15 * MM))

# --- oval (typical THT pad)
run_case("oval 1.7x1.0, 0.9 track from below", (0, -4 * MM), (0, 0.2 * MM), 0.9 * MM,
         oval(0, 0, 1.7 * MM, 1.0 * MM))

# --- track arriving near a corner
run_case("near a corner", (3 * MM, 0.55 * MM), (-0.35 * MM, 0.55 * MM), 0.6 * MM,
         rect(0, 0, 1.0 * MM, 1.6 * MM))

# --- track wider than the pad in every direction
r = run_case("1.0 track into 0.6x0.6 pad", (3 * MM, 0), (0, 0), 1.0 * MM, rect(0, 0, 0.6 * MM, 0.6 * MM),
             expect_point=(0.2 * MM, 0))
r = run_case("1.0 track into 0.4x0.6 pad (does not fit)", (3 * MM, 0), (0, 0), 1.0 * MM, rect(0, 0, 0.4 * MM, 0.6 * MM),
             expect_point=(0.3 * MM, 0))
assert r[1] <= 5
r = run_case("screenshot with a slightly wider track (3.0 mm)", (6 * MM, 0), (0, 0), 3.0 * MM, pad_img,
             expect_point=(0.8 * MM, 0))
assert r[1] <= 5

# --- end exactly on the entry edge: nothing to move
run_case("end already on the edge", (3 * MM, 0), (0.7 * MM, 0), 0.25 * MM, pad_img, expect_change=False)

# --- the whole track is inside the pad: leave it alone
run_case("whole track inside the pad", (0.3 * MM, 0), (-0.3 * MM, 0), 1.2 * MM, pad_img,
         expect_change=False)

# --- end outside the pad: does not apply
run_case("end outside the pad", (6 * MM, 0), (2 * MM, 0), 1.0 * MM, pad_img, expect_change=False)

# --- discretized arc (outline with arcs)
pts = rc.arc_points((MM, 0), (0, MM), (-MM, 0))
assert abs(math.hypot(*pts[len(pts) // 2]) - MM) < 1, "arc discretized wrong"
assert all(p[1] >= -1 for p in pts), "the CCW arc should go over the top"
pts_cw = rc.arc_points((MM, 0), (0, -MM), (-MM, 0))
assert all(p[1] <= 1 for p in pts_cw), "the CW arc should go underneath"
print("OK  arc discretization")

print("\nAll core tests passed.")
