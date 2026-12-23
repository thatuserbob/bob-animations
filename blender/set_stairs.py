"""Six-floor stairwell up to flat 6B.

    import set_stairs
    col = set_stairs.build(scene, "grey")    # collection "Stairs"
    set_stairs.apply_mood(scene)             # near-black cool world (build() never touches the world)

Per floor f (level 3f): landing, flight A climbs towards -Y on the left (x < 0) to a half landing,
flight B climbs back towards +Y on the right to the next floor, round an open well.
Geometry is written in the animatic's three.js axes (see set_lane.py). Everything exported below
is in Blender coordinates. Headings are rotation_euler.z for a character whose front is -Y; they
keep counting up (one full turn per floor), so they can be keyed directly.

Test render:  blender -b --factory-startup --python set_stairs.py [-- 10]
"""

import math
import os
import sys
import time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from set_lane import (HALF, Geo, lamp, mat, new_collection, polyline, put, report, set_world,  # noqa: E402
                      stand_in, test_scene, test_shots, v3, xf)

# ---------- layout ----------
FLOOR = 3.0
TOP = 6  # Bob's floor
RISE = FLOOR / 18
TREAD = 0.27
RUN = 9 * TREAD  # 2.43, one flight
CORE_X = 1.4  # inner half width
FLIGHT_X = 0.8  # he climbs at x = -0.8 (flight A) and +0.8 (flight B)
STEP_IN, STEP_OUT = 0.3, CORE_X  # each flight runs from the well to the wall
RAIL_X = 0.32
_FRONT, _BACK = -1.55, 4.05  # three.js z of the door wall and the window wall

# ---------- exported (Blender coordinates) ----------


def step_edges():
    """All 108 steps from the bottom: floor, flight, index 0-8, `edge` = middle of the nosing (z is the
    tread surface), `centre` = middle of the tread, `climb` = direction of travel."""
    out = []
    for f in range(TOP):
        for flight, x, z0, s in (("A", -FLIGHT_X, 0, 1), ("B", FLIGHT_X, RUN, -1)):
            base = f * FLOOR + (FLOOR / 2 if flight == "B" else 0)
            for i in range(9):
                y = base + (i + 1) * RISE
                out.append({"floor": f, "flight": flight, "index": i, "edge": v3((x, y, z0 + s * i * TREAD)),
                            "centre": v3((x, y, z0 + s * (i + 0.5) * TREAD)), "climb": Vector((0, -s, 0))})
    return out


STEP_EDGES = step_edges()


def _route():
    pts, first = [(0.1, 0, _FRONT + 0.2), (-FLIGHT_X, 0, -0.42)], []
    for f in range(TOP):
        y, h = f * FLOOR, f * FLOOR + FLOOR / 2
        if f:
            pts.append((-0.8, y, -0.35))
        first.append(len(pts))
        pts += [(-0.8, y, -0.05), (-0.8, h, RUN), (-0.8, h, 3.2), (0.8, h, 3.2), (0.8, h, RUN), (0.8, y + FLOOR, 0)]
        if f < TOP - 1:
            pts.append((0.8, y + FLOOR, -0.35))
    return pts + [(0.75, TOP * FLOOR, -0.75), (0.72, TOP * FLOOR, _FRONT + 0.62)], first


_pts, _first = _route()
_at, ROUTE_LENGTH, _dist = polyline(_pts)
ROUTE_POINTS = [v3(p) for p in _pts]
ROUTE_DISTANCES = _dist  # distance of each route point
D_FOOT = _dist[1]  # foot of the first flight
D_FLIGHT = [_dist[i] for i in _first]  # first step of flight A on floors 0-5
D_TOP_STEP = _dist[-3]  # top of the last flight, on the sixth floor
SPEED = 0.75  # the animatic's pace, metres of route per second


def _heading(d):
    a, b = _at(d - 0.35), _at(d + 0.35)
    return math.atan2(b.x - a.x, b.z - a.z)


_turns = [_heading(0)]
for _i in range(1, int(ROUTE_LENGTH / 0.05) + 2):
    _h = _heading(_i * 0.05)
    _turns.append(_h + math.tau * round((_turns[-1] - _h) / math.tau))


def route(distance):
    """(position, heading) along the climb. Between steps the position runs on the slope through the
    nosings, so use STEP_EDGES (or foot_z) to place feet."""
    d = min(max(distance, 0.0), ROUTE_LENGTH)
    h = _heading(d)
    return v3(_at(d)), h + math.tau * round((_turns[round(d / 0.05)] - h) / math.tau)


def foot_z(x, y, near_z):
    """Height of the tread or landing under (x, y) nearest to near_z."""
    z = -y
    if z < 0:
        level = 0.0
    elif z > RUN:
        level = FLOOR / 2
    else:
        level = (math.floor(z / TREAD) + 1) * RISE if x < 0 else FLOOR / 2 + (math.floor((RUN - z) / TREAD) + 1) * RISE
    k = round((near_z - level) / FLOOR)
    return level + FLOOR * min(max(k, 0), TOP)


DOOR_6B = v3((0.7, TOP * FLOOR, _FRONT + 0.1))  # floor at the middle of the door
DOOR_6B_NORMAL = Vector((0, -1, 0))  # out of the flat, onto the landing
DOOR_6B_HINGE = v3((0.24, TOP * FLOOR, _FRONT + 0.06))  # object "Door_6B": rotation_euler.z 0 shut, + swings into the flat
GRILLE_6B_HINGE = v3((0.23, TOP * FLOOR, _FRONT + 0.16))  # object "Grille_6B": 0 shut, negative swings onto the landing
GRILLE_OPEN = -1.6
DOOR_OPEN = 1.4
ARRIVE = v3(_pts[-1])  # end of the route, facing 6B. Inside the grille's swing (radius 0.95)
CLEAR_OF_GRILLE = v3((0.95, TOP * FLOOR, -0.42))  # nearest easy spot outside that swing


# ---------- pieces ----------
CREAM, DADO, RAIL = "#e2d6bc", "#6e2c28", "#3a1f22"


def label(name, text, size, color="#7a1f1f"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size = text, size
    cu.align_x = cu.align_y = "CENTER"
    cu.materials.append(mat(color))
    return cu


def text_on_wall(col, name, text, size, p, yaw=0.0):
    # text lies in its local XY plane: stand it up, then face three.js +z turned by yaw
    ob = put(col, name, label(name, text, size))
    ob.location, ob.rotation_euler = v3(p), (HALF, 0, yaw)


def flight_mesh():
    """Flight A at floor level 0. Flight B is the same mesh turned half round."""
    g, x, w, rx = Geo(), -(STEP_IN + STEP_OUT) / 2, STEP_OUT - STEP_IN, -RAIL_X
    tread, riser, nose, rail = mat("#a49a8c", 0.45), mat("#8f877a"), mat("#3d3833", 0.6), mat(RAIL, 0.5)
    slope, ln = math.atan2(FLOOR / 2, RUN), math.hypot(RUN, FLOOR / 2)
    for i in range(9):
        top, zc = (i + 1) * RISE, (i + 0.5) * TREAD
        g.box((x, top - 0.02, zc), (w, 0.04, TREAD), tread)
        g.box((x, top - 0.019, zc - TREAD / 2 + 0.02), (w, 0.04, 0.04), nose)
        g.box((x, top - RISE / 2 - 0.02, zc - TREAD / 2 + 0.018), (w, RISE - 0.04, 0.03), riser)
        g.box((rx, top + 0.45, zc), (0.018, 0.9, 0.018), rail)
    mid = FLOOR / 4
    g.box((x, mid - 0.18, RUN / 2), (w, 0.16, ln), mat("#cfc4ac"), (-slope, 0, 0))
    g.box((rx, mid + 0.95, RUN / 2), (0.05, 0.04, ln + 0.1), rail, (-slope, 0, 0))
    # dado: a sheared strip, so its ends stay plumb and meet the landings' dados
    d = -CORE_X + 0.004
    g.add([(d, 0, 0), (d, FLOOR / 2, RUN), (d, FLOOR / 2 + 1.1, RUN), (d, 1.1, 0)], [(0, 1, 2, 3)], mat(DADO, 0.6))
    return g.mesh("flight")


def grille_parts(g, x0):
    """Steel door grille from x0 (hinge side) to x0 + 0.94."""
    m = mat(RAIL, 0.5)
    for y in (0.04, 1.05, 2.08):
        g.box((x0 + 0.47, y, 0), (0.94, 0.04, 0.03), m)
    for i in range(9):
        g.box((x0 + 0.02 + i * 0.1125, 1.06, 0), (0.018, 2.06, 0.018), m)
    g.box((x0 + 0.89, 1.02, 0.04), (0.05, 0.06, 0.025), mat("#c9ad64", 0.25))


def door_parts(g, x0):
    """Timber door from x0 (hinge side) to x0 + 0.92."""
    g.box((x0 + 0.46, 1.05, 0), (0.92, 2.1, 0.05), mat("#6a3f24", 0.55))
    for y in (0.55, 1.5):
        g.box((x0 + 0.46, y, 0.028), (0.7, 0.7, 0.01), mat("#5a341d", 0.6))
    g.ball((x0 + 0.82, 1, 0.045), 0.03, mat("#c9ad64", 0.25))


def frame_parts(g):
    m = mat("#e0d6c2", 0.8)
    for s in (-1, 1):
        g.box((s * 0.5, 1.07, -0.03), (0.08, 2.2, 0.1), m)
    g.box((0, 2.21, -0.03), (1.08, 0.08, 0.1), m)
    g.box((0, 2.42, -0.095), (0.34, 0.2, 0.01), mat("#e7dfcf"))


def build(scene, detail="grey"):
    """Build the stairwell in collection "Stairs". detail="full" currently gives the grey set."""
    col = new_collection(scene, "Stairs")
    cream, dado, rail = mat(CREAM), mat(DADO, 0.6), mat(RAIL, 0.5)
    terr, white, glow = mat("#a49a8c", 0.45), mat("#e9e4d8"), mat("#ffd79a", 0.5, 12)
    H, zm, zl = (TOP + 1) * FLOOR, (_FRONT + _BACK) / 2, _BACK - _FRONT
    top = TOP * FLOOR

    g = Geo()  # shell, with a doorway cut for 6B (x 0.24..1.16) and a dark lobby behind it
    for s in (-1, 1):
        g.box((s * (CORE_X + 0.05), H / 2, zm), (0.1, H, zl), cream)
    z = _FRONT - 0.05
    g.box((0, top / 2, z), (2 * CORE_X + 0.2, top, 0.1), cream)
    g.box(((0.24 - CORE_X) / 2, (top + H) / 2, z), (CORE_X + 0.24, FLOOR, 0.1), cream)
    g.box(((1.16 + CORE_X) / 2, (top + H) / 2, z), (CORE_X - 1.16, FLOOR, 0.1), cream)
    g.box((0.7, top + 2.55, z), (0.92, 0.9, 0.1), cream)
    g.box((0, H / 2, _BACK + 0.05), (2 * CORE_X + 0.2, H, 0.1), cream)
    g.box((0, H + 0.08, zm), (2 * CORE_X + 0.2, 0.16, zl + 0.2), mat("#bdb29a"))
    g.box((0, -0.1, zm), (2 * CORE_X + 0.2, 0.18, zl + 0.2), mat("#8f877a", 0.6))  # ground under the first flight
    dark, zb = mat("#0d0c10", 1), _FRONT - 0.1
    g.box((0.7, top - 0.05, zb - 0.6), (1.1, 0.1, 1.2), dark)
    g.box((0.7, top + 2.2, zb - 0.6), (1.1, 0.1, 1.2), dark)
    g.box((0.7, top + 1.1, zb - 1.2), (1.1, 2.3, 0.05), dark)
    for x in (0.12, 1.28):
        g.box((x, top + 1.1, zb - 0.6), (0.06, 2.3, 1.2), dark)
    put(col, "shell", g.mesh("shell"))

    g = Geo()  # floor landing, origin at floor level
    g.box((0, -0.075, _FRONT / 2), (2 * CORE_X, 0.15, -_FRONT), terr)
    for s in (-1, 1):
        g.plane((s * (CORE_X - 0.004), 0.55, _FRONT / 2), -_FRONT, 1.1, dado, (0, -s * HALF, 0))
    g.box((0, 0.95, 0.02), (0.66, 0.04, 0.05), rail)
    for x in (-0.2, 0, 0.2):
        g.box((x, 0.47, 0.02), (0.018, 0.9, 0.018), rail)
    g.box((0, FLOOR - 0.2, -0.75), (0.1, 0.08, 0.1), white)
    g.box((CORE_X - 0.004, 1.75, -0.55), (0.004, 0.44, 0.7), mat("#e7dcc4"))
    landing = g.mesh("landing")

    g = Geo()  # what every upper floor has at the flats
    for x, w in ((-CORE_X + 0.08, 0.16), (0, 0.32), (CORE_X - 0.08, 0.16)):
        g.plane((x, 0.55, _FRONT + 0.004), w, 1.1, dado)
    for x in (-0.7, 0.7):
        g.box((x, 0.006, _FRONT + 0.5), (0.75, 0.012, 0.45), mat("#6a4a2a" if x < 0 else "#2c3e5a", 1))
        g.at = xf((x, 0, _FRONT + 0.1))
        frame_parts(g)
        g.at = xf()
    g.box((-CORE_X + 0.06, 1.75, -0.9), (0.12, 0.34, 0.26), mat("#d9d2c0", 0.6))
    g.box((-CORE_X + 0.121, 1.8, -0.9), (0.004, 0.1, 0.14), mat("#1d2a24", 0.1))
    for i, c in enumerate(("#1a1a1a", "#c8202a", "#e8e6e0")):
        g.box((-1.15 + i * 0.13, 0.035, _FRONT + 0.75 + i % 2 * 0.05), (0.09, 0.07, 0.26), mat(c, 0.6))
    fronts = g.mesh("flat_fronts")

    g = Geo()
    g.at = xf((0, 0, -0.04))
    door_parts(g, -0.46)
    g.at = xf((0, 0, 0.06))
    grille_parts(g, -0.47)
    shut_door = g.mesh("flat_door")

    g = Geo()  # half landing, origin at its floor level
    g.box((0, -0.075, (RUN + _BACK) / 2), (2 * CORE_X, 0.15, _BACK - RUN), terr)
    g.box((0, 0.95, RUN - 0.02), (0.66, 0.04, 0.05), rail)
    for x in (-0.2, 0, 0.2):
        g.box((x, 0.47, RUN - 0.02), (0.018, 0.9, 0.018), rail)
    g.plane((0, 0.55, _BACK - 0.004), 2 * CORE_X, 1.1, dado, (0, math.pi, 0))
    for s in (-1, 1):
        g.plane((s * (CORE_X - 0.004), 0.55, (RUN + _BACK) / 2), _BACK - RUN, 1.1, dado, (0, -s * HALF, 0))
    g.plane((0, 1.75, _BACK - 0.01), 1.2, 0.95, mat("#141a2a", 0.2, 0.8, "#3a5288"), (0, math.pi, 0))
    g.grille((0, 1.75, _BACK - 0.04), 1.2, 0.95, rail)
    half = g.mesh("half_landing")

    g = Geo()
    g.ball((0, 0, 0), 0.04, glow)
    bulb = g.mesh("bulb")
    flight = flight_mesh()
    names = ("GROUND", "1ST", "2ND", "3RD", "4TH", "5TH", "6TH")

    for f in range(TOP + 1):
        y = f * FLOOR
        put(col, f"landing_{f}", landing, xf((0, y, 0)))
        text_on_wall(col, f"floor_no_{f}", f"{f}", 0.24, (CORE_X - 0.008, y + 1.81, -0.55), -HALF)
        text_on_wall(col, f"floor_name_{f}", f"{names[f]} FLOOR", 0.085, (CORE_X - 0.008, y + 1.62, -0.55), -HALF)
        put(col, f"bulb_{f}", bulb, xf((0, y + FLOOR - 0.27, -0.75))).visible_shadow = False
        lamp(col, f"Stairs_Bulb_{f}", "POINT", (0, y + FLOOR - 0.35, -0.75), "#ffb566", 95 if f == TOP else 48)
        if f:
            put(col, f"flat_fronts_{f}", fronts, xf((0, y, 0)))
            for x, k in ((-0.7, "A"), (0.7, "B")):
                text_on_wall(col, f"flat_no_{f}{k}", f"{f}{k}", 0.13, (x, y + 2.42, _FRONT + 0.012))
                if (f, k) != (TOP, "B"):
                    put(col, f"flat_door_{f}{k}", shut_door, xf((x, y, _FRONT + 0.1)))
        if f < TOP:
            h = y + FLOOR / 2
            put(col, f"flight_{f}A", flight, xf((0, y, 0)))
            put(col, f"flight_{f}B", flight, xf((0, h, RUN), (0, math.pi, 0)))
            put(col, f"half_landing_{f}", half, xf((0, h, 0)))
            put(col, f"half_bulb_{f}", bulb, xf((0.55, y + FLOOR - 0.27, 3.6))).visible_shadow = False
            lamp(col, f"Stairs_HalfBulb_{f}", "POINT", (0.55, y + FLOOR - 0.35, 3.6), "#ffb566", 22)
            lamp(col, f"Stairs_Window_{f}", "AREA", (0, h + 1.75, _BACK - 0.08), "#6f93e6", 7, (0, h + 1.2, 0), 1.0)

    # ground floor: the night outside the entry passage
    g = Geo()
    g.plane((0, 1.3, _FRONT + 0.006), 2.2, 2.6, mat("#0d0c10", 0.8, 0.5, "#2a3c68"))
    put(col, "entry_dark", g.mesh("entry_dark"))
    lamp(col, "Stairs_Entry", "AREA", (0, 1.5, _FRONT + 0.03), "#6f93e6", 8, (0, 1.0, 2), 1.6)

    # 6B opens: timber door into the flat, grille onto the landing, both with their origin on the hinge
    g = Geo()
    door_parts(g, 0)
    put(col, "Door_6B", g.mesh("Door_6B")).location = DOOR_6B_HINGE
    g = Geo()
    grille_parts(g, 0)
    put(col, "Grille_6B", g.mesh("Grille_6B")).location = GRILLE_6B_HINGE

    # throws a figure's shadow from the stairs onto the wall by 6B; off until a shot raises it
    ob = lamp(col, "Stairs_ShadowSpot", "SPOT", (0.75, top + 0.35, 3.4), "#ffc07a", 0, (0.45, top + 1.5, _FRONT), 0.04, spot_size=1.1, spot_blend=0.3)
    ob["shot_watts"] = 700.0
    return col


def apply_mood(scene):
    set_world(scene, "Stairs_Night", "#141a2a", 0.35)


if __name__ == "__main__":
    # the route must stay on the geometry it was measured from
    assert len(STEP_EDGES) == 108 and abs(STEP_EDGES[-1]["edge"].z - TOP * FLOOR) < 1e-6
    for e in STEP_EDGES:
        assert abs(foot_z(e["centre"].x, e["centre"].y, e["centre"].z) - e["centre"].z) < 1e-6, e
    sc = test_scene()
    start = time.time()
    stairs = build(sc)
    report(stairs, start)
    apply_mood(sc)
    bob = stand_in(sc)
    print(f"route {ROUTE_LENGTH:.2f} m, top step at {D_TOP_STEP:.2f} m, final heading {math.degrees(route(ROUTE_LENGTH)[1]):.0f} deg")

    def pose(n, t):
        d = {9: min(D_FOOT, SPEED * t), 10: D_FLIGHT[TOP - 1] - 0.2 + SPEED * t, 11: D_TOP_STEP - 0.4 + SPEED * t}[n]
        bob.location, bob.rotation_euler.z = route(d)
        spot = bpy.data.objects["Stairs_ShadowSpot"]
        spot.data.energy = spot["shot_watts"] if n == 11 else 0

    test_shots("stairs", [9, 10, 11], pose)
