import math
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "plugins"))
import rebaba_core as rc  # noqa: E402
from helpers import *  # noqa: E402,F401,F403

results = {}

# --- El caso de la captura: pad angosto y alto, pista ancha que entra por la derecha
pad_img = rect(0, 0, 1.4 * MM, 3.3 * MM)
r = run_case("captura (pad 1.4x3.3, pista 2.8 mm)", (6 * MM, 0), (0, 0), 2.8 * MM, pad_img,
             expect_point=(0.7 * MM, 0))
assert r[1] <= 5

# --- pista delgada: no debe tocarse
run_case("pista 0.25 mm al centro", (6 * MM, 0), (0, 0), 0.25 * MM, pad_img, expect_change=False)

# --- pista media que se pasa del centro
run_case("pista 1.0 mm que llega casi al borde", (6 * MM, 0), (-0.5 * MM, 0), 1.0 * MM, pad_img,
         expect_point=(-0.2 * MM, 0))

# --- a 45 grados en un pad rectangular
pad_q = rect(0, 0, 1.5 * MM, 1.5 * MM)
run_case("45 grados sin rebaba", (3 * MM, 3 * MM), (0, 0), 1.2 * MM, pad_q, expect_change=False)
run_case("45 grados en pad 1.5x1.5, pista 1.7", (3 * MM, 3 * MM), (0, 0), 1.7 * MM, pad_q)

# --- pad rotado 30 grados, pista horizontal
pad_rot = rect(0, 0, 1.0 * MM, 2.0 * MM, 30)
run_case("pad rotado 30 grados", (4 * MM, 0.2 * MM), (-0.2 * MM, 0.2 * MM), 0.9 * MM, pad_rot)

# --- pad circular, pista ancha
run_case("pad circular D=1.0, pista 0.8 al centro", (3 * MM, 0), (0, 0), 0.8 * MM, circle(0, 0, 0.5 * MM), expect_change=False)
run_case("pad circular D=1.0, pista 0.8 pasada", (3 * MM, 0), (-0.3 * MM, 0), 0.8 * MM, circle(0, 0, 0.5 * MM))

# --- pista mas ancha que el pad circular
r = run_case("pista mas ancha que el pad circular", (3 * MM, 0), (0, 0), 1.6 * MM,
             circle(0, 0, 0.5 * MM))

# --- roundrect
run_case("roundrect 1.2x0.6 r=0.15, pista 0.5", (0, 3 * MM), (0.1 * MM, -0.15 * MM),
         0.5 * MM, roundrect(0, 0, 1.2 * MM, 0.6 * MM, 0.15 * MM))

# --- ovalo (pad THT tipico)
run_case("ovalo 1.7x1.0, pista 0.9 desde abajo", (0, -4 * MM), (0, 0.2 * MM), 0.9 * MM,
         oval(0, 0, 1.7 * MM, 1.0 * MM))

# --- pista que llega cerca de una esquina
run_case("cerca de esquina", (3 * MM, 0.55 * MM), (-0.35 * MM, 0.55 * MM), 0.6 * MM,
         rect(0, 0, 1.0 * MM, 1.6 * MM))

# --- pista mas ancha que el pad en todo
r = run_case("pista 1.0 en pad 0.6x0.6", (3 * MM, 0), (0, 0), 1.0 * MM, rect(0, 0, 0.6 * MM, 0.6 * MM),
             expect_point=(0.2 * MM, 0))
r = run_case("pista 1.0 en pad 0.4x0.6 (no cabe)", (3 * MM, 0), (0, 0), 1.0 * MM, rect(0, 0, 0.4 * MM, 0.6 * MM),
             expect_point=(0.3 * MM, 0))
assert r[1] <= 5
r = run_case("captura con pista un poco mas ancha (3.0 mm)", (6 * MM, 0), (0, 0), 3.0 * MM, pad_img,
             expect_point=(0.8 * MM, 0))
assert r[1] <= 5

# --- extremo exactamente en el borde de entrada: no hay que mover
run_case("extremo ya en el borde", (3 * MM, 0), (0.7 * MM, 0), 0.25 * MM, pad_img, expect_change=False)

# --- la pista entera esta dentro del pad: no se toca
run_case("pista completa dentro del pad", (0.3 * MM, 0), (-0.3 * MM, 0), 1.2 * MM, pad_img,
         expect_change=False)

# --- extremo fuera del pad: no aplica
run_case("extremo fuera del pad", (6 * MM, 0), (2 * MM, 0), 1.0 * MM, pad_img, expect_change=False)

# --- arco discretizado (contorno con arcos)
pts = rc.arc_points((MM, 0), (0, MM), (-MM, 0))
assert abs(math.hypot(*pts[len(pts) // 2]) - MM) < 1, "arco mal discretizado"
assert all(p[1] >= -1 for p in pts), "el arco CCW deberia ir por arriba"
pts_cw = rc.arc_points((MM, 0), (0, -MM), (-MM, 0))
assert all(p[1] <= 1 for p in pts_cw), "el arco CW deberia ir por abajo"
print("OK  discretizacion de arcos")

print("\nTodas las pruebas del nucleo pasaron.")
