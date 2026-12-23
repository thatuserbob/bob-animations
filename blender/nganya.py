"""Nairobi vehicles and the traffic jam for Act 1 (see ACT1_CONTRACT.md).

Every vehicle builder returns a root Empty at ground level, centred, front facing -Y.
Vehicle left (walkway side, door side) is +X. Bodies share mesh data.

Animatable values are custom properties on the BODY object (use body_of(root)):
  ["led"] ["head"] ["tail"] ["cabin"]   emission strengths, keyframable per vehicle
Material slot 0 of each four-wheeler body is always the livery. Its UVs are metric, 0.1 UV per metre,
see UV_ATLAS. The material name starts with "livery".

Paint comes from textures/livery_*.png, made by textures/make_portraits.py (Blender) and then
textures/make_liveries.py (plain Python). Saccos: super_metro, zuri, nicco, lopha.
"""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bob_lib import material

ROAD_Z = -0.15
NEAR_X, GAP_X, FAR_X = -3.3, -5.15, (-7.0, -9.7)
FPS = 30

# UV origin of each livery panel; u = u0 + 0.1 * metres (left to right as seen from outside,
# measured from the panel's left end), v = v0 + 0.1 * height.
UV_ATLAS = {"L": (0.02, 0.68), "R": (0.02, 0.35), "F": (0.02, 0.01), "B": (0.30, 0.01), "T": (0.58, 0.01),
            "V": (0.02, 0.63), "W": (0.30, 0.63)}  # V = visor, W = sun strip on the windscreen (heroes only)
VISOR_Z0, STRIP_Z0 = 2.34, 2.02

STYLES = [
    dict(key="red", name="SHUJAA", sacco="lopha", rim=(.35, .02, .03), base=(.42, .018, .022), accent=(.03, .03, .035),
         accent2=(.85, .80, .70), led=(1.0, .03, .02), slant=.16, flare=.06),
    dict(key="blue", name="VUMA", sacco="zuri", rim=None, base=(.02, .09, .42), accent=(.62, .66, .72),
         accent2=(.80, .84, .88), led=(.02, .22, 1.0), slant=0.0, flare=.075),
    dict(key="orange", name="MANZE", sacco="super_metro", rim=None, base=(.05, .045, .06), accent=(.80, .22, .02),
         accent2=(.85, .65, .10), led=(1.0, .24, .01), slant=-.14, flare=.05),
]
SACCOS = ["super_metro", "zuri", "nicco", "lopha"]
SACCO_COLORS = dict(super_metro=(.107, .120, .156), zuri=(.008, .138, .672), nicco=(.776, .012, .089), lopha=(.010, .013, .089))


# ---------------------------------------------------------------- materials
def _mat(name, color, rough=.5, coat=0.0, metal=0.0, emit=None, attr=None, gain=1.0, zfade=None):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, color, rough, coat=coat)
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Metallic"].default_value = metal
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = gain
        if attr:  # strength = object custom property * gain
            a = nt.nodes.new("ShaderNodeAttribute")
            a.attribute_type = "OBJECT"
            a.attribute_name = attr
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.inputs[1].default_value = gain
            nt.links.new(a.outputs["Fac"], mul.inputs[0])
            out = mul.outputs[0]
            if zfade:  # light sits at the ceiling: glow fades towards the window sill
                tc, sep, mr = (nt.nodes.new("ShaderNode" + k) for k in ("TexCoord", "SeparateXYZ", "MapRange"))
                mr.interpolation_type = "SMOOTHSTEP"
                for k, v in zip(("From Min", "From Max", "To Min", "To Max"), (*zfade, .12, 1.0)):
                    next(i for i in mr.inputs if i.name == k and i.type == "VALUE").default_value = v
                m2 = nt.nodes.new("ShaderNodeMath")
                m2.operation = "MULTIPLY"
                nt.links.new(next(o for o in tc.outputs if o.name == "Object"), sep.inputs[0])
                nt.links.new(sep.outputs[2], mr.inputs[0])
                nt.links.new(out, m2.inputs[0])
                nt.links.new(mr.outputs[0], m2.inputs[1])
                out = m2.outputs[0]
            nt.links.new(out, p.inputs["Emission Strength"])
    return m


def _livery(name, color):
    """Glossy, slightly worn, wet paint from textures/livery_<name>.png; flat colour if the file is missing."""
    m = bpy.data.materials.get("livery_" + name)
    if m:
        return m
    m = _mat("livery_" + name, color, .3, coat=.6)
    path = os.path.join(HERE, "textures", f"livery_{name}.png")
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Coat Roughness"].default_value = .08
    if not os.path.exists(path):
        print("nganya: missing", path)
        return m
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "livery"
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path, check_existing=True)
    nt.links.new(uv.outputs[0], t.inputs[0])
    nt.links.new(t.outputs[0], p.inputs["Base Color"])
    n = nt.nodes.new("ShaderNodeTexNoise")          # wet patches: gloss varies, colour does not
    n.inputs["Scale"].default_value = 28
    mr = nt.nodes.new("ShaderNodeMapRange")
    for k, v in zip(("From Min", "From Max", "To Min", "To Max"), (.35, .7, .16, .46)):
        next(i for i in mr.inputs if i.name == k and i.type == "VALUE").default_value = v
    nt.links.new(uv.outputs[0], n.inputs[0])
    nt.links.new(n.outputs[0], mr.inputs[0])
    nt.links.new(mr.outputs[0], p.inputs["Roughness"])
    return m


def _palette(key, livery, accent, accent2, led, cabin=(1.0, .62, .32), zfade=(1.4, 2.45)):
    return dict(
        livery=livery if isinstance(livery, bpy.types.Material) else _mat("livery_" + key, livery, .32, coat=.4),
        accent=_mat("NG_accent_" + key, accent, .35, coat=.3),
        accent2=_mat("NG_accent2_" + key, accent2, .4),
        glass=_mat("NG_glass_" + key, (.012, .014, .02), .07, emit=cabin, attr="cabin", gain=.11, zfade=zfade),
        inner=_mat("NG_inner_" + key, (.06, .055, .055), .7, emit=cabin, attr="cabin", gain=.10, zfade=(.6, 2.4)),
        cabin=_mat("NG_cabin_" + key, (.05, .05, .05), .6, emit=cabin, attr="cabin", gain=4.0),
        led=_mat("NG_led_" + key, (.02, .02, .02), .4, emit=led, attr="led"),
        head=_mat("NG_headlamp", (.6, .6, .55), .2, emit=(1.0, .86, .62), attr="head"),
        amber=_mat("NG_amberlamp", (.5, .2, .02), .3, emit=(1.0, .38, .03), attr="head", gain=.25),
        tail=_mat("NG_taillamp", (.3, .01, .01), .3, emit=(1.0, .02, .01), attr="tail"),
        **_common())


def _common():
    return dict(
        trim=_mat("NG_trim", (.018, .018, .02), .5),
        dark=_mat("NG_dark", (.006, .006, .007), .9),
        chrome=_mat("NG_chrome", (.55, .56, .58), .22, metal=1.0),
        plate=_mat("NG_plate", (.75, .73, .62), .5),
        plate_y=_mat("NG_plate_rear", (.80, .50, .03), .5),
        cyan=_mat("NG_cyan_tint", (.02, .42, .62), .08, emit=(.05, .65, 1.0), attr="cabin", gain=.10),
        tyre=_mat("NG_tyre", (.012, .012, .013), .8),
        rim=_mat("NG_rim", (.45, .45, .47), .35, metal=.7))


# ---------------------------------------------------------------- mesh builder
def _interp(tab, z):
    """tab: rows sorted by first value; linear interpolation of the other values."""
    if z <= tab[0][0]:
        return tab[0][1:]
    for a, b in zip(tab, tab[1:]):
        if z <= b[0]:
            k = (z - a[0]) / (b[0] - a[0])
            return tuple(p + (q - p) * k for p, q in zip(a[1:], b[1:]))
    return tab[-1][1:]


class MB:
    """Collects geometry into one mesh, with material slots by name."""

    def __init__(self, first="livery"):
        self.bm = bmesh.new()
        self.slots = [first]
        self.part = self.bm.faces.layers.int.new("part")
        self.bvh = None

    def mi(self, slot):
        if slot not in self.slots:
            self.slots.append(slot)
        return self.slots.index(slot)

    def face(self, verts, slot):
        try:
            f = self.bm.faces.new(verts)
        except ValueError:
            return None
        f.material_index = self.mi(slot)
        return f

    def grid(self, rows, slot, close_u=False, caps=False):
        """rows: list of equal length lists of points -> quads."""
        vs = [[self.bm.verts.new(p) for p in r] for r in rows]
        n = len(rows[0])
        for a, b in zip(vs, vs[1:]):
            for i in range(n if close_u else n - 1):
                j = (i + 1) % n
                self.face((a[i], a[j], b[j], b[i]), slot)
        if caps:
            self.face(vs[0][::-1], slot)
            self.face(vs[-1], slot)
        return vs

    def box(self, c, s, slot, rot=None, bevel=0.0, taper=1.0):
        c, h = Vector(c), Vector(s) / 2
        b = bmesh.new()
        bmesh.ops.create_cube(b, size=2.0)
        for v in b.verts:
            k = taper if v.co.z > 0 else 1.0
            v.co = Vector((v.co.x * h.x * k, v.co.y * h.y * k, v.co.z * h.z))
        if bevel:
            bmesh.ops.bevel(b, geom=list(b.edges), offset=bevel, segments=2, affect="EDGES", profile=.6)
        self._merge(b, slot, c, rot)

    def _merge(self, b, slot, c, rot=None):
        m = Matrix.Translation(c) @ (rot.to_4x4() if rot else Matrix.Identity(4))
        vm = {v: self.bm.verts.new(m @ v.co) for v in b.verts}
        for f in b.faces:
            self.face([vm[v] for v in f.verts], slot)
        b.free()

    def ell(self, c, r, slot, rot=None, seg=14, rings=9):
        b = bmesh.new()
        bmesh.ops.create_uvsphere(b, u_segments=seg, v_segments=rings, radius=1.0)
        for v in b.verts:
            v.co = Vector((v.co.x * r[0], v.co.y * r[1], v.co.z * r[2]))
        self._merge(b, slot, Vector(c), rot)

    def tube(self, pts, r, slot, seg=6, round_ends=False):
        """r: number or one per point."""
        pts = [Vector(p) for p in pts]
        rs = list(r) if isinstance(r, (list, tuple)) else [r] * len(pts)
        if round_ends:
            d0, d1 = (pts[0] - pts[1]).normalized(), (pts[-1] - pts[-2]).normalized()
            a = [(pts[0] + d0 * rs[0] * s, rs[0] * c) for s, c in ((.95, .3), (.7, .71))]
            z = [(pts[-1] + d1 * rs[-1] * s, rs[-1] * c) for s, c in ((.7, .71), (.95, .3))]
            pts = [q[0] for q in a] + pts + [q[0] for q in z]
            rs = [q[1] for q in a] + rs + [q[1] for q in z]
        rows, ref = [], None
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            if ref is None:
                ref = Vector((0, 0, 1)) if abs(t.z) < .9 else Vector((0, 1, 0))
            u = (ref - t * ref.dot(t)).normalized()
            ref, w = u, t.cross(u)
            rows.append([p + (u * math.cos(k) + w * math.sin(k)) * rs[i]
                         for k in (2 * math.pi * j / seg for j in range(seg))])
        self.grid(rows, slot, close_u=True, caps=True)

    def lathe_x(self, prof, slot, c=(0, 0, 0), seg=20):
        """prof: (x, radius) list, revolved around the X axis."""
        c = Vector(c)
        self.grid([[c + Vector((x, r * math.cos(a), r * math.sin(a)))
                    for a in (2 * math.pi * j / seg for j in range(seg))] for x, r in prof], slot, close_u=True)

    # ---- surface-following details: (a, b) = (y, z) on L/R, (x, z) on F/B, (x, y) on T
    def project(self, side, a, b):
        o, d = {"L": ((6, a, b), (-1, 0, 0)), "R": ((-6, a, b), (1, 0, 0)), "F": ((a, -12, b), (0, 1, 0)),
                "B": ((a, 12, b), (0, -1, 0)), "T": ((a, b, 9), (0, 0, -1))}[side]
        co, n, _, _ = self.bvh.ray_cast(Vector(o), Vector(d))
        if co is None:
            return None, None
        if n.dot(Vector(d)) > 0:
            n = -n
        return co, n

    def ribbon(self, side, pts, w, h, slot, step=.14):
        """Raised strip that follows the body surface."""
        out = []
        for p, q in zip(pts, pts[1:]):
            n = max(1, round(math.dist(p, q) / step))
            out += [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(n)]
        out.append(pts[-1])
        hit = [h_ for h_ in (self.project(side, *p) for p in out) if h_[0]]
        rows = []
        for i, (c, n) in enumerate(hit):
            t = (hit[min(i + 1, len(hit) - 1)][0] - hit[max(i - 1, 0)][0]).normalized()
            s = t.cross(n).normalized() * w / 2
            rows.append([c - s - n * .01, c - s + n * h, c + s + n * h, c + s - n * .01])
        if len(rows) > 1:
            self.grid(rows, slot, close_u=True, caps=True)

    def patch(self, side, quad, slot, off=.012, nu=4, nv=2, bezel=None):
        """quad: 4 (a, b) corners in order; a raised plate that follows the surface."""
        if bezel:
            cx, cy = sum(q[0] for q in quad) / 4, sum(q[1] for q in quad) / 4
            big = [(q[0] + math.copysign(.03, q[0] - cx), q[1] + math.copysign(.03, q[1] - cy)) for q in quad]
            self.patch(side, big, bezel, off * .5, nu, nv)
        a, b, c, d = quad
        rows, base = [], []
        for j in range(nv + 1):
            v = j / nv
            row = []
            for i in range(nu + 1):
                u = i / nu
                p = [(a[k] * (1 - u) + b[k] * u) * (1 - v) + (d[k] * (1 - u) + c[k] * u) * v for k in (0, 1)]
                co, n = self.project(side, *p)
                if co is None:
                    return
                row.append((co, n))
            rows.append([co + n * off for co, n in row])
            base.append([co - n * .01 for co, n in row])
        self.grid(rows, slot)
        ring = lambda g: g[0] + [r[-1] for r in g[1:]] + g[-1][-2::-1] + [r[0] for r in g[-2:0:-1]]
        self.grid([ring(base), ring(rows)], slot, close_u=True)

    def text(self, side, word, at, size, slot, off=.02, shear=0.0):
        """Word centred at (a, b) on a side, readable from outside."""
        flip = {"L": 1, "R": -1, "F": 1, "B": -1}[side]
        verts, faces = _word(word)
        vs = []
        for x, y in verts:
            co, n = self.project(side, at[0] + flip * (x + shear * y) * size, at[1] + y * size)
            if co is None:
                return
            vs.append(self.bm.verts.new(co + n * off))
        for f in faces:
            self.face([vs[i] for i in f], slot)

    def tagged(self, tag, fn, *a, **k):
        """Run a builder and put its faces on one livery panel."""
        n = len(self.bm.faces)
        fn(*a, **k)
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[n:]:
            f[self.part] = {"F": 1, "L": 2, "B": 3, "R": 4, "T": 5, "V": 6, "W": 7}[tag]

    def rebvh(self):
        """Let later details sit on top of parts added so far."""
        self.bm.normal_update()          # new faces have no normals yet
        self.bvh = BVHTree.FromBMesh(self.bm)

    def finish(self, name, palette, smooth=35, origin_uv=None):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        uv = bm.loops.layers.uv.new("livery")
        for f in bm.faces:
            f.smooth = True
            tag = self.part_name(f)
            if origin_uv and tag:
                L, W = origin_uv
                u0, v0 = UV_ATLAS[tag]
                for l in f.loops:
                    x, y, z = l.vert.co
                    a = {"L": y + L / 2, "R": L / 2 - y, "F": x + W / 2, "B": W / 2 - x, "T": x + W / 2, "V": x + 1.2, "W": x + 1.2}[tag]
                    b = y + L / 2 if tag == "T" else z - VISOR_Z0 if tag == "V" else z - STRIP_Z0 if tag == "W" else z
                    l[uv].uv = (u0 + a * .1, v0 + b * (.034 if tag == "T" else .1))
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for s in self.slots:
            me.materials.append(palette[s])
        me.set_sharp_from_angle(angle=math.radians(smooth))
        return me

    def part_name(self, f):
        return {1: "F", 2: "L", 3: "B", 4: "R", 5: "T", 6: "V", 7: "W"}.get(f[self.part])


_WORDS = {}


def _word(word):
    """Flat triangulated outline of a word, unit size, centred. Built-in font."""
    if word not in _WORDS:
        cu = bpy.data.curves.new("tmp", "FONT")
        cu.body, cu.align_x, cu.align_y, cu.resolution_u = word, "CENTER", "CENTER", 2
        cu.offset = 0
        ob = bpy.data.objects.new("tmp", cu)
        me = ob.to_mesh()
        _WORDS[word] = ([(v.co.x, v.co.y) for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        ob.to_mesh_clear()
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
    return _WORDS[word]


# ---------------------------------------------------------------- coach shell
def _shell(mb, P):
    """Body as stacked plan outlines. P keys:
    levels [(z, half width, front y, rear y)], roof_from (level index where the roof starts),
    df/dr corner depth front/rear, pf corner power, glass (first, last level index of the window band),
    wheels [(y, wheel radius, arch radius)], flare, slant, wins {"L": [(y0, y1)], "R": [...]},
    ws (windscreen half width, 0..1), rw (rear window half width), door (y0, y1, z0, z1) or None,
    yfix (front, rear) y between which columns do not follow the nose/tail slope."""
    lv, df, dr = P["levels"], P["df"], P["dr"]
    fref, rref = min(l[2] for l in lv), max(l[3] for l in lv)
    y0, y1 = fref + df, rref - dr
    ya, yb = P["yfix"]
    g0, g1 = P["glass"]
    zb = lv[g0][0]
    ts = [0, .25, .5, .72, .86, .94, .98, 1]
    tf = sorted({-t for t in ts} | set(ts))

    def cols(side):
        c = {y0, y1}
        for w in P["wins"][side]:
            c |= set(w)
        if side == "L" and P["door"]:
            c |= set(P["door"][:2])
        for yw, r, ra in P["wheels"]:
            c |= {yw + s * ra * k for s in (-1, 1) for k in (0, .26, .5, .71, .87, .966, 1, 1.02, 1.5)}
        c = sorted(v for v in c if y0 <= v <= y1)
        out = [c[0]]
        for v in c[1:]:
            if v - out[-1] > .7:
                n = math.ceil((v - out[-1]) / .7)
                a = out[-1]
                out += [a + (v - a) * i / n for i in range(1, n)]
            if v - out[-1] > .004:
                out.append(v)
        out[-1] = y1
        return out

    door = P["door"]
    keep = set(door[:2]) if door else set()

    def pt(part, q, k):
        z, w, f, r = lv[k]
        if part in "FB":
            p = P["pf"] if part == "F" else P.get("pr", 4)
            e = 1 - (1 - abs(q) ** p) ** (1 / p)
            return Vector((w * q, f + df * e if part == "F" else r - dr * e, z))
        y = q
        if q < ya:
            y += (f - fref) * (ya - q) / (ya - y0)
        if q > yb:
            y += (r - rref) * (q - yb) / (y1 - yb)
        if g0 < k <= g1 and q not in keep and ya < q < yb:
            y += P["slant"] * (z - zb)
        fl = 0
        for yw, rr, ra in P["wheels"]:
            s = max(0, 1 - max(0, abs(y - yw) - ra * .8) / (ra * .8))
            fl = max(fl, P["flare"] * s * s * (3 - 2 * s) * max(0, min(1, (zb - z) / .22)))
            if abs(y - yw) <= ra * 1.001:
                z = max(z, rr + math.sqrt(max(0, ra * ra - (y - yw) ** 2)))
        return Vector(((w + fl) * (1 if part == "L" else -1), y, z))

    cl, cr = cols("L"), cols("R")
    ring = ([("F", t) for t in tf] + [("L", c) for c in cl[1:-1]] +
            [("B", t) for t in tf[::-1]] + [("R", c) for c in cr[1:-1][::-1]])
    bm = mb.bm
    V = [[bm.verts.new(pt(a, q, k)) for a, q in ring] for k in range(len(lv))]
    n, glass, kill = len(ring), [], []
    code = {"F": 1, "L": 2, "B": 3, "R": 4}
    end = {("F", 1): y0, ("B", 1): y1, ("F", -1): y0, ("B", -1): y1}
    for k in range(len(lv) - 1):
        for i in range(n):
            j = (i + 1) % n
            (pa, qa), (pb_, qb) = ring[i], ring[j]
            f = bm.faces.new((V[k][i], V[k][j], V[k + 1][j], V[k + 1][i]))
            part = pa if pa == pb_ else (pa if pa in "LR" else pb_ if pb_ in "LR" else "L")
            f[mb.part] = 5 if k >= P["roof_from"] else code[part]
            if part in "LR":
                m = (end.get((pa, qa), qa) + end.get((pb_, qb), qb)) / 2
                if door and part == "L" and door[0] < m < door[1] and door[2] <= (lv[k][0] + lv[k + 1][0]) / 2 <= door[3]:
                    kill.append(f)
                elif g0 <= k < g1 and any(a < m < b for a, b in P["wins"][part]):
                    glass.append(f)
            else:
                lim = P["ws"] if part == "F" else P["rw"]
                lo = P.get("rear_glass_from", g0) if part == "B" else g0
                if lo <= k < g1 and abs(qa + qb) / 2 < lim:
                    glass.append(f)
    top = bm.faces.new(V[-1])
    top[mb.part] = 5
    bmesh.ops.triangulate(bm, faces=[top])
    gi, ti = mb.mi("glass"), mb.mi("trim")
    for f in glass:
        f.material_index = gi
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    mb.bvh = BVHTree.FromBMesh(bm)  # details sit on the shell before the glass is recessed
    glass = [f for f in bm.faces if f.material_index == gi]
    res = bmesh.ops.inset_region(bm, faces=glass, thickness=.035, depth=-.018, use_even_offset=True)
    for f in res["faces"]:
        f.material_index = ti
        f[mb.part] = 0
    bot = lv[0][0]
    w = min(l[1] for l in lv[:3]) - .36
    mb.box((0, (y0 + y1) / 2, bot + .30), (2 * w, y1 - y0 + .3, .62), "dark")
    top_arch = max(r + ra for _, r, ra in P["wheels"]) + .02
    mb.box((0, (y0 + y1) / 2, top_arch + .02), (2 * lv[2][1] - .05, y1 - y0, .03), "dark")


def _arch_lips(mb, P, slot, r=.028):
    zb = P["levels"][0][0]
    for yw, rr, ra in P["wheels"]:
        a0 = math.asin(max(-1, (zb - rr) / ra)) if zb < rr else 0
        for side in "LR":
            pts = [(yw - (ra + .025) * math.cos(a), rr + (ra + .025) * math.sin(a))
                   for a in (max(a0, 0) + (math.pi - 2 * max(a0, 0)) * i / 12 for i in range(13))]
            pts = [(pts[0][0], zb + .02)] + pts + [(pts[-1][0], zb + .02)]
            mb.ribbon(side, pts, .05, r, slot, step=9)


def _heads(mb, wins, z, sides="LR", seed=0, r=.105):
    """Passenger silhouettes just outside the lit glass."""
    rnd = random.Random(seed)
    for s in sides:
        for a, b in wins[s]:
            n = max(1, int((b - a) / .62))
            for i in range(n):
                if rnd.random() < .22:
                    continue
                y, zz = a + (b - a) * (i + .5) / n + rnd.uniform(-.06, .06), z + rnd.uniform(-.03, .05)
                shape = [(r * .9 * math.cos(t), r * 1.2 * math.sin(t)) for t in (math.radians(-50 + 28 * j) for j in range(11))]
                shape += [(-r * .6, -r * 1.3), (-r * 1.9, -r * 1.9), (-r * 2, -r * 3), (r * 2, -r * 3), (r * 1.9, -r * 1.9), (r * .6, -r * 1.3)]
                hit = [mb.project(s, max(a + .05, min(b - .05, y + p)), zz + q) for p, q in shape]
                if all(h[0] for h in hit):
                    mb.face([mb.bm.verts.new(c - n_ * .012) for c, n_ in hit], "dark")


def _axle(name, r, width, half, rim="rim", spokes=5, seg=22):
    """A pair of wheels as one mesh, turning about its own X axis. half = outer face x."""
    me = bpy.data.meshes.get(name)
    if me:
        return me
    mb = MB("tyre")
    for s in (-1, 1):
        o, i = s * half, s * (half - width)
        q = s * .02
        mb.lathe_x([(i, r * .5), (i, r * .93), (i + q, r), (o - q, r), (o, r * .93), (o, r * .66)], "tyre", seg=seg)
        mb.lathe_x([(o, r * .66), (o - s * .015, r * .62), (o - s * .05, r * .56), (o - s * .06, 0.001)], rim, seg=seg)
        mb.lathe_x([(o - s * .06, r * .2), (o + s * .005, r * .17), (o + s * .01, .001)], rim, seg=10)
        for k in range(spokes):
            rot = Matrix.Rotation(2 * math.pi * k / spokes, 3, "X")
            mb.box(rot @ Vector((o - s * .035, 0, r * .38)), (.04, r * .17, r * .48), rim, rot)
            rot = Matrix.Rotation(2 * math.pi * (k + .5) / spokes, 3, "X")
            mb.box(rot @ Vector((o - s * .056, 0, r * .40)), (.012, r * .18, r * .22), "tyre", rot)
    return mb.finish(name, _common())


# ---------------------------------------------------------------- assembly
def _link(ob, coll):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def _assemble(name, body, axles, coll, props, livery=None):
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = .5
    _link(root, coll)
    b = _link(bpy.data.objects.new(name + "_body", body), coll)
    b.parent = root
    b["role"] = "body"
    for k, v in props.items():
        b[k] = float(v)
        b.id_properties_ui(k).update(min=0.0, soft_max=20.0)
    if livery:
        b.material_slots[0].link = "OBJECT"
        b.material_slots[0].material = livery
    for i, (me, y, r) in enumerate(axles):
        w = _link(bpy.data.objects.new(f"{name}_wheel{i}", me), coll)
        w.parent, w.location = root, (0, y, r)
        w["role"], w["radius"] = "wheel", r
    root["length"], root["width"], root["height"] = body.vertices and [
        max(v.co[i] for v in body.vertices) - min(v.co[i] for v in body.vertices) for i in (1, 0, 2)]
    return root


def body_of(root):
    return next(c for c in root.children if c.get("role") == "body")


def wheels_of(root):
    return [c for c in root.children if c.get("role") == "wheel"]


def lights_of(root):
    return [c for c in root.children if c.type == "LIGHT"]


def set_glow(root, frame=None, **values):
    """set_glow(root, led=8, head=0, tail=2, cabin=1, frame=40): frame given -> keyframe."""
    b = body_of(root)
    for k, v in values.items():
        b[k] = float(v)
        if frame is not None:
            b.keyframe_insert(f'["{k}"]', frame=frame)
    b.update_tag()


def set_hero_lights(root, gain, frame=None):
    """Switch the real lights of a hero vehicle: 0 = off, 1 = normal. frame given -> keyframe."""
    for l in lights_of(root):
        l.data.energy = l["base"] * gain
        l.hide_render = l.hide_viewport = gain <= 0
        if frame is not None:
            l.data.keyframe_insert("energy", frame=frame)
            l.hide_render = l.hide_viewport = False


def _hero_lights(root, name, led, L, coll):
    """LED-coloured spill on walkway, road and front, all off until set_hero_lights()."""
    spec = [("side", "AREA", (1.42, 0, 1.2), (0, math.radians(-68), 0), 60, (1.2, L * .8)),
            ("under", "AREA", (0, 0, .28), (0, 0, 0), 14, (2.0, L * .8)),
            ("front", "AREA", (0, -L / 2 - .3, .9), (math.radians(-60), 0, 0), 14, (1.6, .5))]
    for k, kind, loc, rot, e, size in spec:
        d = bpy.data.lights.new(f"{name}_{k}", kind)
        d.shape, d.size, d.size_y, d.color = "RECTANGLE", size[0], size[1], led
        d.energy, d.specular_factor = 0, .35
        o = _link(bpy.data.objects.new(d.name, d), coll)
        o.parent, o.location, o.rotation_euler = root, loc, rot
        o["base"] = float(e)
        o.hide_render = o.hide_viewport = True


# ---------------------------------------------------------------- nganya
NGANYA_DOOR = (-1.93, -1.02)      # door opening along y (vehicle space, left side +X)
NGANYA_STEP = (1.02, -1.47, .42)  # where a tout's feet go: on the step, in the doorway
NGANYA_RAIL = (1.20, -.97, 1.65)  # vertical grab rail, hand height


def _nganya_params(st, hero):
    """33-seat body on an Isuzu-type chassis: flat raked face, tall fascia over the windows."""
    last = [] if hero else [(1.66, 2.98)]           # heroes have a painted panel instead of the last window
    return dict(
        levels=[(.30, 1.04, -3.60, 3.62), (.46, 1.08, -3.69, 3.68), (.72, 1.09, -3.73, 3.70), (.98, 1.09, -3.72, 3.71),
                (1.18, 1.085, -3.69, 3.71), (1.34, 1.08, -3.64, 3.70), (1.80, 1.065, -3.48, 3.67), (2.26, 1.045, -3.31, 3.63),
                (2.38, 1.04, -3.26, 3.61), (2.54, 1.035, -3.20, 3.58), (2.70, 1.00, -3.10, 3.52), (2.81, .92, -2.92, 3.40),
                (2.86, .78, -2.62, 3.2), (2.885, .5, -2.2, 2.9)],
        roof_from=10, df=.40, dr=.22, pf=3.0, pr=3.6, glass=(5, 7), wheels=[(-2.52, .42, .52), (1.95, .42, .52)],
        flare=st["flare"], slant=st["slant"], ws=.97, rw=0 if hero else .80, yfix=(-1.96, 3.2),
        wins=dict(L=[(-3.02, -2.03), (-.90, .28), (.38, 1.56)] + last,
                  R=[(-3.02, -2.03), (-1.93, -.82), (-.72, .38), (.48, 1.56)] + last),
        door=(*NGANYA_DOOR, .40, 2.38))


def _bumper(mb, out, z0, z1, mouth):
    """Deep custom bumper that wraps the nose down to the front arches, painted with the nose panel."""
    path = [mb.project("L", -3.10, .50)] + [mb.project("F", 1.03 - 2.06 * i / 28, .50) for i in range(29)] + [mb.project("R", -3.10, .50)]
    path = [(c, Vector((n.x, n.y, 0)).normalized()) for c, n in path if c]
    zm = z0 + (z1 - z0) * .45
    rows = []
    for c, n in path:
        k = min(1, abs(c.x) / 1.0)
        side = max(0, (c.y + 3.62) / .5)            # thins out along the sides
        o = out * (1 - .55 * min(1, side))
        prof = ((-.03, z0 + .03), (o * .75, z0), (o, z0 + .05), (o * 1.0, zm), (o * .72, z1 - .03 + .06 * k), (-.03, z1 + .07 * k))
        rows.append([Vector((c.x, c.y, z)) + n * a for a, z in prof])
    mb.tagged("F", mb.grid, rows, "livery", caps=True)
    mb.rebvh()
    w = .46
    mb.patch("F", [(-w, z0 + .07), (w, z0 + .07), (w * mouth, zm + .12), (-w * mouth, zm + .12)], "trim", .012, 10, 2)
    for z in (z0 + .11, z0 + .17):
        mb.ribbon("F", [(-w * .95, z), (w * .95, z)], .018, .022, "chrome")
    mb.patch("F", [(-.26, z1 - .14), (.26, z1 - .14), (.26, z1 - .03), (-.26, z1 - .03)], "plate", .03, 2, 1)
    for s in (-1, 1):                               # fog lamps in black pods
        mb.patch("F", [(s * .60, z0 + .07), (s * .92, z0 + .09), (s * .92, zm + .10), (s * .56, zm + .10)], "trim", .012, 5, 2)
        mb.patch("F", [(s * .67, z0 + .10), (s * .82, z0 + .11), (s * .82, zm + .06), (s * .65, zm + .06)], "head", .03, 3, 1)


def _skirts(mb, slot, led):
    """Side skirts between and behind the wheels, clear of the doorway."""
    for s in "LR":
        for a, b in ((NGANYA_DOOR[1] + .08 if s == "L" else -1.90, 1.32), (2.58, 3.40)):
            n = 8
            rows = []
            for i in range(n + 1):
                y = a + (b - a) * i / n
                c, m = mb.project(s, y, .44)
                q = Vector((m.x, 0, 0)).normalized()
                rows.append([Vector((c.x, y, z)) + q * o for o, z in ((-.03, .28), (.05, .25), (.075, .30), (.055, .42), (0, .50))])
            mb.grid(rows, slot, caps=True)


def _visor(mb):
    """Big fairing over the windscreen that carries the nganya's name."""
    prof = [(-3.30, 2.32), (-3.53, 2.34), (-3.55, 2.40), (-3.50, 2.66), (-3.42, 2.86), (-3.30, 2.925), (-2.62, 2.90)]
    rows = []
    n = 24
    for y, z in prof:
        row = []
        for i in range(n + 1):
            t = -1 + 2 * i / n
            t = math.copysign(abs(t) ** .8, t)
            row.append(Vector((1.075 * t * (1 - .07 * max(0, z - 2.5) / .4), y + .46 * (1 - (1 - abs(t) ** 3.2) ** (1 / 3.2)), z)))
        rows.append(row)
    mb.grid(rows[0:2], "trim")
    mb.tagged("V", mb.grid, rows[1:5], "livery")
    mb.grid(rows[4:], "accent")
    for e in (0, -1):                               # side cheeks close the gap to the body
        x = math.copysign(1.0, rows[0][e].x)
        ps = [r[e] for r in rows[1:]]
        mb.face([mb.bm.verts.new(p) for p in ps] + [mb.bm.verts.new((x, -2.62, 2.32))], "accent")
    mb.rebvh()


def _nganya_mesh(i, detail):
    """i = 0, 1, 2: full-art heroes. i = "fleet" or "fleet_tint": the clean company bus on the same body."""
    name = f"ME_nganya_{i}_{detail}"
    me = bpy.data.meshes.get(name)
    if me:
        return me
    hero = isinstance(i, int)
    st = STYLES[i] if hero else dict(key=i, base=SACCO_COLORS["nicco"], accent=(.03, .03, .035), accent2=(.7, .7, .7), led=(1, .6, .2), slant=0, flare=.02)
    P = _nganya_params(st, hero)
    mb = MB()
    _shell(mb, P)
    _heads(mb, P["wins"], 1.62, seed=i if hero else 7)   # before rebvh(): placed just in front of the recessed glass
    R, B, T = mb.ribbon, mb.box, mb.tube
    rear_wheel_f, rear_wheel_b = 1.95 - .58, 1.95 + .58
    front_b = -2.52 + .58

    # doorway: alcove, steps, rails, cabin light, seat edge
    a, b = NGANYA_DOOR
    x0, x1, z0, z1 = .05, 1.03, .42, 2.36
    box = lambda p: [Vector(q) for q in p]
    mb.grid([box([(x1, a, z0), (x0, a, z0), (x0, b, z0), (x1, b, z0)]),
             box([(x1, a, z1), (x0, a, z1), (x0, b, z1), (x1, b, z1)])], "inner")
    mb.face([mb.bm.verts.new(p) for p in ((x0, a, z1), (x1, a, z1), (x1, b, z1), (x0, b, z1))], "dark")
    B((.80, (a + b) / 2, .39), (.62, b - a, .06), "chrome")
    if hero:
        B((.71, (a + b) / 2, .70), (.04, b - a, .03), "led")
    B((.48, (a + b) / 2, .56), (.40, b - a, .30), "dark")
    B((.18, (a + b) / 2, .74), (.36, b - a, .30), "dark")
    B((.45, (a + b) / 2, 2.33), (.75, .10, .03), "cabin")
    B((.12, b - .25, 1.35), (.35, .16, .85), "accent", bevel=.04)
    for y in (a - .03, b + .05):
        T([(1.05, y, .95), (1.19, y, 1.02), (1.19, y, 2.08), (1.03, y, 2.16)], .018, "chrome")
    T([(1.0, a + .08, .6), (.95, a + .08, 1.9)], .016, "chrome")
    if hero:
        for y in (a - .02, b + .02):
            R("L", [(y, .44), (y, 2.36)], .035, .02, "led" if i != 1 else "chrome", step=.3)

    # nose: lamp clusters and grille on the flat face, then the bumper
    if i == 0:                                      # slit lamps swept up
        mb.patch("F", [(-.50, .78), (.50, .78), (.58, 1.06), (-.58, 1.06)], "trim", .02, 8, 3)
        for z in (.84, .92, 1.00):
            R("F", [(-.50, z), (.50, z)], .025, .04, "chrome")
        for s in (-1, 1):
            mb.patch("F", [(s * .62, .82), (s * 1.0, .90), (s * 1.02, 1.12), (s * .64, .98)], "head", .03, 5, 2, "trim")
            R("F", [(s * .60, .74), (s * 1.02, .82)], .03, .035, "led")
    elif i == 1:                                    # round lamps, bar grille
        mb.patch("F", [(-.50, .76), (.50, .76), (.50, 1.06), (-.50, 1.06)], "trim", .02, 8, 3)
        for x in [-.42 + .12 * k for k in range(8)]:
            R("F", [(x, .78), (x, 1.04)], .035, .04, "chrome")
        for s in (-1, 1):
            for x, z, r in ((.68, .96, .125), (.92, .92, .09)):
                co, n = mb.project("F", s * x, z)
                rot = Vector((1, 0, 0)).rotation_difference(Vector((0, -1, 0))).to_matrix()
                for rr, o, sl in ((r + .03, .05, "chrome"), (r, .065, "head")):
                    mb.lathe_x([(-.06, rr), (o, rr), (o + .012, rr * .7), (o + .02, .001)], sl, (0, 0, 0), 16)
                    for v in list(mb.bm.verts)[-64:]:
                        v.co = rot @ v.co + co
    else:                                           # Isuzu-type clusters joined by a slim grille
        mb.patch("F", [(-.56, .92), (.56, .92), (.56, 1.08), (-.56, 1.08)], "trim", .02, 10, 2)
        R("F", [(-.52, 1.0), (.52, 1.0)], .03, .035, "led" if hero else "chrome")
        for s in (-1, 1):
            mb.patch("F", [(s * .60, .78), (s * .92, .80), (s * .94, 1.08), (s * .60, 1.08)], "head", .03, 5, 2, "trim")
            mb.patch("F", [(s * .95, .81), (s * 1.02, .82), (s * 1.02, 1.06), (s * .96, 1.07)], "amber", .025, 1, 2)
    _bumper(mb, .145 if hero else .09, .27, .66 if hero else .60, .8 if i != 1 else 1.0)
    if hero:
        for s in (-1, 1):
            R("F", [(s * .10, .635), (s * .50, .60), (s * .97, .66)], .028, .02, "led")
        _skirts(mb, "accent", True)
        mb.rebvh()
        _visor(mb)
    _arch_lips(mb, P, ("accent", "accent", "led", )[i] if hero else "trim", .035 if hero else .015)

    # LEDs: roof edge all round, sills, visor lip
    zt = 2.70
    if hero:
        for s in "LR":
            R(s, [(-2.40, zt), (3.26, zt)], .05, .028, "led", step=.5)
            R(s, [(front_b + .02, .36), (rear_wheel_f, .36)] if s == "R" else [(b + .10, .36), (rear_wheel_f, .36)], .035, .025, "led", step=.5)
            R(s, [(rear_wheel_b + .06, .36), (3.36, .36)], .035, .025, "led", step=.4)
        R("F", [(-1.0, 2.375), (1.0, 2.375)], .035, .025, "led", .06)
        R("B", [(-.90, zt), (.90, zt)], .05, .03, "led")

    # windscreen: sun strip, wipers, driver on the right-hand side (-X)
    if hero:
        n0 = len(mb.bm.faces)
        mb.patch("F", [(-.93, STRIP_Z0 + .01), (.93, STRIP_Z0 + .01), (.93, STRIP_Z0 + .235), (-.93, STRIP_Z0 + .235)], "livery", .006, 20, 1)
        mb.bm.faces.ensure_lookup_table()
        for f in mb.bm.faces[n0:]:
            f[mb.part] = 7
    for x in (-.55, .25):
        co = [mb.project("F", x + k * .5, 1.36 + k * .30) for k in (0, 1)]
        T([c + n * .02 for c, n in co], .012, "trim", 4)
    co, n = mb.project("F", -.5, 1.62)
    mb.ell(co, (.10, .02, .13), "dark")
    if i == "fleet_tint":                           # NICCO: cyan film along the window tops
        for s in "LR":
            for p, q in P["wins"][s]:
                k = .10 if p < -2.5 else .04
                mb.patch(s, [(p + k + .06, 2.02), (q - .05, 2.02), (q - .05, 2.215), (p + k + .10, 2.215)], "cyan", .004, 4, 1)
        mb.patch("F", [(-.90, 2.08), (.90, 2.08), (.90, 2.215), (-.90, 2.215)], "cyan", .004, 16, 1)

    # tail: stacked lamps, framed mural, plate, bumper
    if hero:
        for s in (-1, 1):
            for k in range(4):
                z = .80 + k * .17
                mb.patch("B", [(s * .86, z), (s * 1.0, z), (s * 1.0, z + .125), (s * .86, z + .125)], "tail" if k != 1 else "amber", .035, 2, 1, "trim")
            R("B", [(s * .99, 1.54), (s * .99, 2.62)], .09, .06, "accent")
            R("B", [(s * .925, 1.54), (s * .925, 2.60)], .025, .035, "led")
        R("B", [(-.99, 2.625), (.99, 2.625)], .07, .06, "accent")
    else:
        for s in (-1, 1):
            for k, sl in enumerate(("tail", "amber", "tail")):
                z = .80 + k * .15
                mb.patch("B", [(s * .84, z), (s * .99, z), (s * .99, z + .12), (s * .84, z + .12)], sl, .02, 2, 1, "trim")
    mb.patch("B", [(-.26, .585), (.26, .585), (.26, .695), (-.26, .695)], "plate_y", .03, 2, 1)
    R("B", [(-1.0, .39), (1.0, .39)], .15, .09, "trim", .06)

    # mirrors: long bug-antenna arms
    for s in (-1, 1):
        T([(s * 1.00, -3.02, 2.30), (s * 1.12, -3.44, 2.34), (s * 1.17, -3.60, 2.18)], .022, "trim")
        B((s * 1.17, -3.62, 1.95), (.17, .09, .42), "accent" if hero else "trim", bevel=.03)
        B((s * 1.17, -3.572, 1.95), (.13, .01, .36), "glass")

    # roof: what makes each silhouette different
    if i == 0:
        prof = [(1.5, 2.86), (2.55, 3.22), (3.25, 3.36), (3.10, 2.80)]
        mb.grid([[Vector((o, y, z)) for y, z in prof] for o in (-.045, .045)], "accent", close_u=True, caps=True)
        for s in (-1, 1):
            mb.grid([[Vector((s * .86 + o, y, z)) for y, z in ((2.3, 2.76), (3.05, 3.10), (3.52, 3.14), (3.30, 2.70))]
                     for o in (-.03, .03)], "accent", close_u=True, caps=True)
        B((0, 3.32, 3.10), (1.78, .34, .045), "accent", Matrix.Rotation(math.radians(6), 3, "X"), .015)
    elif i == 1:
        for s in (-1, 1):
            T([(s * .80, -1.95, 2.84), (s * .80, -1.85, 3.06), (s * .80, 2.75, 3.06), (s * .80, 2.9, 2.84)], .026, "chrome")
            for y in (-1.0, 0, 1.0, 2.0):
                T([(s * .80, y, 2.80), (s * .80, y, 3.06)], .018, "chrome")
        for k in range(9):
            y = -1.85 + k * .575
            T([(-.80, y, 3.0), (.80, y, 3.0)], .018, "chrome")
        for k in range(5):
            x = -.6 + .3 * k
            B((x, -2.80, 3.00), (.2, .1, .16), "trim", bevel=.02)
            B((x, -2.855, 3.00), (.15, .01, .11), "head")
        B((-.1, 1.2, 3.15), (1.0, 1.3, .24), "dark", bevel=.06)
        for z in (.86, 1.16, 1.46, 1.76, 2.06, 2.36, 2.66):
            T([(.60, 3.80, z), (.82, 3.80, z)], .011, "chrome", 5)
        for x in (.60, .82):
            T([(x, 3.55, 3.0), (x, 3.80, 2.9), (x, 3.80, .74), (x, 3.68, .70)], .013, "chrome", 5)
    elif i == 2:
        B((0, -.6, 2.96), (1.2, 1.7, .20), "accent", None, .07, .9)
        B((0, 1.6, 2.94), (1.0, 1.0, .16), "trim", None, .05, .9)
        for s in (-1, 1):
            B((s * .75, 3.30, 2.96), (.05, .32, .36), "accent", bevel=.012)
            R("T", [(s * .74, -2.0), (s * .74, 2.7)], .05, .05, "led", step=.6)
        B((0, 3.36, 3.14), (1.95, .42, .05), "accent", Matrix.Rotation(math.radians(8), 3, "X"), .015)
        B((0, 3.565, 3.165), (1.7, .015, .03), "tail")
    else:
        B((0, 1.4, 2.93), (.9, .9, .12), "trim", None, .04, .9)

    if hero:
        pal = _palette("nganya_" + st["key"], _livery("hero_" + st["name"].lower(), st["base"]), st["accent"], st["accent2"], st["led"],
                       tuple(.35 + .65 * c for c in st["led"]))
    else:
        pal = _palette("fleet", _livery("nicco_coach", st["base"]), st["accent"], st["accent2"], st["led"], zfade=(1.4, 2.35))
    return mb.finish(name, pal, origin_uv=(7.5, 2.4))


def nganya(style=0, detail="grey", coll=None, name=None, lights=True, led=2.4):
    """Full-art hero nganya. style 0 "red" SHUJAA (Lopha), 1 "blue" VUMA (Zuri), 2 "orange" MANZE (Super Metro).
    lights=True adds three real lights, off until set_hero_lights()."""
    i = style if isinstance(style, int) else [s["key"] for s in STYLES].index(style)
    name = name or f"nganya_{STYLES[i]['key']}"
    root = _coach(name, _nganya_mesh(i, detail), coll, dict(led=led, head=7, tail=2.5, cabin=1))
    if STYLES[i]["rim"]:
        m = _mat("NG_rim_" + STYLES[i]["key"], STYLES[i]["rim"], .35, coat=.3)
        for w in wheels_of(root):
            for sl in w.material_slots:
                if sl.material.name.startswith("NG_rim"):
                    sl.link = "OBJECT"
                    sl.material = m
    if lights:
        _hero_lights(root, root.name, STYLES[i]["led"], 7.5, coll)
    return root


def fleet(sacco="super_metro", detail="grey", coll=None, name=None):
    """Clean 33-seat company bus. sacco: name from SACCOS or its index."""
    sacco = SACCOS[sacco] if isinstance(sacco, int) else sacco
    return _coach(name or f"fleet_{sacco}", _nganya_mesh("fleet_tint" if sacco == "nicco" else "fleet", detail), coll,
                  dict(led=0, head=6, tail=2.5, cabin=1.8), _livery(sacco + "_coach", SACCO_COLORS[sacco]))


def _coach(name, mesh, coll, props, livery=None):
    ax = _axle("ME_axle_nganya", .42, .30, 1.10)
    root = _assemble(name, mesh, [(ax, -2.52, .42), (ax, 1.95, .42)], coll, props, livery)
    d = _link(bpy.data.objects.new(root.name + "_door", None), coll)
    d.parent, d.location, d.empty_display_size = body_of(root), NGANYA_STEP, .2
    d["role"] = "door"
    return root


# ---------------------------------------------------------------- bus and van
def bus(livery=0, detail="grey", coll=None, name="bus"):
    """City bus, 9 m. livery: sacco name, its index in SACCOS, or a plain (r, g, b)."""
    if isinstance(livery, int):
        livery = SACCOS[livery % len(SACCOS)]
    tint = livery == "nicco"
    key = f"ME_bus{'_tint' if tint else ''}_{detail}"
    me = bpy.data.meshes.get(key)
    if not me:
        wl = [(-3.75, -3.12), (-2.0, -1.0), (-.92, .08), (.16, 1.16), (1.24, 2.24), (2.32, 3.32), (3.40, 4.05)]
        P = dict(levels=[(.36, 1.17, -4.40, 4.42), (.55, 1.20, -4.47, 4.47), (.90, 1.21, -4.49, 4.48), (1.15, 1.21, -4.48, 4.48),
                         (1.42, 1.205, -4.45, 4.47), (1.9, 1.19, -4.38, 4.45), (2.38, 1.17, -4.29, 4.42), (2.72, 1.16, -4.24, 4.39),
                         (2.86, 1.11, -4.17, 4.34), (2.95, .98, -4.02, 4.2), (3.0, .7, -3.7, 4.0)],
                 roof_from=7, df=.34, dr=.22, pf=3.2, glass=(4, 6), wheels=[(-2.65, .48, .58), (2.35, .48, .58)],
                 flare=.0, slant=0.0, ws=.95, rw=.70, yfix=(-3.2, 4.1),
                 wins=dict(L=wl[1:], R=wl), door=(-3.92, -3.27, .42, 2.40))
        mb = MB()
        _shell(mb, P)
        B, T, Rb = mb.box, mb.tube, mb.ribbon
        _arch_lips(mb, P, "trim", .015)
        # closed folding door set back in the front left opening
        for y in (-3.76, -3.43):
            B((1.12, y, 1.40), (.04, .31, 1.94), "trim")
            B((1.145, y, 1.52), (.02, .24, 1.50), "glass")
        B((1.05, -3.6, .44), (.25, .64, .05), "chrome")
        for s in "LR":
            Rb(s, [(-1.95, .62), (1.7, .62)], .03, .018, "trim", 1)
            for a, b in P["wins"][s]:            # sliding pane bar
                if tint:
                    mb.patch(s, [(a + .05, 2.13), (b - .05, 2.13), (b - .05, 2.335), (a + .05, 2.335)], "cyan", .004, 2, 1)
                Rb(s, [(a + .05, 2.12), (b - .05, 2.12)], .025, .004, "trim", 1)
                if b - a > .8:
                    Rb(s, [((a + b) / 2, 1.46), ((a + b) / 2, 2.12)], .025, .004, "trim", 1)
        mb.patch("F", [(-.80, 2.44), (.80, 2.44), (.80, 2.68), (-.80, 2.68)], "dark", .02, 8, 1)
        mb.text("F", "MTAANI 46", (0, 2.55), .22, "amber", .03)
        mb.patch("F", [(-.50, .62), (.50, .62), (.50, .92), (-.50, .92)], "trim", .012, 6, 2)
        for z in (.69, .77, .85):
            Rb("F", [(-.46, z), (.46, z)], .02, .025, "chrome")
        for s in (-1, 1):
            mb.patch("F", [(s * .62, .66), (s * .92, .66), (s * .92, .88), (s * .62, .88)], "head", .025, 3, 1, "trim")
            mb.patch("F", [(s * .97, .66), (s * 1.10, .66), (s * 1.10, .88), (s * .97, .88)], "amber", .02, 2, 1)
            for k, sl in enumerate(("tail", "amber", "tail")):
                mb.patch("B", [(s * .88, .74 + k * .2), (s * 1.08, .74 + k * .2), (s * 1.08, .90 + k * .2), (s * .88, .90 + k * .2)], sl, .02, 2, 1, "trim")
            T([(s * 1.05, -4.20, 2.5), (s * 1.18, -4.55, 2.5), (s * 1.22, -4.60, 2.3)], .02, "trim")
            B((s * 1.22, -4.60, 2.08), (.18, .08, .40), "trim", bevel=.02)
        Rb("F", [(-1.15, .46), (1.15, .46)], .20, .09, "trim", .06)
        Rb("B", [(-1.15, .47), (1.15, .47)], .20, .08, "trim", .06)
        for q in ("F", "B"):
            mb.patch(q, [(-.26, .50), (.26, .50), (.26, .60), (-.26, .60)], "plate" if q == "F" else "plate_y", .10, 2, 1)
        for x in (-.55, .35):
            T([(x, -4.50, 1.44), (x + .55, -4.42, 1.80)], .012, "trim", 4)
        for y in (-1.9, 1.6):
            B((0, y, 3.03), (.7, .7, .10), "trim", None, .03, .9)
        _heads(mb, P["wins"], 1.78, seed=11)
        pal = _palette("bus", SACCO_COLORS["nicco"], (.72, .68, .56), (.7, .7, .6), (1, .6, .2))
        me = mb.finish(key, pal, origin_uv=(9.0, 2.5))
    if isinstance(livery, str):
        liv = _livery(livery + "_bus", SACCO_COLORS[livery])
    else:
        liv = _mat("livery_bus_%02x%02x%02x" % tuple(int(255 * v) for v in livery), livery, .45)
    ax = _axle("ME_axle_bus", .48, .30, 1.17, spokes=8)
    return _assemble(name, me, [(ax, -2.65, .48), (ax, 2.35, .48)], coll, dict(led=0, head=6, tail=2.5, cabin=2.2), liv)


def van(detail="grey", coll=None, name="van", rack=False):
    """White 14-seat matatu van with the yellow stripe, 4.9 m."""
    key = f"ME_van_{int(rack)}_{detail}"
    me = bpy.data.meshes.get(key)
    if not me:
        P = dict(levels=[(.24, .82, -2.32, 2.38), (.40, .855, -2.42, 2.42), (.62, .87, -2.45, 2.43), (.84, .87, -2.40, 2.43),
                         (1.00, .865, -2.24, 2.42), (1.12, .86, -2.02, 2.41), (1.45, .835, -1.70, 2.36), (1.76, .805, -1.40, 2.30),
                         (1.88, .79, -1.30, 2.26), (2.02, .74, -1.16, 2.18), (2.12, .60, -.95, 2.02), (2.15, .4, -.7, 1.8)],
                 roof_from=9, df=.44, dr=.2, pf=2.5, glass=(5, 7), wheels=[(-1.55, .32, .39), (1.35, .32, .39)],
                 flare=.02, slant=0.0, ws=.97, rw=.80, yfix=(-.72, 2.0),
                 wins=dict(L=[(-1.75, -.80), (-.66, .32), (.40, 1.20), (1.28, 2.08)], R=[(-1.75, -.80), (-.66, .32), (.40, 1.20), (1.28, 2.08)]),
                 door=None)
        mb = MB()
        _shell(mb, P)
        B, T, Rb = mb.box, mb.tube, mb.ribbon
        _arch_lips(mb, P, "trim", .012)
        for s in "LR":
            mb.patch(s, [(-2.0, .80), (2.2, .80), (2.2, .96), (-2.0, .96)], "accent", .012, 40, 2)
            for y in ((-1.02, -.70) if s == "R" else (-.70, .36)):
                Rb(s, [(y, .42), (y, 1.84)], .014, .004, "trim", .3)
            Rb(s, [(-.98, .74), (-.84, .74)], .03, .03, "trim")
            if s == "L":
                Rb(s, [(.40, 1.05), (2.1, 1.05)], .025, .01, "trim", .5)
                Rb(s, [(-.60, .74), (-.46, .74)], .03, .03, "trim")
        mb.patch("F", [(-.76, .80), (.76, .80), (.72, .94), (-.72, .94)], "accent", .014, 30, 3)
        mb.patch("B", [(-.60, .80), (.60, .80), (.60, .96), (-.60, .96)], "accent", .007, 4, 1)
        mb.patch("F", [(-.36, .58), (.36, .58), (.38, .74), (-.38, .74)], "trim", .012, 6, 1)
        Rb("F", [(-.34, .66), (.34, .66)], .02, .02, "chrome")
        for s in (-1, 1):
            mb.patch("F", [(s * .46, .60), (s * .74, .62), (s * .76, .79), (s * .46, .76)], "head", .02, 4, 2, "trim")
            mb.patch("F", [(s * .77, .63), (s * .83, .64), (s * .83, .78), (s * .78, .78)], "amber", .018, 1, 1)
            for z, sl in ((.70, "tail"), (.88, "amber"), (1.02, "tail")):
                mb.patch("B", [(s * .68, z), (s * .80, z), (s * .80, z + .13), (s * .68, z + .13)], sl, .018, 1, 1)
            T([(s * .84, -1.62, 1.16), (s * .95, -1.68, 1.20)], .02, "trim")
            B((s * .98, -1.68, 1.26), (.17, .08, .24), "trim", bevel=.025)
        Rb("F", [(-.83, .37), (.83, .37)], .17, .07, "trim", .05)
        Rb("B", [(-.83, .38), (.83, .38)], .16, .06, "trim", .05)
        mb.patch("F", [(-.24, .42), (.24, .42), (.24, .52), (-.24, .52)], "plate", .07, 2, 1)
        mb.patch("B", [(-.24, .60), (.24, .60), (.24, .70), (-.24, .70)], "plate", .02, 2, 1)
        mb.text("F", "RIZIKI", (0, 1.80), .15, "accent", .012)
        mb.text("B", "BABA YAO", (0, 1.13), .15, "trim", .012)
        for x in (-.45, .15):
            T([(x, -2.12, 1.12), (x + .42, -1.92, 1.30)], .01, "trim", 4)
        if rack:
            for s in (-1, 1):
                T([(s * .58, -.55, 2.10), (s * .58, -.5, 2.26), (s * .58, 1.75, 2.26), (s * .58, 1.8, 2.10)], .018, "trim")
            for k in range(6):
                T([(-.58, -.5 + k * .45, 2.23), (.58, -.5 + k * .45, 2.23)], .014, "trim")
            B((-.1, .3, 2.40), (.8, .9, .30), "accent2", None, .10)
            B((.1, 1.25, 2.36), (.7, .7, .24), "dark", None, .09)
        _heads(mb, P["wins"], 1.36, seed=5, r=.09)
        pal = _palette("van", (.72, .72, .69), (.90, .56, .02), (.30, .24, .16), (1, .6, .2), zfade=(1.1, 1.85))
        me = mb.finish(key, pal, origin_uv=(4.9, 1.8))
    ax = _axle("ME_axle_van", .32, .20, .84, spokes=6)
    return _assemble(name, me, [(ax, -1.55, .32), (ax, 1.35, .32)], coll, dict(led=0, head=6, tail=2.5, cabin=1.8))


# ---------------------------------------------------------------- boda
BODA_R = .31
BODA_COLORS = [(.45, .03, .02), (.02, .10, .34), (.02, .02, .025)]
VESTS = [(.80, .95, .06), (1.0, .28, .02)]


def _boda_wheel():
    me = bpy.data.meshes.get("ME_boda_wheel")
    if me:
        return me
    mb, r = MB("tyre"), BODA_R
    mb.lathe_x([(-.03, r * .84), (-.05, r * .92), (-.025, r), (.025, r), (.05, r * .92), (.03, r * .84), (-.03, r * .84)], "tyre", seg=26)
    mb.lathe_x([(-.028, r * .84), (-.028, r * .76), (.028, r * .76), (.028, r * .84)], "rim", seg=26)
    mb.lathe_x([(-.06, .001), (-.06, .045), (.06, .045), (.06, .001)], "rim", seg=10)
    for k in range(10):
        a = 2 * math.pi * k / 10
        mb.tube([(.03 * (-1) ** k, .04 * math.cos(a), .04 * math.sin(a)), (0, r * .8 * math.cos(a + .12), r * .8 * math.sin(a + .12))], .006, "rim", 4)
    return mb.finish("ME_boda_wheel", _common())


def _boda_mesh(color, vest, load, rider, detail):
    name = f"ME_boda_{color}_{vest}_{load}_{int(rider)}_{detail}"
    me = bpy.data.meshes.get(name)
    if me:
        return me
    mb = MB("paint")
    T, B, E, r = mb.tube, mb.box, mb.ell, BODA_R
    fy, ry = -.66, .62
    rx = lambda d: Matrix.Rotation(math.radians(d), 3, "X")
    # fork, bars, lamp
    for s in (-1, 1):
        T([(s * .075, fy, r), (s * .075, -.42, .92)], [.022, .026], "chrome", 8)
        T([(0, -.40, .98), (s * .16, -.41, 1.03), (s * .24, -.38, 1.06), (s * .38, -.32, 1.05)], .013, "trim", 6)
        T([(s * .27, -.365, 1.06), (s * .39, -.315, 1.05)], .019, "trim", 8)
        T([(s * .22, -.39, 1.06), (s * .29, -.41, 1.24)], .007, "trim", 4)
        E((s * .31, -.41, 1.28), (.062, .014, .042), "trim")
        B((s * .17, -.47, .90), (.06, .04, .035), "amber")
        T([(s * .10, .60, .30), (s * .10, .44, .72)], [.026, .02], "chrome", 8)
        T([(s * .03, .02, .38), (s * .10, ry, r)], .018, "trim", 6)
        T([(s * .05, -.06, .34), (s * .20, -.06, .35)], .013, "trim", 6)
        T([(s * .06, -.30, .72), (s * .25, -.32, .58), (s * .25, -.30, .38), (s * .05, -.12, .30)], .013, "chrome", 6)
        T([(s * .10, .40, .80), (s * .11, .78, .83), (s * .11, .90, .85)], .012, "chrome", 6)
        B((s * .10, .56, .73), (.03, .36, .14), "paint", rx(6), .012)
    T([(0, -.38, 1.00), (0, -.33, .80), (0, -.24, .50), (0, -.04, .30), (0, .22, .32)], .025, "trim", 8)
    T([(0, -.34, .84), (0, .10, .74), (0, .55, .76)], .024, "trim", 8)
    B((0, -.50, .97), (.20, .12, .19), "paint", rx(-12), .04)
    mb.lathe_x([(0, .085), (.03, .08), (.045, .001)], "head", seg=16)
    m = Matrix.Translation((0, -.56, .96)) @ Matrix.Rotation(math.radians(-90), 4, "Z")
    for v in list(mb.bm.verts)[-48:]:
        v.co = m @ v.co
    # mudguards
    for yc, a0, a1, w in ((fy, 25, 150, .06), (ry, 20, 125, .075)):
        rows = []
        for k in range(9):
            a = math.radians(a0 + (a1 - a0) * k / 8)
            c = Vector((0, yc + (r + .045) * math.cos(a), r + (r + .045) * math.sin(a)))
            rows.append([c + Vector((x, 0, z)) for x, z in ((-w, -.03), (-w * .7, .008), (w * .7, .008), (w, -.03))])
        mb.grid(rows, "paint" if yc < 0 else "trim")
    # tank, seat, engine, exhaust
    mb.grid([[Vector((w * math.cos(t), y, z + h * math.sin(t))) for t in (2 * math.pi * j / 12 for j in range(12))]
             for y, z, w, h in ((-.37, .87, .05, .05), (-.33, .87, .11, .09), (-.18, .87, .145, .115), (-.04, .84, .12, .09), (.05, .81, .08, .05))],
            "paint", True, True)
    mb.grid([[Vector((w * x, y, z + q)) for x, q in ((-1, -.05), (-1, .01), (-.7, .045), (.7, .045), (1, .01), (1, -.05))]
             for y, z, w in ((-.02, .80, .08), (.12, .80, .12), (.40, .82, .14), (.74, .86, .13), (.80, .86, .09))], "trim", True, True)
    B((0, -.08, .44), (.22, .34, .22), "chrome", None, .04)
    B((0, -.16, .60), (.16, .18, .20), "rim", rx(-15), .02)
    for z in (.54, .58, .62, .66):
        B((0, -.17, z), (.20, .21, .012), "trim", rx(-15))
    T([(.06, -.26, .58), (.10, -.32, .40), (.14, -.12, .28), (.16, .20, .30), (.17, .78, .42)], [.02, .02, .022, .038, .045], "chrome", 8)
    B((0, .92, .74), (.15, .05, .07), "tail", None, .01)
    mb.box((0, .96, .58), (.18, .01, .13), "plate", rx(12))
    B((0, .80, .86), (.26, .26, .02), "chrome")

    if rider:
        # hips, torso with vest, limbs, helmet
        mb.grid([[Vector((c[0] + a * math.cos(t), c[1] + b * math.sin(t), c[2])) for t in (2 * math.pi * j / 14 for j in range(14))]
                 for c, a, b in (((0, .22, .85), .15, .13), ((0, .21, .95), .17, .13), ((0, .19, 1.02), .16, .115))], "jeans", True, True)
        tors = (((0, .19, .98), .172, .128), ((0, .185, 1.08), .175, .13), ((0, .15, 1.22), .20, .14), ((0, .11, 1.36), .215, .135),
                ((0, .085, 1.44), .185, .11), ((0, .075, 1.49), .10, .08))
        ringp = lambda c, a, b: [Vector((c[0] + a * math.copysign(abs(math.cos(t)) ** .85, math.cos(t)), c[1] + b * math.sin(t), c[2]))
                                 for t in (2 * math.pi * j / 18 for j in range(18))]
        mb.grid([ringp(*q) for q in tors], "vest", True, True)
        for z in (1.10, 1.24):
            c, a, b = (0, .185 - (z - 1.08) * .25, z), .178 + (z - 1.08) * .16, .133 + (z - 1.08) * .06
            mb.grid([ringp((c[0], c[1], z - .022), a + .006, b + .006), ringp((c[0], c[1], z + .022), a + .006, b + .006)], "reflect", True)
        for s in (-1, 1):
            T([(s * .10, .085 + .14, 1.25), (s * .10, .24, 1.36), (s * .11, .17, 1.475), (s * .11, .03, 1.46), (s * .10, -.03, 1.34), (s * .10, .01, 1.24)],
              .018, "reflect", 4)
            sh, el, ha = (s * .215, .09, 1.40), (s * .335, -.09, 1.17), (s * .335, -.315, 1.07)
            T([sh, el], [.066, .05], "jacket", 10, True)
            T([el, ha], [.05, .036], "jacket", 10, True)
            E((s * .335, -.345, 1.065), (.045, .05, .04), "skin")
            hip, kn, an = (s * .10, .20, .88), (s * .20, -.21, .81), (s * .17, .02, .42)
            T([hip, kn], [.092, .066], "jeans", 10, True)
            T([kn, an], [.064, .046], "jeans", 10, True)
            mb.box((s * .17, -.05, .375), (.085, .26, .075), "trim", rx(4), .025)
        T([(0, .075, 1.47), (0, .05, 1.57)], .055, "skin", 8)
        E((0, .02, 1.655), (.132, .158, .150), "helmet", rx(-6), 18, 12)
        B((0, -.045, 1.56), (.17, .16, .09), "helmet", None, .035)
        E((0, -.028, 1.665), (.121, .125, .075), "visor", rx(-6), 16, 10)
        B((0, -.135, 1.755), (.19, .11, .016), "helmet", rx(14), .006)
    if load == "crates":
        for k in range(3):
            B((0, .74, .97 + .25 * k), (.52, .40, .23), ("crate", "crate2", "crate")[k], None, .015)
            for x in (-.17, 0, .17):
                B((x, .945, .97 + .25 * k), (.12, .012, .10), "dark")
        for x in (-.15, .15):
            T([(x, .50, .86), (x, .53, 1.61), (x, .95, 1.61), (x, .95, .86)], .012, "strap", 4)
    elif load == "sack":
        B((0, .74, 1.10), (.56, .44, .46), "sack", None, .15)
        B((.02, .72, 1.44), (.66, .40, .26), "sack", rx(3), .11)
        for x in (-.14, .16):
            T([(x, .49, .86), (x, .50, 1.5), (x, .72, 1.585), (x, .95, 1.5), (x, .97, .86)], .012, "strap", 4)
    elif load == "jerrycans":
        for s in (-1, 1):
            for y in (.52, .84):
                B((s * .28, y, .66), (.22, .28, .42), "yellow", None, .045)
                E((s * .28, y - .07, .89), (.03, .03, .035), "trim")
        B((0, .70, 1.04), (.38, .30, .32), "yellow", None, .05)
        T([(-.4, .68, .86), (0, .68, 1.22), (.4, .68, .86)], .012, "strap", 4)
    pal = dict(_palette("boda", (.5, .5, .5), (.5, .5, .5), (.5, .5, .5), (1, 1, 1)),
               paint=_mat(f"NG_boda_paint{color}", BODA_COLORS[color], .3, coat=.4),
               vest=_mat(f"NG_vest{vest}", VESTS[vest], .6, emit=VESTS[vest], gain=.12),
               reflect=_mat("NG_reflect", (.8, .82, .8), .3, emit=(.8, .85, .85), gain=.35),
               jacket=_mat("NG_jacket", (.035, .04, .055), .8), jeans=_mat("NG_jeans", (.03, .045, .08), .85),
               skin=_mat("NG_skin", (.075, .035, .02), .5), helmet=_mat(f"NG_helmet{color}", [(.6, .6, .58), (.5, .05, .02), (.7, .45, .03)][color], .25, coat=.5),
               visor=_mat("NG_visor", (.006, .006, .008), .08), crate=_mat("NG_crate", (.42, .05, .03), .6), crate2=_mat("NG_crate2", (.03, .18, .32), .6),
               sack=_mat("NG_sack", (.46, .38, .25), .95), strap=_mat("NG_strap", (.02, .02, .02), .8), yellow=_mat("NG_jerry", (.72, .46, .03), .5))
    return mb.finish(name, pal, smooth=50)


def boda(color=0, load=None, detail="grey", coll=None, name="boda", vest=0, rider=True):
    """Motorbike taxi with rider. load: None, "crates", "sack" or "jerrycans"."""
    w = _boda_wheel()
    return _assemble(name, _boda_mesh(color % 3, vest % 2, load, rider, detail), [(w, -.66, BODA_R), (w, .62, BODA_R)], coll,
                     dict(led=0, head=9, tail=2.5, cabin=0))


# ---------------------------------------------------------------- mkokoteni
MKOKOTENI_HANDLE = (.34, 1.95, .98)  # right-hand grip mirrors in x; the pusher stands at y = 2.3, facing -Y


def mkokoteni(seed=0, detail="grey", coll=None, name="mkokoteni"):
    """Two-wheeled handcart with bales; push handles at the back (+Y)."""
    key = f"ME_mkokoteni_{seed}_{detail}"
    me = bpy.data.meshes.get(key)
    if not me:
        rnd, mb = random.Random(seed), MB("wood")
        B, T = mb.box, mb.tube
        for s in (-1, 1):
            T([(s * .46, -1.30, .66), (s * .46, 1.0, .72), (s * .36, 1.65, .90), (s * .34, 2.08, .99)], [.045, .045, .04, .03], "wood", 8)
            T([(s * .46, -1.18, .66), (s * .46, -1.18, 1.12)], .028, "wood", 6)
            T([(s * .46, .92, .72), (s * .46, .96, 1.14)], .028, "wood", 6)
            B((s * .40, .06, .50), (.07, .30, .28), "wood")
            T([(s * .40, .85, .70), (s * .40, .92, .04)], .026, "wood", 6)
        T([(-.36, 1.70, .91), (.36, 1.70, .91)], .026, "wood", 6)
        T([(-.62, 0, .36), (.62, 0, .36)], .025, "rim", 8)
        rot = Matrix.Rotation(math.radians(1.5), 3, "X")
        for k in range(11):
            B((0, -1.22 + k * .22, .725 + k * .006), (1.12, .19, .035), "wood" if k % 3 else "wood2", rot)
        z = .75
        for lay, (nx, ny) in enumerate(((2, 3), (2, 3), (1, 3), (1, 2))):
            h = .36 - .02 * lay
            for i in range(nx):
                for j in range(ny):
                    w, d = (.58, .72) if nx == 2 else (.80, .66)
                    c = ((i - (nx - 1) / 2) * .58 + rnd.uniform(-.03, .03), -.12 + (j - (ny - 1) / 2) * .73 + rnd.uniform(-.04, .04), z + h / 2)
                    r = Matrix.Rotation(rnd.uniform(-.09, .09), 3, "Z") @ Matrix.Rotation(rnd.uniform(-.05, .05), 3, "Y")
                    B(c, (w, d, h + .03), rnd.choice(("bale1", "bale2", "bale3")), r, .085)
                    for o in (-.18, .18):
                        q = Vector(c)
                        hw, hh = w / 2 + .004, h / 2 + .019
                        hw, hh, e, m = hw + .008, hh + .008, .085, .022
                        ring = [(sx * (hw - dx), sz * (hh - dz)) for sx, sz, o3 in ((-1, 1, 0), (1, 1, 1), (1, -1, 0), (-1, -1, 1))
                                for dx, dz in (((0, e), (m, m), (e, 0)) if not o3 else ((e, 0), (m, m), (0, e)))]
                        mb.grid([[q + r @ Vector((x, o + dy, zz)) for x, zz in ring] for dy in (-.018, .018)], "strap", True)
            z += h
        for y in (-.75, .5):
            T([(-.56, y, .74), (-.62, y, 1.3), (-.40, y, 1.86), (.40, y, 1.86), (.62, y, 1.3), (.56, y, .74)], .013, "rope", 5)
        pal = dict(_common(), wood=_mat("NG_wood", (.20, .12, .06), .9), wood2=_mat("NG_wood2", (.12, .075, .045), .9),
                   bale1=_mat("NG_bale1", (.44, .38, .27), .9), bale2=_mat("NG_bale2", (.10, .19, .27), .8), bale3=_mat("NG_bale3", (.50, .46, .40), .85),
                   strap=_mat("NG_strap", (.02, .02, .02), .8), rope=_mat("NG_rope", (.42, .24, .05), .9))
        me = mb.finish(key, pal)
    ax = _axle("ME_axle_cart", .36, .15, .74, spokes=6)
    return _assemble(name, me, [(ax, 0, .36)], coll, {})


# ---------------------------------------------------------------- animation helpers
def _curve(idb, path, frames, values, index=0, interp="BEZIER"):
    """Write one f-curve in bulk."""
    if not idb.animation_data:
        idb.animation_data_create()
    ad = idb.animation_data
    if not ad.action:
        ad.action = bpy.data.actions.new(idb.name)
    fc = ad.action.fcurve_ensure_for_datablock(idb, path, index=index)
    kp = fc.keyframe_points
    kp.clear()
    kp.add(len(frames))
    kp.foreach_set("co", [v for p in zip(frames, values) for v in p])
    for k in kp:
        k.interpolation = interp
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
    fc.update()
    return fc


def _samples(frames, step):
    s = list(range(frames[0], frames[1] + 1, step))
    return s if s[-1] == frames[1] else s + [frames[1]]


def _drive(root, frames, path, step=5, pitch=.10):
    """path(frame) -> y. Moves along Y only; wheels roll; body pitches on braking; tail lamps follow braking."""
    fs = _samples(frames, step)
    ys = [path(f) for f in fs]
    _curve(root, "location", fs, ys, 1)
    for w in wheels_of(root):
        _curve(w, "rotation_euler", fs, [abs(y - ys[0]) / w["radius"] for y in ys], 0)
    b = body_of(root)
    v = lambda f: abs(path(f + 1) - path(f - 1)) * FPS / 2
    acc = [(v(f + 4) - v(f - 4)) * FPS / 8 for f in fs]
    _curve(b, "rotation_euler", fs, [max(-.012, min(.012, -a * pitch * .12)) for a in acc], 0)
    _curve(b, '["tail"]', fs, [6.0 if v(f) < .12 or a < -.25 else 1.5 for f, a in zip(fs, acc)])


def boda_pass(scene, points, detail="grey", coll=None, color=0, load=None, vest=0, name="boda_pass", z=ROAD_Z, step=2, root=None):
    """Ride a boda through (frame, x, y) points: smooth spline, heading and lean from the path, rolling wheels.
    Hidden outside the first and last frame. z: ground height (0 on the walkway). Returns the root."""
    pts = sorted(points)
    root = root or boda(color, load, detail, coll or scene.collection, name, vest)
    n = len(pts)

    def tang(i, k):
        if n == 2:
            return (pts[1][k] - pts[0][k]) / (pts[1][0] - pts[0][0])
        if i == 0 or i == n - 1:
            a, b = (0, 1) if i == 0 else (n - 2, n - 1)
            return (pts[b][k] - pts[a][k]) / (pts[b][0] - pts[a][0])
        d0 = (pts[i][k] - pts[i - 1][k]) / (pts[i][0] - pts[i - 1][0])
        d1 = (pts[i + 1][k] - pts[i][k]) / (pts[i + 1][0] - pts[i][0])
        return 0 if d0 * d1 <= 0 else 2 * d0 * d1 / (d0 + d1)  # monotone: never overshoots the given points

    tg = [(tang(i, 1), tang(i, 2)) for i in range(n)]

    def pos(f):
        i = max(0, min(n - 2, next((j for j in range(n - 1) if f <= pts[j + 1][0]), n - 2)))
        h = pts[i + 1][0] - pts[i][0]
        u = max(0, min(1, (f - pts[i][0]) / h))
        a, b, c, d = 2 * u**3 - 3 * u * u + 1, u**3 - 2 * u * u + u, -2 * u**3 + 3 * u * u, u**3 - u * u
        return tuple(a * pts[i][k] + b * h * tg[i][k - 1] + c * pts[i + 1][k] + d * h * tg[i + 1][k - 1] for k in (1, 2))

    f0, f1 = pts[0][0], pts[-1][0]
    allf = list(range(f0, f1 + 1))
    P = [pos(f) for f in allf]
    head, dist = [], [0.0]
    for i in range(len(P)):
        a, b = P[max(0, i - 3)], P[min(len(P) - 1, i + 3)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        prev = head[-1] if head else 0
        h = math.atan2(dx, -dy) if math.hypot(dx, dy) > .02 else prev
        head.append(prev + (h - prev + math.pi) % (2 * math.pi) - math.pi if head else h)
        if i:
            dist.append(dist[-1] + math.dist(P[i], P[i - 1]))
    lean = []
    for i in range(len(P)):
        a, b = max(0, i - 4), min(len(P) - 1, i + 4)
        t = (b - a) / FPS
        lean.append(max(-.45, min(.45, math.atan((dist[b] - dist[a]) / t * (head[b] - head[a]) / t / 9.81))))
    lean = [sum(lean[max(0, i - 4):i + 5]) / len(lean[max(0, i - 4):i + 5]) for i in range(len(lean))]
    ids = sorted(set(range(0, len(allf), step)) | {len(allf) - 1})
    fs = [allf[i] for i in ids]
    _curve(root, "location", fs, [P[i][0] for i in ids], 0)
    _curve(root, "location", fs, [P[i][1] for i in ids], 1)
    root.location.z = z
    _curve(root, "rotation_euler", fs, [lean[i] for i in ids], 1)
    _curve(root, "rotation_euler", fs, [head[i] for i in ids], 2)
    for w in wheels_of(root):
        _curve(w, "rotation_euler", fs, [dist[i] / w["radius"] for i in ids], 0)
    for o in root.children:
        vis = [f0 - 1, f0, f1, f1 + 1]
        for path in ("hide_render", "hide_viewport"):
            _curve(o, path, vis, [1, 0, 0, 1], interp="CONSTANT")
    return root


# ---------------------------------------------------------------- the jam
def _ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)


# Near lane: the queue moves up in short pulses (start frame, duration, metres). Each vehicle repeats the
# movement of the one ahead NEAR_LAG frames later, so gaps can only open, never close below the start gap.
NEAR_PULSES = [(-260, 90, 1.5), (-90, 80, 1.1), (60, 100, 1.9), (235, 80, 1.2), (400, 110, 2.1), (590, 80, 1.3), (740, 100, 1.8)]
NEAR_LAG = 11
NEAR_ORDER = [("bus", "nicco"), ("van", 0), ("fleet", "zuri"), ("van", 1), ("nganya", 2), ("nganya", 0), ("van", 0), ("nganya", 1),
              ("bus", "super_metro"), ("fleet", "nicco"), ("van", 1), ("fleet", "lopha")]
NEAR_FRONT = -50.0                # front bumper of the first vehicle at rest
# overall length from front to rear extremes, and front extreme from the centre (measured on the meshes)
EXTENT = {"nganya": (3.97, 3.84), "fleet": (3.97, 3.84), "bus": (4.66, 4.55), "van": (2.50, 2.50)}
HEROES = {"hero_orange": 4, "hero_red": 5, "hero_blue": 7}  # name -> index in NEAR_ORDER


def _near_rest():
    rnd, y, out = random.Random(4), NEAR_FRONT, []
    for kind, _ in NEAR_ORDER:
        f, r = EXTENT[kind]
        out.append(y + f)
        y += f + r + rnd.uniform(.45, .85)
    return out


NEAR_REST = _near_rest()


def near_y(i, frame):
    """Centre y of near lane vehicle i at a frame. Pure function, usable without building anything."""
    t = frame - i * NEAR_LAG
    return NEAR_REST[i] - sum(m * _ease((t - s) / d) for s, d, m in NEAR_PULSES)


# {hero name: {frame: (x, y)}} centre positions every 30 frames; hero_position() gives any frame.
HERO_POSITIONS = {n: {f: (NEAR_X, round(near_y(i, f), 3)) for f in [1, *range(30, 901, 30)]} for n, i in HEROES.items()}


def hero_position(name, frame):
    return NEAR_X, near_y(HEROES[name], frame)


FAR = [  # x, first (front-most) centre y at frame 0, m/s, order, seed
    (FAR_X[0], 26.0, 1.15, [("van", 0), ("fleet", "super_metro"), ("bus", "zuri"), ("van", 1), ("fleet", "nicco"), ("van", 0), ("bus", "lopha"),
                            ("fleet", "zuri"), ("van", 0), ("fleet", "super_metro"), ("bus", "nicco"), ("van", 1), ("fleet", "lopha"), ("van", 0)], 7),
    (FAR_X[1], 22.0, 1.55, [("bus", "lopha"), ("van", 0), ("van", 1), ("fleet", "zuri"), ("bus", "nicco"), ("van", 0), ("fleet", "super_metro"),
                            ("van", 0), ("bus", "zuri"), ("van", 1), ("fleet", "nicco"), ("van", 0), ("bus", "super_metro"), ("van", 0)], 8)]


def _far_path(rest, speed, lag, ph):
    def d(t):  # speed breathes between about 25 % and 175 % of the mean, never negative
        w = 2 * math.pi / 330
        return speed / FPS * (t - .75 / w * (math.cos(w * t + ph) - math.cos(ph)))
    return lambda f: rest + d(f - lag)


BODA_RUNS = [  # colour, vest, load, start y, m/s, phase, start frame offset of its hesitation
    (0, 0, None, 9.0, 2.3, 0.0, 300), (2, 1, "crates", 26.0, 2.5, 1.7, 520), (1, 0, "sack", 47.0, 2.7, 3.1, 640)]


def _boda_points(y0, speed, ph, stop, frames):
    pts, y, f = [], y0, frames[0]
    while True:
        pts.append((f, GAP_X + .11 * math.sin(y * .42 + ph) + .02 * math.sin(y * 1.1 + ph), y))
        if f >= frames[1]:
            return pts
        g = min(frames[1], f + 20)
        k = 1 - .75 * math.exp(-((f - stop) / 45) ** 2)  # slows to squeeze through, then goes again
        y -= speed * k * (g - f) / FPS
        f = g


def _make(kind, var, detail, coll, name, hero=False):
    if kind == "nganya":
        return nganya(var, detail, coll, name, lights=hero)
    if kind == "fleet":
        return fleet(var, detail, coll, name)
    if kind == "bus":
        return bus(var, detail, coll, name)
    return van(detail, coll, name, rack=bool(var))


def traffic(scene, detail="grey", frames=(1, 900), check=True):
    """Builds and animates the jam in a collection "Traffic". Returns {"coll", "near", "far", "bodas", "heroes"}."""
    coll = bpy.data.collections.new("Traffic")
    scene.collection.children.link(coll)
    near, far, bodas, heroes = [], [], [], {}
    names = {i: n for n, i in HEROES.items()}
    for i, (kind, var) in enumerate(NEAR_ORDER):
        o = _make(kind, var, detail, coll, names.get(i, f"near{i:02d}_{kind}"), i in names)
        o.location = (NEAR_X + (.10 if kind == "bus" else 0), near_y(i, frames[0]), ROAD_Z)  # buses keep off the boda gap
        _drive(o, frames, lambda f, i=i: near_y(i, f))
        near.append(o)
        if i in names:
            heroes[names[i]] = o
    for n, (x, y, speed, order, seed) in enumerate(FAR):
        rnd = random.Random(seed)
        for i, (kind, var) in enumerate(order):
            f, r = EXTENT[kind]
            y -= f if i else 0
            o = _make(kind, var, detail, coll, f"far{n}{i:02d}_{kind}")
            o.rotation_euler.z = math.pi
            o.location = (x - (.08 if kind == "bus" and n == 0 else 0), y, ROAD_Z)
            _drive(o, frames, _far_path(y, speed, i * 9, seed))
            far.append(o)
            y -= r + rnd.uniform(1.3, 2.8)
    for i, (c, v, load, y0, sp, ph, stop) in enumerate(BODA_RUNS):
        bodas.append(boda_pass(scene, _boda_points(y0, sp, ph, stop, frames), detail, coll, c, load, v, f"boda{i}"))
    out = dict(coll=coll, near=near, far=far, bodas=bodas, heroes=heroes)
    if check:
        out["check"] = check_overlaps(near + far + bodas, frames)
    return out


def _footprint(root):
    """Local xy rectangle from the real meshes."""
    pts = [(v.co.x + o.location.x, v.co.y + o.location.y) for o in root.children if o.type == "MESH" and o.get("role") == "body"
           for v in o.data.vertices]
    return min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts)


def check_overlaps(roots, frames=(1, 900), quiet=False):
    """Oriented-rectangle test of every pair at every frame, read back from the f-curves.
    Returns (overlap list, smallest gap, (frame, a, b))."""
    cache, items = {}, []
    for o in roots:
        me = body_of(o).data.name
        cache.setdefault(me, _footprint(o))
        cv = {}
        ad = o.animation_data
        for lay in ad.action.layers:
            for st in lay.strips:
                bag = st.channelbag(ad.action_slot)
                for fc in bag.fcurves:
                    cv[(fc.data_path, fc.array_index)] = fc
        g = lambda p, i, s: (cv[(p, i)].evaluate if (p, i) in cv else (lambda f, s=s: s))
        items.append((o.name, cache[me], g("location", 0, o.location.x), g("location", 1, o.location.y), g("rotation_euler", 2, o.rotation_euler.z)))
    bad, best = [], (9e9, None)
    for f in range(frames[0], frames[1] + 1):
        rect = []
        for n, (x0, x1, y0, y1), X, Y, A in items:
            c, s, x, y = math.cos(A(f)), math.sin(A(f)), X(f), Y(f)
            rect.append((n, x, y, [(x + c * a - s * b, y + s * a + c * b) for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], ((c, s), (-s, c))))
        for i, a in enumerate(rect):
            for b in rect[i + 1:]:
                if abs(a[2] - b[2]) > 11 or abs(a[1] - b[1]) > 4:
                    continue
                gap = -9e9
                for ax in a[4] + b[4]:
                    pa = [p[0] * ax[0] + p[1] * ax[1] for p in a[3]]
                    pb = [p[0] * ax[0] + p[1] * ax[1] for p in b[3]]
                    gap = max(gap, min(pb) - max(pa), min(pa) - max(pb))
                if gap < best[0]:
                    best = (gap, (f, a[0], b[0]))
                if gap < 0:
                    bad.append((f, a[0], b[0], round(gap, 3)))
    if not quiet:
        print(f"OVERLAP CHECK frames {frames[0]}-{frames[1]}, {len(items)} vehicles: {len(bad)} overlaps; smallest gap {best[0]:.3f} m at {best[1]}")
        for b in bad[:10]:
            print("  overlap", b)
    return bad, best[0], best[1]


# ---------------------------------------------------------------- demo
def _demo_scene(w=540, h=960):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _WORDS.clear()
    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 16
    sc.eevee.use_raytracing = True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = w, h, FPS
    wd = bpy.data.worlds.new("dusk")
    sc.world = wd
    wd.use_nodes = True
    bg = next(n for n in wd.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (.16, .22, .38, 1), .55
    s = bpy.data.lights.new("sky", "SUN")
    s.energy, s.angle, s.color = .9, 1.2, (.75, .82, 1.0)
    so = _link(bpy.data.objects.new("sky", s), None)
    so.rotation_euler = (math.radians(35), math.radians(30), 0)
    g = bpy.data.meshes.new("demo_ground")
    g.from_pydata([(-14, -70, ROAD_Z), (-1.7, -70, ROAD_Z), (-1.7, 45, ROAD_Z), (-14, 45, ROAD_Z), (-1.7, -70, 0), (3, -70, 0), (3, 45, 0), (-1.7, 45, 0)],
                  [], [(0, 1, 2, 3), (4, 5, 6, 7), (1, 4, 7, 2)])
    g.materials.append(_mat("demo_road", (.035, .037, .042), .28))
    _link(bpy.data.objects.new("demo_ground", g), None)
    c = bpy.data.cameras.new("cam")
    co = _link(bpy.data.objects.new("cam", c), None)
    sc.camera = co
    return sc, co


def _shoot(sc, cam, eye, target, lens, path, frame=1):
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    sc.frame_set(frame)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def _stats(tag):
    dg = [o for o in bpy.data.objects if o.type == "MESH"]
    tri = lambda m: sum(len(p.vertices) - 2 for p in m.polygons)
    t = {m.name: tri(m) for m in {o.data for o in dg}}
    print(f"STATS {tag}: {len(bpy.data.objects)} objects ({len(dg)} mesh), {len(t)} unique meshes, "
          f"{sum(t.values())} unique tris, {sum(t[o.data.name] for o in dg)} instanced tris")
    for k in sorted(t):
        print("   ", k, t[k])


if __name__ == "__main__":
    import time
    OUT = os.path.join(HERE, "..", "out", "blender", "act1", "nganya")
    os.makedirs(OUT, exist_ok=True)
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    want = lambda k: not args or k in args
    if want("types"):
        sc, cam = _demo_scene(720, 540)
        x = -6
        shots = [("nganya_red", lambda: nganya(0), 9.2), ("nganya_blue", lambda: nganya(1), 9.2), ("nganya_orange", lambda: nganya(2), 9.2),
                 *((f"bus_{k}", lambda k=k: bus(k), 10.5) for k in SACCOS), *((f"fleet_{k}", lambda k=k: fleet(k), 9.2) for k in SACCOS), ("van", lambda: van(rack=True), 6.6), ("boda", lambda: boda(0, "crates"), 3.2),
                 ("mkokoteni", lambda: mkokoteni(), 4.4)]
        for n, fn, d in shots:
            if any(q[0] in args for q in shots) and n not in args:
                continue
            r = fn()
            r.location = (x, 0, ROAD_Z)
            if n.startswith("nganya"):
                set_hero_lights(r, 1)
            h = r["height"] / 2 + ROAD_Z
            _shoot(sc, cam, (x + d * .66, -d * .80, 1.7), (x, 0, h), 35, os.path.join(OUT, f"type_{n}.png"))
            if n.startswith(("nganya", "fleet", "bus")) or n == "boda":
                _shoot(sc, cam, (x + d * .66, d * .80, 1.9), (x, 0, h), 35, os.path.join(OUT, f"type_{n}_back.png"))
            for o in [*r.children_recursive, r]:
                bpy.data.objects.remove(o)
    if "check" in args:  # numbers only, no renders
        sc, cam = _demo_scene()
        T = traffic(sc, "grey")
        for o in T["near"][:1] + T["far"][:1] + T["bodas"][:1]:  # rolling: turned angle * radius = distance
            w, tot, ps = wheels_of(o)[0], 0, []
            for f in range(1, 901, 10):
                sc.frame_set(f)
                ps.append((o.location.x, o.location.y, w.rotation_euler.x))
            d = sum(math.dist(a[:2], b[:2]) for a, b in zip(ps, ps[1:]))
            print(f"ROLL {o.name}: distance {d:.3f} m, wheel {(ps[-1][2] - ps[0][2]) * w['radius']:.3f} m")
        for k in ("nganya", "fleet", "bus", "van"):
            o = next(o for o in T["near"] if k in o.name or (k == "nganya" and "hero" in o.name))
            x0, x1, y0, y1 = _footprint(o)
            print(f"EXTENT {k}: front {-y0:.3f} rear {y1:.3f} half width {x1:.3f} height {o['height']:.2f}", "table", EXTENT[k])
        front_row = [near_y(i, 1) for i in range(len(NEAR_ORDER))]
        print("near lane y at 1:", [round(v, 1) for v in front_row])
        for n in (0, 1):
            ys = [o for o in T["far"] if o.name.startswith(f"far{n}")]
            for f in (1, 900):
                sc.frame_set(f)
                print(f"far{n} frame {f}: y {min(o.location.y for o in ys):.1f} to {max(o.location.y for o in ys):.1f}")
    if "pass" in args:   # a boda cutting past the walkway camera, and LEDs keyed off -> on
        sc, cam = _demo_scene()
        b = boda_pass(sc, [(1, -5.0, -14), (30, -4.4, -7), (50, -1.2, 0.5), (70, -.75, 6.5), (90, -1.0, 14)], load="jerrycans", z=0)
        n = nganya(2)
        n.location = (NEAR_X, -6, ROAD_Z)
        set_glow(n, 30, led=0, cabin=.2)
        set_glow(n, 48, led=3, cabin=1.5)
        set_hero_lights(n, 0, 30)
        set_hero_lights(n, 1, 48)
        for f in (30, 46, 60):
            _shoot(sc, cam, (0, 6, 1.6), (-1.9, -4, 1.35), 28, os.path.join(OUT, f"pass_{f:03d}.png"), f)
    if want("jam"):
        sc, cam = _demo_scene()
        t = time.time()
        T = traffic(sc, "grey")
        print(f"BUILD {time.time() - t:.1f} s including overlap check")
        _stats("traffic")
        for n, f in HERO_POSITIONS.items():
            print(n, {k: v[1] for k, v in f.items() if k in (1, 300, 600, 900)})
        for f in (1, 300):
            _shoot(sc, cam, (0, 6, 1.6), (-1.9, -4, 1.35), 28, os.path.join(OUT, f"jam_eye_{f:03d}.png"), f)
        _shoot(sc, cam, (-8, 14, 7), (-5.2, -4, 0), 28, os.path.join(OUT, "jam_above.png"), 150)
