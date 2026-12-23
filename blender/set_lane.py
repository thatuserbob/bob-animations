"""Back lane at night with the card-reader gate.

    import set_lane
    col = set_lane.build(scene, "grey")    # collection "Lane"
    set_lane.apply_mood(scene)             # night world (separate: build() never touches the world)

Geometry is written in the animatic's three.js axes (x, y up, z) so it can be checked against
src/sets/Entrance.tsx; `v3` turns it into Blender (x, -z, y). Everything exported below is in
Blender coordinates. Headings are rotation_euler.z for a character whose front is -Y.

Test render:  blender -b --factory-startup --python set_lane.py [-- 7]
"""

import json
import math
import os
import sys
import time

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bob_lib import material  # noqa: E402

TAU, HALF = math.tau, math.pi / 2


# ---------- shared by both sets ----------
def v3(a):
    return Vector((a[0], -a[2], a[1]))


AXES = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def rnd(seed):
    """remotion's random(string), so scattered things land where the animatic has them."""
    m = 0xFFFFFFFF
    h = 0
    for c in seed:
        h = (h * 31 + ord(c)) & m
    t = (h + 0x6D2B79F5) & m
    t = ((t ^ (t >> 15)) * (t | 1)) & m
    t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & m)) & m
    return ((t ^ (t >> 14)) & m) / 4294967296


def rgb(hexa):
    c = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def principled(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def mat(hexa, rough=0.85, glow=0.0, glow_color=None, bump=None):
    name = f"set_{hexa[1:]}_{rough:g}" + (f"_{glow:g}{glow_color or ''}" if glow else "") + ("_b" if bump else "")
    m = bpy.data.materials.get(name)
    if not m:
        m = material(name, rgb(hexa), rough, bump=bump)
        if glow:
            p = principled(m)
            p.inputs["Emission Color"].default_value = (*rgb(glow_color or hexa), 1)
            p.inputs["Emission Strength"].default_value = glow
    return m


def xf(p=(0, 0, 0), rot=None):
    """three.js position + XYZ Euler as a matrix (still in three.js axes)."""
    m = Matrix.Translation(p)
    for a, ax in zip(rot or (), "XYZ"):
        if a:
            m = m @ Matrix.Rotation(a, 4, ax)
    return m


class Geo:
    """Collects simple solids, given in three.js axes, into one mesh."""

    def __init__(self):
        self.v, self.f, self.i, self.mats, self.at = [], [], [], [], Matrix()

    def add(self, verts, faces, m, t=None):
        t = self.at @ t if t else self.at
        n = len(self.v)
        self.v += [v3(t @ Vector(p)) for p in verts]
        self.f += [[n + k for k in f] for f in faces]
        if m not in self.mats:
            self.mats.append(m)
        self.i += [self.mats.index(m)] * len(faces)

    def box(self, p, s, m, rot=None):
        x, y, z = (k / 2 for k in s)
        self.add([(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)],
                 [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m, xf(p, rot))

    def plane(self, p, w, h, m, rot=None):
        self.add([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [(0, 1, 2, 3)], m, xf(p, rot))

    def cyl(self, p, top, bottom, h, m, n=12, rot=None, start=0.0, arc=TAU):
        k = n if arc >= TAU else n + 1
        ring = [(math.sin(start + arc * i / n), math.cos(start + arc * i / n)) for i in range(k)]
        v = [(a * bottom, -h / 2, b * bottom) for a, b in ring] + [(a * top, h / 2, b * top) for a, b in ring]
        f = [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]
        self.add(v, f + [tuple(range(k))[::-1], tuple(range(k, 2 * k))], m, xf(p, rot))

    def ball(self, p, r, m, n=10):
        v = [(r * math.sin(math.pi * j / 6) * math.sin(TAU * i / n), r * math.cos(math.pi * j / 6),
              r * math.sin(math.pi * j / 6) * math.cos(TAU * i / n)) for j in range(7) for i in range(n)]
        self.add(v, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(6) for i in range(n)], m, xf(p))

    def tube(self, pts, r, m, n=4, closed=False):
        """Square-ish tube along points."""
        pts = [Vector(p) for p in pts]
        c, v = len(pts), []
        for i, p in enumerate(pts):
            d = (pts[(i + 1) % c] - pts[i - 1]) if closed else pts[min(i + 1, c - 1)] - pts[max(i - 1, 0)]
            q = d.to_track_quat("Z", "Y")
            v += [p + q @ Vector((r * math.cos(TAU * k / n), r * math.sin(TAU * k / n), 0)) for k in range(n)]
        f = [(i * n + k, i * n + (k + 1) % n, (i + 1) % c * n + (k + 1) % n, (i + 1) % c * n + k)
             for i in range(c if closed else c - 1) for k in range(n)]
        self.add(v, f, m)

    def arc(self, p, radius, r, m, rot=None, arc=TAU, seg=24, n=4):
        t, full = xf(p, rot), arc >= TAU
        self.tube([t @ Vector((radius * math.cos(arc * i / seg), radius * math.sin(arc * i / seg), 0))
                   for i in range(seg if full else seg + 1)], r, m, n, full)

    def grille(self, p, w, h, m, rot=None):
        """Window grille with a centre diamond."""
        old, self.at = self.at, self.at @ xf(p, rot)
        bars = max(3, round(w / 0.12))
        for i in range(bars + 1):
            self.box((-w / 2 + i / bars * w, 0, 0), (0.014, h, 0.014), m)
        for y in (-h / 2, h / 2):
            self.box((0, y, 0), (w, 0.02, 0.016), m)
        self.arc((0, 0, 0.01), min(w, h) * 0.2, 0.008, m, seg=4)
        self.at = old

    def mesh(self, name, smooth=False):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.i)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        if smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        return me


def put(col, name, data, t=None):
    """Object from shared data at a three.js-axes matrix."""
    ob = bpy.data.objects.new(name, data)
    if t is not None:
        ob.matrix_world = AXES @ t @ AXES.inverted()
    col.objects.link(ob)
    return ob


def lamp(col, name, kind, pos, color, watts, aim=None, size=0.03, **props):
    li = bpy.data.lights.new(name, kind)
    li.color, li.energy = rgb(color), watts
    if kind == "AREA":
        li.size = size
    elif kind != "SUN":
        li.shadow_soft_size = size
    for k, v in props.items():
        setattr(li, k, v)
    ob = put(col, name, li)
    ob.location = v3(pos)
    if aim:
        ob.rotation_euler = (v3(aim) - v3(pos)).to_track_quat("-Z", "Y").to_euler()
    return ob


def new_collection(scene, name):
    old = bpy.data.collections.get(name)
    if old:
        for o in list(old.all_objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(old)
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col


def set_world(scene, name, color, strength=1.0):
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*rgb(color), 1)
    bg.inputs["Strength"].default_value = strength
    scene.world = w


def polyline(points):
    """(at(d), total, distance of each point) for a list of three.js points."""
    pts = [Vector(p) for p in points]
    dist = [0.0]
    for a, b in zip(pts, pts[1:]):
        dist.append(dist[-1] + (b - a).length)

    def at(d):
        d = min(max(d, 0.0), dist[-1])
        i = next((k for k in range(1, len(pts)) if d <= dist[k]), len(pts) - 1)
        return pts[i - 1].lerp(pts[i], (d - dist[i - 1]) / max(1e-9, dist[i] - dist[i - 1]))

    return at, dist[-1], dist


def clamp01(x):
    return min(1.0, max(0.0, x))


def smooth01(x):
    k = clamp01(x)
    return k * k * (3 - 2 * k)


# ---------- layout constants (three.js axes, private) ----------
FACE = 3.8  # facades at x = +-FACE
FLOOR = 3.0
_START, _END = (0.2, 0, 15), (3.05, 0, 1.0)
_STAND = (3.1, 0, 1.58)
_READER = (FACE - 0.135 - 0.036, 1.32, 1.28)
_HINGE = (FACE - 0.05, 0, 0.01)
_FLOOD, _FLOOD_AIM = (-1.9, 7.5, 18.8), (1.2, 0, 4)
# Flat apron in front of the gate. The animatic's plinth stopped at z = 1.4 and he stood inside it.
_APRON = (-1.4, 2.8)

# ---------- exported (Blender coordinates) ----------
WALK_START, WALK_END = v3(_START), v3(_END)
WALK_LENGTH = (WALK_END - WALK_START).length
WALK_HEADING = math.atan2(_END[0] - _START[0], _END[2] - _START[2])
WALK_SPEED = 1.1
STAND = v3(_STAND)  # where he stands to tap
STAND_HEADING = HALF  # facing the gate (+X)
READER = v3(_READER)  # centre of the reader's face, which looks towards -X
READER_NORMAL = Vector((-1, 0, 0))
WICKET_HINGE = v3(_HINGE)
WICKET_WIDTH = 1.18  # hinge to free edge; shut, the door runs from the hinge towards -Y
WICKET_OPEN = 1.35  # rotation_euler.z of object "Wicket" when fully open (0 = shut); swings in (+X)
WICKET_HANDLE = v3((_HINGE[0] - 0.07, 1.0, _HINGE[2] + 1.05))  # when shut
WATER_Z = -0.022  # surface of every puddle; ground_z() below this is under water
FLOOD_POSITION, FLOOD_AIM = v3(_FLOOD), v3(_FLOOD_AIM)

_PUDDLES = [(-2.2 + rnd(f"px{i}") * 4.4, 26 - i * 4.6 - rnd(f"pz{i}") * 2, 0.3 + rnd(f"pw{i}") * 0.9) for i in range(14)]


def _ground(x, z):
    if x > 2.95 and _APRON[0] < z < _APRON[1] or x > 3.0:
        return 0.0
    wob = 0.10 * math.sin(z * 0.45) + 0.05 * math.sin(z * 1.3 + 1)
    h = sum(a * noise.noise((x * s, z * s, a * 100)) for s, a in ((0.9, 0.022), (2.7, 0.014), (6.5, 0.012)))
    for rx in (-1.1, 1.0):
        d = abs(x - rx - wob * 0.6) / 0.24
        if d < 1:
            h -= (0.024 + 0.016 * math.sin(z * 0.9 + rx * 3)) * (1 - d ** 3)
        elif d < 1.9:  # mud squeezed up beside the tyre track
            h += 0.022 * math.sin((d - 1) / 0.9 * math.pi)
    for px, pz, r in _PUDDLES:
        a = math.atan2(z - pz, x - px)
        d = math.hypot(x - px, z - pz) / (r * (1 + 0.16 * math.sin(3 * a + px * 5) + 0.09 * math.sin(5 * a)))
        if d < 1.25:
            h += (-0.05 - h) * smooth01((1.25 - d) / 0.5)
    edge = smooth01((3.0 - abs(x)) / 0.35)
    if x > 2 and _APRON[0] - 0.5 < z < _APRON[1] + 0.5:
        edge = min(edge, smooth01((2.95 - x) / 0.6))
    return h * edge


def ground_z(x, y):
    """Mud height under a foot, -0.05 to +0.04 (the apron and passage floor are 0)."""
    return _ground(x, -y)


def route(distance, back=0.0):
    """Lane walk: (position, heading) after `distance` metres. `back` trails behind him on the same line."""
    d = min(max(distance, 0.0), WALK_LENGTH) - back
    return WALK_START + (WALK_END - WALK_START).normalized() * d, WALK_HEADING


def _through():
    p = [(3.1, 1.58), (3.32, 1.25), (3.45, 0.7), (4.25, 0.62)]
    pts = []
    for i in range(31):
        u = i / 30
        b = ((1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u * u, u ** 3)
        pts.append((sum(w * q[0] for w, q in zip(b, p)), 0, sum(w * q[1] for w, q in zip(b, p))))
    return pts + [(8, 0, 0.62)]


_gate_at, GATE_ROUTE_LENGTH, _ = polyline(_through())


def gate_route(distance):
    """From the standing spot, through the wicket and down the passage: (position, heading)."""
    a, b = _gate_at(distance - 0.02), _gate_at(distance + 0.02)
    return v3(_gate_at(distance)), math.atan2(b.x - a.x, b.z - a.z)


def gate_action(t):
    """The animatic's gate shot at `t` seconds: position, heading, walked, reach, granted, open (0..1)."""
    stop, v, go = 2.2, 1.1, 2.85
    tb = max(0, min(t, stop) - (stop - 1))
    d = v * min(t, stop - 1) + v * (tb - tb * tb / 2)
    approach = v * (stop - 1) + v / 2
    tg = max(0, t - go)
    d_in = max(0, 0.85 * (tg - 0.5 * (1 - math.exp(-tg / 0.5))))
    if t > go:
        pos, yaw = gate_route(d_in)
        yaw = HALF + (yaw - HALF) * smooth01(d_in / 0.4)
    else:
        pos = STAND + (WALK_END - WALK_START).normalized() * (d - approach)
        yaw = WALK_HEADING + (HALF - WALK_HEADING) * smooth01((t - 1.6) / 0.8)
    reach = smooth01((t - 1.5) / 0.85) * (1 - 0.2 * smooth01((t - 2.6) / 0.3)) * (1 - smooth01((t - 4) / 0.5))
    by_hand = math.asin(clamp01((pos.x + 0.58 * reach - 3.7) / 1.18)) / WICKET_OPEN
    opened = min(0.95, max(by_hand, smooth01(t - 3.9) * 0.95)) * (1 - smooth01((t - 6.4) / 1.1))
    return {"position": pos, "heading": yaw, "walked": approach + d_in if t > go else d, "reach": reach,
            "granted": float(t > 2.5), "open": opened}


def flood_level(t):
    """Floodlight flicker, 0.1 to 1: multiply the energy of "Lane_Flood" by this. `t` in film seconds."""
    i = math.floor(t * 9)
    a, b = rnd(f"floodlight-{i}"), rnd(f"floodlight-{i + 1}")
    f = a + (b - a) * (t * 9 - i)
    return 0.75 + 0.25 * f if f > 0.3 else 0.1


def set_wicket(open_, frame=None):
    ob = bpy.data.objects["Wicket"]
    ob.rotation_euler.z = open_ * WICKET_OPEN
    if frame is not None:
        ob.keyframe_insert("rotation_euler", index=2, frame=frame)


def set_reader(granted, frame=None):
    """0 = red, 1 = green. Drives the LED and the small light beside it."""
    ob = bpy.data.objects["Reader"]
    ob["granted"] = float(granted)
    if frame is not None:
        ob.keyframe_insert('["granted"]', frame=frame)
    ob.update_tag()


# ---------- pieces ----------
def stone_mat():
    m = bpy.data.materials.get("set_cutstone")
    if m:
        return m
    m = material("set_cutstone", rgb("#6f665a"), 0.95)
    nt = m.node_tree
    pos, sep, com, br = (nt.nodes.new(k) for k in ("ShaderNodeNewGeometry", "ShaderNodeSeparateXYZ", "ShaderNodeCombineXYZ", "ShaderNodeTexBrick"))
    add = nt.nodes.new("ShaderNodeMath")
    nt.links.new(pos.outputs["Position"], sep.inputs[0])
    nt.links.new(sep.outputs["X"], add.inputs[0])  # x + y runs along any wall that is square to the lane
    nt.links.new(sep.outputs["Y"], add.inputs[1])
    nt.links.new(add.outputs[0], com.inputs["X"])
    nt.links.new(sep.outputs["Z"], com.inputs["Y"])
    nt.links.new(com.outputs[0], br.inputs["Vector"])
    for k, v in (("Scale", 1), ("Brick Width", 0.4), ("Row Height", 0.2), ("Mortar Size", 0.012)):
        br.inputs[k].default_value = v
    for k, c in (("Color1", "#6b6256"), ("Color2", "#837868"), ("Mortar", "#4a4138")):
        br.inputs[k].default_value = (*rgb(c), 1)
    nt.links.new(br.outputs["Color"], principled(m).inputs["Base Color"])
    return m


def tank_mesh():
    g, k = Geo(), mat("#1a1b1d", 0.55)
    g.cyl((0, 1, 0), 0.85, 0.9, 2, k, 18)
    for y in (0.3, 0.9, 1.5):
        g.arc((0, y, 0), 0.89, 0.03, k, (HALF, 0, 0))
    g.cyl((0, 2.05, 0), 0.3, 0.3, 0.12, k)
    return g.mesh("tank")


def pane(lit, seed):
    if not lit:
        return mat("#151a22", 0.15)
    return mat("#3a2a1c", 0.4, 0.9, ("#ffcf8a", "#ffe2b0", "#c8e0ff", "#ffb86b")[int(rnd(seed + "c") * 4)])


_windows = {}


def window_mesh(trim, glass):
    key = trim, glass.name
    if key not in _windows:
        g, t, w = Geo(), mat(trim), mat("#e9e6df")
        for y in (0.72, -0.72):
            g.box((0, y, 0.06), (1.5, 0.14, 0.08), t)
        for x in (-0.68, 0.68):
            g.box((x, 0, 0.06), (0.14, 1.3, 0.08), t)
        g.plane((0, 0, 0.02), 1.22, 1.3, glass)
        for x in (-0.3, 0.3):
            g.box((x, 0, 0.035), (0.03, 1.3, 0.02), w)
        for y in (-0.22, 0.22):
            g.box((0, y, 0.035), (1.22, 0.03, 0.02), w)
        _windows[key] = g.mesh("window")
    return _windows[key]


def walk_up(col, name, t, w, floors, seed, trim="#b8492e", band="#d9c8a2", gate_at=None, tank=None):
    """Cut-stone walk-up. Facade on local z = 0, frontage x = 0..w."""
    H, bays = floors * 2.9 + 0.6, max(2, int(w / 3.2))
    bw, g, b, blue, rust = w / bays, Geo(), mat(band), mat("#8fb3c4", 0.5), mat("#6a6a6a")
    g.box((w / 2, H / 2, -5), (w, H, 10), stone_mat())
    for f in range(floors + 1):
        top = f == floors
        g.box((w / 2, f * 2.9 + 0.45 * top, 0.04), (w, 0.3 if top else 0.22, 0.1), b)
    for i in range(bays + 1):
        g.box((i * bw, H / 2, 0.05), (0.42, H, 0.1), b)
    for k in (0.55, 0.8):  # aerials
        g.box((w * k, H + 1.2, -1.5), (0.03, 2.4, 0.03), rust)
        for y in (1.8, 2.1, 2.35):
            g.box((w * k, H + y, -1.5), (0.9 - (y - 1.8), 0.02, 0.02), rust)
    for f in range(floors):
        for i in range(bays):
            cx = (i + 0.5) * bw
            if f == 0 and gate_at == i:
                g.box((cx, 0.95, 0.02), (2.2, 1.9, 0.05), blue)
                for k in range(12):
                    g.box((cx - 1 + k * 0.18, 0.95, 0.055), (0.03, 1.85, 0.02), mat("#7fa3b4", 0.5))
                g.grille((cx, 2.25, 0.05), 2.2, 0.7, blue)
                continue
            glass = pane(rnd(f"{seed}l{f}{i}") < 0.4, f"{seed}{f}{i}")
            put(col, f"{name}_window", window_mesh(trim, glass), t @ xf((cx, f * 2.9 + 1.55, 0)))
    put(col, name, g.mesh(name), t)
    put(col, f"{name}_tank", tank, t @ xf((w * 0.3, H, -2)))


def balcony_mesh():
    r, g = 1.25, Geo()
    cream, terra, rail = mat("#e6d8bc"), mat("#b8603a"), mat("#ecebe6", 0.5)
    g.cyl((0, 0, 0), r, r, 0.16, cream, 28, start=-HALF, arc=math.pi)
    k = 28
    ring = [(math.sin(-HALF + math.pi * i / k), math.cos(-HALF + math.pi * i / k)) for i in range(k + 1)]
    g.add([(a * (r + 0.03), y, b * (r + 0.03)) for y in (-0.1, 0.1) for a, b in ring],
          [(i, i + 1, i + k + 2, i + k + 1) for i in range(k)], terra)
    for i in range(19):
        a = -HALF + i / 18 * math.pi
        g.box((math.sin(a) * (r - 0.08), 0.55, math.cos(a) * (r - 0.08)), (0.02, 0.95, 0.02), rail)
    for y, th in ((0.5, 0.012), (1.02, 0.025)):
        g.arc((0, y, 0), r - 0.08, th, rail, (HALF, 0, 0), math.pi, 28)
    for a in (-0.9, 0, 0.9):
        g.arc((math.sin(a) * (r - 0.06), 0.72, math.cos(a) * (r - 0.06)), 0.13, 0.014, terra, (0, a, 0), seg=4)
    g.plane((0, 1.15, 0.02), 0.9, 2.0, pane(False, ""))
    return g.mesh("balcony")


def gate_leaf(g, x, w, m, rib):
    g.box((x + w / 2, 0.98, 0), (w, 1.94, 0.04), m)
    for i in range(round(w / 0.15)):
        g.box((x + 0.08 + i * 0.15, 0.98, 0.025), (0.025, 1.88, 0.015), rib)


def home_block(col, tank):
    """Bob's block. Local x = -7..7 along the lane, facade on z = 0; the gate is at local x = -1."""
    t = xf((FACE, 0, 1), (0, -HALF, 0))
    H, g = 7 * FLOOR + 0.8, Geo()
    plaster, terra, rail, sill = mat("#b89a76", 0.95), mat("#a9573a"), mat("#ecebe6", 0.5), mat("#d8c8a8")
    dado, dark, post = mat("#6e2c28", 0.6), mat("#17130f", 1), mat("#c9b896")
    cream, rib, lattice, glow = mat("#e3d7bb", 0.5), mat("#d4c6a6", 0.5), mat("#e3d7bb", 0.5), mat("#ffd79a", 0.5, 12)
    for x, y, z, w, h, d in ((-4.6, H / 2, -6, 4.8, H, 12), (3.6, H / 2, -6, 6.8, H, 12),
                             (-1, (H + 2.6) / 2, -6, 2.4, H - 2.6, 12), (-1, 1.3, -8, 2.4, 2.6, 8)):
        g.box((x, y, z), (w, h, d), plaster)
    # entry passage
    g.box((-1, -0.045, -2), (2.4, 0.1, 4), mat("#8f877a", 0.5))
    for x in (-2.19, 0.19):
        g.box((x, 0.55, -2), (0.01, 1.1, 4), dado)
    for i in range(4):
        g.box((-1.5, (i + 1) * 0.167 / 2, -2.99 - i * 0.27), (1, (i + 1) * 0.167, 0.27), mat("#a49a8c", 0.5))
    for f in range(7):
        g.box((1.2, (f + 1) * FLOOR - 0.05, 0.03), (11.6, 0.12, 0.06), terra)
    # stair slot above the gate
    g.plane((-1, (H + FLOOR) / 2, 0.012), 2.0, H - FLOOR - 0.6, dark)
    for f in range(6):
        y = (f + 1) * FLOOR
        g.box((-1, y, 0.05), (2, 0.16, 0.12), sill)
        g.box((-1, y + 1, 0.05), (2, 0.04, 0.04), rail)
        for i in range(9):
            g.box((-1.9 + i * 0.225, y + 0.55, 0.05), (0.018, 0.9, 0.018), rail)
        g.plane((-0.4, y + 2.2, 0.02), 0.5, 0.5, mat("#ffb860", 0.9, 0.35))
    # ground-floor barred window
    g.plane((3.7, 1.7, 0.015), 1, 0.8, pane(False, ""))
    g.grille((3.7, 1.7, 0.05), 1, 0.8, sill)
    # gate frame, fixed leaf, strip over the wicket, lattice
    for x in (-2.28, 0.28):
        g.box((x, 1.3, 0.03), (0.16, 2.6, 0.2), post)
    g.box((-1, 2.62, 0.03), (2.72, 0.12, 0.2), post)
    old, g.at = g.at, xf((-1, 0, 0.05))
    gate_leaf(g, -1.2, 1.2, cream, rib)
    g.box((0.6, 1.99, 0), (1.2, 0.08, 0.04), cream)
    g.at = old
    g.grille((-1, 2.25, 0.06), 2.4, 0.66, lattice)
    g.box((-1, 2.95, 0.45), (3, 0.08, 0.9), mat("#8a4a32"))
    g.box((-1, 2.78, 0.2), (0.22, 0.14, 0.12), mat("#e9e4d8"))
    put(col, "home_block", g.mesh("home_block"), t)
    g = Geo()
    g.ball((0, 0, 0), 0.04, glow)
    put(col, "passage_bulb", g.mesh("bulb"), t @ xf((-1, 2.45, -2.6))).visible_shadow = False

    bal = balcony_mesh()
    for f in range(6):
        put(col, f"balcony_{f + 1}", bal, t @ xf((-4.6, (f + 1) * FLOOR, 0)))
    panes = {}
    for f in range(7):
        for x in ("2.3", "5.1"):
            m = pane(rnd(f"hb{f}{x}") < 0.5, f"hb{f}{x}")
            if m.name not in panes:
                w = Geo()
                w.box((0, -0.78, 0.08), (1.5, 0.08, 0.16), sill)
                w.plane((0, 0, 0.015), 1.3, 1.4, m)
                w.grille((0, 0, 0.06), 1.3, 1.4, rail)
                panes[m.name] = w.mesh("home_window")
            put(col, "home_window", panes[m.name], t @ xf((float(x), f * FLOOR + 1.6, 0)))
    for p in ((3, H, -3), (-4, H, -8)):
        put(col, "home_tank", tank, t @ xf(p))

    # wicket: mesh baked in world orientation, origin on the hinge, rotation 0 = shut
    g = Geo()
    g.at = xf(rot=(0, -HALF, 0))
    g.box((0.6, 0.98, 0), (1.18, 1.94, 0.04), cream)
    for i in range(7):
        g.box((0.1 + i * 0.165, 0.98, 0.025), (0.025, 1.88, 0.015), rib)
    g.box((1.05, 1, 0.05), (0.04, 0.16, 0.04), mat("#8a8a8a", 0.3))
    put(col, "Wicket", g.mesh("Wicket")).location = WICKET_HINGE


def card_reader(col):
    g = Geo()
    g.at = xf(rot=(0, -HALF, 0))
    g.box((0, 0, 0.02), (0.09, 0.13, 0.03), mat("#141518", 0.3))
    g.cyl((0, -0.01, 0.036), 0.025, 0.025, 0.002, mat("#2a2c30", 0.4), 20, (HALF, 0, 0))
    base = (FACE - 0.135, 1.33, 1.28)
    ob = put(col, "Reader", g.mesh("Reader"), xf(base))
    ob["granted"] = 0.0
    ob.id_properties_ui("granted").update(min=0, max=1, description="0 red, 1 green")
    led = bpy.data.materials.get("set_reader_led")
    if led:
        bpy.data.materials.remove(led)
    led = material("set_reader_led", (0.02, 0.02, 0.02), 0.4)
    p = principled(led)
    p.inputs["Emission Strength"].default_value = 8
    g = Geo()
    g.at = xf(rot=(0, -HALF, 0))
    g.cyl((0, 0.045, 0.036), 0.008, 0.008, 0.002, led, 12, (HALF, 0, 0))
    put(col, "Reader_LED", g.mesh("Reader_LED"), xf(base))
    light = lamp(col, "Lane_ReaderLight", "POINT", (base[0] - 0.06, base[1] + 0.045, base[2]), "#ffffff", 0.05, size=0.01)

    def drive(owner, path, i, expr):
        d = owner.driver_add(path, i).driver
        v = d.variables.new()
        v.name = "g"
        v.targets[0].id, v.targets[0].data_path = ob, '["granted"]'
        d.expression = expr

    for i, e in enumerate(("1-0.97*g", "0.04+0.96*g", "0.02+0.18*g")):
        drive(p.inputs["Emission Color"], "default_value", i, e)
        drive(light.data, "color", i, e)
    drive(light.data, "energy", -1, "0.05+0.35*g")


def mud(col):
    n = 76
    xs = [-3.05 + 6.1 * i / n for i in range(n + 1)]
    zs, z = [], 35.0
    while z > -45:
        zs.append(z)
        z -= 0.09 if -4 < z < 26 else 0.35
    w = len(xs)
    g = Geo()
    g.add([(x, _ground(x, z), z) for z in zs for x in xs],
          [(j * w + i, (j + 1) * w + i, (j + 1) * w + i + 1, j * w + i + 1) for j in range(len(zs) - 1) for i in range(w - 1)],
          mat("#4a3a2e", 0.55, bump=(28, 0.6)))
    put(col, "mud", g.mesh("mud", True))
    g = Geo()
    g.plane((0, WATER_Z, -5), 6.0, 80, mat("#2a303b", 0.05), (-HALF, 0, 0))
    put(col, "puddle_water", g.mesh("puddle_water"))


def street_furniture(col):
    g, conc = Geo(), mat("#8a8680")
    g.box((-3.4, 0.12, -5), (0.8, 0.25, 80), conc)
    g.box((3.4, 0.12, (-45 + _APRON[0]) / 2), (0.8, 0.25, 45 + _APRON[0]), conc)
    g.box((3.4, 0.12, (35.6 + _APRON[1]) / 2), (0.8, 0.25, 35.6 - _APRON[1]), conc)
    g.box((3.37, -0.05, sum(_APRON) / 2), (0.86, 0.1, _APRON[1] - _APRON[0]), mat("#77736c"))
    put(col, "plinths", g.mesh("plinths"))

    g = Geo()
    for i in range(50):
        x = (-1 if rnd(f"rbx{i}") < 0.5 else 1) * (2.2 + rnd(f"rbs{i}") * 0.7)
        z = 26 - rnd(f"rbz{i}") * 60
        if x > 0 and -1.5 < z < 6 and x > 2.35:
            x = 2.25  # keep his line to the gate clear
        c = ("#7a746c", "#5c564e", "#9a948a", "#3a6ab0", "#c8c2b4")[int(rnd(f"rbc{i}") * 5)]
        g.box((x, 0.05, z), (0.1 + rnd(f"rbw{i}") * 0.25, 0.06 + rnd(f"rbh{i}") * 0.12, 0.1 + rnd(f"rbd{i}") * 0.25), mat(c), (0, rnd(f"rbr{i}") * 3, 0))
    put(col, "rubble", g.mesh("rubble"))
    g = Geo()
    for i in range(60):
        x, z = (-1 if i % 2 else 1) * (2.85 + rnd(f"gx{i}") * 0.2), 26 - rnd(f"gz{i}") * 60
        if x > 0 and _APRON[0] - 0.2 < z < _APRON[1] + 0.4:
            continue
        r, h = 0.08 + rnd(f"gs{i}") * 0.08, 0.18 + rnd(f"gh{i}") * 0.2
        for k in range(5):  # a few blades instead of one cone
            a = k * 2.4 + i
            g.cyl((x + 0.6 * r * math.sin(a), h / 2, z + 0.6 * r * math.cos(a)), 0.002, 0.014, h * (0.7 + 0.1 * (k % 4)),
                  mat("#3d4a2a" if rnd(f"gc{i}") < 0.5 else "#4a5a30"), 4, (0.35 * math.cos(a), 0, -0.35 * math.sin(a)))
    put(col, "grass", g.mesh("grass"))

    poles = ((-2.7, 19, -0.07, True), (-2.6, -6, 0.05, False), (2.8, -20, -0.06, False))
    g, wood, arm = Geo(), mat("#5a4632", 1), mat("#4a3a2a", 1)
    for x, z, lean, transformer in poles:
        g.at = xf((x, 0, z), (0, 0, lean))
        g.cyl((0, 4.5, 0), 0.09, 0.13, 9, wood, 10)
        g.box((0, 8.4, 0), (0.12, 0.12, 2), arm)
        for k in (-0.85, -0.3, 0.3, 0.85):
            g.box((0, 8.52, k), (0.06, 0.14, 0.06), mat("#d8d8d0"))
        if transformer:
            g.box((0.35, 6.8, 0), (0.5, 0.8, 0.5), mat("#6c7078", 0.5))
        else:  # spare cable coiled on the pole
            for k in range(4):
                g.arc((0.14, 5.6 + k * 0.03, 0), 0.3 + k * 0.02, 0.012, mat("#111111"), (0, HALF, 0))
        g.box((0.12, 2, 0), (0.01, 0.4, 0.28), mat("#d8d2c0"))
        g.box((0.12, 2.5, 0.05), (0.01, 0.3, 0.22), mat("#c8302a"))
    g.at = Matrix()
    put(col, "poles", g.mesh("poles"))

    g, black = Geo(), mat("#111111", 0.8)

    def wire(a, b, sag):
        mid = [(p + q) / 2 - (sag if k == 1 else 0) for k, (p, q) in enumerate(zip(a, b))]
        g.tube([[(1 - u) ** 2 * p + 2 * u * (1 - u) * m + u * u * q for p, m, q in zip(a, mid, b)] for u in (i / 16 for i in range(17))], 0.012, black)

    def top(i, y=8.5, dz=0.0):
        x, z, lean, _ = poles[i]
        return x - math.sin(lean) * 8.5, y, z + dz

    for i, dz in enumerate((-0.85, -0.3, 0.3, 0.85)):
        wire(top(0, dz=dz), top(1, dz=dz), 0.7 + i * 0.1)
    for i, dz in enumerate((-0.6, 0.4)):
        wire(top(1, dz=dz), top(2, dz=dz), 0.8 + i * 0.2)
    for i, (p, b) in enumerate(((0, (FACE, 6.5, 12)), (0, (-FACE, 5.5, 16)), (1, (FACE, 6.8, 2.5)), (1, (FACE, 4.2, -3)),
                                (1, (-FACE, 4.8, -9)), (2, (FACE, 5.5, -16)), (2, (-FACE, 7.5, -24)))):
        wire(top(p, 8.2), b, 0.5 + rnd(f"ds{i}") * 0.6)
    put(col, "wires", g.mesh("wires"))

    g, tyre = Geo(), mat("#111111")
    g.box((0, 0.62, 0), (1.75, 0.65, 4.4), mat("#c9c4b8", 0.3))
    g.box((0, 1.15, -0.25), (1.55, 0.5, 2.2), mat("#15191f", 0.12))
    for x in (-0.6, 0.6):
        g.box((x, 0.66, 2.21), (0.34, 0.12, 0.02), mat("#fff6e0", 0.4, 0.5))
        g.box((x, 0.72, -2.21), (0.3, 0.12, 0.02), mat("#ff2a1a", 0.4))
        for z in (1.35, -1.35):
            g.cyl((x * 4 / 3, 0.33, z), 0.33, 0.33, 0.2, tyre, 16, (0, 0, HALF))
    put(col, "parked_car", g.mesh("parked_car"), xf((1.4, 0, -14), (0, 0.06, 0)))


def build(scene, detail="grey"):
    """Build the lane in collection "Lane". detail="full" currently gives the grey set."""
    _windows.clear()
    col = new_collection(scene, "Lane")
    tank = tank_mesh()
    mud(col)
    street_furniture(col)
    home_block(col, tank)
    card_reader(col)
    right, left = (0, -HALF, 0), (0, HALF, 0)
    for name, p, r, w, n, seed, kw in (
        ("block_r1", (FACE, 0, -40), right, 33.8, 5, "r1", {}),
        ("block_r2", (FACE, 0, 8.2), right, 25.8, 4, "r2", {"trim": "#c25a7a", "gate_at": 2}),
        ("block_l1", (-FACE, 0, -2.6), left, 37, 5, "l1", {"gate_at": 4}),
        ("block_l2", (-FACE, 0, 11.8), left, 14, 2, "l2", {"band": "#e0d3b0", "trim": "#9a6a40"}),
        ("block_l3", (-FACE, 0, 34), left, 22, 6, "l3", {"trim": "#c25a7a", "gate_at": 1}),
    ):
        walk_up(col, name, xf(p, r), w, n, seed, tank=tank, **kw)

    g = Geo()
    g.box((0, 0, 0), (0.35, 0.22, 0.3), mat("#eef2ff", 0.4, 6))
    put(col, "flood_housing", g.mesh("flood_housing"), xf((-2.0, 7.6, 19))).visible_shadow = False
    lamp(col, "Lane_Flood", "SPOT", _FLOOD, "#c4d6ff", 9000, _FLOOD_AIM, 0.06, spot_size=1.5, spot_blend=0.45, use_shadow_jitter=True)
    lamp(col, "Lane_Moon", "SUN", (-14, 30, -10), "#8fa6dc", 0.45, (0, 0, 0), angle=0.2)
    lamp(col, "Lane_GateBulb", "POINT", (FACE - 0.35, 2.6, 0), "#ffc27a", 60, use_shadow_jitter=True)
    lamp(col, "Lane_PassageBulb", "POINT", (FACE + 2.6, 2.3, 0), "#ffb869", 40)
    return col


def apply_mood(scene):
    set_world(scene, "Lane_Night", "#1d2538", 1.0)


# ---------- test renders through the animatic cameras (both sets) ----------
def animatic_camera(scene, shot_n, i):
    """Active camera at frame `i` of a shot. Uses three.js's lookAt with the rolled up vector, as CameraRig does."""
    data = animatic_camera.data = getattr(animatic_camera, "data", None) or json.load(open(os.path.join(HERE, "ep1-animatic.json")))
    row = next(s for s in data["shots"] if s["n"] == shot_n)["camera"]["frames"][i]
    cam = scene.camera
    if not cam:
        cam = scene.camera = bpy.data.objects.new("test_cam", bpy.data.cameras.new("test_cam"))
        scene.collection.objects.link(cam)
    p, target = v3(row[:3]), v3(row[3:6])
    z = (p - target).normalized()
    x = v3((math.sin(row[7]), math.cos(row[7]), 0)).cross(z).normalized()
    cam.matrix_world = Matrix.Translation(p) @ Matrix((x, z.cross(x), z)).transposed().to_4x4()
    cam.data.sensor_fit, cam.data.sensor_height = "VERTICAL", 24
    cam.data.lens = 12 / math.tan(math.radians(row[6]) / 2)
    cam.data.clip_start = row[8]


def shot_length(n):
    return {6: 120, 7: 75, 8: 255, 9: 120, 10: 135, 11: 135}[n]


def stand_in(scene, name="stand_in", h=1.75, camera=True):
    g, m, k = Geo(), mat("#8c8c8c", 0.8), h / 1.75
    for x in (-0.1, 0.1):
        g.box((x * k, 0.42 * k, 0), (0.15 * k, 0.84 * k, 0.17 * k), m)
        g.box((x * k, 0.04 * k, 0.07 * k), (0.11 * k, 0.08 * k, 0.28 * k), m)
        g.box((x * 2.6 * k, 1.1 * k, 0), (0.09 * k, 0.7 * k, 0.1 * k), m)
    g.box((0, 1.14 * k, 0), (0.4 * k, 0.6 * k, 0.22 * k), m)
    g.ball((0, 1.62 * k, 0), 0.13 * k, m)
    g.box((0, 1.61 * k, 0.14 * k), (0.03 * k, 0.04 * k, 0.05 * k), m)  # nose = front
    ob = put(scene.collection, name, g.mesh(name))
    ob.visible_camera = camera
    return ob


def test_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = e
            break
        except TypeError:
            pass
    scene.render.resolution_x, scene.render.resolution_y, scene.render.fps = 540, 960, 30
    scene.eevee.taa_render_samples = 16
    return scene


def report(col, t0):
    me = [o for o in col.all_objects if o.type == "MESH"]
    tris = sum(sum(p.loop_total - 2 for p in o.data.polygons) for o in me)
    print(f"{col.name}: {len(col.all_objects)} objects, {len({o.data for o in me})} meshes, {tris} tris, built in {time.time() - t0:.2f}s")


def test_shots(folder, shots, pose):
    """Render first, middle and last frame of each shot; `pose(n, seconds)` places everything."""
    scene = bpy.context.scene
    out = os.path.normpath(os.path.join(HERE, "..", "out", "blender", "act1", folder))
    os.makedirs(out, exist_ok=True)
    only = [int(a) for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else shots
    for n in only:
        for k, i in (("a", 0), ("b", shot_length(n) // 2), ("c", shot_length(n) - 1)):
            pose(n, i / 30)
            animatic_camera(scene, n, i)
            scene.render.filepath = os.path.join(out, f"shot{n:02d}{k}.png")
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    sc = test_scene()
    start = time.time()
    lane = build(sc)
    report(lane, start)
    apply_mood(sc)
    bob = stand_in(sc)
    boss = stand_in(sc, "boss_shadow", 1.98, camera=False)

    def pose(n, t):
        boss.hide_render = n == 8
        if n == 8:
            g = gate_action(t)
            bob.location, bob.rotation_euler.z = g["position"], g["heading"]
            set_wicket(g["open"])
            set_reader(g["granted"])
            return
        d = t * WALK_SPEED + (0.3 * WALK_LENGTH if n == 7 else 0)
        for ob, back in ((bob, 0), (boss, 2.6)):
            ob.location, ob.rotation_euler.z = route(d, back)
        bob.location.z = ground_z(*bob.location.xy)

    test_shots("lane", [6, 7, 8], pose)
