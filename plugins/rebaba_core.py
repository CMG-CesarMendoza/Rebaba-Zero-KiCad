"""
Rebaba Zero - nucleo geometrico (sin dependencias de KiCad).

Problema: una pista recta termina dentro de un pad, pero su remate redondo
(radio = ancho/2) asoma por el otro lado del pad.  Esa "rebaba" es cobre
que no deberia estar ahi.

Solucion: retroceder el extremo de la pista sobre su propio eje lo justo
para que el remate quede dentro del pad, sin dejar de tocar el pad.

Marco local de la pista:
    u = distancia a lo largo de la pista, medida desde el extremo que NO
        se mueve (S) hacia el extremo dentro del pad (E)
    v = distancia lateral (perpendicular) al eje

Para cada desplazamiento lateral v dentro del ancho de la pista, el remate
llega hasta  u_E + sqrt(r^2 - v^2).  Si en esa misma linea lateral el pad
termina en F(v), entonces hace falta:

        u_E <= F(v) - sqrt(r^2 - v^2)      para todo v

El nuevo extremo es el minimo de esa cota, tomado solo sobre las lineas
laterales que llegan mas alla del centro del pad (F(v) >= u_centro).  Las
demas pasan por un costado del pad: si la pista es mas ancha que el pad, o
va montada sobre uno de sus bordes, ese cobre es del cuerpo de la pista y no
del remate, y recortarlo destrozaria la conexion.  Como el centro del pad no
cambia al mover el extremo, aplicar el recorte dos veces no cambia nada.

Conexion: en KiCad 10 una pista se conecta a un pad cuando sus cobres se
tocan (CN_VISITOR usa colision de formas), y el DRC de "extremo colgante"
acepta un extremo a menos de ancho/2 del pad.  Por eso, si la pista es tan
ancha que el remate no cabe ni con el extremo en el borde del pad, el
extremo puede quedar un poco antes del borde: la punta redonda llega justo
al lado opuesto y la pista sigue conectada.

Limite de seguridad: el remate siempre pisa el pad (sobre el eje) al menos la
mitad de lo que el pad mide a lo largo de la pista, o medio radio si el pad
es mas largo.  Asi el "cuello" de cobre entre pista y pad nunca baja de ~87%
del ancho de la pista.  Solo en geometrias extremas (pista muchas veces mas
ancha que un pad girado) ese limite gana y queda una rebaba minima; el
resultado lo marca como `limited`.

Funciona con cualquier forma de pad que llegue como poligono (rect,
roundrect, circulo, ovalo, chaflan, trapecio, custom) y cualquier angulo.
Todas las unidades son nanometros (las de KiCad).
"""

from __future__ import annotations

import math
from typing import List, NamedTuple, Optional, Sequence, Tuple

Point = Tuple[float, float]


class TrimResult(NamedTuple):
    point: Point      # nuevo extremo
    limited: bool     # True si el limite de conexion impidio quitar toda la rebaba

# Traslape minimo absoluto de cobre entre el remate y el pad (sobre el eje).
MIN_OVERLAP_NM = 10_000

# Largo minimo que se le deja a una pista.
MIN_LENGTH_NM = 1_000

# Por debajo de esto se considera que no hay nada que recortar (0.1 um).
# Evita micro-movimientos por el redondeo a la rejilla de 1 nm de KiCad.
NO_CHANGE_TOL_NM = 100.0

# Muestras laterales extra (ademas de vertices y puntos criticos exactos).
LATERAL_SAMPLES = 96



def _sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def _dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def to_local(poly: Sequence[Point], origin: Point, d: Point) -> List[Point]:
    """Pasa un poligono a coordenadas (u, v) de la pista."""
    n = (-d[1], d[0])
    out = []
    for p in poly:
        q = _sub(p, origin)
        out.append((_dot(q, d), _dot(q, n)))
    return out


def line_intervals(local_poly: Sequence[Point], v: float) -> List[Tuple[float, float]]:
    """Tramos [u_in, u_out] donde la linea lateral v queda dentro del poligono."""
    xs = []
    m = len(local_poly)
    for i in range(m):
        u0, v0 = local_poly[i]
        u1, v1 = local_poly[(i + 1) % m]
        if v0 == v1:
            continue
        # Regla semiabierta para no contar dos veces un vertice.
        if (v0 <= v < v1) or (v1 <= v < v0):
            t = (v - v0) / (v1 - v0)
            xs.append(u0 + t * (u1 - u0))
    xs.sort()
    return [(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2)]


def _pick_interval(intervals, u_ref: float, tol: float = 1.0):
    """El tramo que contiene u_ref; si ninguno, el mas cercano."""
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
    """Punto dentro del poligono (o sobre el borde, con tolerancia)."""
    # Linea horizontal por p en coordenadas globales == marco con d = (1, 0).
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
    """Valores de v donde el minimo de F(v) - sqrt(r^2 - v^2) puede ocurrir."""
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
        # Sobre una arista recta F(v) = a + b*v; el minimo de
        # a + b*v - sqrt(r^2 - v^2) esta en v = -b*r / sqrt(1 + b^2).
        b = (u1 - u0) / (v1 - v0)
        vs_crit = -b * r / math.sqrt(1.0 + b * b)
        lo, hi = min(v0, v1), max(v0, v1)
        if lo <= vs_crit <= hi:
            vs.add(vs_crit)
        # Donde la arista cruza u_centro (frontera del filtro de lineas).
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
    Calcula el nuevo extremo para `end` (el que esta dentro del pad).

    start    -- extremo que se queda quieto
    end      -- extremo dentro del pad
    width    -- ancho de la pista
    pad_poly -- contorno del pad (lista de puntos, sin repetir el primero)

    Devuelve TrimResult, o None si no hay rebaba o no aplica.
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

    # Tramo del eje que contiene el extremo actual (el extremo debe estar en el pad).
    axis = line_intervals(local, 0.0)
    hit = None
    for a, b in axis:
        if a - 1.0 <= u_end <= b + 1.0:
            hit = (a, b)
            break
    if hit is None:
        return None
    u_entry = hit[0]

    # Si el otro extremo tambien esta dentro de este pad, la pista entera
    # vive dentro del pad: no se toca.
    if u_entry <= 0.0:
        return None

    # Vertices por su v exacta: en una esquina la linea lateral solo toca un
    # punto y la regla semiabierta no lo ve; se agrega como tramo de largo 0.
    # Igual con aristas paralelas al eje: la linea corre sobre la arista.
    vertex_us = {}
    nloc = len(local)
    for k in range(nloc):
        uu, vv = local[k]
        u2, v2 = local[(k + 1) % nloc]
        if -r <= vv <= r:
            vertex_us.setdefault(vv, []).append((uu, uu))
            if v2 == vv:
                vertex_us[vv].append((min(uu, u2), max(uu, u2)))

    # Centro del pad proyectado en el eje (no depende del extremo).
    c = polygon_centroid(local)
    u_center = c[0]

    # Cota del remate.
    u_cap = math.inf
    for v in _critical_vs(local, r, u_center):
        h = math.sqrt(max(0.0, r * r - v * v))
        ints = line_intervals(local, v)
        if v in vertex_us:
            ints = _merge(ints + vertex_us[v])
        if not ints:
            continue  # la pista es mas ancha que el pad en esta linea
        a_b = _pick_interval(ints, u_center)
        if a_b is None:
            continue
        if a_b[1] < u_center - 1.0:
            continue  # linea que sale del pad antes de su centro: costado
        u_cap = min(u_cap, a_b[1] - h)

    u_new = min(u_end, u_cap)

    # Conexion garantizada (ver limite de seguridad arriba).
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
    """Discretiza un arco (inicio, medio, fin) en puntos; incluye inicio, excluye fin."""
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
    if norm(am - a0) > sweep:  # el medio no esta en el barrido CCW: va CW
        sweep -= 2 * math.pi
    steps = max(2, int(abs(sweep) * rad / max_seg_nm) + 1)
    return [(ux + rad * math.cos(a0 + sweep * k / steps),
             uy + rad * math.sin(a0 + sweep * k / steps)) for k in range(steps)]


def dist_point_polygon(poly: Sequence[Point], p: Point) -> float:
    """0 si p esta dentro; si no, distancia al contorno."""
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
