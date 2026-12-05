#!/usr/bin/env python3
"""
Rebaba Zero - boton para el editor de PCB de KiCad 10 (API IPC).

Un clic: toda pista recta que termina dentro de un pad se acorta lo justo
para que su remate redondo no asome por el otro lado del pad, sin importar
el ancho de la pista.

Alcance:
  * Si hay pistas seleccionadas      -> solo esas pistas.
  * Si hay pads o huellas seleccionados -> solo las pistas que llegan a esos pads.
  * Si no hay nada seleccionado       -> toda la placa.

Todo queda en un solo paso de deshacer (Ctrl+Z), y al terminar quedan
seleccionadas las pistas que se recortaron.

CMG-Electronics - licencia MIT.
"""

from __future__ import annotations

import math
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from rebaba_core import (  # noqa: E402
    arc_points,
    dist_point_segment,
    point_in_polygon,
    solve_trim,
)

from kipy import KiCad  # noqa: E402
from kipy.board_types import ArcTrack, FootprintInstance, Pad, Track  # noqa: E402
from kipy.geometry import PolygonWithHoles, Vector2  # noqa: E402
from kipy.proto.board import board_commands_pb2  # noqa: E402

UNDO_LABEL = "Rebaba Zero"
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rebaba_zero.log")
_LOG = []


def dbg(msg):
    _LOG.append(str(msg))
PAD_BATCH = 400        # pads por llamada al pedir contornos
GRID_NM = 2_000_000    # celda del indice espacial (2 mm)


# --------------------------------------------------------------------------
# utilidades
# --------------------------------------------------------------------------

def xy(v: Vector2):
    return (float(v.x), float(v.y))


def polyline_points(polyline):
    """Contorno de kipy (puntos y arcos) -> lista de puntos."""
    pts = []
    for node in polyline.nodes:
        if node.has_point:
            pts.append(xy(node.point))
        elif node.has_arc:
            a = node.arc
            pts.extend(arc_points(xy(a.start), xy(a.mid), xy(a.end)))
            pts.append(xy(a.end))
    clean = []
    for p in pts:
        if not clean or abs(p[0] - clean[-1][0]) > 0.5 or abs(p[1] - clean[-1][1]) > 0.5:
            clean.append(p)
    if len(clean) > 1 and abs(clean[0][0] - clean[-1][0]) <= 0.5 and abs(clean[0][1] - clean[-1][1]) <= 0.5:
        clean.pop()
    return clean


def bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def in_bbox(b, p, margin=1.0):
    return b[0] - margin <= p[0] <= b[2] + margin and b[1] - margin <= p[1] <= b[3] + margin


def _client(board):
    return getattr(board, "client", None) or board._kicad


def _document(board):
    return getattr(board, "document", None) or board._doc


def pads_present_on(board, pads, layers):
    """{capa: {id_pad}} con los pads que de verdad tienen cobre en cada capa.

    Hace falta porque GetPadShapeAsPolygon devuelve la forma del pad para
    cualquier capa que se le pida, exista o no el pad en ella (un pad SMD de
    F.Cu tambien "aparece" en B.Cu)."""
    present = {layer: set() for layer in layers}
    try:
        for i in range(0, len(pads), PAD_BATCH):
            chunk = pads[i:i + PAD_BATCH]
            cmd = board_commands_pb2.CheckPadstackPresenceOnLayers()
            cmd.board.CopyFrom(_document(board))
            cmd.items.extend([p.id for p in chunk])
            cmd.layers.extend(layers)
            resp = _client(board).send(cmd, board_commands_pb2.PadstackPresenceResponse)
            for entry in resp.entries:
                if entry.presence == board_commands_pb2.PadstackPresence.PSP_PRESENT:
                    present.setdefault(entry.layer, set()).add(entry.item.value)
    except Exception:
        return None  # KiCad sin este comando: se asume presencia
    return present


def fetch_pad_polygons(board, pads, layer):
    """{id_pad: [puntos]} del cobre de cada pad en `layer`.

    Se arma la peticion a mano para emparejar cada poligono con su pad por ID
    (los pads sin cobre en esa capa simplemente no vuelven)."""
    out = {}
    for i in range(0, len(pads), PAD_BATCH):
        chunk = pads[i:i + PAD_BATCH]
        cmd = board_commands_pb2.GetPadShapeAsPolygon()
        cmd.board.CopyFrom(_document(board))
        cmd.layer = layer
        cmd.pads.extend([p.id for p in chunk])
        resp = _client(board).send(cmd, board_commands_pb2.PadShapeAsPolygonResponse)
        for kiid, poly in zip(resp.pads, resp.polygons):
            pts = polyline_points(PolygonWithHoles(poly).outline)
            if len(pts) >= 3:
                out[kiid.value] = pts
    return out


class Grid:
    """Indice espacial simple por celdas."""

    def __init__(self, cell=GRID_NM):
        self.cell = cell
        self.cells = defaultdict(list)

    def _keys(self, b):
        c = self.cell
        for gx in range(int(math.floor(b[0] / c)), int(math.floor(b[2] / c)) + 1):
            for gy in range(int(math.floor(b[1] / c)), int(math.floor(b[3] / c)) + 1):
                yield (gx, gy)

    def add(self, b, item):
        for k in self._keys(b):
            self.cells[k].append(item)

    def query(self, p):
        k = (int(math.floor(p[0] / self.cell)), int(math.floor(p[1] / self.cell)))
        return self.cells.get(k, ())


def track_shape(t):
    """(lista de segmentos, radio) de una pista recta o en arco."""
    if isinstance(t, ArcTrack):
        pts = arc_points(xy(t.start), xy(t.mid), xy(t.end)) + [xy(t.end)]
    else:
        pts = [xy(t.start), xy(t.end)]
    return list(zip(pts[:-1], pts[1:])), t.width / 2.0, (pts[0], pts[-1])


def via_radius(via):
    try:
        return via.diameter / 2.0
    except Exception:
        try:
            return max(cl.size.x for cl in via.padstack.copper_layers) / 2.0
        except Exception:
            return 0.0


# --------------------------------------------------------------------------
# logica principal
# --------------------------------------------------------------------------

def run(board, log=print):
    all_tracks = list(board.get_tracks())
    straight = [t for t in all_tracks if isinstance(t, Track)]
    vias = list(board.get_vias())
    pads = list(board.get_pads())
    dbg(f"pistas={len(all_tracks)} rectas={len(straight)} vias={len(vias)} pads={len(pads)}")

    # ---- alcance segun la seleccion
    try:
        selection = list(board.get_selection())
    except Exception as ex:
        dbg(f"get_selection fallo: {ex!r}")
        selection = []
    dbg("seleccion: " + ", ".join(type(i).__name__ for i in selection[:20]) + (f" (+{len(selection)-20})" if len(selection) > 20 else ""))
    sel_tracks = {i.id.value for i in selection if isinstance(i, Track)}
    sel_pads = {i.id.value for i in selection if isinstance(i, Pad)}
    for item in selection:
        if isinstance(item, FootprintInstance):
            try:
                sel_pads.update(p.id.value for p in item.definition.pads)
            except Exception:
                pass

    if sel_tracks:
        candidates = [t for t in straight if t.id.value in sel_tracks]
        scope = f"{len(candidates)} pistas seleccionadas"
    else:
        candidates = list(straight)
        scope = "toda la placa" if not sel_pads else f"pistas de {len(sel_pads)} pads seleccionados"
    if sel_pads and not sel_tracks:
        pads_in_scope = [p for p in pads if p.id.value in sel_pads]
    else:
        pads_in_scope = pads

    skipped_locked = 0
    work = []
    for t in candidates:
        if getattr(t, "locked", False):
            skipped_locked += 1
            continue
        work.append(t)

    dbg(f"alcance={scope} candidatas={len(candidates)} a_revisar={len(work)} bloqueadas={skipped_locked} pads_en_alcance={len(pads_in_scope)}")
    if not work or not pads_in_scope:
        log(f"Rebaba Zero: nada que revisar ({scope}).")
        return []

    # ---- contornos de pads por capa (solo pads con cobre en esa capa)
    layers = sorted({t.layer for t in work})
    pad_by_id = {p.id.value: p for p in pads_in_scope}
    present = pads_present_on(board, pads_in_scope, layers)
    pad_grid = {}
    for layer in layers:
        on_layer = pads_in_scope if present is None else [
            p for p in pads_in_scope if p.id.value in present.get(layer, ())]
        polys = fetch_pad_polygons(board, on_layer, layer) if on_layer else {}
        dbg(f"capa {layer}: pads presentes={'?' if present is None else len(on_layer)} contornos={len(polys)}")
        g = Grid()
        for pid, pts in polys.items():
            b = bbox(pts)
            g.add(b, (pad_by_id[pid], pts, b))
        pad_grid[layer] = g

    # ---- cobre vecino (para no romper uniones que dependen del extremo)
    track_grid = defaultdict(Grid)
    for t in all_tracks:
        segs, r, ends = track_shape(t)
        b = bbox([p for s in segs for p in s])
        b = (b[0] - r, b[1] - r, b[2] + r, b[3] + r)
        track_grid[t.layer].add(b, (t, segs, r, ends))
    via_grid = Grid()
    for v in vias:
        p = xy(v.position)
        rv = via_radius(v)
        via_grid.add((p[0] - rv, p[1] - rv, p[0] + rv, p[1] + rv), (p, rv))

    def pads_at(layer, p, net_name):
        hits = []
        for pad, pts, b in pad_grid[layer].query(p):
            if not in_bbox(b, p):
                continue
            if pad.net.name != net_name:
                continue
            if point_in_polygon(pts, p):
                hits.append((pad, pts))
        return hits

    def endpoint_is_safe(track, p, pad_pts):
        """El extremo se puede mover si nada depende de el para conectarse."""
        for vp, rv in via_grid.query(p):
            if math.hypot(p[0] - vp[0], p[1] - vp[1]) <= rv:
                return False  # via en el pad: no se toca
        for other, segs, r, ends in track_grid[track.layer].query(p):
            if other.id.value == track.id.value:
                continue
            if not any(dist_point_segment(p, a, b) <= r for a, b in segs):
                continue
            # La otra pista toca este extremo; si ella misma llega al pad,
            # el pad las sigue uniendo.  Si no, mover el extremo la soltaria.
            if not any(point_in_polygon(pad_pts, q) for q in ends):
                return False
        return True

    modified = []
    limited = 0
    stats = defaultdict(int)
    detail = bool(sel_tracks) or len(work) <= 20
    for t in work:
        changed = False
        for which in ("end", "start"):
            e = xy(t.end if which == "end" else t.start)
            s = xy(t.start if which == "end" else t.end)
            hits = pads_at(t.layer, e, t.net.name)
            if detail:
                near = [(pad.number, pad.net.name, point_in_polygon(pts, e))
                        for pad, pts, b in pad_grid[t.layer].query(e) if in_bbox(b, e)]
                dbg(f"  pista {t.id.value[-6:]} {which}: e=({e[0]/1e6:.4f},{e[1]/1e6:.4f}) s=({s[0]/1e6:.4f},{s[1]/1e6:.4f}) "
                    f"ancho={t.width/1e6:.4f} capa={t.layer} red='{t.net.name}' pads_cerca={near}")
            if not hits:
                stats["extremo_sin_pad"] += 1
                continue
            stats["extremo_en_pad"] += 1
            results = []
            ok = True
            for pad, pts in hits:
                if not endpoint_is_safe(t, e, pts):
                    stats["inseguro"] += 1
                    if detail:
                        dbg("    -> no seguro (via u otra pista depende del extremo)")
                    ok = False
                    break
                res = solve_trim(s, e, float(t.width), pts)
                if res is None:  # en alguno de los pads no hay rebaba
                    stats["sin_rebaba"] += 1
                    if detail:
                        b = bbox(pts)
                        dbg(f"    -> sin rebaba; pad {pad.number} bbox=({b[0]/1e6:.4f},{b[1]/1e6:.4f})-({b[2]/1e6:.4f},{b[3]/1e6:.4f}) puntos={len(pts)}")
                    ok = False
                    break
                results.append(res)
            if not ok or not results:
                continue
            stats["recortado"] += 1
            # Con pads encimados, el que pide menos recorte.
            best = max(results, key=lambda r: math.hypot(r.point[0] - s[0], r.point[1] - s[1]))
            new = Vector2.from_xy(int(round(best.point[0])), int(round(best.point[1])))
            if which == "end":
                t.end = new
            else:
                t.start = new
            limited += int(best.limited)
            changed = True
        if changed:
            modified.append(t)

    dbg("conteo: " + ", ".join(f"{k}={v}" for k, v in sorted(stats.items())))
    if not modified:
        log(f"Rebaba Zero: sin rebabas ({scope}).")
        return []

    label = f"{UNDO_LABEL}: {len(modified)} pista" + ("s" if len(modified) != 1 else "")
    commit = board.begin_commit()
    try:
        board.update_items(modified)
    except Exception:
        board.drop_commit(commit)
        raise
    board.push_commit(commit, label)

    try:
        board.clear_selection()
        board.add_to_selection(modified)
    except Exception:
        pass

    extra = []
    if limited:
        extra.append(f"{limited} con pista mucho más ancha que el pad (se dejó traslape mínimo)")
    if skipped_locked:
        extra.append(f"{skipped_locked} bloqueadas sin tocar")
    log(f"{label} ({scope})" + ("; " + "; ".join(extra) if extra else ""))
    return modified


def main():
    import datetime
    import traceback
    dbg(f"Rebaba Zero {datetime.datetime.now():%Y-%m-%d %H:%M:%S}  python {sys.version.split()[0]}")
    try:
        import kipy
        dbg(f"kicad-python {getattr(kipy, '__version__', '?')}")
        for k in ("KICAD_API_SOCKET", "KICAD_API_TOKEN", "TEMP", "TMP", "USERPROFILE"):
            v = os.environ.get(k)
            dbg(f"env {k}={'(no definido)' if v is None else ('(definido)' if k == 'KICAD_API_TOKEN' else v)}")
        kicad = KiCad(client_name="rebaba-zero", timeout_ms=20000)
        try:
            dbg(f"KiCad {kicad.get_version()}")
        except Exception as ex:
            dbg(f"get_version fallo: {ex!r}")
        board = kicad.get_board()
        run(board, log=dbg)
    except Exception:
        dbg(traceback.format_exc())
        raise
    finally:
        try:
            with open(LOG_PATH, "w", encoding="utf-8") as f:
                f.write("\n".join(_LOG) + "\n")
        except Exception:
            pass


if __name__ == "__main__":
    main()
