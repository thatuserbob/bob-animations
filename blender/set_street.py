"""Act 1 street set: a tight, busy downtown Nairobi walkway (see ACT1_CONTRACT.md).

    import set_street
    col = set_street.build(scene, detail="grey")   # Collection "Street"
    set_street.SELLER_SPOTS / BUYER_SPOTS          # [(x, y, facing)], ready at import

`facing` is a Z rotation in radians for a model whose front is -Y at rotation 0:
0 looks -Y, pi/2 looks +X, pi looks +Y, -pi/2 looks -X.

Surfaces are "kinds" (paving, wall, cloth, plastic, ...): one material per kind, tinted by the
mesh colour attribute "Col" times the object colour. `full` only has to upgrade `kind_material()`
and add props; positions stay the same.

Second-hand clothes (heaps, hung stock, folded stacks, bales, price cards) come from mtumba.py, baked in
cache/street_mtumba.blend; without that file the older simple shapes are used.

Demo: blender -b --python set_street.py -- [1,2,3]
"""

import math
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy
from mathutils import Matrix, Vector, noise

from bob_lib import material
import mtumba

# ------------------------------------------------------------------ dimensions

Y0, Y1 = 18.0, -42.0            # block runs from Y0 down to Y1
LANE = (-16.0, -19.0)           # side lane opening on the +X side
FACE, BACK = 2.2, 10.0          # near shopfront face, back of the near buildings
FAR_FACE, FAR_BACK = -14.0, -20.0
CLEAR_X, HEADROOM = 0.65, 2.1
KERB_X, ROAD_Z = -1.7, -0.15
CANOPY_Z, CANOPY_X = 3.0, -0.3
STRIP_X = -1.14                 # centre line of the floor sellers' strip (0.9 wide)
TABLE_X = 1.04                  # centre line of the stall tables (0.7 deep)
SEED = 11

# ------------------------------------------------------------------ plans (plain data)

# Floor sellers from Y0 down: goods, "S" = gap where a seller sits, "B" = gap where a buyer stands.
UNIT_LEN = {"heap_l": 2.1, "heap_m": 1.55, "shoes": 1.5, "low_phone": 1.2, "low_veg": 1.3,
            "sacks": 1.35, "cartons": 0.95, "jerry": 0.95, "rack": 1.5, "S": 0.72, "B": 0.62}
STRIP = ("heap_l S shoes B low_phone S heap_m B rack S heap_l B sacks S low_veg cartons "
         "rack S B heap_l jerry S low_phone B shoes S heap_l B rack S heap_m cartons "
         "low_veg S B heap_l S sacks rack B S shoes low_phone B heap_l S rack "
         "heap_m cartons jerry").split()

# Near shops from Y0 to the lane, then from the lane to Y1: (width, kind, name, line 2, tables)
SHOPS_A = [
    (3.2, "open", "MTUMBA CORNER", "BEI POA - FRESH BALES", ("folded", "shoes")),
    (3.8, "window", "FUNDI WA SIMU", "PHONE REPAIR", ("phone", "phone")),
    (3.0, "shutter", "KAMAU & SONS", "WHOLESALERS", ("bags", "folded")),
    (3.6, "window", "BARAKA", "ELECTRONICS", ("phone", "caps")),
    (4.0, "open", "AKINYI", "BOUTIQUE", ("folded", "bags")),
    (3.0, "window", "KINYOZI", "SHAVE - FADE - DESIGN", ("caps",)),
    (3.4, "window", "SIMU POINT", "COVERS - CHARGERS", ("phone", "shoes")),
    (3.2, "open", "CHAPATI CORNER", "CAFE", ("veg", "folded")),
    (3.6, "shutter", "OTIENO", "HARDWARE LTD", ("shoes", "bags")),
    (3.2, "window", "UPENDO", "CYBER & PRINTING", ("phone",)),
]
SHOPS_B = [
    (3.4, "open", "MOTURAAA", "MUTURA - SMOKIE", ("veg", "folded")),
    (3.0, "window", "DUKA LA DAWA", "CHEMIST", ("caps",)),
    (3.8, "window", "NEEMA", "BEAUTY PARLOUR", ("phone", "bags")),
    (3.2, "shutter", "WAFULA", "SHOES", ("shoes", "shoes")),
    (3.6, "open", "WAMBUI", "TAILORING", ("folded", "caps")),
    (3.0, "window", "RIZIKI", "GENERAL SHOP", ("phone",)),
    (3.0, "open", "MWANGI", "UNIFORMS", ("folded", "bags")),
]
# Buildings above them: (number of shops, floors, wall colour, vertical sign)
BLOCKS_A = [(2, 4, "#b9a27c", "LODGING"), (3, 3, "#7f9a94", None),
            (2, 5, "#a8745a", "SALON"), (3, 6, "#b4b0a4", "HOTEL")]
BLOCKS_B = [(2, 5, "#c2b184", None), (3, 4, "#8d8f8a", "COLLEGE"), (2, 6, "#9c8468", None)]
FAR_BLOCKS = [(9, 5, "#a89a80", "MAMA NJERI", "GROCERIES"), (11, 4, "#87938f", "AMANI", "BOOKSHOP"),
              (8, 6, "#b59a72", "NYAMA CHOMA", "JOINT"), (12, 4, "#94705c", "MUTUA", "PHOTO STUDIO"),
              (10, 6, "#aaa89e", "CHEPKOECH", "OPTICIANS"), (10, 5, "#7c8a80", "MANDAZI", "BAKERY")]

SIGN_COLS = [("#c8202a", "#ffffff"), ("#f2c230", "#1a1a1a"), ("#1d4f9c", "#ffffff"),
             ("#1e7a3c", "#ffffff"), ("#f1efe8", "#c8202a"), ("#e8641c", "#ffffff"),
             ("#6a2b86", "#ffffff"), ("#161616", "#f2c230")]
CLOTH = ["#b3262c", "#24508f", "#dba52b", "#26713f", "#e3ddd0", "#7a2b62", "#c96a2a", "#1c1d22",
         "#5f87b3", "#d98aa0", "#6e7a45", "#8f8f92", "#2c3650", "#efe9dc", "#3c9a9a", "#7b4a30"]
BAGC = ["#1b1c20", "#28324a", "#7d1f28", "#56422f", "#3d4a3a", "#b0342c", "#205f86", "#8c6a3e",
        "#c9b79a", "#5a2f58"]
SHOEC = ["#1a1a1a", "#d9d5ca", "#3a2618", "#5c4030", "#2c3650", "#77787c", "#8c6a4a", "#8a2a2c", "#1c1d22", "#4d6484", "#b9ab90", "#b3262c"]
PRICES = ["50/=", "100/=", "3 KWA 100", "200/=", "BEI POA", "MIA MBILI", "30/=", "FIFTY BOB"]


def _shop_spans():
    """[(y_top, y_bottom, shop)] for both runs of near shops."""
    out = []
    for start, shops in ((Y0, SHOPS_A), (LANE[1], SHOPS_B)):
        y = start
        for s in shops:
            out.append((y, y - s[0], s))
            y -= s[0]
    return out


def _plan():
    """Positions of everything a crowd has to know about. Pure arithmetic, no bpy."""
    units, tables, sellers, buyers = [], [], [], []
    y, prev = Y0 - 0.25, None
    for t in STRIP:
        length = UNIT_LEN[t]
        mid = y - length / 2
        if mid - length / 2 < Y1:
            break
        if t == "S":
            sellers.append((-1.3, round(mid, 3), math.pi / 2))
        elif t == "B":
            # looks at the goods behind (+Y) or ahead (-Y), whichever is not another gap
            buyers.append((-1.05, round(mid, 3), 0.0 if prev == "S" else math.pi))
        else:
            units.append((t, round(mid, 3)))
        y -= length + 0.04
        prev = t
    for i, (a, b, shop) in enumerate(_shop_spans()):
        top, bot = a - 0.2, b + 0.2
        gap = 0.8                                     # way into the shop, room for one buyer
        first = i % 2 == 0
        gy = top - gap / 2 if first else bot + gap / 2
        # half of the buyers face the tables, half face the shop window
        face = math.pi / 2 if i % 3 == 0 else (0.0 if first else math.pi)
        buyers.append((1.1, round(gy, 3), face))
        t0, t1 = (top - gap, bot) if first else (top, bot + gap)
        n = len(shop[4])
        length = (t0 - t1) / n
        for k, kind in enumerate(shop[4]):
            tables.append((kind, round(t0 - (k + .5) * length, 3), min(length - 0.06, 1.7)))
        sellers.append((1.88, tables[-1 if first else -n][1], -math.pi / 2))
    return units, tables, sellers, buyers


UNITS, TABLES, SELLER_SPOTS, BUYER_SPOTS = _plan()

# ------------------------------------------------------------------ colour and materials


def lin(c, k=1.0):
    """'#rrggbb' or linear tuple -> linear rgb."""
    if isinstance(c, str):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return tuple(min(1.0, x * k) for x in c)


# kind: (roughness, metallic, emission strength)
KINDS = {
    "asphalt": (.75, 0, 0), "wet": (.08, 0, 0), "paving": (.6, 0, 0), "concrete": (.85, 0, 0),
    "wall": (.9, 0, 0), "metal": (.45, .6, 0), "paint": (.45, 0, 0), "glass": (.12, 0, 0),
    "cloth": (.95, 0, 0), "leather": (.62, 0, 0), "plastic": (.4, 0, 0), "wood": (.8, 0, 0), "card": (.9, 0, 0),
    "produce": (.5, 0, 0), "cable": (.7, 0, 0), "sign": (.5, 0, .25), "ink": (.6, 0, .25),
    "bright": (.5, 0, 5.0), "warm": (.5, 0, 2.0), "dimlit": (.5, 0, .7),
}


def kind_material(kind, detail="grey"):
    name = f"ST_{kind}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    rough, metal, emit = KINDS[kind]
    m = material(name, (1, 1, 1), rough)
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Metallic"].default_value = metal
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_name = "Col"
    o = nt.nodes.new("ShaderNodeObjectInfo")
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "MULTIPLY"
    nt.links.new(a.outputs["Color"], mul.inputs[0])
    nt.links.new(o.outputs["Color"], mul.inputs[1])
    nt.links.new(mul.outputs[0], p.inputs["Base Color"])
    if emit:
        nt.links.new(mul.outputs[0], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = emit
    return m


# ------------------------------------------------------------------ mesh builder


class Geo:
    """Collects faces with a kind and a colour, then becomes one mesh."""

    def __init__(self):
        self.v, self.f, self.c, self.k, self.s = [], [], [], [], []

    def add(self, verts, faces, col, kind, smooth=False, m=None):
        o = len(self.v)
        self.v += [tuple(m @ Vector(p)) for p in verts] if m else [tuple(p) for p in verts]
        self.f += [tuple(i + o for i in f) for f in faces]
        many = isinstance(col, list)
        c = None if many else lin(col)
        self.c += [lin(x) for x in col] if many else [c] * len(faces)
        self.k += [kind] * len(faces)
        self.s += [smooth] * len(faces)

    def box(self, x0, x1, y0, y1, z0, z1, col, kind, m=None):
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        self.add(v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2),
                     (1, 3, 7, 5)], col, kind, False, m)

    def loops(self, rings, col, kind, cap=True, smooth=True, m=None):
        n = len(rings[0])
        v = [p for r in rings for p in r]
        f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)
             for i in range(len(rings) - 1) for j in range(n)]
        if cap:
            f += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
        self.add(v, f, col, kind, smooth, m)

    def tube(self, pts, r, col, kind, n=6, m=None, cap=True):
        """Pipe through points; r is a number or one per point."""
        pts = [Vector(p) for p in pts]
        rings = []
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            a = d.cross(Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((1, 0, 0))).normalized()
            b = d.cross(a)
            q = r[i] if isinstance(r, (list, tuple)) else r
            rings.append([p + q * (math.cos(t) * a + math.sin(t) * b)
                          for t in (2 * math.pi * j / n for j in range(n))])
        self.loops(rings, col, kind, cap, True, m)

    def grid(self, nu, nv, fn, col, kind, smooth=True, m=None):
        """fn(u, v) with u, v in 0..1; col is a colour or fn(i, j)."""
        v = [fn(i / nu, j / nv) for i in range(nu + 1) for j in range(nv + 1)]
        w = nv + 1
        f = [(i * w + j, (i + 1) * w + j, (i + 1) * w + j + 1, i * w + j + 1)
             for i in range(nu) for j in range(nv)]
        c = [col(i, j) for i in range(nu) for j in range(nv)] if callable(col) else col
        self.add(v, f, c, kind, smooth, m)

    def blob(self, r, col, kind, e=1.0, nu=10, nv=6, m=None, warp=0.0, seed=0):
        """Superellipsoid: e=1 ellipsoid, e<1 boxier. Optional lumpy warp."""
        def pw(x):
            return math.copysign(abs(x) ** e, x)
        rings = []
        for i in range(nv + 1):
            a = -math.pi / 2 + math.pi * (i + .001) / (nv + .002)
            ring = []
            for j in range(nu):
                t = 2 * math.pi * j / nu
                p = Vector((r[0] * pw(math.cos(a)) * pw(math.cos(t)),
                            r[1] * pw(math.cos(a)) * pw(math.sin(t)), r[2] * pw(math.sin(a))))
                if warp:
                    p *= 1 + warp * noise.noise(p * 6 + Vector((seed, 0, 0)))
                ring.append(p)
            rings.append(ring)
        self.loops(rings, col, kind, True, True, m)

    def mesh(self, name, detail="grey"):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        kinds = sorted(set(self.k))
        for k in kinds:
            me.materials.append(kind_material(k, detail))
        idx = {k: i for i, k in enumerate(kinds)}
        me.polygons.foreach_set("material_index", [idx[k] for k in self.k])
        me.polygons.foreach_set("use_smooth", self.s)
        att = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        att.data.foreach_set("color", [x for f, c in zip(self.f, self.c)
                                       for _ in f for x in (*c, 1.0)])
        me.update()
        return me


class Kit:
    """Holds the collections, the shared meshes and the random stream of one build."""

    PARTS = ("Ground", "Near", "Canopy", "Tables", "Hung", "Floor", "Kerb", "Wires", "Far",
             "Signs", "Lights")

    def __init__(self, scene, detail):
        self.detail = detail
        old = bpy.data.collections.get("Street")
        if old:
            for c in [*old.children_recursive, old]:
                for o in list(c.objects):
                    bpy.data.objects.remove(o)
                bpy.data.collections.remove(c)
        self.root = bpy.data.collections.new("Street")
        scene.collection.children.link(self.root)
        self.cols = {}
        for p in self.PARTS:
            self.cols[p] = bpy.data.collections.new("Street_" + p)
            self.root.children.link(self.cols[p])
        self.meshes = {}
        self.mtumba = mtumba.load()                      # baked clothes available?

    def rng(self, tag):
        return random.Random(f"{SEED}-{tag}")

    def shared(self, name, make):
        if name not in self.meshes:
            g = make()
            self.meshes[name] = g.mesh("ST_" + name, self.detail) if hasattr(g, "tube") else g
        return self.meshes[name]

    def put(self, part, me, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), color=None, name=None):
        if hasattr(me, "tube"):
            me = me.mesh("ST_" + (name or part), self.detail)
        o = bpy.data.objects.new(name or me.name, me)
        o.location, o.rotation_euler, o.scale = loc, rot, scale
        if color is not None:
            o.color = (*lin(color), 1)
        self.cols[part].objects.link(o)
        return o

    def text(self, string, height, width=None):
        """Flat lettering mesh, centred, reading along +X in the XY plane."""
        def make():
            cu = bpy.data.curves.new("tmp", "FONT")
            cu.body, cu.align_x, cu.align_y = string, "CENTER", "CENTER"
            cu.resolution_u = 2
            ob = bpy.data.objects.new("tmp", cu)
            me = bpy.data.meshes.new_from_object(ob)
            bpy.data.objects.remove(ob)
            bpy.data.curves.remove(cu)
            g = Geo()
            g.add([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons],
                  "#ffffff", "ink")
            bpy.data.meshes.remove(me)
            return g
        me = self.shared("txt_" + string, make)
        s = height / 0.7
        w = max(v.co.x for v in me.vertices) - min(v.co.x for v in me.vertices)
        return me, (min(s, width / w) if width else s, s, 1)

    def sign(self, part, centre, w, h, lines, bg, fg, turn, both=False, thick=0.06):
        """Sign board; `turn` is the facing (0 looks -Y), text on the front."""
        g = Geo()
        g.box(-w / 2, w / 2, -thick / 2, thick / 2, -h / 2, h / 2, bg, "sign")
        self.put(part, g, centre, (0, 0, turn), name="sign_" + lines[0])
        for side in ((0, math.pi) if both else (0,)):
            m = Matrix.Translation(centre) @ Matrix.Rotation(turn + side, 4, "Z")
            rows = [(lines[0], h * .42, h * .14 if len(lines) > 1 else 0)]
            if len(lines) > 1:
                rows.append((lines[1], h * .2, -h * .28))
            for s, th, z in rows:
                me, sc = self.text(s, th, w * .9)
                self.put("Signs", me, m @ Vector((0, -thick / 2 - .004, z)),
                         (math.pi / 2, 0, turn + side), sc, fg, "txt_" + s)


# ------------------------------------------------------------------ goods: hanging things
# Local frame: hook at the origin, thing hangs down -Z, width along X.


def torso(widths, depth, length, sleeve, col="#ffffff", seed=0):
    """Garment on a hanger: rippled tube body plus two drooping sleeves."""
    g = Geo()
    rings, n = [], 14
    for i, w in enumerate(widths):
        t = max(0, i - 1) / (len(widths) - 2)
        z = -.07 if i == 0 else -.125 - t * (length - .035)      # sloped shoulders
        ring = []
        for j in range(n):
            a = 2 * math.pi * j / n
            fold = (.7 if i == 0 else 1) + .75 * t * math.sin(a * 5 + seed)
            ring.append((w * math.copysign(abs(math.cos(a)) ** .7, math.cos(a)) * (1 + .04 * t * math.sin(a * 7 + seed)),
                         depth * math.sin(a) * fold, z + .012 * math.sin(a * 3 + seed)))
        rings.append(ring)
    g.loops(rings, col, "cloth", cap=True)
    if sleeve:
        for s in (-1, 1):
            g.tube([(s * (widths[1] - .05), 0, -.165), (s * (widths[1] + .03), .01, -.2 - sleeve * .4),
                    (s * (widths[1] + .065), 0, -.18 - sleeve)], [.05, .062, .056], col, "cloth", 7)
    g.tube([(0, 0, 0), (.02, 0, -.03), (0, 0, -.09)], .005, "#9a9a9a", "metal", 4)
    return g


def trousers(seed=0):
    g = Geo()
    n = 10
    g.loops([[(w * math.cos(2 * math.pi * j / 12), .06 * math.sin(2 * math.pi * j / 12), z)
              for j in range(12)] for w, z in ((.17, -.06), (.18, -.2), (.19, -.32))],
            "#ffffff", "cloth")
    for s in (-1, 1):
        g.loops([[(s * .095 + r * math.cos(2 * math.pi * j / n),
                   .055 * math.sin(2 * math.pi * j / n) + .01 * math.sin(z * 14 + s + seed), z)
                  for j in range(n)] for r, z in ((.095, -.28), (.09, -.55), (.085, -.8), (.09, -1.02))],
                "#ffffff", "cloth")
    g.box(-.17, .17, -.015, .015, -.06, -.03, "#bdbdbd", "plastic")
    g.tube([(0, 0, 0), (0, 0, -.04)], .005, "#9a9a9a", "metal", 4)
    return g


def backpack(small=False):
    g = Geo()
    T = Matrix.Translation
    g.blob((.16, .09, .22), "#ffffff", "cloth", .55, 14, 8, T((0, 0, -.32)))
    g.blob((.12, .05, .11), "#c4c4c4", "cloth", .55, 12, 6, T((0, -.09, -.39)))
    g.tube([(-.04, 0, -.1), (-.03, 0, -.02), (0, 0, 0), (.03, 0, -.02), (.04, 0, -.1)], .01,
           "#8a8a8a", "cloth", 5)
    for s in (-1, 1):
        g.tube([(s * .08, .08, -.14), (s * .11, .14, -.3), (s * .1, .08, -.5)], .014, "#8a8a8a",
               "cloth", 5)
    g.tube([(-.13, -.05, -.24), (0, -.1, -.2), (.13, -.05, -.24)], .006, "#d9d9d9", "metal", 4)
    return g


def handbag():
    """Structured shoulder bag: tapered body, flap, piping, two handles."""
    g = Geo()

    def ring(w, d, z):
        return [(math.copysign(abs(math.cos(t)) ** .45, math.cos(t)) * w, math.copysign(abs(math.sin(t)) ** .6, math.sin(t)) * d
                 * (1 + .06 * math.sin(3 * t + z * 20)), z) for t in (2 * math.pi * j / 18 for j in range(18))]
    g.loops([ring(.15, .055, -.485), ring(.172, .066, -.475), ring(.17, .064, -.40), ring(.155, .05, -.31), ring(.145, .03, -.262), ring(.142, .012, -.258)],
            "#ffffff", "leather", True, True)
    for z, w, d in ((-.478, .174, .068), (-.262, .147, .032)):     # piping
        g.tube([(x, y, z) for x, y, _ in ring(w, d, z)] + [ring(w, d, z)[0]], .004, "#6e6e6e", "leather", 4)
    g.grid(8, 5, lambda u, v: ((u - .5) * (.27 - .05 * v * abs(2 * u - 1)), -.034 - .034 * min(1, v * 1.6) - .004,
                               -.258 - v * (.12 - .035 * abs(2 * u - 1) ** 2)), "#d2d2d2", "leather")
    g.box(-.016, .016, -.082, -.07, -.385, -.36, "#b79a5c", "metal")
    for y in (-.02, .02):
        g.tube([(-.085, y * 1.6, -.285), (-.078, y, -.13), (-.05, y, -.045), (0, y * .6, -.008), (.05, y, -.045), (.078, y, -.13), (.085, y * 1.6, -.285)],
               .0065, "#9a9a9a", "leather", 5)
        for x in (-.085, .085):
            g.box(x - .011, x + .011, y * 1.6 - .008, y * 1.6 + .008, -.30, -.275, "#b79a5c", "metal")
    return g


def duffel():
    g = Geo()
    g.blob((.26, .12, .13), "#ffffff", "cloth", .7, 14, 8, Matrix.Translation((0, 0, -.33)))
    for x in (-.12, .12):
        g.tube([(x, -.12, -.36), (x * .8, -.09, -.2), (0, 0, 0), (x * .8, .09, -.2), (x, .12, -.36)],
               .011, "#7d7d7d", "cloth", 5)
    return g


def shoe_geo(g, m, col, sole="#e9e6de", laces=False):
    """One shoe 0.27 long, toe towards -Y, on the ground."""
    prof = [(-.135, .026, .045), (-.1, .044, .062), (-.02, .043, .085), (.05, .036, .105),
            (.115, .034, .1), (.135, .024, .06)]
    rings = [[(w * math.cos(t), y, .02 + max(0, math.sin(t)) * (h - .02))
              for t in (2 * math.pi * j / 8 for j in range(8))] for y, w, h in prof]
    g.loops(rings, col, "plastic", True, True, m)
    pts = [(-.13, .02), (-.1, .047), (-.02, .044), (.06, .038), (.13, .03)]
    out = [(w, y) for y, w in pts] + [(-w, y) for y, w in reversed(pts)]
    g.loops([[(x, y, z) for x, y in out] for z in (0, .024)], sole, "plastic", True, False, m)
    if laces:                                            # open mouth, tongue and laces
        g.blob((.024, .04, .006), "#17171a", "cloth", 1, 8, 3, m @ Matrix.Translation((0, .078, .104)) @ Matrix.Rotation(-.08, 4, "X"))
        for k in range(4):
            y = -.055 + k * .026
            g.box(-.022, .022, y - .004, y + .004, 0, .004, "#e9e6de", "cloth",
                  m @ Matrix.Translation((0, 0, .083 + k * .0058)))


def shoe_string(seed):
    r = random.Random(f"shoes{seed}")
    g = Geo()
    g.tube([(0, 0, 0), (0, 0, -.62)], .004, "#d8d8d0", "cable", 3)
    for i in range(4):
        for s in (-1, 1):
            m = (Matrix.Translation((s * .06, 0, -.24 - i * .13)) @ Matrix.Rotation(s * .3, 4, "Y")
                 @ Matrix.Rotation(math.pi / 2 + r.uniform(-.2, .2), 4, "X"))
            shoe_geo(g, m, r.choice(CLOTH))
    return g


def cap_geo(g, m, col):
    rings = [[(.09 * w * math.cos(t), .1 * w * math.sin(t), z)
              for t in (2 * math.pi * j / 10 for j in range(10))]
             for w, z in ((1, 0), (.98, .05), (.75, .09), (.25, .11))]
    g.loops(rings, col, "cloth", True, True, m)
    g.grid(6, 1, lambda u, v: ((u - .5) * .17, -.085 - v * .075 * math.sin(math.pi * (.15 + .7 * u)),
                               .012 - v * .025), lin(col, .55), "cloth", True, m)


def cap_string(seed):
    r = random.Random(f"caps{seed}")
    g = Geo()
    g.tube([(0, 0, 0), (0, 0, -.66)], .004, "#d8d8d0", "cable", 3)
    for i in range(5):
        cap_geo(g, Matrix.Translation((0, 0, -.2 - i * .12)) @ Matrix.Rotation(.5, 4, "X"),
                r.choice(CLOTH))
    return g


def belts(seed):
    r = random.Random(f"belts{seed}")
    g = Geo()
    g.tube([(-.2, 0, -.03), (.2, 0, -.03)], .008, "#8a8a8a", "metal", 5)
    g.tube([(-.15, 0, -.03), (0, 0, 0), (.15, 0, -.03)], .004, "#8a8a8a", "metal", 3)
    for i in range(9):
        x = -.18 + i * .045
        ln = r.uniform(.75, .95)
        sway = r.uniform(-.02, .02)
        c = r.choice(["#2a1a12", "#5a3a22", "#141414", "#8a5a30"])
        g.grid(1, 4, lambda u, v: (x + (u - .5) * .032 + sway * v, .012 * math.sin(v * 5 + i),
                                   -.03 - v * ln), c, "plastic")
        g.box(x - .02, x + .02, -.012, .004, -.07, -.03, "#cdbb84", "metal")
    return g


def ball_net():
    g = Geo()
    for i, (x, y, z) in enumerate(((0, 0, -.42), (.12, .05, -.3), (-.11, .03, -.29), (.02, -.1, -.27))):
        g.blob((.1, .1, .1), ["#efece2", "#d9742a", "#2c5aa0", "#d9c02a"][i], "plastic", 1, 10, 7,
               Matrix.Translation((x, y, z)))
    g.tube([(0, 0, 0), (0, 0, -.2)], .006, "#d8d8d0", "cable", 3)
    return g


# name: (maker, length below the hook, half width, palette)
HANG = {
    "tee": (lambda: torso((.05, .2, .21, .21, .22, .23), .05, .62, .2), .73, .29, CLOTH),
    "shirt": (lambda: torso((.05, .21, .22, .22, .22, .23), .055, .68, .5, seed=2), .8, .31, CLOTH),
    "dress": (lambda: torso((.05, .17, .15, .18, .24, .3), .06, 1.0, .12, seed=1), 1.11, .32, CLOTH),
    "jacket": (lambda: torso((.06, .23, .24, .24, .24, .24), .085, .66, .55, seed=4), .78, .33,
               BAGC + CLOTH[8:]),
    "kids": (lambda: torso((.04, .14, .15, .16, .17), .04, .42, .14, seed=3), .54, .23, CLOTH),
    "trousers": (trousers, 1.03, .2, ["#24365a", "#3d567d", "#1c1d22", "#6b5a42", "#77808a", "#44504a"]),
    "backpack": (backpack, .55, .17, BAGC),
    "handbag": (handbag, .49, .18, BAGC),
    "duffel": (duffel, .47, .27, BAGC),
    "shoes": (lambda: shoe_string(1), .77, .13, None),
    "caps": (lambda: cap_string(1), .72, .12, None),
    "caps2": (lambda: cap_string(2), .72, .12, None),
    "belts": (lambda: belts(1), .99, .21, None),
    "balls": (ball_net, .53, .23, None),
}


def hang(kit, rng, item, x, y, top, turn=None, floor=None):
    """Hang an item from height `top`. Scaled down if it would drop below `floor`."""
    make, length, half, pal = HANG[item]
    cloth = kit.mtumba and item in mtumba.HANG_AS
    if cloth:                                          # own random stream, so positions stay as approved
        own = random.Random(f"{x:.3f}{y:.3f}{top:.3f}")
        name = own.choice(mtumba.HANG_AS[item])
        was = half
        length, half = mtumba.extent(name)
        x += max(0, half - was) * .9 if x > .9 else 0
    s = rng.uniform(.93, 1.06)
    if x - half * 1.1 < CLEAR_X:                       # over the clear path: keep the headroom
        floor = max(floor or 0, HEADROOM + .05)
    if floor:
        s = min(s, (top - floor) / (length + .03))
    if s < .5:
        return None
    rot = (rng.uniform(-.05, .05), rng.uniform(-.05, .05),
           rng.choice((0, math.pi)) + rng.uniform(-.35, .35) if turn is None else turn + rng.uniform(-.25, .25))
    tint = rng.choice(pal) if pal else None
    if cloth:
        return mtumba.hung(kit, "Hung", own, name, (x, y, top), rot, s)
    return kit.put("Hung", kit.shared("hang_" + item, make), (x, y, top), rot, (s, s, s), tint)


# ------------------------------------------------------------------ goods: heaps and floor units
# Floor units: 0.9 wide in X, centred, along Y, on the ground.


def heap(g, rng, lx, ly, h, pieces, pal, cx=0.0, cy=0.0, z0=0.0):
    """Low irregular mound of thrown-down clothes: a lumpy core covered in crumpled pieces."""
    off = Vector((rng.uniform(0, 90), rng.uniform(0, 90), 0))
    peak = (rng.uniform(-.15, .15), rng.uniform(-.3, .3))

    def top(x, y):
        u, v = 2 * x / lx - peak[0] * .5, 2 * y / ly - peak[1] * .5
        d = max(0.0, 1 - u * u - v * v)
        n = noise.noise(Vector((x * 3.2, y * 3.2, 0)) + off)
        n2 = noise.noise(Vector((x * 9, y * 9, 3)) + off)
        return h * d ** .55 * (1 + .34 * n + .1 * n2)

    n = (12, max(12, int(ly * 11)))
    core = [lin(rng.choice(pal), .45) for _ in range(40)]
    g.grid(*n, lambda u, v: ((u - .5) * lx + cx, (v - .5) * ly + cy, z0 + top((u - .5) * lx, (v - .5) * ly)),
           lambda i, j: core[int(40 * abs(noise.noise(Vector((i * .35, j * .35, 9)) + off))) % 40],
           "cloth")
    def slope(x, y):
        e = .06
        return Vector((top(x - e, y) - top(x + e, y), top(x, y - e) - top(x, y + e), 2 * e)).normalized()

    for i in range(pieces):
        a, r = rng.uniform(0, 2 * math.pi), math.sqrt(rng.random()) * .9
        px, py = math.cos(a) * r * lx / 2, math.sin(a) * r * ly / 2
        col, ph, rot = rng.choice(pal), rng.uniform(0, 6), rng.uniform(0, math.pi)
        ca, sa = math.cos(rot), math.sin(rot)
        if i % 5 < 3:                                    # balled-up garment: folded, uneven dome
            A, B, H = rng.uniform(.13, .23), rng.uniform(.08, .14), rng.uniform(.045, .085)
            k, nrm, nu, nv = rng.choice((3, 4, 5)), slope(px, py), 14, 4
            base = Vector((px, py, top(px, py) - .012))
            q = Vector((0, 0, 1)).rotation_difference(nrm)
            v = []
            for t in range(nv + 1):
                e = t / nv
                for j in range(nu):
                    w = 2 * math.pi * j / nu
                    f = math.sin(k * w + ph + e * 2.5)
                    rad = e * (1 + .2 * math.sin(2 * w + ph) + .13 * f)
                    p = base + q @ Vector((A * rad * math.cos(w) * ca - B * rad * math.sin(w) * sa,
                                           A * rad * math.cos(w) * sa + B * rad * math.sin(w) * ca,
                                           H * math.sqrt(max(0, 1 - e ** 3)) * (1 + .5 * f * e) - .03 * e ** 4))
                    v.append((max(-lx / 2, min(lx / 2, p.x)) + cx, max(-ly / 2, min(ly / 2, p.y)) + cy,
                              max(z0 + .004, z0 + p.z)))
            f = [(t * nu + j, (t + 1) * nu + j, (t + 1) * nu + (j + 1) % nu, t * nu + (j + 1) % nu)
                 for t in range(nv) for j in range(nu)]
            # creases and rims a little darker, so the folds read without textures
            c = [lin(col, (1.0, 1.0, .85, .55)[t] * (1 + .06 * math.sin(k * (2 * math.pi * j / nu) + ph + t * .6)))
                 for t in range(nv) for j in range(nu)]
            g.add(v, f, c, "cloth", True)
            continue
        L, W = rng.uniform(.3, .55), rng.uniform(.09, .2)   # thrown flat: sleeves, legs, scarves
        k, lift, bend = rng.uniform(9, 17), .035 + .03 * i / pieces, rng.uniform(-.9, .9)

        def fn(u, v):
            a1, b1 = (u - .5) * L, (v - .5) * W * (1 + .3 * math.sin(u * 5 + ph))
            b1 += bend * a1 * a1 * 1.6
            x = max(-lx / 2, min(lx / 2, px + a1 * ca - b1 * sa))
            y = max(-ly / 2, min(ly / 2, py + a1 * sa + b1 * ca))
            edge = 1 - abs(2 * v - 1) ** 3
            return (x + cx, y + cy, z0 + .004 + top(x, y) + lift * (.35 + .65 * edge)
                    + .014 * math.sin(v * 12 + ph + a1 * k))
        g.grid(7, 5, fn, lambda i, j: lin(col, (.6, 1.0, .82, 1.0, .6)[j]), "cloth")


def sheet(g, rng, ly, col, lx=.9):
    ph = rng.uniform(0, 6)
    g.grid(6, 14, lambda u, v: ((u - .5) * lx * (.95 + .05 * math.sin(v * 9 + ph)),
                                (v - .5) * ly * (.97 + .03 * math.sin(u * 7 + ph)),
                                .006 + .01 * abs(math.sin(u * 9 + ph) * math.sin(v * 21 + ph))),
           col, "plastic")


HEAP_PALS = {
    "mix": CLOTH,
    "denim": ["#24365a", "#3d567d", "#6b8bb0", "#1c2436", "#8fa6bf", "#4b4f58", "#c9c4b6"],
    "pale": ["#efe9dc", "#e3ddd0", "#d9b8b0", "#b9c8d4", "#f3f0e8", "#d5cf9e", "#b3262c", "#a9b8a0"],
    "kids": ["#e0474c", "#f0b52d", "#3d9bd0", "#e87aa5", "#54ad5c", "#8a5bb0", "#f0ece0", "#e8762c"],
}


def unit_heap(length, pal, seed):
    r = random.Random(f"heap{seed}")
    g = Geo()
    sheet(g, r, length, r.choice(["#2a62a8", "#c9c6ba", "#3a7a58", "#a8862e"]))
    heap(g, r, .84, length * .92, r.uniform(.36, .46), int(length * 48), HEAP_PALS[pal])
    return g


def unit_shoes(seed):
    r = random.Random(f"ushoe{seed}")
    g = Geo()
    sheet(g, r, 1.48, "#2f5f9e")
    for i in range(3):
        for j in range(4):
            if r.random() < .06:
                continue
            c = r.choice(SHOEC)
            for s in (-.052, .052):
                m = (Matrix.Translation((-.29 + i * .29 + r.uniform(-.015, .015),
                                         -.6 + j * .24 + s + r.uniform(-.01, .01), .015))
                     @ Matrix.Rotation(math.pi / 2 + r.uniform(-.13, .13), 4, "Z"))
                shoe_geo(g, m, c, laces=r.random() < .7)
    for k in range(26):                                  # the rest thrown in a pile
        a, q = r.uniform(0, 6.3), math.sqrt(r.random())
        x, y = .27 * q * math.cos(a), .49 + .17 * q * math.sin(a)
        z = .02 + .2 * (1 - q * q) * (k / 26)
        m = (Matrix.Translation((x, y, z)) @ Matrix.Rotation(r.uniform(0, 6.3), 4, "Z")
             @ Matrix.Rotation(r.choice((0, 0, 1.4, 2.8)) + r.uniform(-.4, .4), 4, "Y") @ Matrix.Rotation(r.uniform(-.4, .4), 4, "X")
             @ Matrix.Translation((0, 0, -.04)))
        n0 = len(g.v)
        shoe_geo(g, m, r.choice(SHOEC), laces=k % 2 == 0)
        low = min(v[2] for v in g.v[n0:])
        g.v[n0:] = [(max(-.45, min(.45, v[0])), v[1], v[2] + max(0, .012 - low)) for v in g.v[n0:]]
    return g


def legs(g, lx, ly, h, col="#4a3a2c"):
    for x in (-1, 1):
        for y in (-1, 1):
            g.box(x * (lx / 2 - .05) - .02, x * (lx / 2 - .05) + .02, y * (ly / 2 - .06) - .02,
                  y * (ly / 2 - .06) + .02, 0, h, col, "wood")


def unit_low(kind, seed):
    r = random.Random(f"low{kind}{seed}")
    g = Geo()
    lx, ly, h = .74, UNIT_LEN["low_" + kind] - .1, .42
    legs(g, lx, ly, h)
    g.box(-lx / 2, lx / 2, -ly / 2, ly / 2, h, h + .03, "#7a5c40", "wood")
    m = Matrix.Translation((0, 0, h + .03))
    goods(g, r, kind, lx - .04, ly - .06, m)
    return g


def produce_pile(g, r, m, col, n=3, s=.045):
    for lay in range(n):
        k = n - lay
        for i in range(k):
            for j in range(k):
                g.blob((s, s, s * .92), lin(col, r.uniform(.8, 1.15)), "produce", 1, 7, 5,
                       m @ Matrix.Translation(((i - (k - 1) / 2) * s * 1.9, (j - (k - 1) / 2) * s * 1.9,
                                               s * .9 + lay * s * 1.45)))


def goods(g, r, kind, lx, ly, m):
    """Things on a table top. x- edge faces the walkway for the stall side; both edges are fine."""
    T = Matrix.Translation
    if kind == "phone":
        g.box(-lx / 2, lx / 2, -ly / 2, ly / 2, 0, .012, "#16181c", "cloth", m)
        n = int(ly / .1)
        for i in range(4):
            for j in range(n):
                x, y = -lx / 2 + .09 + i * (lx - .16) / 3, -ly / 2 + .06 + j * (ly - .1) / max(1, n - 1)
                mm = m @ T((x, y, .02)) @ Matrix.Rotation(r.uniform(-.2, .2), 4, "Z")
                q = r.random()
                if q < .6:
                    g.box(-.07, .07, -.036, .036, 0, .014, r.choice(HEAP_PALS["kids"] + ["#111111", "#f4f4f4"]), "plastic", mm)
                elif q < .85:
                    g.box(-.06, .06, -.035, .035, 0, r.uniform(.03, .09), r.choice(["#f4f4f4", "#d8282d", "#2458a8", "#f2c230"]), "card", mm)
                else:
                    g.blob((.05, .045, .025), r.choice(["#111111", "#f4f4f4", "#d8282d"]), "plastic", .7, 8, 4, mm @ T((0, 0, .02)))
        for j in range(3):                              # small stand with cables
            y = (j - 1) * ly * .32
            g.box(lx / 2 - .06, lx / 2 - .03, y - .13, y + .13, .02, .42, "#e9e9e6", "plastic", m)
            for i in range(5):
                g.box(lx / 2 - .085, lx / 2 - .06, y - .11 + i * .05, y - .08 + i * .05, .1, .38,
                      r.choice(HEAP_PALS["kids"] + ["#111111"]), "plastic", m)
    elif kind == "veg":
        cols = ["#c8302a", "#d9742a", "#3f7d33", "#d9b32a", "#8a2f45", "#5b8f3a"]
        n = max(3, int(ly / .3))
        for i in range(2):
            for j in range(n):
                mm = m @ T((-lx / 4 + i * lx / 2, -ly / 2 + (j + .5) * ly / n, 0))
                c = cols[(i * 2 + j + r.randrange(2)) % 6]
                if r.random() < .3:
                    for k in range(5):                  # greens in bunches
                        g.blob((.13, .05, .035), lin("#2f6b2a", r.uniform(.7, 1.4)), "produce", 1, 7, 4,
                               mm @ T((r.uniform(-.02, .02), -.08 + k * .04, .035 + .02 * (k % 2)))
                               @ Matrix.Rotation(r.uniform(-.2, .2), 4, "Z"), .5, k)
                else:
                    produce_pile(g, r, mm, c, 3 if r.random() < .8 else 2, r.uniform(.036, .046))
    elif kind == "folded":
        n = max(3, int(ly / .3))
        for i in range(2):
            for j in range(n):
                for k in range(r.randrange(4, 11)):
                    mm = (m @ T((-lx / 4 + i * lx / 2 + r.uniform(-.012, .012),
                                 -ly / 2 + (j + .5) * ly / n + r.uniform(-.012, .012), .022 + k * .036))
                          @ Matrix.Rotation(r.uniform(-.09, .09), 4, "Z"))
                    g.blob((.155, .125, .02), r.choice(CLOTH), "cloth", .45, 10, 4, mm)
    elif kind == "shoes":
        for i in range(2):
            for j in range(max(3, int(ly / .24))):
                if -ly / 2 + .12 + j * .24 > ly / 2 - .08:
                    break
                c = r.choice(SHOEC)
                for s in (-.05, .05):
                    shoe_geo(g, m @ T((-lx / 4 + i * lx / 2, -ly / 2 + .12 + j * .24 + s, i * .1))
                             @ Matrix.Rotation(math.pi / 2 + r.uniform(-.1, .1), 4, "Z"), c)
        g.box(.02, lx / 2, -ly / 2, ly / 2, 0, .1, "#8a7a5c", "card", m)
    elif kind == "caps":
        for i in range(3):
            for j in range(int(ly / .21)):
                x, y = -lx / 2 + .12 + i * .21, -ly / 2 + .11 + j * .21
                for k in range(r.randrange(1, 5)):
                    cap_geo(g, m @ T((x, y, k * .035 + i * .04)) @ Matrix.Rotation(-math.pi / 2 + r.uniform(-.3, .3), 4, "Z"),
                            r.choice(CLOTH))
    elif kind == "bags":
        for i in range(2):
            for j in range(int(ly / .3)):
                # same bags as the hung ones, leaning together
                src, hgt = r.choice(((backpack, .55), (backpack, .55), (handbag, .485)))
                q = src()
                mm = (m @ T((-lx / 4 + i * lx / 2, -ly / 2 + .16 + j * .3, hgt * .92))
                      @ Matrix.Rotation(-math.pi / 2 + r.uniform(-.5, .5), 4, "Z")
                      @ Matrix.Rotation(r.uniform(-.12, .12), 4, "X") @ Matrix.Diagonal((.92, .92, .92, 1)))
                c = lin(r.choice(BAGC))
                n0 = len(g.v)
                g.v += [tuple(mm @ Vector(p)) for p in q.v]
                g.f += [tuple(n + n0 for n in f) for f in q.f]
                g.c += [v if k == "metal" else tuple(a * b for a, b in zip(v, c)) for v, k in zip(q.c, q.k)]
                g.k += q.k
                g.s += q.s


def unit_sacks(seed):
    r = random.Random(f"sack{seed}")
    g = Geo()
    for y in (-.5, 0, .5):
        g.box(-.42, .42, y - .05, y + .05, 0, .09, "#6d5238", "wood")
    for i in range(6):
        x = -.36 + i * .144
        g.box(x - .055, x + .055, -.63, .63, .09, .115, lin("#8a6b48", r.uniform(.8, 1.15)), "wood")
    grain = ["#d9b25a", "#8a2f22", "#e8dcc0", "#5a7a3a", "#3a2a20", "#c98a3a"]
    r.shuffle(grain)
    for i, (x, y) in enumerate(((-.21, -.42), (.22, -.4), (-.22, .02), (.2, .04), (-.2, .44), (.22, .44))):
        h, col = r.uniform(.4, .56), r.choice(["#e4dfd0", "#cdbb92", "#d9d4c6"])
        ph = r.uniform(0, 6)

        def ring(rad, z):
            return [(x + rad * math.cos(t) * (1 + .06 * math.sin(3 * t + ph)),
                     y + rad * math.sin(t) * (1 + .06 * math.sin(2 * t + ph)), z)
                    for t in (2 * math.pi * j / 12 for j in range(12))]
        z = .115
        g.loops([ring(.17, z), ring(.205, z + h * .3), ring(.2, z + h * .7), ring(.18, z + h),
                 ring(.205, z + h - .03), ring(.21, z + h - .08)], col, "cloth", False)
        g.loops([ring(.178, z + h - .03), ring(.12, z + h + .02), ring(.04, z + h + .06)], grain[i % 6],
                "produce")
    return g


def unit_cartons(seed):
    r = random.Random(f"cart{seed}")
    g = Geo()
    for col in range(2):
        z, x = 0.0, -.21 + col * .42
        for y in (-.22, .22):
            z = 0.0
            for k in range(r.randrange(1, 4)):
                a, b, h = r.uniform(.33, .4), r.uniform(.34, .42), r.uniform(.22, .34)
                m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(r.uniform(-.09, .09), 4, "Z")
                g.box(-a / 2, a / 2, -b / 2, b / 2, 0, h, lin("#a07a4c", r.uniform(.75, 1.2)), "card", m)
                g.box(-.025, .025, -b / 2 - .002, b / 2 + .002, h * .55, h + .002, "#cdb58a", "plastic", m)
                z += h
    return g


def unit_jerry(seed):
    r = random.Random(f"jerry{seed}")
    g = Geo()
    T = Matrix.Translation
    for i, (x, y, z) in enumerate(((-.27, -.3, 0), (0, -.31, 0), (.27, -.29, 0), (-.26, .02, 0), (.02, 0, 0),
                                   (.28, .03, 0), (-.13, -.16, .41), (.16, -.14, .41), (-.2, .32, 0), (.12, .33, 0))):
        m = T((x, y, z)) @ Matrix.Rotation(r.uniform(-.15, .15), 4, "Z")
        c = lin("#dba21c", r.uniform(.8, 1.1)) if i % 4 else lin("#d8d8cc")
        g.blob((.12, .13, .17), c, "plastic", .4, 12, 6, m @ T((0, 0, .17)))
        g.tube([(0, -.09, .33), (0, -.07, .395), (0, .03, .395), (0, .05, .33)], .014, c, "plastic", 5, m)
        g.tube([(0, .09, .32), (0, .09, .385)], .028, "#b3262c", "plastic", 7, m)
    return g


def unit_rack(seed):
    """Clothes rail along the kerb, up to 1.95 m: the wall that hides the road."""
    r = random.Random(f"rack{seed}")
    g = Geo()
    for y in (-.7, .7):
        g.tube([(-.15, y, 0), (-.15, y, 1.95)], .018, "#a8a8a8", "metal", 6)
        g.tube([(-.42, y, .02), (.12, y, .02)], .016, "#a8a8a8", "metal", 5)
    g.tube([(-.15, -.72, 1.93), (-.15, .72, 1.93)], .016, "#a8a8a8", "metal", 6)
    for i in range(15):
        k = r.choice(["tee", "shirt", "jacket", "dress", "kids"])
        src = HANG[k][0]()
        c = lin(r.choice(CLOTH))
        m = (Matrix.Translation((-.15, -.62 + i * .088, 1.93)) @ Matrix.Rotation(r.uniform(-.22, .22), 4, "Z")
             @ Matrix.Diagonal((.88, .7, 1, 1)))
        g.add(src.v, src.f, [tuple(a * b for a, b in zip(q, c)) for q in src.c], "cloth", True, m)
    for i in range(3):                                   # folded bales underneath
        g.blob((.2, .22, .13), r.choice(CLOTH), "cloth", .5, 10, 5,
               Matrix.Translation((-.12, -.45 + i * .45, .14)), .15, i)
    return g


UNIT_MAKERS = {
    "heap_l": [lambda i=i, p=p: unit_heap(2.05, p, i) for i, p in enumerate(("mix", "kids", "denim", "mix"))],
    "heap_m": [lambda i=i, p=p: unit_heap(1.5, p, 10 + i) for i, p in enumerate(("pale", "mix", "kids"))],
    "shoes": [lambda i=i: unit_shoes(i) for i in range(2)],
    "low_phone": [lambda i=i: unit_low("phone", i) for i in range(2)],
    "low_veg": [lambda i=i: unit_low("veg", i) for i in range(2)],
    "sacks": [lambda: unit_sacks(0)], "cartons": [lambda i=i: unit_cartons(i) for i in range(2)],
    "jerry": [lambda: unit_jerry(0)], "rack": [lambda i=i: unit_rack(i) for i in range(2)],
}


def price_card(kit, part, loc, turn, i, h=.5):
    """Handwritten card on a stick; `loc` is the foot of the stick."""
    if kit.mtumba:
        return mtumba.card(kit, part, loc, turn, i, h)
    def make():
        g = Geo()
        g.tube([(0, .006, 0), (0, .006, 1)], .006, "#8a6b48", "wood", 4)
        return g
    kit.put(part, kit.shared("stick", make), loc, (0, 0, turn), (1, 1, h))

    def board():
        g = Geo()
        g.box(-.15, .15, -.004, .004, -.09, .09, "#ffffff", "card")
        return g
    tilt = (.12, (-.09, .05, .11, -.04)[i % 4], turn)
    at = Vector(loc) + Vector((0, 0, h))
    kit.put(part, kit.shared("card", board), at, tilt, (1, 1, 1),
            ("#f3efe0", "#c9a06a", "#f2d84a", "#f6f4ee")[i % 4])
    me, sc = kit.text(PRICES[i % len(PRICES)], .075, .26)
    face = Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(tilt[1], 4, "Y") @ Matrix.Rotation(tilt[0], 4, "X")
    for side in (0, math.pi):                              # written on both sides
        m = face @ Matrix.Rotation(side, 4, "Z") @ Matrix.Translation((0, -.007, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        kit.put(part, me, m.translation, m.to_euler(), sc, ("#14182a", "#a01c1c")[i % 2], "txt_price")


# ------------------------------------------------------------------ street parts


def ground(kit):
    r = kit.rng("ground")
    g = Geo()
    y_far, y_near = Y1 - 22, Y0 + 14
    n, q = int((y_near - y_far) / .3), 14
    g.add([(-1.6 + i * .3, y_far + j * .3, 0) for j in range(n + 1) for i in range(q + 1)],
          [(j * (q + 1) + i, j * (q + 1) + i + 1, (j + 1) * (q + 1) + i + 1, (j + 1) * (q + 1) + i)
           for j in range(n) for i in range(q)],
          [lin("#77736b", r.uniform(.8, 1.02)) for _ in range(n * q)], "paving")
    g.box(2.6, BACK, y_far, LANE[1], -.1, -.001, "#55524c", "concrete")
    g.box(2.6, BACK, LANE[0], y_near, -.1, -.001, "#55524c", "concrete")
    j = y_far
    while j < y_near:                                    # kerb stones
        g.box(-1.8, -1.6, j + .01, j + .99, -.2, .004, lin("#8d897f", r.uniform(.8, 1.1)), "concrete")
        j += 1.0
    g.box(-11.0, -1.8, y_far, y_near, -.35, ROAD_Z, "#33343a", "asphalt")
    g.box(-11.2, -11.0, y_far, y_near, -.3, .004, "#8d897f", "concrete")
    g.box(FAR_FACE - .2, -11.2, y_far, y_near, -.2, 0, "#6d6a63", "paving")
    for y in range(int(y_far), int(y_near), 4):          # worn lane dashes
        g.box(-5.75, -5.63, y, y + 1.6, ROAD_Z, ROAD_Z + .004, "#8f8d84", "asphalt")
        g.box(-8.4, -8.3, y + 1, y + 2.6, ROAD_Z, ROAD_Z + .004, "#8f8d84", "asphalt")
    kit.put("Ground", g, name="ground")
    g = Geo()                                            # lane mouth, delete if set_lane covers it
    g.box(2.6, BACK, LANE[1], LANE[0], -.1, 0, "#4a4843", "concrete")
    kit.put("Ground", g, name="lane_mouth_ground")
    g = Geo()                                            # puddles
    for k in range(46):
        road = k % 3 > 0
        x, z = (r.uniform(-10.5, -2.2), ROAD_Z + .005) if road else (r.uniform(-.7, .8), .005)
        y, a, b = r.uniform(Y1, Y0), r.uniform(.1, .7 if road else .25), r.uniform(.2, 1.1 if road else .5)
        ph = r.uniform(0, 6)
        g.add([(x + a * math.cos(t) * (1 + .1 * math.sin(3 * t + ph)),
                y + b * math.sin(t) * (1 + .12 * math.sin(2 * t + ph)), z)
               for t in (2 * math.pi * i / 18 for i in range(18))], [tuple(range(18))], "#26282d", "wet")
    kit.put("Ground", g, name="puddles")


def facade(g, r, face, back, a, b, z0, floors, wall, grille=True):
    """Upper floors between y=a (top) and y=b. `face` is the street plane, `back` the rear."""
    out = -1 if back > face else 1                       # direction towards the street
    H = 3.0
    g.box(face, back, a, b, z0, z0 + floors * H, wall, "wall")
    n = max(2, round((a - b) / 1.75))
    w = (a - b) / n
    balcony = r.randrange(3) if floors > 3 else -1
    trim = lin(wall, .7)
    for f in range(floors):
        z = z0 + f * H
        g.box(face + out * .22, face, a, b, z - .06, z + .1, trim, "concrete")
        for i in range(n):
            y = a - (i + .5) * w
            lit = r.random()
            pane = ("glass", "#1b232b") if lit < .68 else (("warm", "#ffc476") if lit < .88 else ("dimlit", "#bcd6ea"))
            ww = w * .32
            g.box(face + out * .05, face, y - ww - .06, y + ww + .06, z + .85, z + 2.4, lin(wall, 1.25), "concrete")
            g.box(face + out * .07, face, y - ww, y + ww, z + .92, z + 2.33, pane[1], pane[0])
            for k in (-1, 0, 1) if grille else (0,):
                g.box(face + out * .1, face + out * .06, y + k * ww * .55 - .015, y + k * ww * .55 + .015,
                      z + .92, z + 2.33, "#2c2c2e", "metal")
            g.box(face + out * .45, face, y - ww - .15, y + ww + .15, z + 2.42, z + 2.5, trim, "concrete")
            if f and r.random() < .3:
                g.box(face + out * .4, face + out * .05, y - .4, y + .38, z + .3, z + .82, "#d5d3cb", "plastic")
                g.box(face + out * .42, face + out * .4, y - .28, y + .1, z + .36, z + .76, "#4a4c4e", "plastic")
        if balcony == f % 3 and f:
            g.box(face + out * .95, face, a - .3, b + .3, z - .08, z + .04, trim, "concrete")
            for k in range(int((a - b - .6) / .22)):
                g.box(face + out * .94, face + out * .91, a - .32 - k * .22, a - .35 - k * .22, z, z + .95,
                      "#3a3c40", "metal")
            g.box(face + out * .96, face + out * .9, a - .3, b + .3, z + .92, z + .98, "#3a3c40", "metal")
            for k in range(4):                          # washing on the rail
                y = r.uniform(b + .6, a - .6)
                g.box(face + out * .99, face + out * .97, y - .22, y + .22, z + .3, z + .95, r.choice(CLOTH), "cloth")
    top = z0 + floors * H
    g.box(face + out * .1, face - out * .15, a, b, top, top + .6, trim, "concrete")
    for y in (a - .25, b + .3):
        g.tube([(face + out * .1, y, z0 + .1), (face + out * .1, y, top)], .05, "#5c5a55", "metal", 6)
    ty = r.uniform(b + 1.5, a - 1.5)                      # roof tank
    g.tube([(face - out * 2, ty, top), (face - out * 2, ty, top + 1.5)], .7, "#17181a", "plastic", 14)
    return top


def shopfront(kit, g, r, a, b, kind, idx):
    """Ground floor of one near shop, face at x = FACE, between y=a and y=b."""
    y0, y1 = a - .2, b + .2
    for y in (a, b):                                      # half pillars
        s = -1 if y == a else 1
        g.box(FACE - .06, FACE + .5, y, y + s * .2, 0, 3.0, lin("#8a8478", r.uniform(.8, 1.1)), "wall")
    g.box(FACE + .02, FACE + .5, y0, y1, 2.55, 3.0, "#3b3a39", "wall")
    if kind == "shutter":
        n = int(2.55 / .055)
        c = r.choice(["#5d7f8c", "#8c8f90", "#7a5a48"])
        g.grid(1, n, lambda u, v: (FACE + .1 + (.018 if round(v * n) % 2 else 0), y0 + (y1 - y0) * u,
                                   2.55 * v), c, "metal", False)
        g.box(FACE + .04, FACE + .12, y0, y1, 0, .07, "#3a3c40", "metal")
        g.box(FACE, FACE + .3, y0, y1, 2.5, 2.75, lin(c, .8), "metal")
        g.box(FACE + .3, FACE + .4, y0, y1, 0, 2.55, "#2a2a2a", "wall")
        return
    if kind == "window":
        door = .75
        ya, yb = (y0 - door - .1, y1) if idx % 2 == 0 else (y0, y1 + door + .1)
        dy = (y0, y0 - door) if idx % 2 == 0 else (y1 + door, y1)
        g.box(FACE, FACE + .3, ya, yb, 0, .55, "#4a4d52", "paint")
        g.box(FACE + .26, FACE + .3, ya, yb, .55, 2.5, "#e9f4ff", "bright")
        g.box(FACE + .9, FACE + 1.0, *dy, 0, 2.5, "#9db6c8", "dimlit")
        g.box(FACE + .3, FACE + .95, dy[0] if idx % 2 else dy[1], (dy[0] if idx % 2 else dy[1]) + .04, 0, 2.5,
              "#c9c9c4", "wall")
        for y in (ya, (ya + yb) / 2, yb):
            g.box(FACE - .02, FACE + .04, y - .025, y + .025, .5, 2.55, "#b9bcc0", "metal")
        g.box(FACE - .02, FACE + .04, ya, yb, 2.47, 2.55, "#b9bcc0", "metal")
        nc, nr = int((ya - yb - .1) / .125), 8            # wall of phone covers
        for i in range(nc):
            for j in range(nr):
                if r.random() < .13:
                    continue
                y, z = yb + .1 + (i + .5) * (ya - yb - .2) / nc, .66 + j * .225
                g.box(FACE + .12, FACE + .15, y - .038, y + .038, z, z + .16,
                      r.choice(HEAP_PALS["kids"] + ["#141414", "#23262c", "#e8e8e8", "#1d4f9c"]), "plastic")
        for z in (.62, 1.1, 1.55, 2.0):
            g.box(FACE + .1, FACE + .24, yb, ya, z - .012, z, "#dfe6ea", "plastic")
        return
    # open shop: lit room full of stacked goods
    d = 1.9
    g.box(FACE + d, FACE + d + .1, a, b, 0, 3.0, "#a89c86", "wall")
    for y in (a, b):
        g.box(FACE + .5, FACE + d, y - .04, y + .04, 0, 3.0, "#a89c86", "wall")
    g.box(FACE + .5, FACE + d, a, b, 2.6, 2.7, "#8a857a", "wall")
    for y in (y0 - (y0 - y1) * .3, y0 - (y0 - y1) * .7):
        g.box(FACE + .4, FACE + 1.7, y - .05, y + .05, 2.53, 2.58, "#fff1d8", "bright")
    for lv in range(5):
        z = .35 + lv * .45
        g.box(FACE + d - .42, FACE + d, y0, y1, z - .03, z, "#6d5238", "wood")
        y = y1 + .02
        while y < y0 - .2:
            w, h = r.uniform(.2, .34), r.uniform(.16, .38)
            g.box(FACE + d - .38, FACE + d - .02, y, y + w - .02, z, z + h, r.choice(CLOTH), "cloth")
            y += w
    g.box(FACE + .35, FACE + .8, (y0 + y1) / 2 - .6, (y0 + y1) / 2 + .6, 0, .95, "#7a5c40", "wood")


def near_side(kit):
    spans = _shop_spans()
    r = kit.rng("near")
    for i, (a, b, s) in enumerate(spans):
        g = Geo()
        shopfront(kit, g, r, a, b, s[1], i)
        kit.put("Near", g, name=f"shop_{i:02d}_{s[1]}")
        bg, fg = SIGN_COLS[(i * 3 + 1) % 8]
        kit.sign("Signs", (FACE - .1, (a + b) / 2, 3.66), a - b - .16, .78, (s[2], s[3]), bg, fg, -math.pi / 2)
        kit.sign("Signs", (FACE - .02, (a + b) / 2, 2.77), a - b - .5, .34, (s[2],), bg, fg, -math.pi / 2)
    k = 0
    for start, blocks in ((0, BLOCKS_A), (len(SHOPS_A), BLOCKS_B)):
        for n, floors, wall, vert in blocks:
            a, b = spans[start][0], spans[start + n - 1][1]
            start += n
            g = Geo()
            g.box(FACE + 2.0, BACK, a, b, 0, 3.0, lin(wall, .6), "wall")
            for y in (a - .05, b + .05):                   # solid party walls (seen from the lane)
                g.box(FACE + .5, FACE + 2.0, y - .05, y + .05, 0, 3.0, wall, "wall")
            top = facade(g, r, FACE, BACK, a, b, 3.0 + .15, floors, wall)
            kit.put("Near", g, name=f"building_{k}")
            k += 1
            if vert:
                y, bg = b + .8, SIGN_COLS[(k * 5) % 8]
                h = .5 * len(vert) + .2
                g = Geo()
                g.box(1.15, 1.85, y - .06, y + .06, 4.6, 4.6 + h, bg[0], "sign")
                for z in (4.8, 4.4 + h):
                    g.box(1.85, 2.25, y - .02, y + .02, z, z + .04, "#3a3c40", "metal")
                kit.put("Signs", g, name="vsign_" + vert)
                for i, ch in enumerate(vert):
                    me, sc = kit.text(ch, .36)
                    for t in (0, math.pi):
                        kit.put("Signs", me, (1.5, y - .065 * math.cos(t), 4.6 + h - .35 - i * .5),
                                (math.pi / 2, 0, t), sc, bg[1])


def in_lane(y, pad=0.0):
    return LANE[1] - pad < y < LANE[0] + pad


POST_YS = [y for y, _, _ in _shop_spans()] + [LANE[0] + .12, Y1 + .1]
BLADES = [(14.8, "SIMU"), (9.2, "KINYOZI"), (2.9, "BEI POA"), (-4.6, "VIATU"), (-8.9, "CHAPATI"),
          (-12.4, "CYBER"), (-22.0, "DAWA"), (-27.4, "NYWELE"), (-33.5, "FUNDI"), (-38.2, "SARE")]


def canopy(kit):
    r = kit.rng("canopy")
    g, y = Geo(), Y0
    while y > Y1 + .2:
        w = 2.0
        if in_lane(y - w / 2, .9):                        # the lane mouth stays open to the sky
            y -= .25
            continue
        c = r.choice(["#6f7476", "#7d5a45", "#5f6a70", "#80827e", "#496a78", "#8c4a38"])
        lift, dip = r.uniform(0, .05), r.uniform(-.03, .03)
        edge = CANOPY_X + r.uniform(-.05, .12)
        n = 26
        g.grid(1, n, lambda u, v: (2.18 + (edge - 2.18) * u, y - v * (w + .06),
                                   CANOPY_Z + .1 - .07 * u + lift + dip * v + (.022 if round(v * n) % 2 else -.022)),
               c, "metal", False)
        y -= w
    kit.put("Canopy", g, name="canopy_sheets")
    g = Geo()
    wood = "#5a4634"
    for run in ((Y0, LANE[0] + .1), (LANE[1] - .1, Y1)):
        for x in (-.22, .3, .78, 1.05, 1.6):              # rails that goods hang from
            g.box(x - .02, x + .02, *run, 2.9, 2.94, wood, "wood")
    seen = []
    for y in POST_YS:
        if any(abs(y - s) < .6 for s in seen):
            continue
        seen.append(y)
        yy = min(max(y, Y1 + .1), Y0 - .1)
        if y == LANE[1]:
            yy = LANE[1] - .12
        elif y == LANE[0]:
            yy = LANE[0] + .12
        g.tube([(.79, yy, 0), (.79, yy, 2.95)], .032, "#42566a", "metal", 8)
        g.box(.7, .88, yy - .08, yy + .08, 0, .04, "#42566a", "metal")
        g.box(-.28, 2.2, yy - .03, yy + .03, 2.94, 3.0, wood, "wood")
        g.tube([(.79, yy, 2.4), (-.05, yy, 2.93)], .018, "#42566a", "metal", 5)
    kit.put("Canopy", g, name="canopy_frame")
    g = Geo()                                              # plastic valance and light tubes
    y = Y0
    while y > Y1 + .8:
        w = r.uniform(.9, 1.8)
        if not in_lane(y - w / 2, 1.0) and r.random() < .6:
            c, d = r.choice(["#2a62a8", "#b3262c", "#d9d4c6", "#26713f", "#dba52b"]), r.uniform(.14, .3)
            ph = r.uniform(0, 6)
            g.grid(8, 2, lambda u, v: (CANOPY_X - .02 + .02 * math.sin(u * 14 + ph), y - u * w,
                                       2.98 - v * d * (.8 + .2 * math.sin(u * 19 + ph))), c, "plastic")
        y -= w + .1
    for y in range(int(Y1) + 2, int(Y0), 4):
        if not in_lane(y, .8):
            g.box(.95, .99, y - .55, y + .55, 2.84, 2.88, "#eef6ff", "bright")
    kit.put("Canopy", g, name="canopy_trim")
    for i, (y, word) in enumerate(BLADES):
        bg, fg = SIGN_COLS[(i * 3) % 8]
        kit.sign("Signs", (.22, y, 2.6), .92, .34, (word,), bg, fg, 0, both=True, thick=.05)
        g = Geo()
        for x in (-.15, .6):
            g.box(x - .006, x + .006, y - .006, y + .006, 2.76, 2.92, "#222222", "cable")
        kit.put("Signs", g, name="sign_hanger")


def near_spot(x, y, pad):
    return any(abs(y - sy) < pad and abs(x - sx) < .55 for sx, sy, _ in SELLER_SPOTS + BUYER_SPOTS)


def tables(kit):
    r = kit.rng("tables")
    for i, (kind, y, length) in enumerate(TABLES):
        v = i % 2 if kind in ("phone", "folded", "shoes") else 0

        def make():
            q = random.Random(f"table{kind}{v}")
            g, h, lx, ly = Geo(), .78, .7, 1.2
            legs(g, lx, ly, h)
            g.box(-lx / 2, lx / 2, -ly / 2, ly / 2, h, h + .03, "#7a5c40", "wood")
            c = {"phone": "#c9c6ba", "folded": "#24508f", "shoes": "#8f2a2c", "caps": "#3a6b4a",
                 "bags": "#7a2b62", "veg": "#a8862e"}[kind]
            c = "#2f3238" if v else c
            for x, sg in ((-lx / 2, -1),):                  # skirt on the walkway side
                g.grid(16, 2, lambda s, t: (x + sg * (.006 + .01 * t * math.sin(s * 40)), (s - .5) * ly,
                                            h + .02 - t * .66), c, "cloth")
            for sg in (-1, 1):
                g.grid(12, 2, lambda s, t: ((s - .5) * lx, sg * (ly / 2 + .006 + .008 * t * math.sin(s * 30)),
                                            h + .02 - t * .6), c, "cloth")
            for j in range(3):
                g.box(-.22, .2, -.5 + j * .36, -.2 + j * .36, .0, .3, lin("#a07a4c", q.uniform(.8, 1.1)), "card")
            if not (kind == "folded" and kit.mtumba):
                goods(g, q, kind, lx - .05, ly - .05, Matrix.Translation((0, 0, h + .03)))
            return g
        kit.put("Tables", kit.shared(f"table_{kind}{v}", make), (TABLE_X, y, 0), (0, 0, 0),
                (1, length / 1.2, 1), name=f"table_{kind}")
        if kind == "folded" and kit.mtumba:
            kit.put("Tables", mtumba.mesh(f"MT_table_{i // 2 % 2}", y), (TABLE_X, y, .812), (0, 0, 0),
                    (1, min(1, length / 1.2), 1), name="table_clothes")
        if i % 2 == 0:
            price_card(kit, "Tables", (TABLE_X - .12, y + .1, .81), (0, -math.pi / 2)[r.random() < .3]
                       if i % 4 else math.pi, i, .42)


def hung(kit):
    r = kit.rng("hung")
    signs = [y for y, _ in BLADES]
    posts = [a for a, _, _ in _shop_spans()]
    mixes = {"open": ["tee", "shirt", "dress", "jacket", "trousers", "kids", "belts"],
             "window": ["backpack", "handbag", "caps", "shoes", "backpack", "duffel", "tee", "kids"],
             "shutter": ["backpack", "duffel", "handbag", "shoes", "jacket", "backpack", "balls"]}
    for a, b, s in _shop_spans():
        mix = mixes[s[1]]
        # rows over the tables, facing the walker: top tier from the canopy, low tier from a rail
        y = a - .25
        while y > b + .2:
            item = r.choice(mix)
            low = near_spot(1.1, y, .5)
            hang(kit, r, item, .72 + HANG[item][2] * 1.15 + r.uniform(0, .08), y, 2.9 - r.uniform(0, .06),
                 floor=2.0 if low else 1.42)
            y -= r.uniform(.2, .32)
        y, run = a - .3, []
        dense = .35 if s[1] == "window" else .9              # keep the bright windows readable
        while y > b + .25:
            if not near_spot(1.1, y, .5):
                run.append(y)
                item = r.choice(mix)
                if r.random() < dense and HANG[item][1] < .82:
                    hang(kit, r, item, .72 + HANG[item][2] * 1.15 + r.uniform(0, .05), y, 2.08, floor=1.2)
            y -= r.uniform(.2, .3)
        if run:
            g = Geo()
            g.tube([(.98, run[0] + .1, 2.09), (.98, run[-1] - .1, 2.09)], .012, "#8a8a8a", "metal", 5)
            for q in (run[0] + .05, run[-1] - .05):
                g.tube([(.98, q, 2.09), (.98, q, 2.92)], .005, "#8a8a8a", "cable", 3)
            kit.put("Hung", g, name="low_rail")
        # row against the shop, facing the walkway
        y = a - .4
        while y > b + .3:
            if s[1] == "window":
                if r.random() < .3:
                    hang(kit, r, r.choice(["caps", "handbag", "kids"]), 1.68, y, 2.9, -math.pi / 2, 2.05)
            else:
                hang(kit, r, r.choice(mix), 1.72, y, 2.9, -math.pi / 2, 2.0 if near_spot(1.8, y, .55) else 1.3)
            y -= r.uniform(.32, .5)
        # ceiling of the tunnel: small things over the clear path
        for x in (-.2, .3, .74):
            y = a - r.uniform(.1, .5)
            while y > b + .1:
                if not any(-.1 < y - sy < .75 for sy in signs) and not any(abs(y - p) < .1 for p in posts):
                    if r.random() < .82:
                        hang(kit, r, r.choice(["handbag", "backpack", "kids", "duffel", "kids", "tee", "handbag",
                                               "backpack", "caps", "balls", "shirt", "backpack"]), x + r.uniform(-.05, .05), y,
                             2.9 - r.uniform(0, .05))
                y -= r.uniform(.34, .62)


def mtumba_stock(kit):
    """Clothes hung in walls on the closed shutters, bales waiting behind the tables."""
    if not kit.mtumba:
        return
    taken = [y for x, y, _ in SELLER_SPOTS if x > 0]
    for i, (a, b, s) in enumerate(_shop_spans()):
        if s[1] == "shutter":
            mtumba.wall(kit, "Hung", a - .2, b + .2, lambda y: any(abs(y - q) < .62 for q in taken), i)
        if s[1] != "window":                             # second row behind the first, packed like a rail
            r, y = random.Random(f"dense{i}"), a - .3
            while y > b + .28:
                if y > -17 and r.random() < .92:
                    name = r.choice(sum((mtumba.HANG_AS[k] for k in ("tee", "shirt", "jacket", "dress")), []))
                    length = mtumba.extent(name)[0]
                    low = near_spot(1.35, y, .5) or any(abs(y - q) < .45 for q in taken)
                    sc = min(r.uniform(.9, 1.0), (2.9 - (2.0 if low else 1.5)) / length)
                    mtumba.hung(kit, "Hung", r, name, (1.36 + r.uniform(-.06, .06), y, 2.9), (0, r.uniform(-.04, .04), r.choice((0, math.pi)) + r.uniform(-.3, .3)), sc)
                y -= r.uniform(.12, .2)
        if s[1] == "open":
            r = kit.rng(f"bales{i}")
            for y in (a - .55, b + .55):
                if any(abs(y - q) < .55 for q in taken) or near_spot(1.1, y, .3):
                    continue
                for k in range(r.choice((1, 2))):
                    kit.put("Tables", mtumba.mesh(f"MT_bale_{r.randrange(3)}"), (1.86, y + r.uniform(-.03, .03), k * .37),
                            (0, 0, math.pi / 2 + r.uniform(-.12, .12)), name="bale")


def floor_sellers(kit):
    r = kit.rng("floor")
    count = {}
    for i, (kind, y) in enumerate(UNITS):
        n = count.get(kind, 0)
        count[kind] = n + 1
        v = n % len(UNIT_MAKERS[kind])
        turn = math.pi if (n // len(UNIT_MAKERS[kind])) % 2 and kind != "rack" else 0
        if kit.mtumba and kind == "rack":
            mtumba.rack(kit, "Floor", STRIP_X, y, n)
        elif kit.mtumba and kind.startswith("heap"):
            mtumba.floor_heap(kit, "Floor", kind, STRIP_X, y, i)
        else:
            kit.put("Floor", kit.shared(f"{kind}_{v}", UNIT_MAKERS[kind][v]), (STRIP_X, y, 0), (0, 0, turn),
                    name=f"floor_{kind}")
        if kind not in ("rack", "cartons", "jerry"):
            h = {"sacks": .95, "low_phone": .4, "low_veg": .42}.get(kind, .66)
            z = .45 if kind.startswith("low") else 0
            # face the walker, or the walkway
            turn = 2.25 if kit.mtumba else math.pi + .3 if i % 3 else math.pi / 2
            price_card(kit, "Floor", (STRIP_X + r.uniform(-.12, .16), y + r.uniform(-.3, .3), z), turn, i, h)


# pole just behind a floor seller's gap: (index into the floor sellers, colour)
_FLOOR = [y for x, y, _ in SELLER_SPOTS if x < 0]
PARASOLS = [(round(_FLOOR[i] + .39, 3), c) for i, c in ((1, 0), (4, 2), (6, 1), (8, 0), (9, 2), (11, 1))]


def parasol(cols):
    g, n = Geo(), 8
    R, rim, top = .93, 2.24, 2.68
    g.tube([(0, 0, 0), (0, 0, top + .06)], .022, "#c9c6bc", "metal", 8)
    g.tube([(0, 0, 0), (0, 0, .12)], .15, "#4a4843", "concrete", 10)

    def p(i, t, z=0.0):
        a = 2 * math.pi * i / n + .2
        return (R * t * math.cos(a), R * t * math.sin(a), top - (top - rim) * t ** 1.35 + z)
    for i in range(n):
        c = cols[i % 2]
        g.add([p(i, 0), p(i, .5), p(i + 1, .5), p(i, 1), p(i + 1, 1)], [(0, 1, 2), (1, 3, 4, 2)], c, "cloth")
        g.add([p(i, 1), p(i + 1, 1), p(i + 1, .99, -.09), p(i, .99, -.09)], [(0, 1, 2, 3)], cols[(i + 1) % 2], "cloth")
        g.tube([p(i, .02, -.02), p(i, 1, -.015)], .006, "#c9c6bc", "metal", 3)
    return g


LAMP_YS = [13.5, 0.0, -14.0, -28.0, -40.0]


def kerb(kit):
    def bollard():
        g = Geo()
        for i in range(5):
            g.tube([(0, 0, i * .16), (0, 0, (i + 1) * .16)], .075, "#101012" if i % 2 else "#e6e3da", "paint", 12)
        g.blob((.075, .075, .05), "#101012", "paint", 1, 12, 6, Matrix.Translation((0, 0, .8)))
        return g
    y = Y0 - .5
    while y > Y1:
        if not any(abs(y - l) < .4 for l in LAMP_YS):
            kit.put("Kerb", kit.shared("bollard", bollard), (KERB_X, y, 0), (0, 0, y))
        y -= 1.5

    def lamp():
        g = Geo()
        g.tube([(0, 0, 0), (0, 0, 1.0)], .085, "#3c4a44", "paint", 10)
        g.tube([(0, 0, 1.0), (0, 0, 6.6), (-.25, 0, 7.0), (-1.5, 0, 7.15)], [.06, .05, .045, .035],
               "#3c4a44", "paint", 8)
        g.box(-2.0, -1.4, -.12, .12, 7.1, 7.2, "#3c4a44", "paint")
        g.box(-1.95, -1.5, -.09, .09, 7.07, 7.1, "#ffd9a0", "bright")
        return g
    for y in LAMP_YS:
        kit.put("Kerb", kit.shared("lamp", lamp), (KERB_X, y, 0), name="street_lamp")
    pals = (("#b3262c", "#e8e3d6"), ("#24508f", "#dba52b"), ("#26713f", "#e8e3d6"))
    for y, c in PARASOLS:
        kit.put("Kerb", kit.shared(f"parasol{c}", lambda: parasol(pals[c])), (-1.03, y, 0),
                (0, 0, y), name="parasol")


def wires(kit):
    r = kit.rng("wires")
    g = Geo()

    def span(p, q, sag, rad=.012):
        p, q = Vector(p), Vector(q)
        n = 10
        g.tube([p.lerp(q, i / n) - Vector((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)],
               rad, "#141416", "cable", 3, cap=False)
    pts = [Y0 + 10] + LAMP_YS + [Y1 - 12]
    for a, b in zip(pts, pts[1:]):                         # pole to pole
        for k in range(5):
            span((KERB_X + r.uniform(-.1, .1), a, 6.3 - k * .13), (KERB_X + r.uniform(-.1, .1), b, 6.3 - k * .13),
                 r.uniform(.25, .75))
    for y in LAMP_YS:                                      # pole to the near facades, tangled
        for k in range(5):
            span((KERB_X, y, 6.2 - k * .1), (FACE - .05, y + r.uniform(-5, 5), r.uniform(4.4, 8)), r.uniform(.1, .5))
        for k in range(3):                                 # across the road
            span((KERB_X, y, 6.5), (FAR_FACE + .1, y + r.uniform(-6, 6), r.uniform(6.5, 9)), r.uniform(.3, .8))
        for k in range(4):                                 # coil of spare cable on the pole
            q = .14 + .02 * k
            g.tube([(KERB_X + q * math.cos(t), y + .06, 5.7 + q * math.sin(t))
                    for t in (2 * math.pi * i / 10 for i in range(11))], .012, "#141416", "cable", 3)
    for k in range(5):                                     # bundle along the shop signs
        for a, b in zip(range(int(Y0), int(Y1), -5), range(int(Y0) - 5, int(Y1) - 5, -5)):
            span((FACE - .28, a, 4.3 + k * .05), (FACE - .28, max(b, Y1), 4.3 + k * .05), r.uniform(.05, .3), .014)
    kit.put("Wires", g, name="wires")


def far_side(kit):
    r = kit.rng("far")
    y = Y0
    for i, (w, floors, wall, name, sub) in enumerate(FAR_BLOCKS):
        a, b = y, y - w
        y = b
        g = Geo()
        g.box(FAR_FACE - .6, FAR_BACK, a, b, 0, 3.4, lin(wall, .6), "wall")
        facade(g, r, FAR_FACE, FAR_BACK, a, b, 3.4, floors, wall, False)
        n = round(w / 3.3)
        s = w / n
        for k in range(n):
            t, u = a - k * s, a - (k + 1) * s
            g.box(FAR_FACE - .6, FAR_FACE + .05, t, t - .2, 0, 3.4, lin(wall, .8), "wall")
            g.box(FAR_FACE - .6, FAR_FACE + .02, t, u, 2.6, 3.4, "#3b3a39", "wall")
            q = r.random()
            if q < .3:
                m = 34
                c = r.choice(["#5d7f8c", "#8c8f90", "#7a5a48"])
                g.grid(1, m, lambda p, v: (FAR_FACE - .1 - (.02 if round(v * m) % 2 else 0), t + (u - t) * p, 2.6 * v),
                       c, "metal", False)
            else:
                g.box(FAR_FACE - .6, FAR_FACE - .55, t - .2, u, 0, 2.6, "#ffdca8" if q < .6 else "#e2efff",
                      "warm" if q < .8 else "bright")
                for z in range(7):                         # goods against the light
                    for h in range(int(s / .3)):
                        if r.random() < .6:
                            g.box(FAR_FACE - .5, FAR_FACE - .4, t - .3 - h * .3, t - .5 - h * .3, .2 + z * .33,
                                  .44 + z * .33, r.choice(CLOTH), "cloth")
            if r.random() < .8:                            # awning
                c = r.choice(["#2a62a8", "#b3262c", "#6f7476", "#26713f", "#8c4a38"])
                g.grid(4, 1, lambda p, v: (FAR_FACE + 1.5 * v, t - .1 + (u - t + .2) * p, 3.05 - .4 * v), c, "cloth")
            if r.random() < .75:                           # table with a heap, or bales
                g.box(FAR_FACE + .5, FAR_FACE + 1.2, t - .4, t - 1.8, 0, .75, r.choice(CLOTH), "cloth")
                heap(g, r, .66, 1.3, .28, 12, CLOTH, FAR_FACE + .85, t - 1.1, .75)
            bg, fg = SIGN_COLS[(i * 3 + k) % 8]
            nm = ((name, sub), ("UPENDO", "HAIR"), ("MALI YA MAMA", "NGUO"), ("JUHUDI", "SPARES"))[k % 4]
            kit.sign("Far", (FAR_FACE + .1, (t + u) / 2, 3.55), s - .3, .75, nm, bg, fg, math.pi / 2)
        kit.put("Far", g, name=f"far_building_{i}")
    n = 0
    y = Y0 - 1
    kinds = [("heap_m", 0), ("sacks", 0), ("heap_l", 0), ("cartons", 0), ("heap_m", 1), ("jerry", 0), ("heap_l", 1)]
    while y > Y1 + 1:                                      # goods along the far kerb
        k, v = kinds[n % 7]
        if kit.mtumba and k.startswith("heap"):
            mtumba.floor_heap(kit, "Far", k, -11.8, y, n)
        else:
            kit.put("Far", kit.shared(f"{k}_{v}", UNIT_MAKERS[k][v]), (-11.8, y, 0), (0, 0, math.pi), name="far_" + k)
        y -= UNIT_LEN[k] + r.uniform(.6, 2.2)
        n += 1
    g = Geo()                                              # simple masses closing both ends
    for y0, sgn in ((Y1 - 16, -1), (Y0 + 10, 1)):
        x = -26.0
        while x < 16:
            w, f = r.uniform(5, 8), r.randrange(4, 9)
            c = lin(r.choice(["#8f8a7e", "#7d8688", "#96836a"]), .8)
            g.box(x, x + w - .1, y0, y0 + sgn * 7, -.2, f * 3.1, c, "wall")
            for i in range(f):
                for j in range(int(w / 1.6)):
                    lit = r.random() < .3
                    g.box(x + .5 + j * 1.6, x + 1.5 + j * 1.6, y0 - sgn * .03, y0, i * 3.1 + 1, i * 3.1 + 2.3,
                          "#ffc476" if lit else "#1b232b", "warm" if lit else "glass")
            x += w
    kit.put("Far", g, name="end_blocks")


def lights(kit):
    """Practical lights: one soft area light per shop, one warm spot per street lamp."""
    for a, b, s in _shop_spans():
        d = bpy.data.lights.new("shop_light", "AREA")
        d.shape = "RECTANGLE"
        d.size, d.size_y = .5, (a - b) * .7
        cool = s[1] == "window"
        d.energy = {"window": 60, "open": 48, "shutter": 14}[s[1]]
        d.color = (.82, .92, 1.0) if cool else (1.0, .8, .55)
        o = bpy.data.objects.new("shop_light", d)
        o.location = (1.95, (a + b) / 2, 2.45)              # shop spill: down and out over the walkway
        o.rotation_euler = (0, math.radians(52), 0)
        kit.cols["Lights"].objects.link(o)
    for y in LAMP_YS:
        d = bpy.data.lights.new("lamp_light", "SPOT")
        d.energy, d.color, d.spot_size, d.spot_blend, d.shadow_soft_size = 420, (1.0, .72, .42), 2.4, .8, .25
        o = bpy.data.objects.new("lamp_light", d)
        o.location = (KERB_X - 1.7, y, 7.0)
        kit.cols["Lights"].objects.link(o)


def build(scene, detail="grey", with_lights=True):
    """Build the street into Collection "Street" (rebuilds if it exists) and return it."""
    kit = Kit(scene, detail)
    for part in (ground, near_side, canopy, tables, hung, mtumba_stock, floor_sellers, kerb, wires, far_side):
        part(kit)
    if with_lights:
        lights(kit)
    return kit.root


# ------------------------------------------------------------------ checks


def _clip(poly, lo, hi):
    for ax in range(3):
        for lim, sg in ((lo[ax], 1), (hi[ax], -1)):
            out = []
            for p, q in zip(poly, poly[1:] + poly[:1]):
                dp, dq = sg * (p[ax] - lim), sg * (q[ax] - lim)
                if dp > 0:
                    out.append(p)
                if dp * dq < 0:
                    out.append(p.lerp(q, dp / (dp - dq)))
            poly = out
            if not poly:
                return False
    return True


def intruders(col, lo, hi):
    """{object name: faces} whose surface really passes through the box lo..hi (exact clipping)."""
    bpy.context.view_layer.update()
    hits = {}
    for o in col.all_objects:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        bb = [mw @ Vector(c) for c in o.bound_box]
        if any(max(p[i] for p in bb) <= lo[i] or min(p[i] for p in bb) >= hi[i] for i in range(3)):
            continue
        vs = [mw @ v.co for v in o.data.vertices]
        for p in o.data.polygons:
            pts = [vs[i] for i in p.vertices]
            if any(max(q[i] for q in pts) <= lo[i] or min(q[i] for q in pts) >= hi[i] for i in range(3)):
                continue
            if _clip(pts, lo, hi):
                hits[o.name] = hits.get(o.name, 0) + 1
    return hits


def check(col):
    """Print and return True if the clear path, lane mouth, road and people spots are free."""
    e = 1e-3
    zones = {
        "clear path (|x|<0.65, z<2.1)": ((-CLEAR_X + e, Y1, .02), (CLEAR_X - e, Y0, HEADROOM)),
        "lane mouth (x 0.65-10, z<2.1)": ((CLEAR_X, LANE[1] + .15, .02), (BACK, LANE[0] - .15, HEADROOM)),
        "road (x -11 to -1.98, z<4.3)": ((-10.98, Y1, ROAD_Z + .02), (-1.98, Y0, 4.3)),
    }
    ok = True
    for name, (lo, hi) in zones.items():
        h = intruders(col, lo, hi)
        ok &= not h
        print(f"CHECK {name}: {'FREE' if not h else 'BLOCKED ' + str(h)}")
    bad = {}
    for label, spots, top in (("seller", SELLER_SPOTS, 1.8), ("buyer", BUYER_SPOTS, 1.85)):
        for x, y, _ in spots:
            tall = top if x > 0 or label == "buyer" else 1.35   # floor sellers sit
            h = intruders(col, (x - .22, y - .22, .03), (x + .22, y + .22, tall))
            if h:
                bad[(label, x, y)] = h
    print(f"CHECK people spots ({len(SELLER_SPOTS)} sellers, {len(BUYER_SPOTS)} buyers, 0.44 m wide): "
          f"{'FREE' if not bad else 'BLOCKED ' + str(bad)}")
    return ok and not bad


def stats(col):
    objs = [o for o in col.all_objects if o.type == "MESH"]
    tri = {}
    for o in objs:
        if o.data.name not in tri:
            o.data.calc_loop_triangles()
            tri[o.data.name] = len(o.data.loop_triangles)
    print(f"STATS objects {len(objs)}, lights {len(col.all_objects) - len(objs)}, unique meshes {len(tri)}, "
          f"triangles {sum(tri[o.data.name] for o in objs)} drawn / {sum(tri.values())} stored")


# ------------------------------------------------------------------ demo


def demo(views):
    out = os.path.join(HERE, "..", "out", "blender", "act1", "set_street")
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    t = time.time()
    col = build(sc)
    print(f"BUILD {time.time() - t:.1f} s")
    stats(col)
    print("CHECK ALL", "PASS" if check(col) else "FAIL")

    g = Geo()                                              # 1.75 m stand-in, demo only
    grey = "#6f6f72"
    g.tube([(0, 0, .8), (0, 0, 1.15), (0, 0, 1.45), (0, 0, 1.52)], [.16, .17, .2, .07], grey, "cloth", 14)
    g.blob((.09, .11, .13), grey, "cloth", 1, 14, 10, Matrix.Translation((0, 0, 1.62)))
    for s in (-1, 1):
        g.tube([(s * .09, 0, 0), (s * .09, 0, .85)], [.06, .085], grey, "cloth", 10)
        g.tube([(s * .22, 0, 1.42), (s * .27, 0, 1.1), (s * .26, -.06, .82)], [.055, .045, .035], grey, "cloth", 8)
    stand = bpy.data.objects.new("standin", g.mesh("standin"))
    sc.collection.objects.link(stand)

    w = bpy.data.worlds.new("dusk")
    sc.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (.20, .27, .42, 1)
    bg.inputs[1].default_value = 1.0
    sun = bpy.data.objects.new("dusk_sun", bpy.data.lights.new("dusk_sun", "SUN"))
    sun.data.energy, sun.data.color, sun.data.angle = .5, (1, .62, .42), .5
    sun.rotation_euler = (math.radians(62), 0, math.radians(-70))
    sc.collection.objects.link(sun)

    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            pass
    sc.eevee.taa_render_samples = 16
    sc.view_settings.exposure = .5
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    hy = [y for k, y in UNITS if k == "heap_l"][1]
    shots = {1: ((0, 6, 1.6), (0, -4, 1.45), 24, (540, 960), 0.0), 2: ((-.4, -3, 1.5), (0, 3, 1.2), 24, (540, 960), 1.0),
             3: ((-8, 12, 7), (.2, 1, 1.2), 28, (960, 540), 4.0),
             4: ((.5, hy + 1.5, 1.4), (-1.1, hy, .15), 26, (540, 960), 4.0), 5: ((-.5, 14.6, 1.5), (2.2, 12.7, 1.35), 24, (540, 960), 4.0),
             6: ((-.05, 10.6, 1.15), (-1.15, 9.85, .22), 26, (720, 720), 4.0), 7: ((-.05, 5.9, 1.15), (-1.15, 5.0, .22), 26, (720, 720), 9.0),
             8: ((-.05, -12.6, 1.15), (-1.15, -13.3, .22), 26, (720, 720), 4.0), 9: ((0, -4.5, 1.55), (-1.0, -5.0, .35), 19, (540, 960), 4.0),
             10: ((.62, 10.5, 1.55), (1.75, 9.3, 1.5), 22, (720, 720), 4.0), 11: ((-.1, -9.9, 1.2), (-1.14, -10.7, .1), 26, (720, 720), 4.0),
             12: ((.25, 3.9, 1.5), (1.2, 2.6, 1.0), 24, (720, 720), 9.0)}
    for k in views:
        loc, at, lens, res, sy = shots[k]
        stand.location.y = sy
        cam.location = loc
        cam.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.filepath = os.path.join(out, f"grey_{k}.png")
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"STILL {k} {time.time() - t:.1f} s")


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    demo([int(x) for x in a[0].split(",")] if a else [1, 2, 3])
