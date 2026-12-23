"""Bob's office at dusk: shared wood desks, low partition, mesh chairs, warm cove light.

  blender -b --factory-startup --python blender/set_office.py     -> stills in out/blender/act1/office/

build(scene, detail) -> Collection "Office". Metres, Z up. Bob sits at the origin facing -Y; his desk is in front of
him, the partition at y = -1.05 and the facing row behind it. Pictures come from textures/office_make.py.
Objects carry a custom property "part"; use parts(col, name) to hide pieces a camera has to pass through:
  wing_near / wing_far   desk, chair and laptop to the right (-X) of Bob, own row / facing row
  chair_bob, laptop_bob, drawer (slides: 0 shut, +Y opens), chair_a1.., chair_b0.., group
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bob_lib import material  # noqa: E402

DESK = 0.74          # top of the desk
NEAR, DEEP = -0.28, 0.75  # near edge of Bob's desk, depth
WALL = -1.045        # middle of the partition
WIDE = 1.4           # one place
SEAT = 0.455         # top of a chair seat
FAR_SEAT = 2 * WALL  # y of the hips of the people facing him
ROOM = (-5.0, 5.4, -4.8, 5.2)  # x0 x1 y0 y1
LID = math.radians(18)  # how far a laptop screen leans back
GROUP = Vector((-2.60, 3.45, 0))  # the desk where the others celebrate


# ---------------------------------------------------------------- materials
def _picture(name, file, glow=0.0, rough=0.5):
    m = material(name, (0.8, 0.8, 0.8), rough)
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(HERE, "textures", f"office_{file}.png"), check_existing=True)
    t.extension = "EXTEND"
    if glow:
        nt.links.new(t.outputs[0], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value, p.inputs["Base Color"].default_value = glow, (0.01, 0.01, 0.01, 1)
    else:
        nt.links.new(t.outputs[0], p.inputs["Base Color"])
    return m


def _grain(m, dark, light, scale, stretch, fine=0.0):
    """Two colours mixed by stretched noise, in object space."""
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    c, mp, no, ra = (nt.nodes.new("ShaderNode" + k) for k in ("NewGeometry", "Mapping", "TexNoise", "ValToRGB"))
    mp.inputs["Scale"].default_value = stretch
    no.inputs["Scale"].default_value, no.inputs["Detail"].default_value, no.inputs["Distortion"].default_value = scale, 4, fine
    ra.color_ramp.elements[0].position, ra.color_ramp.elements[1].position = 0.32, 0.68
    ra.color_ramp.elements[0].color, ra.color_ramp.elements[1].color = (*dark, 1), (*light, 1)
    nt.links.new(c.outputs["Position"], mp.inputs[0])
    nt.links.new(mp.outputs[0], no.inputs["Vector"])
    nt.links.new(no.outputs[0], ra.inputs[0])
    nt.links.new(ra.outputs[0], p.inputs["Base Color"])
    return m


def _materials(full):
    M = {}

    def add(key, col, rough, metal=0.0, glow=0.0):
        m = M[key] = material("Office " + key, col, rough)
        p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        p.inputs["Metallic"].default_value = metal
        if glow:
            p.inputs["Emission Color"].default_value, p.inputs["Emission Strength"].default_value = (*col, 1), glow
        return m
    add("wood", (0.20, 0.115, 0.062), 0.42)
    add("partition", (0.33, 0.22, 0.13), 0.55)
    add("carpet", (0.035, 0.036, 0.040), 0.97)
    add("wall", (0.66, 0.64, 0.60), 0.9)
    add("soffit", (0.70, 0.68, 0.64), 0.9)
    add("steel", (0.16, 0.16, 0.17), 0.4, 0.8)
    add("alu", (0.60, 0.61, 0.63), 0.32, 0.85)
    add("silver", (0.52, 0.53, 0.55), 0.36, 0.6)
    add("keys", (0.045, 0.047, 0.052), 0.6)
    add("chair", (0.020, 0.021, 0.024), 0.65)
    add("mesh", (0.034, 0.035, 0.039), 0.92)
    add("plastic", (0.014, 0.014, 0.016), 0.4)
    add("paper", (0.74, 0.72, 0.67), 0.9)
    add("cup", (0.62, 0.40, 0.19), 0.8)
    add("coffee", (0.05, 0.022, 0.01), 0.25)
    add("leaf", (0.075, 0.20, 0.045), 0.6)
    add("pot", (0.60, 0.58, 0.54), 0.6)
    add("soil", (0.03, 0.02, 0.014), 1.0)
    add("red", (0.42, 0.04, 0.03), 0.5)
    add("frost", (0.47, 0.53, 0.56), 0.35, 0, 0.10)
    add("cove", (1.0, 0.55, 0.10), 0.5, 0, 3.6)
    add("lamp", (1.0, 0.90, 0.74), 0.5, 0, 6.0)
    g = add("glowboard", (0.72, 0.68, 0.60), 0.9)  # lit panel inside a ceiling step, brightest along its edge
    nt = g.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "edge"
    p.inputs["Emission Color"].default_value = (1.0, 0.55, 0.13, 1)
    k = nt.nodes.new("ShaderNodeMath")
    k.operation, k.inputs[1].default_value = "MULTIPLY", 1.5
    nt.links.new(at.outputs["Fac"], k.inputs[0])
    nt.links.new(k.outputs[0], p.inputs["Emission Strength"])
    if full:
        _grain(M["wood"], (0.115, 0.062, 0.033), (0.27, 0.160, 0.088), 5.5, (0.45, 7.0, 7.0), 0.6)
        _grain(M["partition"], (0.25, 0.155, 0.085), (0.40, 0.27, 0.165), 5.0, (0.5, 5.0, 7.0), 0.5)
        _grain(M["carpet"], (0.022, 0.023, 0.026), (0.052, 0.053, 0.058), 90.0, (1, 1, 1))
    for i in range(4):
        M[f"code_{i}"] = _picture(f"Office code {i}", f"code_{i}", 1.6, 0.25)
    M["error"] = _picture("Office error", "error", 2.0, 0.25)
    for n, glow in (("poster_0", 0), ("poster_1", 0), ("poster_2", 0), ("whiteboard", 0), ("wallscreen", 1.3), ("dusk", 1.15)):
        M[n] = _picture("Office " + n, n, glow, 0.35 if n == "whiteboard" else 0.7)
    return M


# ---------------------------------------------------------------- mesh building
class Shape:
    """Collects boxes, tubes and panes into one mesh."""

    def __init__(self, M):
        self.M, self.v, self.f, self.m, self.uv, self.flat, self.edge = M, [], [], [], [], [], {}

    def add(self, verts, faces, mat, uv=None, flat=True):
        n = len(self.v)
        self.v += [tuple(p) for p in verts]
        for i, f in enumerate(faces):
            self.f.append([n + k for k in f])
            self.m.append(mat)
            self.uv.append(uv[i] if uv else None)
            self.flat.append(flat)

    def box(self, c, s, mat, turn=None):
        c, h = Vector(c), Vector(s) / 2
        pts = [Vector((x * h.x, y * h.y, z * h.z)) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
        self.add([c + (turn @ p if turn else p) for p in pts], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat)

    def span(self, a, b, mat):
        a, b = Vector(a), Vector(b)
        self.box((a + b) / 2, b - a, mat)

    def pane(self, o, u, v, mat):
        """Picture pane: corner o, edges u (picture right) and v (picture up)."""
        o, u, v = Vector(o), Vector(u), Vector(v)
        self.add([o, o + u, o + u + v, o + v], [(0, 1, 2, 3)], mat, [((0, 0), (1, 0), (1, 1), (0, 1))])

    def tube(self, pts, r, mat, seg=8, caps=True):
        """Round bar through points; r is a number or one per point."""
        pts = [Vector(p) for p in pts]
        rs = r if isinstance(r, (list, tuple)) else [r] * len(pts)
        rings, side = [], None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            if side is None:
                side = d.orthogonal().normalized()
            side = (side - d * side.dot(d)).normalized()
            up = d.cross(side)
            rings.append([p + (side * math.cos(t) + up * math.sin(t)) * rs[i] for t in (2 * math.pi * k / seg for k in range(seg))])
        faces = [(a * seg + k, a * seg + (k + 1) % seg, (a + 1) * seg + (k + 1) % seg, (a + 1) * seg + k) for a in range(len(pts) - 1) for k in range(seg)]
        self.add([q for x in rings for q in x], faces, mat, flat=False)
        if caps:
            self.add(rings[0], [tuple(reversed(range(seg)))], mat)
            self.add(rings[-1], [tuple(range(seg))], mat)

    def mesh(self, name, bevel=0.0):
        me = bpy.data.meshes.new("Office_" + name)
        me.from_pydata(self.v, [], self.f)
        names = list(dict.fromkeys(self.m))
        for n in names:
            me.materials.append(self.M[n])
        me.polygons.foreach_set("material_index", [names.index(n) for n in self.m])
        me.polygons.foreach_set("use_smooth", [not x for x in self.flat])
        uv = me.uv_layers.new(name="UV").data
        for p, co in zip(me.polygons, self.uv):
            if co:
                for li, c in zip(p.loop_indices, co):
                    uv[li].uv = c
        if self.edge:
            me.attributes.new("edge", "FLOAT", "POINT").data.foreach_set("value", [self.edge.get(i, 0.0) for i in range(len(self.v))])
        if bevel:
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(me)
            sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle() > 1.0 and min(f.calc_area() for f in e.link_faces) > 4 * bevel * bevel and not any(f.smooth for f in e.link_faces)]
            bmesh.ops.bevel(bm, geom=sharp, offset=bevel, segments=2, profile=0.6, affect="EDGES", clamp_overlap=True)
            bm.to_mesh(me)
            bm.free()
        return me


def _laptop(M, screen):
    """Origin under the middle of the base; the user sits at +Y. Returns a mesh with its screen lit."""
    s = Shape(M)
    s.box((0, 0, 0.009), (0.325, 0.222, 0.014), "silver")
    s.box((0, -0.028, 0.0163), (0.285, 0.105, 0.0012), "keys")
    for i in range(5):  # rows of keys
        for j in range(14):
            if not (i == 4 and 4 <= j <= 8):
                s.box((-0.1315 + j * 0.0202, -0.070 + i * 0.0205, 0.0176), (0.0168, 0.0168, 0.0016), "plastic")
    s.box((0, -0.070 + 4 * 0.0205, 0.0176), (0.096, 0.0168, 0.0016), "plastic")
    s.box((0, 0.068, 0.0163), (0.105, 0.062, 0.0008), "alu")
    up, back = Vector((0, -math.sin(LID), math.cos(LID))), Vector((0, -math.cos(LID), -math.sin(LID)))
    hinge = Vector((0, -0.112, 0.014))
    turn = Matrix((Vector((1, 0, 0)), -back, up)).transposed()
    s.box(hinge + up * 0.108 + back * 0.003, (0.325, 0.006, 0.212), "silver", turn)
    s.box(hinge + up * 0.108 - back * 0.0004, (0.315, 0.001, 0.202), "plastic", turn)
    o = hinge + up * 0.014 - back * 0.0014
    s.pane(o + Vector((0.150, 0, 0)), (-0.300, 0, 0), up * 0.188, screen)
    return s.mesh("laptop_" + screen, 0.0012)


def _chair(M, arms):
    """Mesh office chair for somebody facing -Y with the hips at the origin."""
    s = Shape(M)
    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.3
        d = Vector((math.cos(a), math.sin(a), 0))
        s.tube([Vector((0, 0.02, 0.115)), Vector((0, 0.02, 0)) + d * 0.27 + Vector((0, 0, 0.075))], [0.026, 0.015], "chair", 6)
        c = Vector((0, 0.02, 0.028)) + d * 0.27
        x = d.cross(Vector((0, 0, 1)))
        s.tube([c - x * 0.021, c + x * 0.021], 0.028, "plastic", 10)
    s.tube([(0, 0.02, 0.10), (0, 0.02, SEAT - 0.07)], 0.024, "steel", 10)
    s.box((0, 0.02, SEAT - 0.072), (0.22, 0.24, 0.03), "plastic")
    n, m = 10, 9  # cushion: rounded outline, front edge falls away
    pts = []
    for lay, (z, k) in enumerate(((SEAT - 0.052, 0.90), (SEAT - 0.030, 1.0), (SEAT - 0.010, 0.985), (SEAT, 0.90))):
        for i in range(32):
            t = 2 * math.pi * i / 32
            cx, cy = math.copysign(abs(math.cos(t)) ** 0.45, math.cos(t)), math.copysign(abs(math.sin(t)) ** 0.45, math.sin(t))
            y = -0.005 + cy * 0.235 * k
            pts.append((cx * 0.245 * k, y, z - 0.030 * max(0, (-y - 0.10) / 0.14) ** 2))
    f = [(a * 32 + i, a * 32 + (i + 1) % 32, (a + 1) * 32 + (i + 1) % 32, (a + 1) * 32 + i) for a in range(3) for i in range(32)]
    s.add(pts, f + [tuple(range(96, 128)), tuple(reversed(range(32)))], "chair", flat=False)
    # back: curved frame with a mesh panel
    line = lambda u: Vector((0, 0.262 + 0.055 * u - 0.05 * math.sin(math.pi * min(1, u * 1.3)), 0.56 + 0.52 * u))
    grid = []
    for j in range(m):
        u = j / (m - 1)
        w = 0.215 + 0.022 * math.sin(math.pi * u) - 0.02 * u
        for i in range(n):
            x = 2 * i / (n - 1) - 1
            grid.append(line(u) + Vector((x * w, -0.045 * x * x + 0.01, 0)))
    s.add(grid, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(m - 1) for i in range(n - 1)], "mesh", flat=False)
    rim = [grid[j * n] for j in range(m)] + [grid[(m - 1) * n + i] for i in range(1, n)] + [grid[j * n + n - 1] for j in range(m - 2, -1, -1)] + [grid[i] for i in range(n - 2, -1, -1)]
    s.tube(rim, 0.012, "chair", 6)
    s.tube([(0, 0.13, SEAT - 0.07), (0, 0.27, SEAT - 0.05), (0, 0.315, 0.60), (0, 0.300, 0.80)], 0.019, "chair", 8)
    if arms:
        for x in (-1, 1):
            s.tube([(x * 0.20, 0.06, SEAT - 0.06), (x * 0.275, 0.06, SEAT - 0.05), (x * 0.285, 0.05, 0.655)], 0.014, "chair", 8)
            s.box((x * 0.285, 0.0, 0.668), (0.055, 0.25, 0.024), "plastic")
    return s.mesh("chair_arms" if arms else "chair", 0.004)


def _desk(M):
    """One place: top, one shared leg frame at its left end (+X), cable tray."""
    s = Shape(M)
    y0, y1 = NEAR - DEEP, NEAR
    s.span((-WIDE / 2 + 0.001, y0, DESK - 0.034), (WIDE / 2 - 0.001, y1, DESK), "wood")
    for x in (-WIDE / 2 + 0.05, WIDE / 2 - 0.05):
        s.span((x - 0.02, y0 + 0.05, 0), (x + 0.02, y0 + 0.09, DESK - 0.034), "steel")
        s.span((x - 0.02, y1 - 0.12, 0), (x + 0.02, y1 - 0.08, DESK - 0.034), "steel")
        s.span((x - 0.02, y0 + 0.05, DESK - 0.075), (x + 0.02, y1 - 0.08, DESK - 0.034), "steel")
    s.span((-WIDE / 2, y0 + 0.02, 0.38), (WIDE / 2, y0 + 0.035, DESK - 0.034), "partition")
    return s.mesh("desk", 0.003)


def _pedestal(M):
    """Drawer unit under the desk to Bob's right; the middle drawer is its own object."""
    s = Shape(M)
    x0, x1, y0, y1 = -0.665, -0.295, NEAR - 0.52, NEAR - 0.02
    for a, b in (((x0, y0, 0.05), (x0 + 0.016, y1, 0.70)), ((x1 - 0.016, y0, 0.05), (x1, y1, 0.70)), ((x0, y0, 0.05), (x1, y0 + 0.016, 0.70)), ((x0, y0, 0.05), (x1, y1, 0.066)), ((x0, y0, 0.684), (x1, y1, 0.70)), ((x0, y0, 0.425), (x1, y1, 0.437))):
        s.span(a, b, "alu")
    s.span((x0 + 0.004, y1, 0.056), (x1 - 0.004, y1 + 0.016, 0.424), "alu")
    s.span((-0.53, y1 + 0.016, 0.36), (-0.43, y1 + 0.028, 0.372), "steel")
    d = Shape(M)
    d.span((x0 + 0.004, y1, 0.440), (x1 - 0.004, y1 + 0.016, 0.694), "alu")
    d.span((-0.53, y1 + 0.016, 0.640), (-0.43, y1 + 0.028, 0.652), "steel")
    for a, b in (((x0 + 0.022, y0 + 0.03, 0.445), (x0 + 0.030, y1, 0.60)), ((x1 - 0.030, y0 + 0.03, 0.445), (x1 - 0.022, y1, 0.60)), ((x0 + 0.022, y0 + 0.03, 0.445), (x1 - 0.022, y1, 0.452)), ((x0 + 0.022, y0 + 0.03, 0.445), (x1 - 0.022, y0 + 0.038, 0.60))):
        d.span(a, b, "steel")
    d.box((-0.48, y1 - 0.15, 0.475), (0.22, 0.20, 0.035), "paper")
    d.box((-0.47, y1 - 0.13, 0.503), (0.15, 0.17, 0.018), "red")
    return s.mesh("pedestal", 0.002), d.mesh("drawer", 0.002)


def _mouse(M):
    s = Shape(M)
    pts, seg = [], 14
    for z, k in ((0, 0.95), (0.012, 1.0), (0.024, 0.82), (0.031, 0.45)):
        pts += [(0.029 * k * math.cos(2 * math.pi * i / seg), 0.052 * k * math.sin(2 * math.pi * i / seg), z) for i in range(seg)]
    s.add(pts, [(a * seg + i, a * seg + (i + 1) % seg, (a + 1) * seg + (i + 1) % seg, (a + 1) * seg + i) for a in range(3) for i in range(seg)] + [tuple(range(3 * seg, 4 * seg))], "plastic", flat=False)
    s.tube([(0, -0.05, 0.008), (0.01, -0.09, 0.004), (0.05, -0.14, 0.004), (0.06, -0.20, 0.004)], 0.0022, "plastic", 5)
    return s.mesh("mouse")


def _cup(M):
    s = Shape(M)
    s.tube([(0, 0, 0), (0, 0, 0.095)], [0.029, 0.040], "cup", 20, False)
    s.tube([(0, 0, 0.093), (0, 0, 0.098)], [0.0415, 0.0415], "paper", 20, False)
    s.tube([(0, 0, 0.080), (0, 0, 0.082)], [0.037, 0.037], "coffee", 20)
    s.tube([(0, 0, 0.035), (0, 0, 0.060)], [0.0339, 0.0363], "red", 20, False)
    return s.mesh("cup")


def _plant(M, seed, leaves=46, size=1.0):
    r, s = random.Random(seed), Shape(M)
    s.tube([(0, 0, 0), (0, 0, 0.075 * size)], [0.036 * size, 0.047 * size], "pot", 16)
    s.tube([(0, 0, 0.073 * size), (0, 0, 0.0765 * size)], 0.043 * size, "soil", 16)
    for _ in range(leaves):
        a, out, h = r.random() * 6.283, r.uniform(0.03, 0.105) * size, r.uniform(0.05, 0.17) * size
        d, x = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        root = Vector((0, 0, 0.074 * size))
        mid, tip = root + d * out * 0.6 + Vector((0, 0, h)), root + d * out * 1.25 + Vector((0, 0, h * r.uniform(0.75, 1.1)))
        w = r.uniform(0.010, 0.018) * size
        s.add([root + d * 0.01, mid - x * w, mid + x * w, tip], [(0, 1, 2), (1, 3, 2)], "leaf", flat=False)
    return s.mesh("plant_%d" % seed)


def _papers(M):
    s = Shape(M)
    for i, a in enumerate((0.1, -0.12, 0.3)):
        s.box((0.01 * i, 0.006 * i, 0.002 + 0.003 * i), (0.21, 0.297, 0.002), "paper", Matrix.Rotation(a, 3, "Z"))
    return s.mesh("papers")


def _charger(M):
    s = Shape(M)
    s.box((0, 0, 0.015), (0.055, 0.12, 0.028), "plastic")
    s.tube([(0, -0.06, 0.012), (0.03, -0.12, 0.004), (0.12, -0.16, 0.004), (0.17, -0.10, 0.004)], 0.003, "plastic", 5)
    s.tube([(0, 0.06, 0.012), (-0.03, 0.11, 0.004), (-0.10, 0.12, 0.004)], 0.003, "plastic", 5)
    return s.mesh("charger", 0.003)


def _room(M, full):
    s = Shape(M)
    x0, x1, y0, y1 = ROOM
    top, low = 2.95, 2.66
    s.span((x0, y0, -0.05), (x1, y1, 0), "carpet")
    # ceiling: lit steps cut into a lower white field
    holes = [(-2.4, 3.9, -2.5, 0.55), (-3.9, 3.9, 1.75, 4.3)]
    ys = [y0] + [v for h in holes for v in h[2:]] + [y1]
    for a, b in ((ys[0], ys[1]), (ys[2], ys[3]), (ys[4], ys[5])):
        s.span((x0, a, low), (x1, b, top), "soffit")
    for hx0, hx1, hy0, hy1 in holes:
        s.span((x0, hy0, low), (hx0, hy1, top), "soffit")
        s.span((hx1, hy0, low), (x1, hy1, top), "soffit")
        n = len(s.v)  # panel with a glow that fades from the edge inwards
        w = 0.55
        out = [(hx0, hy0), (hx1, hy0), (hx1, hy1), (hx0, hy1)]
        ins = [(hx0 + w, hy0 + w), (hx1 - w, hy0 + w), (hx1 - w, hy1 - w), (hx0 + w, hy1 - w)]
        s.add([(*p, top) for p in out + ins], [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)] + [(4, 5, 6, 7)], "glowboard")
        s.edge.update({n + i: 1.0 if i < 4 else 0.10 for i in range(8)})
        e = 0.035  # the strip itself, just visible above a lip
        for a, b in (((hx0, hy0, 0), (hx1, hy0 + e, 0)), ((hx0, hy1 - e, 0), (hx1, hy1, 0)), ((hx0, hy0, 0), (hx0 + e, hy1, 0)), ((hx1 - e, hy0, 0), (hx1, hy1, 0))):
            s.span((*a[:2], low + 0.12), (*b[:2], low + 0.16), "cove")
        for i in range(3):  # small round downlights in the lower field
            x = hx0 + (hx1 - hx0) * (i + 0.5) / 3
            s.tube([(x, hy1 + 0.45, low + 0.004), (x, hy1 + 0.45, low - 0.004)], 0.055, "lamp", 16)
    # walls
    s.span((x0 - 0.1, y0, 0), (x0, y1, top), "wall")
    s.span((x0, y1, 0), (x1, y1 + 0.1, top), "wall")
    for x in (2.75, ):
        s.span((x, 1.05, 0), (x + 0.42, 1.47, low), "wall")
    s.span((-0.62, y1 - 0.4, 0), (-0.20, y1, low), "wall")
    # windows: the -Y wall and the +X wall, dusk outside
    sill, head = 0.86, 2.28
    for side in range(2):
        a, b = (x0, x1) if side == 0 else (y0, y1)
        P = (lambda u, d, z: (u, y0 - d, z)) if side == 0 else (lambda u, d, z: (x1 + d, u, z))

        def slab(u0, d0, z0, u1, d1, z1, mat):
            p, q = P(u0, d0, z0), P(u1, d1, z1)
            s.span([min(i, j) for i, j in zip(p, q)], [max(i, j) for i, j in zip(p, q)], mat)
        slab(a, 0, 0, b, 0.12, sill, "wall")
        slab(a, 0, head, b, 0.12, top, "wall")
        slab(a, -0.05, sill - 0.03, b, 0.12, sill, "soffit")
        n = 6
        for i in range(n + 1):
            u = a + (b - a) * i / n
            thick = 0.17 if i % 2 == 0 else 0.03
            slab(max(a, u - thick), 0, sill, min(b, u + thick), 0.10, head, "wall" if i % 2 == 0 else "alu")
        slab(a, 0.03, head - 0.48, b, 0.07, head - 0.45, "alu")
        for k in range(5 if full else 0):  # blinds pulled most of the way up
            slab(a, 0.0, head - 0.03 - k * 0.032, b, 0.028, head - 0.026 - k * 0.032, "paper")
        if side == 0:
            s.pane((x1 + 1, y0 - 1.6, -0.1), (x0 - x1 - 2, 0, 0), (0, 0, 3.3), "dusk")
        else:
            s.pane((x1 + 1.6, y0 - 1, -0.1), (0, y1 - y0 + 2, 0), (0, 0, 3.3), "dusk")
    # back wall: whiteboard, posters, frosted glass room
    s.span((-3.75, y1 - 0.03, 0.95), (-1.75, y1, 2.10), "alu")
    s.pane((-3.71, y1 - 0.034, 0.99), (1.92, 0, 0), (0, 0, 1.07), "whiteboard")
    g0 = 0.15
    for i in range(5):
        x = g0 + i * 1.08
        s.span((x - 0.025, y1 - 0.55, 0), (x + 0.025, y1 - 0.50, 2.4), "alu")
        if i < 4:
            s.span((x, y1 - 0.53, 0.06), (x + 1.08, y1 - 0.52, 2.37), "frost")
    for z in (0.03, 2.4):
        s.span((g0, y1 - 0.55, z - 0.03), (g0 + 4.32, y1 - 0.50, z + 0.03), "alu")
    # left wall and the pillars: posters, wall screen
    for y, z, h, mat in ((0.30, 1.12, 0.92, "poster_0"), (1.25, 1.12, 0.92, "poster_1")):
        w = h * 512 / 720
        s.span((x0, y - w / 2 - 0.02, z - 0.02), (x0 + 0.02, y + w / 2 + 0.02, z + h + 0.02), "plastic")
        s.pane((x0 + 0.022, y - w / 2, z), (0, w, 0), (0, 0, h), mat)
    s.pane((2.79, 1.046, 1.18), (0.34, 0, 0), (0, 0, 0.48), "poster_2")
    s.pane((2.746, 1.43, 1.18), (0, -0.34, 0), (0, 0, 0.48), "poster_1")
    s.span((-1.10, y0, 1.02), (0.70, y0 + 0.05, 2.08), "plastic")
    s.pane((0.67, y0 + 0.052, 1.05), (-1.74, 0, 0), (0, 0, 0.98), "wallscreen")
    s.span((-1.25, y0 - 0.02, sill - 0.05), (0.85, y0 + 0.012, head), "wall")
    return s.mesh("room")


# ---------------------------------------------------------------- assembly
def parts(col, *names):
    return [o for o in col.all_objects if o.get("part") in names]


def screen_glow(col, name, laptop, color, power, size=0.30):
    """Small light just in front of a laptop's screen."""
    d = bpy.data.lights.new(name, "AREA")
    d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", size, size * 0.62, power, color
    d.use_shadow = False
    o = bpy.data.objects.new(name, d)
    m = laptop.matrix_basis @ Matrix.Translation((0, -0.125, 0.12))
    way = laptop.matrix_basis.to_3x3() @ Vector((0, math.cos(LID), math.sin(LID)))
    o.location, o.rotation_euler = m.translation + way * 0.02, way.to_track_quat("-Z", "Y").to_euler()
    col.objects.link(o)
    return o


def light(scene, col):
    """Dusk outside, warm coves inside."""
    def area(name, at, to, size, power, color, shadow=True):
        d = bpy.data.lights.new(name, "AREA")
        d.shape, d.size, d.size_y, d.energy, d.color, d.use_shadow = "RECTANGLE", *size, power, color, shadow
        o = bpy.data.objects.new(name, d)
        o.location = at
        o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        col.objects.link(o)
        return o
    warm, blue = (1.0, 0.74, 0.43), (0.45, 0.60, 1.0)
    area("Cove desk", (0.6, -0.9, 2.62), (0.6, -0.9, 0), (5.4, 2.4), 125, warm)
    area("Cove back", (0.0, 3.0, 2.62), (0.0, 3.0, 0), (6.6, 2.0), 150, warm)
    area("Dusk front", (0.2, -4.7, 1.6), (0.2, 0, 0.9), (9.0, 1.4), 46, blue, False)
    area("Dusk side", (5.3, 0.2, 1.6), (0, 0.2, 0.9), (9.0, 1.4), 60, blue)
    area("Bounce", (0.2, 0.2, 0.01), (0.2, 0.2, 3), (9, 9), 75, (1.0, 0.82, 0.62), False)
    w = bpy.data.worlds.new("Office dusk")
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.30, 0.31, 0.42, 1), 0.22
    scene.world = w


def build(scene, detail="grey"):
    full = detail == "full"
    M = _materials(full)
    col = bpy.data.collections.new("Office")
    scene.collection.children.link(col)

    def put(name, me, at=(0, 0, 0), yaw=0.0, part="room"):
        o = bpy.data.objects.new("Office_" + name, me)
        o.location, o.rotation_euler.z, o["part"] = at, yaw, part
        col.objects.link(o)
        return o
    put("room", _room(M, full))
    desk, chair, armed, mouse, cup, papers, charger = _desk(M), _chair(M, False), _chair(M, True), _mouse(M), _cup(M), _papers(M), _charger(M)
    lap = [_laptop(M, f"code_{i}") for i in range(4)]
    plants = [_plant(M, i, 46, 1.15) for i in range(2)]
    ped, drawer = _pedestal(M)
    r = random.Random(8)
    places = (("wing", -WIDE), ("0", 0.0), ("1", WIDE), ("2", 2 * WIDE))
    for i, (k, x) in enumerate(places):
        for row, yaw, y in (("a", 0.0, 0.0), ("b", math.pi, FAR_SEAT)):
            side = -1 if yaw else 1
            wing = k == "wing"
            tag = ("wing_near" if row == "a" else "wing_far") if wing else f"desk_{row}{k}"
            put(f"desk_{row}{k}", desk, (x, y, 0), yaw, tag)
            mine = row == "a" and k == "0"
            put(f"chair_{row}{k}", chair if mine else armed, (x, y + side * 0.02, 0), yaw + (0 if mine else r.uniform(-0.12, 0.12)), tag if wing else "chair_bob" if mine else f"chair_{row}{k}")
            at = lambda dx, dy: (x + side * dx, y + side * dy, DESK)
            if mine:
                put("laptop_bob", _laptop(M, "error"), at(0.03, -0.665), 0.10, "laptop_bob")
                put("mouse_bob", mouse, at(-0.60, -0.60), 0.2, "desk_a0")
                put("cup_bob", cup, at(0.42, -0.72), 0.4, "desk_a0")
                put("papers_bob", papers, at(0.47, -0.45), -0.3, "desk_a0")
                put("charger_bob", charger, at(0.33, -0.90), 0.5, "desk_a0")
                continue
            if wing and row == "a":  # this neighbour sits a little closer to Bob
                at = lambda dx, dy: (x + 0.10 + dx, dy, DESK)
                bpy.data.objects["Office_chair_awing"].location = (x + 0.10, 0.09, 0)
            put(f"laptop_{row}{k}", lap[(i * 2 + (row == "b")) % 4], at(0, -0.64), yaw + r.uniform(-0.08, 0.08), tag)
            put(f"mouse_{row}{k}", mouse, at(-0.30, -0.56), yaw + 0.1, tag)
            if (i + (row == "b")) % 2:
                put(f"cup_{row}{k}", cup, at(0.33, -0.60), r.uniform(0, 3), tag)
            elif not (wing and row == "a"):
                put(f"papers_{row}{k}", papers, at(0.42, -0.50), yaw + r.uniform(-0.3, 0.3), tag)
    s = Shape(M)  # low partition with a cap
    s.span((-WIDE / 2, WALL - 0.014, DESK - 0.03), (2.5 * WIDE, WALL + 0.014, DESK + 0.30), "partition")
    s.span((-WIDE / 2, WALL - 0.020, DESK + 0.30), (2.5 * WIDE, WALL + 0.020, DESK + 0.312), "alu")
    put("partition", s.mesh("partition", 0.002), part="partition")
    s = Shape(M)
    s.span((-1.5 * WIDE, WALL - 0.014, DESK - 0.03), (-WIDE / 2, WALL + 0.014, DESK + 0.30), "partition")
    s.span((-1.5 * WIDE, WALL - 0.020, DESK + 0.30), (-WIDE / 2, WALL + 0.020, DESK + 0.312), "alu")
    put("partition_wing", s.mesh("partition_wing", 0.002), part="wing_far")
    s = Shape(M)
    s.span((0.40, WALL + 0.02, DESK), (0.72, WALL + 0.125, DESK + 0.012), "partition")
    put("plant_bob", plants[0], (0.60, WALL + 0.085, DESK), 0, "desk_a0")
    put("plant_1", plants[1], (2.05, WALL + 0.085, DESK), 1, "desk_a1")
    put("pedestal", ped, part="desk_a0")
    put("drawer", drawer, part="drawer")
    # the desk where the others gather, and more places behind
    for i, (at, yaw) in enumerate(((GROUP, math.pi / 2), (Vector((1.15, 3.30, 0)), 0.0), (Vector((2.55, 3.30, 0)), 0.0))):
        put(f"desk_g{i}", desk, at, yaw, "group" if i == 0 else "back")
        q = Matrix.Rotation(yaw, 3, "Z")
        put(f"laptop_g{i}", lap[(i + 1) % 4], at + q @ Vector((0, -0.64, DESK)), yaw, "group" if i == 0 else "back")
        put(f"chair_g{i}", armed, at + q @ Vector((0.0, 0.12, 0)), yaw + 0.35, "group_chair" if i == 0 else "back")
        put(f"cup_g{i}", cup, at + q @ Vector((0.36, -0.55, DESK)), 0, "group" if i == 0 else "back")
    for i, at in enumerate(((-4.6, 4.75, 0), (4.95, 0.75, 0))):
        put(f"bush_{i}", _plant(M, 20 + i, 130, 5.2), at)
    light(scene, col)
    for n, k in (("a1", (0.62, 0.76, 1)), ("b0", (0.62, 0.76, 1)), ("b1", (0.62, 0.76, 1)), ("awing", (0.62, 0.76, 1)), ("bwing", (0.62, 0.76, 1))):
        o = screen_glow(col, "Glow_" + n, bpy.data.objects["Office_laptop_" + n], k, 1.1)
        o["part"] = {"awing": "wing_near", "bwing": "wing_far"}.get(n, "glow")
    screen_glow(col, "Glow_bob", bpy.data.objects["Office_laptop_bob"], (1.0, 0.16, 0.10), 2.2)["part"] = "laptop_bob"
    return col


def triangles(col):
    n = 0
    for o in col.all_objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            n += len(o.data.loop_triangles)
    return n


if __name__ == "__main__":
    import time
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    t = time.time()
    c = build(scene, "full")
    print("BUILD %.1f s, objects %d, triangles %d, unique meshes %d" % (time.time() - t, len(c.objects), triangles(c), len({o.data for o in c.objects if o.type == "MESH"})))
    out = os.path.join(HERE, "..", "out", "blender", "act1", "office")
    os.makedirs(out, exist_ok=True)
    r = scene.render
    r.engine = "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y, scene.eevee.taa_render_samples = 540, 960, 16
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.sensor_fit, cam.data.sensor_height, cam.data.clip_start = "VERTICAL", 24, 0.05
    scene.collection.objects.link(cam)
    scene.camera = cam
    for name, at, to, lens, hide in (("set_front", (0.55, -1.75, 1.45), (-0.9, 1.6, 1.0), 20, ("desk_b0", "chair_b0")), ("set_behind", (-0.65, 1.5, 1.35), (0.1, -1.2, 0.85), 20, ()), ("set_side", (-2.2, -0.9, 1.35), (0.6, 0.2, 0.85), 22, ("wing_near", "wing_far")), ("set_wide", (-4.6, 0.6, 1.7), (2.0, 0.4, 1.2), 14, ())):
        gone = parts(c, *hide)
        for o in gone:
            o.hide_render = True
        cam.location, cam.data.lens = at, lens
        cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        r.filepath = os.path.join(out, name + ".png")
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print("STILL %s %.1f s" % (name, time.time() - t))
        for o in gone:
            o.hide_render = False
