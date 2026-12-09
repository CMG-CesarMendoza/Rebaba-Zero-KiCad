"""Integration test of the plugin on a simulated board built from real
kicad-python (protobuf) objects, without KiCad running."""
import math
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "plugins"))


from kipy.board_types import Pad, Track, Via, ArcTrack  # noqa: E402
from kipy.geometry import Vector2  # noqa: E402
from kipy.proto.board import board_commands_pb2  # noqa: E402
from kipy.proto.board.board_types_pb2 import BoardLayer  # noqa: E402
from kipy.proto.common.types import DocumentSpecifier  # noqa: E402

import rebaba_zero as rz  # noqa: E402
from helpers import MM, rect, circle  # noqa: E402

_next = [0]


def kiid():
    _next[0] += 1
    return f"00000000-0000-0000-0000-{_next[0]:012d}"


def mk_track(s, e, w, net, layer=BoardLayer.BL_F_Cu, locked=False):
    t = Track()
    t.proto.id.value = kiid()
    t.start = Vector2.from_xy(int(s[0]), int(s[1]))
    t.end = Vector2.from_xy(int(e[0]), int(e[1]))
    t.width = int(w)
    t.layer = layer
    t.proto.net.name = net
    if locked:
        t.locked = True
    return t


def mk_pad(center, net, poly_by_layer):
    p = Pad()
    p.proto.id.value = kiid()
    p.position = Vector2.from_xy(int(center[0]), int(center[1]))
    p.proto.net.name = net
    return p, poly_by_layer


def mk_via(pos, d, net):
    v = Via()
    v.proto.id.value = kiid()
    v.position = Vector2.from_xy(int(pos[0]), int(pos[1]))
    v.proto.net.name = net
    v.diameter = int(d)
    return v


class FakeClient:
    def __init__(self, board):
        self.board = board
        self.calls = 0

    def send(self, cmd, resp_type):
        self.calls += 1
        if isinstance(cmd, board_commands_pb2.CheckPadstackPresenceOnLayers):
            assert resp_type is board_commands_pb2.PadstackPresenceResponse
            resp = board_commands_pb2.PadstackPresenceResponse()
            for iid in cmd.items:
                for layer in cmd.layers:
                    e = resp.entries.add()
                    e.item.value = iid.value
                    e.layer = layer
                    e.presence = (board_commands_pb2.PadstackPresence.PSP_PRESENT
                                  if layer in self.board.polys.get(iid.value, {})
                                  else board_commands_pb2.PadstackPresence.PSP_NOT_PRESENT)
            return resp
        assert isinstance(cmd, board_commands_pb2.GetPadShapeAsPolygon), type(cmd)
        assert resp_type is board_commands_pb2.PadShapeAsPolygonResponse
        resp = board_commands_pb2.PadShapeAsPolygonResponse()
        for pid in cmd.pads:
            layer_polys = self.board.polys.get(pid.value, {})
            # Like real KiCad: returns the shape even if the pad is not on that layer.
            poly = layer_polys.get(cmd.layer) or next(iter(layer_polys.values()), None)
            if poly is None:
                continue
            resp.pads.add().value = pid.value
            pw = resp.polygons.add()
            for x, y in poly:
                n = pw.outline.nodes.add()
                n.point.x_nm = int(round(x))
                n.point.y_nm = int(round(y))
            pw.outline.closed = True
        return resp


class FakeBoard:
    def __init__(self):
        self.tracks, self.vias, self.pads, self.polys = [], [], [], {}
        self.selection = []
        self.client = FakeClient(self)
        self.document = DocumentSpecifier()
        self.committed = None
        self.label = None
        self.dropped = False
        self.new_selection = None

    def add_pad(self, center, net, layer_polys):
        p, polys = mk_pad(center, net, layer_polys)
        self.pads.append(p)
        self.polys[p.id.value] = polys
        return p

    def get_tracks(self):
        return [type(t)(t.proto) for t in self.tracks]  # copies, like the real API

    def get_vias(self):
        return list(self.vias)

    def get_pads(self):
        return list(self.pads)

    def get_selection(self, types=None):
        return [type(i)(i.proto) for i in self.selection]

    def begin_commit(self):
        return "commit-1"

    def update_items(self, items):
        self.committed = items
        return items

    def push_commit(self, commit, message=""):
        self.label = message

    def drop_commit(self, commit):
        self.dropped = True

    def clear_selection(self):
        self.new_selection = []

    def add_to_selection(self, items):
        self.new_selection = list(items)


def by_id(items, t):
    return next(i for i in items if i.id.value == t.id.value)


F = BoardLayer.BL_F_Cu
B = BoardLayer.BL_B_Cu
logs = []

# ------------------------------------------------------------------ board 1
b = FakeBoard()
# SMD pad from the screenshot (F.Cu only)
padA = b.add_pad((0, 0), "+3V3", {F: rect(0, 0, 1.4 * MM, 3.3 * MM)})
tA = mk_track((6 * MM, 0), (0, 0), 2.8 * MM, "+3V3")                 # has a burr
tThin = mk_track((0, -6 * MM), (0, -0.5 * MM), 0.25 * MM, "+3V3")    # thin: nothing
# round THT pad on both layers
padB = b.add_pad((10 * MM, 0), "GND", {F: circle(10 * MM, 0, 0.5 * MM), B: circle(10 * MM, 0, 0.5 * MM)})
tB = mk_track((10 * MM, 5 * MM), (10 * MM, -0.3 * MM), 0.8 * MM, "GND", layer=B)  # on B.Cu
# pad with a via in the center: left alone
padC = b.add_pad((20 * MM, 0), "VBUS", {F: rect(20 * MM, 0, 1.0 * MM, 1.0 * MM)})
tC = mk_track((25 * MM, 0), (20 * MM, 0), 1.6 * MM, "VBUS")
b.vias.append(mk_via((20 * MM, 0), 0.6 * MM, "VBUS"))
# different net (DRC error): left alone
padD = b.add_pad((30 * MM, 0), "SIG", {F: rect(30 * MM, 0, 1.0 * MM, 1.0 * MM)})
tD = mk_track((35 * MM, 0), (30 * MM, 0), 1.6 * MM, "OTRA")
# locked: left alone
padE = b.add_pad((40 * MM, 0), "SW", {F: rect(40 * MM, 0, 1.0 * MM, 1.0 * MM)})
tE = mk_track((45 * MM, 0), (40 * MM, 0), 1.6 * MM, "SW", locked=True)
# T: a track that ends on the body of another inside the pad, and the other
# crosses the pad without ending in it -> the end is not safe
padF = b.add_pad((50 * MM, 0), "T", {F: rect(50 * MM, 0, 1.0 * MM, 1.0 * MM)})
tF = mk_track((55 * MM, 0), (50 * MM, 0), 1.6 * MM, "T")
tPass = mk_track((50 * MM, -5 * MM), (50 * MM, 5 * MM), 0.3 * MM, "T")
# two tracks reaching the same pad point from opposite sides: both get trimmed
padG = b.add_pad((60 * MM, 0), "DUO", {F: rect(60 * MM, 0, 1.0 * MM, 2.0 * MM)})
tG1 = mk_track((65 * MM, 0), (60 * MM, 0), 1.2 * MM, "DUO")
tG2 = mk_track((55.5 * MM, 0), (60 * MM, 0), 1.2 * MM, "DUO")
# short pad-to-pad track: burr at both ends
padH1 = b.add_pad((70 * MM, 0), "BR", {F: rect(70 * MM, 0, 0.6 * MM, 1.2 * MM)})
padH2 = b.add_pad((72 * MM, 0), "BR", {F: rect(72 * MM, 0, 0.6 * MM, 1.2 * MM)})
tH = mk_track((70 * MM, 0), (72 * MM, 0), 1.0 * MM, "BR")
# arc: ignored as a candidate
arc = ArcTrack()
arc.proto.id.value = kiid()
arc.start = Vector2.from_xy(80 * MM, 0)
arc.mid = Vector2.from_xy(81 * MM, 1 * MM)
arc.end = Vector2.from_xy(82 * MM, 0)
arc.width = 1 * MM
arc.layer = F
arc.proto.net.name = "ARC"

# B.Cu track ending "under" an SMD pad that only exists on F.Cu: left alone
padI = b.add_pad((90 * MM, 0), "BOT", {F: rect(90 * MM, 0, 1.0 * MM, 1.0 * MM)})
tI = mk_track((95 * MM, 0), (90 * MM, 0), 1.6 * MM, "BOT", layer=B)

b.tracks = [tA, tThin, tB, tC, tD, tE, tF, tPass, tG1, tG2, tH, arc, tI]

mod = rz.run(b, log=logs.append)
mod_ids = {t.id.value for t in mod}
print(logs[-1])
assert b.label and b.label.startswith("Rebaba Zero: "), b.label
assert not b.dropped

expect = {tA.id.value, tB.id.value, tG1.id.value, tG2.id.value, tH.id.value}
assert mod_ids == expect, f"modified {mod_ids ^ expect}"
assert {t.id.value for t in b.new_selection} == expect

nA = by_id(mod, tA)
assert (nA.end.x, nA.end.y) == (700_000, 0), nA.end
assert (nA.start.x, nA.start.y) == (6 * MM, 0)
nB = by_id(mod, tB)
assert nB.layer == B and abs(nB.end.y + 100_000) <= 500, nB.end  # edge -0.5 + r 0.4 = -0.1 mm
nG1, nG2 = by_id(mod, tG1), by_id(mod, tG2)
assert nG1.end.x == 60_100_000 and nG2.end.x == 59_900_000, (nG1.end, nG2.end)
nH = by_id(mod, tH)
assert (nH.start.x, nH.end.x) == (70_200_000, 71_800_000), (nH.start, nH.end)
print("OK  board 1: exactly the 5 expected tracks trimmed, correct values")

# ------------------------------------------------------------------ selection
b2 = FakeBoard()
p1 = b2.add_pad((0, 0), "N", {F: rect(0, 0, 1.4 * MM, 3.3 * MM)})
p2 = b2.add_pad((10 * MM, 0), "N", {F: rect(10 * MM, 0, 1.4 * MM, 3.3 * MM)})
s1 = mk_track((6 * MM, 0), (0, 0), 2.8 * MM, "N")
s2 = mk_track((16 * MM, 0), (10 * MM, 0), 2.8 * MM, "N")
b2.tracks = [s1, s2]
b2.selection = [s2]
mod = rz.run(b2, log=logs.append)
assert [t.id.value for t in mod] == [s2.id.value], "should only touch the selected track"
b2.selection = [p1]
mod = rz.run(b2, log=logs.append)
assert [t.id.value for t in mod] == [s1.id.value], "should only touch the track of the selected pad"
arc = ArcTrack()
arc.proto.id.value = kiid()
arc.start = Vector2.from_xy(int(20 * MM), 0)
arc.mid = Vector2.from_xy(int(21 * MM), int(1 * MM))
arc.end = Vector2.from_xy(int(22 * MM), 0)
arc.width = int(0.25 * MM)
arc.layer = F
arc.proto.net.name = "N"
b2.tracks = [s1, s2, arc]
b2.selection = [arc]
mod = rz.run(b2, log=logs.append)
assert mod == [], "a selection made only of arcs must not fall back to the whole board"
print("OK  scope by track and pad selection")

# ------------------------------------------------------------------ idempotence
b3 = FakeBoard()
b3.add_pad((0, 0), "N", {F: rect(0, 0, 1.4 * MM, 3.3 * MM)})
b3.tracks = [mk_track((6 * MM, 0), (0, 0), 3.0 * MM, "N")]
mod = rz.run(b3, log=logs.append)
assert len(mod) == 1
b3.tracks = mod
b3.label = None
mod2 = rz.run(b3, log=logs.append)
assert mod2 == [] and b3.label is None, "a second click must change nothing"
print("OK  second click changes nothing; last message:", logs[-1])

# ------------------------------------------------------------------ outline with arcs (like a real roundrect)
b4 = FakeBoard()
padR = b4.add_pad((0, 0), "R", {})
b4.tracks = [mk_track((5 * MM, 0), (0, 0), 1.0 * MM, "R")]


_orig_send = b4.client.send


def send_arc(cmd, resp_type):
    if isinstance(cmd, board_commands_pb2.CheckPadstackPresenceOnLayers):
        b4.polys[padR.id.value] = {F: [(0, 0)]}
        return _orig_send(cmd, resp_type)
    resp = board_commands_pb2.PadShapeAsPolygonResponse()
    for pid in cmd.pads:
        resp.pads.add().value = pid.value
        pw = resp.polygons.add()
        w, h, rr = 0.6 * MM, 1.2 * MM, 0.15 * MM   # roundrect 0.6 x 1.2, r 0.15
        hw, hh = w / 2, h / 2
        corners = [((hw - rr, -hh + rr), -90), ((hw - rr, hh - rr), 0), ((-hw + rr, hh - rr), 90),
                   ((-hw + rr, -hh + rr), 180)]
        for (cx, cy), a0 in corners:
            a1 = a0 + 90
            am = a0 + 45
            n = pw.outline.nodes.add()
            n.arc.start.x_nm = int(cx + rr * math.cos(math.radians(a0)))
            n.arc.start.y_nm = int(cy + rr * math.sin(math.radians(a0)))
            n.arc.mid.x_nm = int(cx + rr * math.cos(math.radians(am)))
            n.arc.mid.y_nm = int(cy + rr * math.sin(math.radians(am)))
            n.arc.end.x_nm = int(cx + rr * math.cos(math.radians(a1)))
            n.arc.end.y_nm = int(cy + rr * math.sin(math.radians(a1)))
        pw.outline.closed = True
    return resp


b4.client.send = send_arc
mod = rz.run(b4, log=logs.append)
assert len(mod) == 1
# axis: pad from -0.3 to 0.3 in x, r=0.5 -> does not fit; tip at x=-0.3 -> end at x=0.2
assert abs(mod[0].end.x - 200_000) <= 50, mod[0].end
print("OK  outline with arc nodes:", mod[0].end)

print("\nAll integration tests passed.")

