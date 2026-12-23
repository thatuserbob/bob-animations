"""Second-hand clothes for the Act 1 street: garments, heaps, hung stock, folded stacks, bales, price cards.

Garments are cut from flat patterns, dropped or hung once with a throwaway cloth simulation, and stored as
plain meshes in cache/street_mtumba.blend. `set_street.py` only loads that file; nothing simulates at render time.

  python3 textures/street_make.py                 -> textures/street_*.png (prints, garment details, cards)
  blender -b --factory-startup --python mtumba.py -- bake [names]   -> cache/street_mtumba.blend

UVMap = metres on the flat cloth (prints), Detail = cell of the garment atlas (seams, buttons, pockets).
"""

import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CACHE = os.path.join(HERE, "cache", "street_mtumba.blend")
TEX = os.path.join(HERE, "textures")

# ------------------------------------------------------------------ patterns (no bpy needed)
# Right half of the flat front, metres, z = 0 at the neck point. (x, z, open): `open` marks the edge that
# STARTS at this point as a hem or cuff instead of a seam. First point: neck point. Last: centre of the hem.

LONG = [(.10, 0, 0), (.235, -.045, 0), (.40, -.30, 0), (.535, -.56, 1), (.455, -.595, 0), (.33, -.38, 0), (.262, -.235, 0)]
PATTERNS = {
    # name: (outline, front neck drop, back neck drop, extra)
    "tee": ([(.095, 0, 0), (.24, -.045, 0), (.395, -.165, 1), (.335, -.265, 0), (.258, -.205, 0), (.25, -.45, 0),
             (.262, -.70, 1), (0, -.71, 0)], .10, .025, None),
    "jumper": (LONG + [(.262, -.45, 0), (.25, -.66, 1), (0, -.665, 0)], .08, .025, "rib"),
    "shirt": (LONG + [(.255, -.45, 0), (.265, -.70, 1), (.12, -.755, 1), (0, -.76, 0)], .07, .015, "collar"),
    "hoodie": (LONG + [(.27, -.45, 0), (.25, -.66, 1), (0, -.665, 0)], .09, .02, "hood"),
    "jacket": (LONG + [(.26, -.42, 0), (.255, -.60, 1), (0, -.605, 0)], .08, .015, "collar"),
    "dress": ([(.09, 0, 0), (.20, -.04, 0), (.27, -.13, 1), (.225, -.19, 0), (.20, -.20, 0), (.165, -.40, 0),
               (.27, -.75, 0), (.35, -1.06, 1), (0, -1.09, 0)], .13, .05, None),
    "vest": ([(.075, 0, 0), (.125, -.01, 1), (.15, -.12, 1), (.23, -.22, 0), (.235, -.45, 0), (.24, -.66, 1), (0, -.67, 0)],
             .15, .06, None),
    "trousers": ([(.19, 0, 0), (.225, -.18, 0), (.225, -.55, 0), (.20, -1.02, 1), (.075, -1.03, 0), (.06, -.6, 0),
                  (0, -.29, 0)], 0, 0, "waist"),
    "shorts": ([(.19, 0, 0), (.225, -.18, 0), (.245, -.48, 1), (.05, -.50, 0), (0, -.29, 0)], 0, 0, "waist"),
    "skirt": ([(.17, 0, 0), (.22, -.15, 0), (.30, -.40, 0), (.35, -.62, 1), (0, -.64, 0)], 0, 0, "waist"),
}

# atlas cells: name -> (pattern, index of the front cell; the back is the next one)
CELLS = {n: (p, 2 * i) for i, (n, p) in enumerate((
    ("tee", "tee"), ("tee_sun", "tee"), ("tee_88", "tee"), ("jersey_a", "tee"), ("jersey_b", "tee"),
    ("jumper", "jumper"), ("shirt", "shirt"), ("hoodie", "hoodie"), ("denim_jkt", "jacket"), ("dress", "dress"),
    ("vest", "vest"), ("jeans", "trousers"), ("chinos", "trousers"), ("shorts", "shorts"), ("skirt", "skirt")))}
ATLAS = (6, 5)                                       # columns, rows


def window(pattern):
    """(centre x, centre z, size) of the square a pattern takes in its atlas cell."""
    pts = PATTERNS[pattern][0]
    top = .02
    zmin = min(p[1] for p in pts)
    size = max(2 * max(p[0] for p in pts), top - zmin) * 1.04
    return 0.0, (top + zmin) / 2, size


def cell_uv(cell, back, x, z):
    pat, i = CELLS[cell]
    i += int(back)
    cx, cz, s = window(pat)
    u = min(.995, max(.005, (x - cx) / s + .5))
    v = min(.995, max(.005, (z - cz) / s + .5))
    return (i % ATLAS[0] + u) / ATLAS[0], 1 - (i // ATLAS[0] + 1 - v) / ATLAS[1]


# prints: metres covered by one image, mean tint range is chosen by the caller
PRINTS = {"plain": .6, "heather": .4, "stripe": .24, "breton": .20, "tartan": .22, "gingham": .16, "floral": .34,
          "kitenge": .42, "kitenge2": .36, "denim": .5, "knit": .12, "polka": .18, "camo": .6}
CARDS = ["50/=", "100 BOB", "BEI YA\nJIONI", "3 KWA\n100", "200/=", "BEI\nPOA", "MIA\nMBILI", "30/="]

try:
    import bpy
    import numpy as np
    from mathutils import Euler, Matrix, Vector, geometry, noise
    from mathutils.bvhtree import BVHTree
except ImportError:                                  # imported by textures/street_make.py
    bpy = None

# ------------------------------------------------------------------ colours: worn, with some bright ones

WORN = ["#8f4a48", "#4d6484", "#b09a62", "#5d7563", "#d4cfc4", "#77596f", "#a8714c", "#2b2d33", "#7f97a8", "#b98a90",
        "#7f8467", "#94949a", "#3a4358", "#e4dfd2", "#5f8a8a", "#75594a"]
BRIGHT = ["#c22d33", "#1f5fae", "#e2a92c", "#2a8a4c", "#d9568c", "#e2692a", "#6a45a0"]
JEANS = ["#4a6488", "#33476a", "#6f8cad", "#262c3c", "#8ea6bd", "#565d68", "#3d557c", "#1f2129"]
KNITS = ["#8a5a4a", "#c9bda6", "#4d5f55", "#5a4a6a", "#33363e", "#a33a3a", "#b98a4a", "#6d7f92", "#d9d2c4"]
WHITE = "#f2eee6"


def lin(c):
    v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)] if isinstance(c, str) else None
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v) if v else tuple(c)


# kind of garment -> (atlas cells, prints, tints). Prints with their own colours get a near-white tint.
OWN = {"breton", "floral", "kitenge", "kitenge2", "camo", "polka"}
STYLE = {
    "tee": (["tee", "tee", "tee_sun", "tee_88"], ["plain", "plain", "heather", "stripe", "breton"], WORN + BRIGHT),
    "jersey": (["jersey_a", "jersey_b"], ["plain"], BRIGHT + ["#1d2c5c", "#1b1c22"]),
    "jumper": (["jumper"], ["knit", "knit", "heather", "stripe"], KNITS),
    "shirt": (["shirt"], ["plain", "tartan", "gingham", "stripe", "tartan", "floral"], WORN + ["#c22d33", "#2f5fa0"]),
    "hoodie": (["hoodie"], ["plain", "heather", "camo", "plain"], WORN + ["#2b2d33", "#c22d33", "#94949a", "#e2a92c"]),
    "jacket": (["denim_jkt"], ["denim"], JEANS),
    "dress": (["dress"], ["floral", "kitenge", "kitenge2", "polka", "plain", "gingham"], WORN + BRIGHT),
    "vest": (["vest"], ["plain", "stripe", "heather"], WORN + BRIGHT),
    "jeans": (["jeans"], ["denim"], JEANS),
    "chinos": (["chinos"], ["plain"], ["#a08a66", "#55513f", "#2c2f38", "#7a7468", "#8c5f48"]),
    "shorts": (["shorts"], ["denim", "camo", "plain"], JEANS + ["#a08a66"]),
    "skirt": (["skirt"], ["kitenge2", "kitenge", "tartan", "floral", "denim"], WORN + BRIGHT),
}


def style(rng, kind):
    cells, prints, tints = STYLE[kind]
    pr = rng.choice(prints)
    if pr in OWN:
        t = lin(rng.choice(["#f2eee6", "#e3ddd2", "#d9d4cc"]))
    else:
        t = lin(rng.choice(tints))
    k = rng.uniform(.8, 1.1)
    return rng.choice(cells), pr, tuple(min(1, x * k) for x in t)


# ------------------------------------------------------------------ materials


def image(name, data=False):
    path = os.path.join(TEX, f"street_{name}.png")
    im = bpy.data.images.load(path, check_existing=True)
    if data:
        im.colorspace_settings.name = "Non-Color"
    return im


def cloth_material(pr):
    """Col (mesh) x object colour x print, garment details laid over, soft creases, damp near the ground."""
    name = f"ST_cloth_{pr}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    from bob_lib import material
    m = material(name, (1, 1, 1), .95)
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    N, L = nt.nodes.new, nt.links.new

    def tex(img, uv, scale, data=False):
        u, s, t = N("ShaderNodeUVMap"), N("ShaderNodeVectorMath"), N("ShaderNodeTexImage")
        u.uv_map, s.operation, t.image = uv, "SCALE", image(img, data)
        s.inputs["Scale"].default_value = scale
        L(u.outputs[0], s.inputs[0])
        L(s.outputs[0], t.inputs[0])
        return t

    def mul(a, b):
        v = N("ShaderNodeVectorMath")
        v.operation = "MULTIPLY"
        L(a, v.inputs[0])
        L(b, v.inputs[1])
        return v.outputs[0]
    a, o = N("ShaderNodeAttribute"), N("ShaderNodeObjectInfo")
    a.attribute_name = "Col"
    base = mul(mul(a.outputs["Color"], o.outputs["Color"]), tex("print_" + pr, "UVMap", 1 / PRINTS[pr]).outputs["Color"])
    det = tex("garments", "Detail", 1)
    mix = N("ShaderNodeMix")
    mix.data_type = "RGBA"
    fac = [s for s in mix.inputs if s.enabled]           # factor, A, B of the colour version
    L(det.outputs["Alpha"], fac[0])
    L(base, fac[1])
    L(det.outputs["Color"], fac[2])
    out = [s for s in mix.outputs if s.enabled][0]
    # damp: darker and slightly less rough in the last few centimetres above the ground
    geo, sep, mr = N("ShaderNodeNewGeometry"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeMapRange")
    L(geo.outputs["Position"], sep.inputs[0])
    L(sep.outputs[2], mr.inputs[0])
    mr.inputs[1].default_value, mr.inputs[2].default_value = .015, .11
    mr.inputs[3].default_value, mr.inputs[4].default_value = .5, 1.0
    s = N("ShaderNodeVectorMath")
    s.operation = "SCALE"
    L(out, s.inputs[0])
    L(mr.outputs[0], s.inputs["Scale"])
    L(s.outputs[0], p.inputs["Base Color"])
    r = N("ShaderNodeMapRange")
    L(mr.outputs[0], r.inputs[0])
    r.inputs[1].default_value, r.inputs[2].default_value = .5, 1.0
    r.inputs[3].default_value, r.inputs[4].default_value = .62, .96
    L(r.outputs[0], p.inputs["Roughness"])
    p.inputs["Specular IOR Level"].default_value = .25
    b = N("ShaderNodeBump")
    b.inputs["Strength"].default_value = .55
    b.inputs["Distance"].default_value = .012 if pr != "knit" else .016
    L(tex("crease", "UVMap", 1 / .55, True).outputs["Color"], b.inputs["Height"])
    L(b.outputs["Normal"], p.inputs["Normal"])
    return m


def image_material(kind, img, uv="UVMap", scale=1.0, rough=.7):
    """Sacking and price cards: one picture times the object colour."""
    name = "ST_" + kind
    m = bpy.data.materials.get(name)
    if m:
        return m
    from bob_lib import material
    m = material(name, (1, 1, 1), rough)
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    u, s, t = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeTexImage")
    a, o = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeObjectInfo")
    v, w = nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeVectorMath")
    v.operation = w.operation = "MULTIPLY"
    a.attribute_name, u.uv_map, s.operation, t.image = "Col", uv, "SCALE", image(img)
    s.inputs["Scale"].default_value = scale
    nt.links.new(u.outputs[0], s.inputs[0])
    nt.links.new(s.outputs[0], t.inputs[0])
    nt.links.new(t.outputs["Color"], v.inputs[0])
    nt.links.new(o.outputs["Color"], v.inputs[1])
    nt.links.new(v.outputs[0], w.inputs[0])
    nt.links.new(a.outputs["Color"], w.inputs[1])
    nt.links.new(w.outputs[0], p.inputs["Base Color"])
    return m


def clear_plastic():
    m = bpy.data.materials.get("ST_clear_plastic")
    if m:
        return m
    from bob_lib import material
    m = material("ST_clear_plastic", (.82, .88, .92), .16)
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    lw = m.node_tree.nodes.new("ShaderNodeLayerWeight")   # clear face on, milky at the folds
    lw.inputs[0].default_value = .35
    mr = m.node_tree.nodes.new("ShaderNodeMapRange")
    mr.inputs[3].default_value, mr.inputs[4].default_value = .10, .62
    m.node_tree.links.new(lw.outputs["Facing"], mr.inputs[0])
    m.node_tree.links.new(mr.outputs[0], p.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    return m


def material_for(name):
    """Slot name stored in the cache -> material in this file."""
    if name in PRINTS:
        return cloth_material(name)
    if name == "sack":
        return image_material("sack", "sack", scale=2.0, rough=.55)
    if name == "clear":
        return clear_plastic()
    if name == "card_ink":
        return image_material("card_ink", "cards", rough=.92)
    import set_street
    return set_street.kind_material(name)


# ------------------------------------------------------------------ pattern -> two layer mesh


def resample(pts, res):
    out = []
    for a, b in zip(pts, pts[1:]):
        n = max(1, round(math.dist(a, b) / res))
        out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    return out + [pts[-1]]


def seg_dist(p, a, b):
    ab, ap = (b[0] - a[0], b[1] - a[1]), (p[0] - a[0], p[1] - a[1])
    t = max(0, min(1, (ap[0] * ab[0] + ap[1] * ab[1]) / max(1e-12, ab[0] ** 2 + ab[1] ** 2)))
    return math.hypot(ap[0] - t * ab[0], ap[1] - t * ab[1])


class Flat:
    """Flat garment: verts (x, z), side (+1 front, -1 back, 0 seam), faces with a layer flag."""

    def __init__(self, pattern, res, seed=0, scale=1.0):
        self.pattern = pattern
        pts, front, rear, extra = PATTERNS[pattern]
        self.v, self.side, self.f, self.back, self.puff, index = [], [], [], [], [], {}
        rng = random.Random(f"{pattern}{seed}")

        def add(poly, back, pu=1.0, keep=()):
            """Triangulate one closed outline into the shared vertex list."""
            clean = []
            for p in poly:
                if not clean or math.dist(p, clean[-1]) > 1e-5:
                    clean.append(p)
            if math.dist(clean[0], clean[-1]) < 1e-5:
                clean.pop()
            n = len(clean)
            edges = [(i, (i + 1) % n) for i in range(n)]
            xs, zs = [p[0] for p in clean], [p[1] for p in clean]
            inner = []
            h = res * .866
            for j in range(int((max(zs) - min(zs)) / h) + 1):
                for i in range(int((max(xs) - min(xs)) / res) + 2):
                    q = (min(xs) + (i + .5 * (j % 2)) * res + rng.uniform(-.12, .12) * res, min(zs) + j * h + rng.uniform(-.12, .12) * res)
                    hit = False
                    for a, b in edges:
                        (ax, az), (bx, bz) = clean[a], clean[b]
                        if (az > q[1]) != (bz > q[1]) and q[0] < (bx - ax) * (q[1] - az) / (bz - az) + ax:
                            hit = not hit
                    if hit and min(seg_dist(q, clean[a], clean[b]) for a, b in edges) > res * .55:
                        inner.append(q)
            vs, _, fs, orig, _, _ = geometry.delaunay_2d_cdt([Vector(p) for p in clean + inner], edges, [list(range(n))], 1, 1e-6)
            mp = []
            for k, co in enumerate(vs):
                p = (co.x, co.y)
                d = min(seg_dist(p, clean[a], clean[b]) for a, b in edges)
                key = (round(p[0], 4), round(p[1], 4))
                if d < 1e-4 and key in index and not (key in keep):
                    mp.append(index[key])
                    self.side[index[key]] = 0
                    continue
                mp.append(len(self.v))
                if d < 1e-4 and key not in keep:
                    index[key] = len(self.v)
                self.v.append(p)
                self.side.append(-1 if back else 1)
                self.puff.append(pu * min(1, d / .07))
            for f in fs:
                t = [mp[i] for i in f]
                self.f.append(tuple(t[::-1]) if back else tuple(t))
                self.back.append(back)
        half = [(p[0], p[1]) for p in pts]
        opened = {i for i, p in enumerate(pts) if p[2]}
        necks = []
        for back in (False, True):
            drop = rear if back else front
            w = half[0][0]
            neck = [(w * math.cos(t), -drop * math.sin(t)) for t in (math.pi * k / 10 for k in range(11))] if drop else [(w, 0), (-w, 0)]
            neck = resample(neck, res * .8)
            body = resample(half, res)
            loose = set()                                 # hem points must not be welded
            for i in opened:
                for q in resample([half[i], half[min(i + 1, len(half) - 1)]], res)[1:-1]:
                    for s in (1, -1):
                        loose.add((round(s * q[0], 4), round(q[1], 4)))
            if half[-1][0] == 0 and (len(half) - 2) in opened:
                loose.add((0.0, round(half[-1][1], 4)))
            for q in neck[1:-1]:
                loose.add((round(q[0], 4), round(q[1], 4)))
            poly = body + [(-a, b) for a, b in body[::-1]][1:] + neck[::-1][1:-1]
            add(poly, back, 1.0, loose)
            necks.append(neck)
        if extra == "hood":
            arc = [(.09, 0), (.14, .07), (.155, .16), (.125, .25), (.065, .30), (0, .312)]
            arc[0] = (half[0][0], 0)
            hole = [(.0, .235), (.055, .215), (.085, .15), (.08, .07), (half[0][0] - .012, .0)]
            o = resample(arc, res)
            o = o + [(-a, b) for a, b in o[::-1]][1:]
            i = resample(hole, res)
            add(o + [(-a, b) for a, b in i[::-1]] + i[1:], False, .8, {(round(s * a, 4), round(b, 4)) for a, b in i for s in (1, -1)})
            add(o + necks[1][::-1][1:-1], True, .8, {(round(a, 4), round(b, 4)) for a, b in necks[1][1:-1]})
        n0 = len(self.v)
        self.co = np.array([(x * scale, -s * (.004 + .022 * pf), z * scale) for (x, z), s, pf in zip(self.v, self.side, self.puff)])
        if extra == "collar":
            # stand and fold-over strip along the neck opening, open at the front
            ring = [(x, z, 1) for x, z in necks[0][:len(necks[0]) // 2 + 1]][::-1] + [(x, z, -1) for x, z in necks[1][1:-1]] + [(x, z, 1) for x, z in necks[0][len(necks[0]) // 2:]][::-1]
            rows, co = [], []
            for up, outw in ((0, 0), (.030, .004), (.022, .020), (-.022, .034)):
                row = []
                for j, (x, z, sd) in enumerate(ring):
                    t = min(1, min(j, len(ring) - 1 - j) / 4 + (.55 if up < 0 else .8))
                    r = math.hypot(x, z) or 1
                    zz = z + up * t + (0 if up >= 0 else -.012 * (1 - t))
                    xx = x * (1 + outw / max(.05, r) * .8)
                    co.append((xx * scale, (-sd * (.008 + outw * .7)) * scale if abs(x) < .085 else -sd * .006, zz * scale))
                    row.append(n0 + len(co) - 1)
                    self.v.append((x, z - .004))
                    self.side.append(sd)
                    self.puff.append(0)
                rows.append(row)
            for a, b in zip(rows, rows[1:]):
                for j in range(len(ring) - 1):
                    self.f.append((a[j], a[j + 1], b[j + 1], b[j]))
                    self.back.append(ring[j][2] < 0)
            self.co = np.vstack([self.co, np.array(co)])
            self.weld = [(rows[0][j], j) for j in range(len(ring))]
        self.collar_from = n0
        self.scale = scale

    def object(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(c) for c in self.co], [], self.f)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        if self.collar_from < len(self.co):               # sew the collar to the neck
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.verts.ensure_lookup_table()
            # sew with extra edges; the cloth solver pulls them shut
            base = [v for v in bm.verts if v.index < self.collar_from]
            for r0, _ in self.weld:
                v = bm.verts[r0]
                q = min(base, key=lambda b: (b.co - v.co).length_squared)
                if not bm.edges.get((v, q)):
                    bm.edges.new((v, q))
            bm.to_mesh(me)
            bm.free()
        return ob


# ------------------------------------------------------------------ baking: throwaway cloth simulation


def simulate(flat, start, frames, colliders=(), pins=None, stiff=.5, mass=.25, wind=None, pressure=0, selfcol=True):
    """Run one garment from `start` positions with the flat pattern as rest shape. Returns coordinates."""
    sc = bpy.context.scene
    ob = flat.object("sim")
    ob.shape_key_add(name="Basis").data.foreach_set("co", np.asarray(start, "f").ravel())
    ob.data.vertices.foreach_set("co", np.asarray(start, "f").ravel())
    rest = ob.shape_key_add(name="rest")
    rest.value = 0
    rest.data.foreach_set("co", flat.co.astype("f").ravel())
    cl = ob.modifiers.new("c", "CLOTH")
    st, co = cl.settings, cl.collision_settings
    st.rest_shape_key = rest
    st.quality, st.mass, st.air_damping = 6, mass, 2.0
    st.tension_stiffness = st.compression_stiffness = 18
    st.shear_stiffness, st.bending_stiffness = 8, stiff
    st.tension_damping = st.compression_damping = 12
    st.bending_damping = 1.5
    st.use_sewing_springs, st.sewing_force_max = True, 6
    co.collision_quality, co.distance_min = 3, .005
    co.use_self_collision, co.self_distance_min, co.self_friction = selfcol, .004, 12
    co.friction = 25
    if pins is not None:
        g = ob.vertex_groups.new(name="pin")
        for i, w in pins.items():
            g.add([i], w, "REPLACE")
        st.vertex_group_mass = "pin"
    cl.point_cache.frame_start, cl.point_cache.frame_end = 1, frames
    sc.frame_start, sc.frame_end = 1, frames
    for f in range(1, frames + 1):
        sc.frame_set(f)
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = np.empty(len(ev.data.vertices) * 3, "f")
    ev.data.vertices.foreach_get("co", out)
    bpy.data.objects.remove(ob)
    return out.reshape(-1, 3).astype(float)


def relax(flat, co, rounds):
    """Taubin smoothing over the garment's own edges: spikes go, size and folds stay."""
    e = np.array(sorted({(min(a, b), max(a, b)) for f in flat.f for a, b in zip(f, f[1:] + f[:1])}))
    n = np.bincount(e.ravel(), minlength=len(co)).clip(1)[:, None]
    for k in (.5, -.52) * rounds + (.3,):
        s = np.zeros_like(co)
        np.add.at(s, e[:, 0], co[e[:, 1]])
        np.add.at(s, e[:, 1], co[e[:, 0]])
        co = co * (1 - k) + k * s / n
    return co


class Ground:
    """Height field that carries the pile; grows as garments land on it."""

    def __init__(self, lx, ly, fn, step=.03, margin=.12):
        self.nx, self.ny = int((lx + 2 * margin) / step) + 1, int((ly + 2 * margin) / step) + 1
        self.x0, self.y0, self.step = -(self.nx - 1) * step / 2, -(self.ny - 1) * step / 2, step
        self.h = np.array([[fn(self.x0 + i * step, self.y0 + j * step) for j in range(self.ny)] for i in range(self.nx)])
        self.ob = None

    def at(self, x, y):
        i = min(self.nx - 1, max(0, round((x - self.x0) / self.step)))
        j = min(self.ny - 1, max(0, round((y - self.y0) / self.step)))
        return self.h[i, j]

    def collider(self):
        if self.ob:
            bpy.data.objects.remove(self.ob)
        v = [(self.x0 + i * self.step, self.y0 + j * self.step, self.h[i, j]) for i in range(self.nx) for j in range(self.ny)]
        n = self.ny
        f = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(self.nx - 1) for j in range(n - 1)]
        me = bpy.data.meshes.new("ground")
        me.from_pydata(v, [], f)
        self.ob = bpy.data.objects.new("ground", me)
        bpy.context.scene.collection.objects.link(self.ob)
        self.ob.modifiers.new("c", "COLLISION")
        s = self.ob.collision
        s.thickness_outer, s.thickness_inner, s.cloth_friction, s.damping = .006, .1, 40, .8

    def raise_by(self, co, faces):
        tree = BVHTree.FromPolygons([tuple(c) for c in co], faces)
        new = self.h.copy()
        for i in range(self.nx):
            for j in range(self.ny):
                hit = tree.ray_cast((self.x0 + i * self.step, self.y0 + j * self.step, 3), (0, 0, -1))
                if hit[0] is not None:
                    new[i, j] = max(new[i, j], hit[0].z)
        self.h = new


def crumple(rng, flat, squeeze=(.62, .85), fold=.4, bunch=False):
    """Flat pattern -> thrown-down start pose: accordion folds, sometimes folded over or bunched upright."""
    c = flat.co.copy()
    x, y, z = c[:, 0], c[:, 2] - (c[:, 2].max() + c[:, 2].min()) / 2, -c[:, 1]
    if rng.random() < .35:                             # back side up
        x, z = -x, -z
    for k in range(2):
        a, q = rng.uniform(0, math.pi), rng.uniform(*squeeze)
        lam, ph = rng.uniform(.11, .24), rng.uniform(0, 6)
        s = x * math.cos(a) + y * math.sin(a)
        warp = .03 * np.sin((-x * math.sin(a) + y * math.cos(a)) * rng.uniform(8, 16) + ph)
        x, y = x - s * (1 - q) * math.cos(a), y - s * (1 - q) * math.sin(a)
        z = z + lam / (2 * math.pi) * math.sqrt(2 * (1 - q * q)) * np.sin(2 * math.pi * (s + warp) / lam + ph)
    if rng.random() < fold:
        a, d = rng.uniform(0, 2 * math.pi), rng.uniform(.02, .12)
        s = x * math.cos(a) + y * math.sin(a) - d
        over = s > 0
        x, y = np.where(over, x - 2 * s * math.cos(a), x), np.where(over, y - 2 * s * math.sin(a), y)
        z = np.where(over, .10 - z + .05 * np.minimum(1, s / .1), z)
    if bunch:
        t = rng.uniform(.5, 1.0)
        y, z = y * math.cos(t) - z * math.sin(t), y * math.sin(t) + z * math.cos(t)
        x, y = x * .75, y * .9
    r = rng.uniform(0, 2 * math.pi)
    x, y = x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r)
    return np.stack([x, y, z], 1)


class Pile:
    """Garments landed so far, as one mesh in the making."""

    def __init__(self):
        self.co, self.f, self.mat, self.col, self.uv, self.det, self.smooth = [], [], [], [], [], [], []

    def add(self, flat, co, sty):
        cell, pr, tint = sty
        o = len(self.co)
        self.co += [tuple(c) for c in co]
        for f, b in zip(flat.f, flat.back):
            self.f.append(tuple(i + o for i in f))
            self.mat.append(pr)
            self.col.append(tint)
            self.smooth.append(True)
            for i in f:
                px, pz = flat.v[i]
                self.uv.append((px * flat.scale + (3.1 if b else 0), pz * flat.scale))
                self.det.append(cell_uv(cell, b, px, pz))

    def geo(self, g, mat=None):
        """Append a set_street.Geo (props); its kinds become slot names."""
        o = len(self.co)
        self.co += g.v
        for f, c, k, s in zip(g.f, g.c, g.k, g.s):
            self.f.append(tuple(i + o for i in f))
            self.mat.append(mat or k)
            self.col.append(c)
            self.smooth.append(s)
            n = Vector((0, 0, 0))
            q = [Vector(g.v[i]) for i in f]
            for a, b in zip(q, q[1:] + q[:1]):
                n += a.cross(b)
            ax = max(range(3), key=lambda i: abs(n[i]))
            for p in q:
                self.uv.append((p[(ax + 1) % 3], p[(ax + 2) % 3]))
                self.det.append((.001, .001))

    def cull(self, dirs=26, keep=()):
        """Drop cloth faces that no upward or sideways ray can escape from."""
        tree = BVHTree.FromPolygons(self.co, self.f)
        D = []
        for k in range(dirs):
            z = .04 + .96 * (k + .5) / dirs
            a = k * 2.39996
            D.append(Vector((math.cos(a) * math.sqrt(1 - z * z), math.sin(a) * math.sqrt(1 - z * z), z)))
        seen = []
        for f, m in zip(self.f, self.mat):
            q = [Vector(self.co[i]) for i in f]
            c = sum(q, Vector()) / len(q)
            n = (q[1] - q[0]).cross(q[2] - q[0]).normalized()
            ok = m not in PRINTS
            for p in (c, *(c.lerp(v, .8) for v in q)):
                if ok:
                    break
                for d in D:
                    s = 1 if n.dot(d) > 0 else -1
                    if tree.ray_cast(p + n * s * .0015 + d * .001, d, 3)[0] is None:
                        ok = True
                        break
            seen.append(ok)
        loops = np.cumsum([0] + [len(f) for f in self.f])
        keep_l = [k for i, s in enumerate(seen) if s for k in range(loops[i], loops[i + 1])]
        for n in ("f", "mat", "col", "smooth"):
            setattr(self, n, [v for v, s in zip(getattr(self, n), seen) if s])
        self.uv, self.det = [self.uv[k] for k in keep_l], [self.det[k] for k in keep_l]

    def mesh(self, name):
        used = sorted({i for f in self.f for i in f})
        mp = {i: k for k, i in enumerate(used)}
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(self.co[i]) for i in used], [], [tuple(mp[i] for i in f) for f in self.f])
        slots = sorted(set(self.mat))
        for s in slots:
            me.materials.append(bpy.data.materials.get("SLOT_" + s) or bpy.data.materials.new("SLOT_" + s))
        me.polygons.foreach_set("material_index", [slots.index(m) for m in self.mat])
        me.polygons.foreach_set("use_smooth", self.smooth)
        att = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        att.data.foreach_set("color", [v for f, c in zip(self.f, self.col) for _ in f for v in (*c, 1.0)])
        for n, d in (("UVMap", self.uv), ("Detail", self.det)):
            me.uv_layers.new(name=n).data.foreach_set("uv", [v for p in d for v in p])
        me.use_fake_user = True
        me.update()
        return me


def lighter(me, name, ratio):
    """Decimated copy for stock far from the camera."""
    ob = bpy.data.objects.new("lod", me)
    bpy.context.scene.collection.objects.link(ob)
    d = ob.modifiers.new("d", "DECIMATE")
    d.ratio = ratio
    lo = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True,
                                         depsgraph=bpy.context.evaluated_depsgraph_get())
    lo.name, lo.use_fake_user = name, True
    bpy.data.objects.remove(ob)
    return lo


LIMIT = (-.455, .455)                                  # local x a floor unit may use (kerb side, path side)


def bake_heap(name, seed, ly, kinds, n, res, h=.24, lx=.84, limit=LIMIT, core=None, small=1.0, y_off=0.0, big_first=True):
    """Drop `n` garments one after another on a low mound. kinds: [(kind, weight)]. Returns (Pile, Ground)."""
    rng = random.Random(f"heap-{name}-{seed}")
    off = Vector((rng.uniform(0, 50), rng.uniform(0, 50), 0))

    def mound(x, y):
        d = max(0.0, 1 - (2 * x / (lx * .86)) ** 2 - (2 * y / (ly * .9)) ** 2)
        return h * d ** .6 * (1 + .5 * noise.noise(Vector((x * 4, y * 4, 0)) + off)) + .008
    gr = Ground(1.0, ly + .1, core or mound)
    pile = Pile()
    bag = [k for k, w in kinds for _ in range(w)]
    for i in range(n):
        kind = rng.choice(bag)
        sty = style(rng, kind)
        fl = Flat(CELLS[sty[0]][0], res, i % 3, small * rng.uniform(.9, 1.06))
        late = i > n * .55
        co = crumple(rng, fl, (.6, .85) if not late else (.7, .92), .45, rng.random() < .2)
        # low-discrepancy spread along the heap, so no part of the core stays bare
        ty = ((i * .618034 + .2) % 1 - .5) * (ly - .42)
        tx = ((i * .754877 + .5) % 1 - .5) * (lx - .22)
        ext = lambda c: (c[:, 0].min(), c[:, 0].max(), c[:, 1].min(), c[:, 1].max())
        for attempt in range(3):
            a, b, c, d = ext(co)
            sx = min(max(tx - (a + b) / 2, limit[0] + .03 - a), limit[1] - .03 - b) if b - a < limit[1] - limit[0] - .06 else -(a + b) / 2 + (limit[0] + limit[1]) / 2
            sy = min(max(ty - (c + d) / 2, -ly / 2 - c), ly / 2 - d) if d - c < ly else -(c + d) / 2
            if b - a > limit[1] - limit[0] - .06:
                co[:, 0] *= (limit[1] - limit[0] - .07) / (b - a)
                continue
            break
        co[:, 0] += sx
        co[:, 1] += sy
        lift = max(gr.at(x, y) - z for x, y, z in co) + .012
        co[:, 2] += lift
        gr.collider()
        thick = sty[1] in ("denim", "knit")
        out = simulate(fl, co, 36, stiff=.9 if thick else .25, mass=.5 if thick else .3)
        if not np.isfinite(out).all() or out[:, 2].max() > 1.5:
            print("  skipped", i, kind)
            continue
        under = np.array([gr.at(x, y) for x, y, _ in out])
        d = np.maximum(0, out[:, 2] - under)               # weight of the pile: loose tents sink, folds stay
        out[:, 2] = np.minimum(out[:, 2], under + .105 * (1 - np.exp(-d / .085)) + .004)
        out = relax(fl, out, 3)                           # takes the spikes off, leaves the folds
        out[:, 2] = np.maximum(out[:, 2], np.minimum(under + .004, out[:, 2] + .02))
        over = max(0, out[:, 0].max() - limit[1]), max(0, limit[0] - out[:, 0].min())
        out[:, 0] = np.clip(out[:, 0] - over[0] * .5 + over[1] * .5, *limit)
        out[:, 1] = np.clip(out[:, 1], -ly / 2 - .02, ly / 2 + .02)
        out[:, 2] = np.maximum(out[:, 2], .007)
        out[:, 1] += y_off
        pile.add(fl, out, sty)
        out[:, 1] -= y_off
        gr.raise_by(out, fl.f)
    bpy.data.objects.remove(gr.ob)
    gr.ob = None
    return pile, gr


class Sheet:
    """Single layer rectangle for tarpaulins and clear plastic; same interface as Flat."""

    def __init__(self, a, b, res):
        n, m = round(a / res), round(b / res)
        self.v = [(a * (i / n - .5), b * (j / m - .5)) for i in range(n + 1) for j in range(m + 1)]
        w = m + 1
        self.f = [(i * w + j, (i + 1) * w + j, (i + 1) * w + j + 1, i * w + j + 1) for i in range(n) for j in range(m)]
        self.back = [False] * len(self.f)
        self.co = np.array([(x, y, 0) for x, y in self.v])
        self.collar_from, self.scale, self.pattern = len(self.co), 1.0, "sheet"

    object = Flat.object


def add_plain(pile, sheet, co, slot, col):
    o = len(pile.co)
    pile.co += [tuple(c) for c in co]
    for f in sheet.f:
        pile.f.append(tuple(i + o for i in f))
        pile.mat.append(slot)
        pile.col.append(lin(col))
        pile.smooth.append(True)
        for i in f:
            pile.uv.append(sheet.v[i])
            pile.det.append((.001, .001))


def hanger_geo(clips=False):
    import set_street as S
    g = S.Geo()
    c = "#c9c9c6"
    g.tube([(-.012, 0, -.018), (-.014, 0, -.004), (0, 0, .008), (.016, 0, -.006), (.004, 0, -.03), (0, 0, -.075)], .0028, c, "metal", 4)
    if clips:
        g.tube([(-.17, 0, -.085), (.17, 0, -.085)], .003, c, "metal", 4)
        g.tube([(-.02, 0, -.085), (0, 0, -.06), (.02, 0, -.085)], .003, c, "metal", 4)
        for x in (-.13, .13):
            g.box(x - .013, x + .013, -.012, .012, -.115, -.08, "#2c5a8c", "plastic")
    else:
        g.tube([(0, 0, -.072), (-.20, 0, -.135), (.20, 0, -.135), (0, 0, -.072)], .0032, c, "metal", 4)
    return g


HUNG = {  # name: (sim key, atlas cell, scale)
    "tee0": ("tee0", "tee", 1), "tee1": ("tee1", "tee", 1), "sun": ("tee0", "tee_sun", 1), "t88": ("tee1", "tee_88", 1),
    "jersey_a": ("tee1", "jersey_a", 1), "jersey_b": ("tee0", "jersey_b", 1), "jumper0": ("jumper0", "jumper", 1),
    "shirt0": ("shirt0", "shirt", 1), "shirt1": ("shirt1", "shirt", 1), "hoodie0": ("hoodie0", "hoodie", 1),
    "hoodie1": ("hoodie1", "hoodie", 1), "jacket0": ("jacket0", "denim_jkt", 1), "jacket1": ("jacket1", "denim_jkt", 1),
    "dress0": ("dress0", "dress", 1), "dress1": ("dress1", "dress", 1), "vest0": ("vest0", "vest", 1),
    "jeans0": ("trousers0", "jeans", 1), "jeans1": ("trousers1", "jeans", 1), "chinos0": ("trousers0", "chinos", 1),
    "skirt0": ("skirt0", "skirt", 1), "kid_tee": ("tee1", "tee_sun", .62), "kid_dress": ("dress1", "dress", .52),
}


def bake_hung(res=.045):
    """Hang each pattern on a hanger, let it settle, store it with the hook at the origin."""
    import set_street as S
    sims = {}
    for key in sorted({v[0] for v in HUNG.values()}):
        pat, seed = key[:-1], int(key[-1])
        rng = random.Random("hung" + key)
        fl = Flat(pat, res, seed)
        waist = PATTERNS[pat][3] == "waist"
        c = fl.co.copy()
        x, y, z = c.T
        top = -.115 if waist else -.085
        t = np.clip(-z / .5, 0, 1)
        lam, ph, q = rng.uniform(.15, .22), rng.uniform(0, 6), rng.uniform(.72, .82)
        # slack towards the hem becomes long vertical folds
        k = 1 - (1 - q) * (1 if waist else t)
        y = y + lam / (2 * math.pi) * np.sqrt(2 * (1 - k * k)) * np.sin(2 * math.pi * (x + .05 * z) / lam + ph)
        x = x * k
        if pat in ("tee", "jumper", "shirt", "hoodie", "jacket"):   # arms fall beside the body
            w = np.clip((np.abs(fl.co[:, 0]) - .225) / .08, 0, 1) * (fl.co[:, 2] < .01)
            a = w * (.62 if pat == "tee" else .36) * np.sign(x)
            px, pz = .235 * np.sign(x), -.045
            x, z = px + (x - px) * np.cos(a) + (z - pz) * np.sin(a), pz - (x - px) * np.sin(a) + (z - pz) * np.cos(a)
            y = y * (1 - .5 * w)
        start = np.stack([x, y, z], 1)
        pins = {}
        for i, (px, pz) in enumerate(fl.v):
            if waist and pz > -.012 and abs(abs(px) - .15) < .045:
                pins[i] = 1.0
            elif not waist and i < fl.collar_from and fl.side[i] == 0 and -.05 < pz < .004 and .06 < abs(px) < .245:
                pins[i] = 1.0
        out = simulate(fl, start, 60, pins=pins, stiff=.9 if pat in ("jacket", "trousers") else .35, mass=.35)
        out = relax(fl, out, 4)
        out[:, 2] += top
        sims[key] = (fl, out)
        print("BAKE hung", key, len(fl.f), "pins", len(pins), out.min(0).round(2), out.max(0).round(2), flush=True)
    for name, (key, cell, sc) in HUNG.items():
        fl, out = sims[key]
        p = Pile()
        co = out * sc
        co[:, 2] -= .085 * (1 - sc)
        p.add(fl, co, (cell, "plain", (1, 1, 1)))
        p.geo(hanger_geo(fl.pattern in ("trousers", "skirt", "shorts")))
        lighter(p.mesh("MT_hung_" + name), "MT_hung_" + name + "_lo", .32)


def folded(pile, rng, m, kind, top):
    """One folded garment about 0.27 x 0.25: a sheet folded back on itself, edges visible."""
    sty = style(rng, kind)
    W, D, t = rng.uniform(.24, .28), rng.uniform(.21, .26), rng.uniform(.0085, .013) * (1.35 if kind in ("jumper", "hoodie", "jeans") else 1)
    prof = []
    layers = 4
    for k in range(layers):                             # back and forth, rounded at the turns
        a, b = (-D / 2, D / 2) if k % 2 == 0 else (D / 2, -D / 2)
        j = rng.uniform(-.008, .008)
        prof += [(a + (.004 if a < 0 else -.004), k * t), ((a + b) / 2, k * t), (b - (.004 if b > 0 else -.004), k * t)]
        if k < layers - 1:
            prof.append((b + j + (.006 if b > 0 else -.006), (k + .5) * t))
    nx = 6
    ph, o = rng.uniform(0, 6), len(pile.co)
    s = 0
    arc = [0]
    for a, b in zip(prof, prof[1:]):
        s += math.dist(a, b)
        arc.append(s)
    for i in range(nx + 1):
        u = i / nx - .5
        for (y, z) in prof:
            e = (abs(2 * u)) ** 4 * .35 + (abs(2 * y / D)) ** 6 * .2
            pile.co.append(tuple(m @ Vector((u * W * (1 + .03 * math.sin(y * 20 + ph)), y + .006 * math.sin(u * 9 + ph),
                                             z * (1 - e * .6) + .003 * math.sin(u * 14 + y * 18 + ph)))))
    n = len(prof)
    cell, pr, tint = sty
    pat = CELLS[cell][0]
    zoff = -.02 if kind != "jeans" else -.03
    for i in range(nx):
        for j in range(n - 1):
            pile.f.append((o + i * n + j, o + (i + 1) * n + j, o + (i + 1) * n + j + 1, o + i * n + j + 1))
            pile.mat.append(pr)
            pile.col.append(tint)
            pile.smooth.append(True)
            on_top = j >= n - 3 and top
            for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                u = a / nx - .5
                pile.uv.append((u * W, arc[b]))
                pile.det.append(cell_uv(cell, kind == "jeans", u * W * 1.15, zoff - (prof[b][0] + D / 2) * 1.1) if on_top else cell_uv(cell, True, u * .1, -.33))
    return layers * t


def stack(pile, rng, x, y, z, kinds, n, turn=0.0):
    """Uneven stack; the neck or pocket side of the top one faces -Y turned by `turn`."""
    for k in range(n):
        m = (Matrix.Translation((x + rng.uniform(-.014, .014), y + rng.uniform(-.014, .014), z))
             @ Matrix.Rotation(turn + math.pi + rng.uniform(-.13, .13), 4, "Z") @ Matrix.Rotation(rng.uniform(-.03, .03), 4, "X"))
        z += folded(pile, rng, m, rng.choice(kinds), k == n - 1) * .93
    return z


def bale_body(g, rng, m, a, b, h, tint, opened, straps="#d8b03a"):
    """Woven plastic sacking pressed into a block, strapped."""
    seed = rng.uniform(0, 50)
    nu, nv = 28, 9
    rings = []
    top = 1.0 if not opened else .93
    for k in range(nv + 1):
        t = -math.pi / 2 + math.pi * k / nv if not opened else -math.pi / 2 + (math.pi / 2 + .45) * k / nv
        r_, zz = abs(math.cos(t)) ** .32, math.copysign(abs(math.sin(t)) ** .45, math.sin(t))
        ring = []
        for j in range(nu):
            w = 2 * math.pi * j / nu
            c, s = math.cos(w), math.sin(w)
            px, py = math.copysign(abs(c) ** .45, c) * a / 2 * r_, math.copysign(abs(s) ** .45, s) * b / 2 * r_
            n = noise.noise(Vector((px * 7 + seed, py * 7, zz * 2)))
            q = 1 + .10 * n
            ring.append((px * q, py * q, h / 2 + zz * h / 2 * top))
        rings.append(ring)
    if opened:                                          # torn sacking folded outwards
        for up, out in ((.05, 1.03), (.03, 1.12), (-.05, 1.10)):
            ring = []
            for j, (px, py, pz) in enumerate(rings[nv]):
                f = 1 + .05 * math.sin(j * 2.3 + seed) + .06 * noise.noise(Vector((j * .9, up * 9, seed)))
                ring.append((px * out * f, py * out * f, pz + up * (1 + .8 * math.sin(j * 1.7 + seed))))
            rings.append(ring)
    g.loops(rings, tint, "sack", not opened, True, m)
    if straps:
        for ax in ((0, .22), (0, -.24), (1, 0)):
            pts = []
            for k in range(20):
                w = 2 * math.pi * k / 20
                c, s = math.cos(w), math.sin(w)
                e = lambda v: math.copysign(abs(v) ** .34, v)
                if opened and s > .75:
                    continue
                if ax[0] == 0:
                    pts.append((e(c) * a * .51, ax[1] * b, h / 2 + e(s) * h * .508))
                else:
                    pts.append((ax[1] * a, e(c) * b * .51, h / 2 + e(s) * h * .508))
            if not opened:
                pts.append(pts[0])
            g.tube(pts, .0065, straps, "plastic", 4, m)


def ground_sheet(g, rng, ly, col, lx=.82, card=True):
    """Tarpaulin with wrinkles and knotted corners, flattened cartons showing under it."""
    import set_street as S
    if card:
        for k in range(3):
            y, a, b = (k - 1) * ly * .31 + rng.uniform(-.05, .05), rng.uniform(.40, .44), rng.uniform(.24, .33)
            m = Matrix.Translation((rng.uniform(-.012, .012), y, .003 + k * .001)) @ Matrix.Rotation(rng.uniform(-.06, .06), 4, "Z")
            g.box(-a, a, -b, b, 0, .003, S.lin("#8c6a42", rng.uniform(.7, 1.05)), "card", m)
    off = Vector((rng.uniform(0, 30), rng.uniform(0, 30), 0))

    def fn(u, v):
        x, y = (u - .5) * lx, (v - .5) * ly
        ed = min(u, 1 - u, v, 1 - v)
        cx = 1 - .10 * max(0, 1 - 4 * min(v, 1 - v)) * 1    # corners are drawn in by the knots
        w = abs(noise.noise(Vector((x * 6, y * 6, 0)) + off)) ** 1.4 * .03 + abs(noise.noise(Vector((x * 15, y * 5, 4)) + off)) * .012
        curl = .02 * max(0, 1 - ed / .05) * (.5 + .5 * noise.noise(Vector((x * 5, y * 5, 8)) + off))
        return (x * cx * (1 + .02 * math.sin(y * 17)), y * (1 + .008 * math.sin(x * 19)), .009 + w + curl)
    g.grid(16, int(ly * 18), fn, col, "plastic")
    for sx in (-1, 1):
        for sy in (-1, 1):
            m = Matrix.Translation((sx * lx * .445, sy * ly * .492, .03)) @ Matrix.Rotation(rng.uniform(0, 3), 4, "Z")
            g.blob((.026, .02, .02), S.lin(col, .8), "plastic", 1, 7, 5, m, .5, rng.random() * 9)
            for k in range(3):                          # ears of the knot
                a = rng.uniform(0, 6.3)
                e = Vector((math.cos(a) * .04 * (1 if math.cos(a) * sx < 0 else .4), math.sin(a) * .05, .03))
                g.tube([(0, 0, 0), e * .6, e], [.007, .013, .004], S.lin(col, .9), "plastic", 5, m)


def carrier_bag(g, rng, m, col):
    """Limp plastic carrier with two handles."""
    ph = rng.uniform(0, 6)
    rings = []
    for z, r_ in ((0, .08), (.03, .13), (.10, .14), (.19, .10), (.23, .07)):
        rings.append([(r_ * math.cos(w) * (1.15 + .18 * math.sin(3 * w + ph + z * 9)), r_ * .75 * math.sin(w) * (1 + .22 * math.sin(4 * w + ph)), z)
                      for w in (2 * math.pi * j / 16 for j in range(16))])
    g.loops(rings, col, "plastic", True, True, m)
    for s in (-1, 1):
        g.tube([(s * .05, -.03, .22), (s * .075, -.01, .31), (s * .07, .02, .33), (s * .05, .03, .22)], [.02, .012, .011, .02], col, "plastic", 5, m)


SINGLE = {  # name: (length, kinds, garments, mesh size, height, scale, sheet colour)
    "fp": (2.02, [("tee", 4), ("shirt", 3), ("hoodie", 2), ("jersey", 2), ("dress", 1), ("jeans", 1), ("vest", 1)], 42, .036, .13, 1.0, "#2a5c9c"),
    "jeans": (1.44, [("jeans", 7), ("jacket", 2), ("shorts", 2), ("chinos", 1)], 30, .040, .13, 1.0, "#7d7a70"),
    "kids": (1.46, [("tee", 4), ("dress", 3), ("jumper", 2), ("shorts", 2), ("jersey", 1), ("hoodie", 2)], 72, .058, .13, .62, "#b8862c"),
    "knit": (2.02, [("jumper", 4), ("hoodie", 3), ("dress", 2), ("skirt", 1), ("shirt", 1)], 36, .040, .13, 1.0, "#3f6f58"),
}


def bake_unit(name):
    """Whole floor unit: sheet, heap, bale or plastic, small props. Stored near and far version."""
    import set_street as S
    ly, kinds, n, res, h, small, col = SINGLE[name]
    rng = random.Random("unit" + name)
    yo = -.29 if name == "jeans" else 0.0
    pile, gr = bake_heap(name, 1, ly, kinds, n, res, h, small=small, y_off=yo)
    print("BAKE heap", name, "faces", len(pile.f), "height", round(float(gr.h.max()), 2), flush=True)
    if name == "jeans":                                # half-emptied bale at the far end
        def core(x, y):
            d = max(abs(x) / .25, abs(y) / .23)
            return .40 * min(1, max(0, (1.12 - d) / .14)) + .006
        top, _ = bake_heap("bale", 2, .66, [("jeans", 3), ("jacket", 1), ("shorts", 2)], 8, .045, lx=.7, core=core, y_off=.72, small=.85, limit=(-.40, .40))
        for i, f in enumerate(top.f):
            pile.f.append(tuple(k + len(pile.co) for k in f))
        pile.co += top.co
        for a in ("mat", "col", "smooth", "uv", "det"):
            getattr(pile, a).extend(getattr(top, a))
    g = S.Geo()
    ground_sheet(g, rng, 2.03 if ly > 1.5 or name == "jeans" else 1.5, S.lin(col))
    if name == "jeans":
        bale_body(g, rng, Matrix.Translation((0, .72, .012)), .54, .50, .40, "#dfe3e6", True)
    if name in ("kids", "fp"):
        carrier_bag(g, rng, Matrix.Translation((-.25, (ly / 2 - .12) * (1 if name == "kids" else -1), .02)) @ Matrix.Rotation(.6, 4, "X"),
                    "#c9ccd0" if name == "fp" else "#c22d5a")
    pile.geo(g)
    for k in range(1):       # stray hangers lying on top
        x, y = rng.uniform(-.2, .3), rng.uniform(-ly * .38, ly * .38)
        q = S.Geo()
        m = Matrix.Translation((x, y + yo, gr.at(x, y) + .004)) @ Matrix.Rotation(rng.uniform(0, 6), 4, "Z") @ Matrix.Rotation(math.pi / 2 + .1, 4, "X") @ Matrix.Translation((0, 0, .1))
        src = hanger_geo()
        q.add(src.v, src.f, src.c, "metal", True, m)
        pile.geo(q)
    before = len(pile.f)
    pile.cull()
    print("BAKE cull", name, before, "->", len(pile.f), flush=True)
    if name == "knit":                                 # clear plastic pulled over one end
        sh = Sheet(.84, .95, .042)
        c = sh.co.copy()
        c[:, 1] += .52
        c[:, 2] = gr.h.max() + .05 + .03 * np.sin(c[:, 0] * 21) * np.cos(c[:, 1] * 17)
        gr.collider()
        out = simulate(sh, c, 50, stiff=.6, mass=.12, selfcol=False)
        out[:, 0] = np.clip(out[:, 0], LIMIT[0], LIMIT[1])
        out[:, 1] = np.minimum(out[:, 1], 1.03)
        out[:, 2] = np.maximum(out[:, 2], .012)
        add_plain(pile, sh, out, "clear", "#ffffff")
    lighter(pile.mesh("MT_heap_" + name), f"MT_heap_{name}_lo", .16)


def bake_table():
    """Loose clothes for a table end, and the folded stacks beside them (two versions)."""
    import set_street as S
    for v in range(2):
        rng = random.Random(f"table{v}")
        pile, _ = bake_heap(f"table{v}", v, .52, [("tee", 3), ("shirt", 3), ("jersey", 1)] if v else [("jumper", 2), ("hoodie", 1), ("shirt", 2)], 11, .045,
                            .05, lx=.6, limit=(-.32, .32), y_off=.30, small=.9)
        pile.cull()
        kinds = (["shirt", "tee", "tee"], ["jeans", "jeans", "chinos"], ["jumper", "hoodie"], ["shirt"], ["tee", "jersey"], ["jumper", "tee"])
        for i in range(2):
            for j in range(2):
                stack(pile, rng, -.165 + i * .32, -.45 + j * .29, 0, kinds[(i * 2 + j + v * 3) % 6], rng.randrange(4, 9), rng.choice((0, 0, math.pi)))
        lighter(pile.mesh(f"MT_table_{v}"), f"MT_table_{v}_lo", .25)


def bake_bales():
    import set_street as S
    for v, (tint, strap) in enumerate((("#e9edf0", "#d8b03a"), ("#8fb0d8", "#1c1d22"), ("#e6d9b0", "#b3262c"))):
        rng = random.Random(f"bale{v}")
        g, p = S.Geo(), Pile()
        bale_body(g, rng, Matrix(), .56, .44, .38, tint, False, strap)
        p.geo(g)
        p.mesh(f"MT_bale_{v}")


def bake(names=()):
    """Rebuild the cache file (or only the named parts of it)."""
    import time
    jobs = {"hung": bake_hung, "table": bake_table, "bales": bake_bales, **{k: (lambda k=k: bake_unit(k)) for k in SINGLE}}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.gravity = (0, 0, -9.81)
    todo = [j for j in jobs if not names or j in names]
    if not names and os.path.exists(CACHE):
        os.remove(CACHE)
    if os.path.exists(CACHE):
        with bpy.data.libraries.load(CACHE) as (src, dst):
            dst.meshes = [m for m in src.meshes if m.startswith("MT_")]
        own = {"hung": "MT_hung_", "table": "MT_table_", "bales": "MT_bale_"}
        for m in list(bpy.data.meshes):
            m.use_fake_user = True
            if any(m.name.startswith(own.get(j, f"MT_heap_{j}")) for j in todo):
                bpy.data.meshes.remove(m)
    for j in todo:
        t = time.time()
        jobs[j]()
        keep = {m for m in bpy.data.meshes if m.name.startswith("MT_")}
        tmp = CACHE[:-6] + "_part.blend"                 # saved after every job; an interrupted bake loses little
        bpy.data.libraries.write(tmp, keep, fake_user=True, compress=True)
        os.replace(tmp, CACHE)
        print(f"BAKE {j} {time.time() - t:.0f} s", flush=True)
    print("BAKE saved", len(keep), "meshes,", sum(len(m.polygons) for m in keep), "faces,", os.path.getsize(CACHE) // 1024, "KB")


# ------------------------------------------------------------------ runtime: what set_street.py calls

NEAR = (10.8, -17.0)                                  # y range where the camera passes: full-detail meshes
HANG_AS = {  # set_street item -> hung meshes
    "tee": ["tee0", "sun", "tee1", "t88", "jersey_a", "jersey_b", "vest0"],
    "shirt": ["shirt0", "shirt1", "jumper0", "shirt0", "hoodie1"],
    "jacket": ["jacket0", "hoodie0", "jacket1", "hoodie1"],
    "dress": ["dress0", "dress1", "skirt0"], "trousers": ["jeans0", "chinos0", "jeans1"], "kids": ["kid_tee", "kid_dress"]}
KIND_OF = {"tee0": "tee", "tee1": "tee", "sun": "tee", "t88": "tee", "jersey_a": "jersey", "jersey_b": "jersey", "jumper0": "jumper",
           "shirt0": "shirt", "shirt1": "shirt", "hoodie0": "hoodie", "hoodie1": "hoodie", "jacket0": "jacket", "jacket1": "jacket",
           "dress0": "dress", "dress1": "dress", "vest0": "vest", "jeans0": "jeans", "jeans1": "jeans", "chinos0": "chinos",
           "skirt0": "skirt", "kid_tee": "tee", "kid_dress": "dress"}


def load():
    """Append the baked meshes and give them real materials. False if the cache is missing."""
    if not os.path.exists(CACHE):
        return False
    if any(m.get("mtumba") for m in bpy.data.meshes):
        return True
    with bpy.data.libraries.load(CACHE, link=False) as (src, dst):
        need = {"MT_hung_" + n for n in HUNG} | {"MT_heap_" + n for n in SINGLE} | {"MT_table_0", "MT_table_1", "MT_bale_0"}
        if not need <= set(src.meshes):                 # half-finished bake
            return False
        dst.meshes = [m for m in src.meshes if m.startswith("MT_")]
    for me in dst.meshes:
        me["mtumba"] = me.name.split(".")[0]
        for i, m in enumerate(me.materials):
            me.materials[i] = material_for(m.name.split(".")[0][5:])
    for m in [m for m in bpy.data.materials if m.name.startswith("SLOT_")]:
        bpy.data.materials.remove(m)
    return True


def mesh(name, y=0.0, x=0.0):
    """Baked mesh, near or far version by position along the street."""
    names = {m["mtumba"]: m for m in bpy.data.meshes if m.get("mtumba")}
    lo = name + "_lo"
    return names[lo if lo in names and not (NEAR[1] < y < NEAR[0] and x > -2) else name]


_box = {}


def extent(name):
    """(length below the hook, half width) of a hung garment."""
    if name not in _box:
        v = [q.co for q in mesh("MT_hung_" + name).vertices]
        _box[name] = (-min(c.z for c in v), max(abs(c.x) for c in v))
    return _box[name]


def hung(kit, part, rng, name, loc, rot, s, sty=None):
    """One garment on a hanger with its own colour and print."""
    me = mesh("MT_hung_" + name, loc[1], loc[0])
    _, pr, tint = sty or style(rng, KIND_OF[name])
    o = kit.put(part, me, loc, rot, (s, s, s), None, "mt_" + name)
    o.color = (*tint, 1)
    for i, m in enumerate(me.materials):
        if m.name.startswith("ST_cloth_"):
            o.material_slots[i].link = "OBJECT"
            o.material_slots[i].material = cloth_material(pr)
    return o


def rack(kit, part, x, y, seed):
    """Floor rail 1.93 m high with a tight row of garments and bales underneath."""
    import set_street as S
    rng = random.Random(f"rack{seed}")

    def frame():
        g = S.Geo()
        for q in (-.7, .7):
            g.tube([(-.15, q, 0), (-.15, q, 1.95)], .016, "#a8a8a8", "metal", 7)
            g.tube([(-.42, q, .02), (.12, q, .02)], .016, "#a8a8a8", "metal", 6)
        g.tube([(-.15, -.74, 1.93), (-.15, .74, 1.93)], .014, "#a8a8a8", "metal", 7)
        return g
    kit.put(part, kit.shared("mt_rack", frame), (x, y, 0), name="rack")
    near = NEAR[1] < y < NEAR[0]
    n = 17 if near else 11
    kinds = [["shirt0", "shirt1", "jacket0", "shirt0"], ["hoodie0", "jumper0", "hoodie1", "jacket1"], ["dress0", "dress1", "skirt0", "shirt1"],
             ["tee0", "jersey_a", "t88", "jersey_b", "sun"]][seed % 4]
    for i in range(n):
        name = rng.choice(kinds)
        L, half = extent(name)
        s = min(rng.uniform(.92, 1.0), .50 / half, 1.6 / L)
        hung(kit, part, rng, name, (x - .15, y - .66 + 1.32 * i / (n - 1) + rng.uniform(-.012, .012), 1.935),
             (rng.uniform(-.03, .03), 0, rng.choice((0, 0, math.pi)) + rng.uniform(-.24, .24)), s)
    for k in range(2):
        b = mesh(f"MT_bale_{(seed + k) % 3}")
        kit.put(part, b, (x - .13, y - .34 + k * .66, 0), (0, 0, math.pi / 2 + rng.uniform(-.1, .1)), (.95, .95, .8), name="bale")


def floor_heap(kit, part, kind, x, y, index):
    """Heap unit for the floor strip; near ones are chosen by position, the rest alternate."""
    near = NEAR[1] < y < NEAR[0] and x > -2
    if kind == "heap_m":
        name = "kids"
    elif near:
        name = min((("jeans", 5.05), ("fp", -5.19), ("knit", -13.28)), key=lambda q: abs(q[1] - y))[0]
    else:
        name = ("knit", "fp", "jeans")[index % 3]
    turn = 0 if near or index % 2 else math.pi
    kit.put(part, mesh("MT_heap_" + name, y, x), (x, y, 0), (0, 0, turn), name=f"floor_{kind}_{name}")
    return name


def card(kit, part, loc, turn, i, h=.5, width=.32):
    """Price in marker on torn cardboard, wedged on a stick. `loc` is the foot of the stick."""
    import set_street as S
    k = i % len(CARDS)

    def make():
        rng = random.Random(f"card{k}")
        W, H = width, width * .7
        pts, n = [], 9
        for (ax, ay), (bx, by) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            torn = rng.random() < .65                   # some edges torn, some cut
            for j in range(n):
                t = j / n
                r_ = rng.uniform(.93, 1.0) if torn else .985
                pts.append((W / 2 * (ax + (bx - ax) * t) * (r_ if ax == bx else 1), H / 2 * (ay + (by - ay) * t) * (r_ if ay == by else 1)))
        me_v, f = [], []
        bend = lambda x, z: .10 * x * x + .05 * x * z
        for d in (-.0025, .0025):
            me_v += [(x, bend(x, z) + d, z) for x, z in pts]
        N = len(pts)
        f = [tuple(range(N)), tuple(range(2 * N - 1, N - 1, -1))] + [(j, (j + 1) % N + 0, (j + 1) % N + N, j + N)[::-1] for j in range(N)]
        me = bpy.data.meshes.new(f"ST_mt_card{k}")
        me.from_pydata(me_v, [], f)
        me.materials.append(material_for("card_ink"))
        me.materials.append(S.kind_material("card"))
        att = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        uv = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            p.material_index = 0 if p.index < 2 else 1
            for li in p.loop_indices:
                x, _, z = me_v[me.loops[li].vertex_index]
                u, v = (x / W if p.index == 0 else -x / W) + .5, z / H + .5
                uv.data[li].uv = ((k % 4 + min(.995, max(.005, u))) / 4, (1 - k // 4 + min(.995, max(.005, v))) / 2)
                att.data[li].color = (1, 1, 1, 1) if p.index < 2 else (.32, .19, .09, 1)
        me.update()
        return me

    def stick():
        g = S.Geo()
        g.tube([(0, .008, 0), (.003, .007, .5), (0, .009, 1)], [.006, .0075, .006], "#8a6b48", "wood", 5)
        return g
    kit.put(part, kit.shared("mt_stick", stick), loc, (0, 0, turn), (1, 1, h))
    rng = random.Random(f"tilt{i}{loc[1]:.2f}")
    kit.put(part, kit.shared(f"mt_card{k}", make), (loc[0], loc[1], loc[2] + h), (rng.uniform(.02, .16), rng.uniform(-.14, .14), turn), name="price_card")


def wall(kit, part, a, b, busy, seed, x=2.10):
    """Two overlapping tiers of clothes flat against a shop front between y = a and y = b."""
    import set_street as S
    rng = random.Random(f"wall{seed}")
    for tier, (top, pool) in enumerate(((2.46, ["shirt0", "jersey_a", "tee0", "shirt1", "jersey_b", "sun", "hoodie1"]),
                                        (1.52, ["jacket0", "hoodie0", "tee1", "jumper0", "t88", "kid_dress", "jeans0"]))):
        g = S.Geo()
        g.tube([(x + .03, a - .1, top), (x + .03, b + .1, top)], .008, "#8a8a8a", "metal", 5)
        kit.put(part, g, name="wall_rail")
        y = a - .28
        while y > b + .25:
            if not busy(y) or tier == 0 and top - .8 > 1.8:
                name = rng.choice(pool)
                L, half = extent(name)
                s = min(rng.uniform(.9, 1.02), (top - .62) / L)
                hung(kit, part, rng, name, (x + rng.uniform(-.03, .03), y, top + .004), (0, rng.uniform(-.03, .03), -math.pi / 2 + rng.uniform(-.13, .13)), s)
            y -= rng.uniform(.19, .27)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if a[:1] == ["bake"]:
        bake(a[1:])
