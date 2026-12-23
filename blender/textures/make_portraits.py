"""Step 1 of the nganya art: tone + region maps of three invented characters.

Heads come from the CC0 MakeHuman base mesh with made-up shape weights; hair and accessories are modelled here.
Each output PNG holds: R = light on the form, G = region id * 20, A = coverage. make_liveries.py turns them into
posterised spray-paint portraits.   blender -b --factory-startup -P textures/make_portraits.py
"""
import bpy, math, os, random, sys
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bob_lib import load_base, add_target, fit_sphere

SRC = os.path.join(HERE, "src")
ID = dict(skin=1, lips=2, white=3, iris=4, brow=5, hair=6, cloth=7, metal=8, wrap=9, bead=10, lens=11, pupil=12)
B = lambda k, w: {f"cheek/{s}-{k}": w for s in "lr"}
CAST = {
    "shujaa": ({"macro/african-male-young": 1.0, "macro/universal-male-young-averagemuscle-averageweight": 1.0,
                "head/head-rectangular": .35, "chin/chin-prominent-incr": .3, "chin/chin-width-incr": .3,
                "nose/nose-scale-horiz-incr": .2, "mouth/mouth-scale-vert-incr": .2, **B("cheek-bones-incr", .8),
                "expression/eyebrows-left-down": .35, "expression/eyebrows-right-down": .35}, ),
    "vuma": ({"macro/african-male-young": .55, "head/head-oval": .7, "head/head-age-decr": .3, "chin/chin-width-decr": .5,
              "nose/nose-scale-horiz-decr": .15, "nose/nose-width1-decr": .3, "mouth/mouth-scale-vert-incr": .45,
              "mouth/mouth-lowerlip-volume-incr": .5, "mouth/mouth-upperlip-volume-incr": .5, **B("cheek-bones-incr", 1.0),
              "neck/neck-scale-horiz-decr": .7}, ),
    "manze": ({"macro/african-male-young": 1.0, "macro/universal-male-young-averagemuscle-averageweight": .8,
               "head/head-oval": .5, "nose/nose-scale-horiz-incr": .1, "mouth/mouth-scale-horiz-incr": .3,
               "expression/mouth-corner-puller": .7, **B("cheek-bones-incr", .5)}, ),
}
V3 = lambda p: Vector((p[0], -p[2], p[1]))   # base mesh (Y up, +Z front) -> Z up, front -Y


def mat(kind, pass_):
    name = f"{kind}_{pass_}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if pass_ == "id":
        e = nt.nodes.new("ShaderNodeEmission")
        g = lambda k: ID[k] * 20 / 255
        e.inputs[0].default_value = (0, g(kind), 0, 1)
        if kind == "skin":
            col = None
            for attr, k in (("lips", "lips"), ("beard", "lens")):
                a = nt.nodes.new("ShaderNodeAttribute")
                a.attribute_name = attr
                gt = nt.nodes.new("ShaderNodeMath")
                gt.operation = "GREATER_THAN"
                gt.inputs[1].default_value = .5
                nt.links.new(a.outputs["Fac"], gt.inputs[0])
                mx = nt.nodes.new("ShaderNodeMix")
                mx.data_type = "RGBA"
                cin = [i for i in mx.inputs if i.type == "RGBA"]
                cin[0].default_value = (0, g("skin"), 0, 1)
                cin[1].default_value = (0, g(k), 0, 1)
                if col:
                    nt.links.new(col, cin[0])
                nt.links.new(gt.outputs[0], mx.inputs[0])
                col = next(o for o in mx.outputs if o.type == "RGBA")
            nt.links.new(col, e.inputs[0])
        nt.links.new(e.outputs[0], out.inputs[0])
    else:
        p = nt.nodes.new("ShaderNodeBsdfPrincipled")
        c = {"pupil": .02, "lens": .1}.get(kind, .62)
        p.inputs["Base Color"].default_value = (c, c, c, 1)
        p.inputs["Roughness"].default_value = {"skin": .38, "metal": .2, "lens": .08, "bead": .25}.get(kind, .6)
        nt.links.new(p.outputs[0], out.inputs[0])
    return m


def obj(name, verts, faces, kind, sub=0, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o["kind"] = kind
    me.materials.append(mat(kind, "lit"))
    if sub:
        m = o.modifiers.new("s", "SUBSURF")
        m.levels = m.render_levels = sub
    return o


def lathe(name, prof, kind, m=Matrix.Identity(4), seg=48, sx=1, sy=1):
    vs = [m @ Vector((r * math.cos(a) * sx, r * math.sin(a) * sy, z)) for r, z in prof for a in (2 * math.pi * i / seg for i in range(seg))]
    fs = [(k * seg + i, k * seg + (i + 1) % seg, (k + 1) * seg + (i + 1) % seg, (k + 1) * seg + i) for k in range(len(prof) - 1) for i in range(seg)]
    return obj(name, vs, fs, kind)


def tubes(name, paths, r, kind, taper=.6):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", r, 3, True
    for p in paths:
        s = cu.splines.new("NURBS")
        s.points.add(len(p) - 1)
        for i, (q, pt) in enumerate(zip(p, s.points)):
            pt.co, pt.radius = (*q, 1), 1 - (1 - taper) * i / (len(p) - 1)
        s.use_endpoint_u, s.order_u = True, 4
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    o["kind"] = kind
    cu.materials.append(mat(kind, "lit"))
    return o


def blob(name, c, r, kind, noise=0, freq=3, seed=0, cut=None):
    from mathutils import noise as N
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6 if noise else 5, radius=1)
    for v in bm.verts:
        d = v.co.normalized()
        k = 1 + noise * (N.noise(d * freq + Vector((seed, 0, 0))) + .6 * N.noise(d * freq * 3.1) + .4 * N.noise(d * freq * 7))
        v.co = Vector((d.x * r[0], d.y * r[1], d.z * r[2])) * k + Vector(c)
    if cut:
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if cut(v.co)], context="VERTS")
    vs = [v.co.copy() for v in bm.verts]
    bm.verts.index_update()
    fs = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return obj(name, vs, fs, kind)


def build(who):
    shapes, = CAST[who]
    V, F = load_base()
    for k, w in shapes.items():
        add_target(V, k, w)
    P = [V3(v) for v in V]
    grp = {}
    for g, f in F:
        grp.setdefault(g, set()).update(f)
    eyes = {s: fit_sphere([P[i] for i in grp[f"helper-{s}-eye"]]) for s in "lr"}
    ec = (eyes["l"][0] + eyes["r"][0]) / 2
    # everything below is placed relative to the midpoint of the eyes, in decimetres
    P = [p - ec for p in P]
    eyes = {s: (c - ec, r) for s, (c, r) in eyes.items()}
    body = [f for g, f in F if g == "body" and all(P[i].z > -3.4 for i in f)]
    used = sorted({i for f in body for i in f})
    ix = {v: k for k, v in enumerate(used)}
    hv = [P[i] for i in used]
    head = obj("head", hv, [[ix[i] for i in f] for f in body], "skin", 2)
    disp = [Vector() for _ in V]                 # lips = where the lip-volume shapes push hardest
    for t in ("mouth/mouth-lowerlip-volume-incr", "mouth/mouth-upperlip-volume-incr"):
        add_target(disp, t, 1)
    big = max(d.length for d in disp)
    lipv = {i for i in used if disp[i].length > .36 * big}
    a = head.data.attributes.new("lips", "FLOAT", "POINT")
    a.data.foreach_set("value", [1.0 if i in lipv else 0.0 for i in used])
    beard = head.data.attributes.new("beard", "FLOAT", "POINT")
    lc = sum((P[i] for i in lipv), Vector()) / max(1, len(lipv))
    print(who, "lips", len(lipv), "centre", lc, "eye r", eyes["l"])
    if who == "shujaa":
        def bd(p):
            if p.y > .25 or p.z > -.55 or p.z < -1.75 or abs(p.x) > .95:
                return 0
            d = math.hypot((p.x - lc.x) / .42, (p.z - lc.z + .03) / .23)
            line = -.66 - .55 * max(0, .72 - abs(p.x))
            return 1.0 if d > 1 and p.z < line else 0
        beard.data.foreach_set("value", [bd(p) for p in hv])
    bvh = BVHTree.FromPolygons(hv, [[ix[i] for i in f] for f in body])
    hit = lambda x, z: bvh.ray_cast(Vector((x, -6, z)), Vector((0, 1, 0)))
    for s in "lr":
        c, r = eyes[s]
        blob("eye" + s, c, (r, r, r), "white")
        for kind, a, k in (("iris", 31, 1.012), ("pupil", 14, 1.03)):
            lathe(kind + s, [(r * k * math.sin(t), r * k * math.cos(t)) for t in (math.radians(a) * i / 6 for i in range(7))], kind,
                  Matrix.Translation(c) @ Matrix.Rotation(math.radians(90), 4, "X"))
        lathe("glint" + s, [(0, 0), (.026, 0)], "white", Matrix.Translation(c + Vector((-.05, -r * 1.06, .055))) @ Matrix.Rotation(math.radians(90), 4, "X"), 16)
        sg = 1 if c.x > 0 else -1
        lash = [f for g, f in F if g.startswith(f"helper-{s}-eyelashes")]
        lu = sorted({i for f in lash for i in f})
        li = {v: k for k, v in enumerate(lu)}
        if who != "shujaa":
            obj("lash" + s, [P[i] for i in lu], [[li[i] for i in f] for f in lash], "brow")
        # eyebrow: tapered band laid on the brow ridge
        rows, n = [], 14
        thick = {"vuma": .038, "shujaa": .07, "manze": .06}[who]
        for i in range(n + 1):
            u = i / n
            x = sg * (.13 + .50 * u)
            z = .235 + .10 * math.sin(math.pi * min(1, u * .72 + .06)) - (.03 if who == "shujaa" else 0) * (1 - u)
            w = thick * (1 - .75 * u ** 2.2) * (.75 + .25 * min(1, u * 6))
            rows.append([(hit(x, z + q * w)[0] or Vector((x, -.6, z))) + Vector((0, -.025, 0)) for q in (-1, 0, 1)])
        obj("brow" + s, [p for r_ in rows for p in r_], [(i * 3 + k, i * 3 + k + 1, i * 3 + k + 4, i * 3 + k + 3) for i in range(n) for k in (0, 1)], "brow")
    top = max(p.z for p in hv)
    back = max(p.y for p in hv if p.z > 0)
    wide = max(p.x for p in hv if 0 < p.z < .6)
    print("  head top", top, "back", back, "half width", wide, "neck", [round(v, 2) for v in (hit(0, -1.6)[0] or (0, 0, 0))])
    mid = back / 2 - .3
    rnd = random.Random(3)
    # shoulders: a plain garment hides the T-pose
    lathe("coat", [(.62, -1.95), (.80, -2.02), (1.1, -2.22), (1.7, -2.45), (2.15, -2.75), (2.3, -3.3), (2.35, -4.5)], "cloth",
          Matrix.Translation((0, mid + .05, .14)), 64, 1.12, .84)
    if who == "vuma":
        blob("afro", (0, mid + .62, .62), (1.66, 1.28, 1.45), "hair", .07, 3.2, 1)
        blob("hairline", (0, mid + .16, .40), (wide + .07, back * .5 + .50, top - .34), "hair", .03, 5, 2,
             lambda p: p.y < mid + .1 and p.z < .74 - .5 * max(0, abs(p.x) - .55))
        for s in (-1, 1):
            m = Matrix.Translation((s * (wide + .04), mid + .05, -1.02)) @ Matrix.Rotation(math.radians(90 + s * 12), 4, "X") @ Matrix.Rotation(math.radians(s * 25), 4, "Y")
            lathe(f"hoop{s}", [(.36 + .035 * math.cos(t), .035 * math.sin(t)) for t in (2 * math.pi * i / 10 for i in range(11))], "metal", m)
            # headphone cup
            m = Matrix.Translation((s * (wide + .16), mid + .02, -.02)) @ Matrix.Rotation(math.radians(90 * s), 4, "Y")
            lathe(f"cup{s}", [(0, .24), (.30, .23), (.40, .12), (.42, 0), (.42, -.12)], "wrap", m)
            lathe(f"cupr{s}", [(0, .26), (.20, .26), (.22, .22)], "metal", m)
        tubes("band", [[(1.62 * math.cos(t) * .73 * (1 + .22 * math.sin(t)), mid + .02, .1 + 1.98 * math.sin(t)) for t in (math.pi * i / 16 for i in range(17))]], .09, "wrap", 1)
    if who == "shujaa":
        blob("cap", (0, mid + .10, .40), (wide + .10, back * .5 + .52, top - .33), "hair", .05, 5, 2,
             lambda p: p.y < mid - .2 and p.z < .72)
        paths = []
        for i in range(120):
            a = rnd.uniform(-.62, math.pi + .62)
            ph = rnd.uniform(.15, 1.2)
            d = Vector((math.cos(a) * math.sin(ph), math.sin(a) * math.sin(ph), math.cos(ph)))
            p0 = Vector((d.x * (wide + .08), mid + .1 + d.y * (back * .5 + .5), .42 + d.z * (top - .36)))
            o = Vector((d.x, d.y * .8, 0)).normalized() if abs(d.x) + abs(d.y) > .01 else Vector((1, 0, 0))
            if o.y < .1:
                o = (o + Vector((math.copysign(.9, o.x), .35, 0))).normalized()
            L = rnd.uniform(1.5, 2.6)
            p1 = p0 + o * .30 + Vector((0, 0, .16))
            p2 = p1 + o * rnd.uniform(.18, .36) + Vector((0, 0, -.45))
            p3 = p2 + o * .08 + Vector((rnd.uniform(-.1, .1), .02, -L * .5))
            p4 = p3 + Vector((rnd.uniform(-.14, .14), .02, -L * .5))
            paths.append([p0, p1, p2, p3, p4])
        tubes("dreads", paths, .085, "hair", .75)
        # headband with beads and a shell-like centre
        R = lambda t: Vector(((wide + .13) * math.cos(t), mid + (back * .5 + .60) * math.sin(t), .66 + .10 * math.sin(t)))
        for dz, k in ((-.09, "wrap"), (.0, "bead"), (.09, "wrap")):
            tubes("hb%s" % dz, [[R(2 * math.pi * i / 40) + Vector((0, 0, dz)) for i in range(41)]], .055, k, 1)
        for i in range(56):
            blob("b", R(2 * math.pi * i / 56) * 1.045, (.05, .05, .05), "bead" if i % 2 else "metal")
        for j, (r, z) in enumerate(((.80, -2.02), (.96, -2.16), (1.14, -2.30))):
            for i in range(60):
                t = 2 * math.pi * i / 60
                blob("n", (r * 1.1 * math.cos(t), mid + .05 + r * .9 * math.sin(t), z + .16 - .06 * max(0, -math.sin(t))), (.065, .065, .065),
                     ("bead", "metal", "wrap")[(i // 4 + j) % 3])
    if who == "manze":
        m = Matrix.Translation((0, mid + .06, .10)) @ Matrix.Rotation(math.radians(-9), 4, "X")
        k = wide + .14
        lathe("hat", [(0, top + .16), (k * .55, top + .15), (k * .80, top + .06), (k * .86, top - .06), (k * .98, .62), (k, .50),
                      (k * 1.16, .40), (k * 1.27, .29), (k * 1.29, .26), (k * 1.24, .28), (k * 1.0, .44)], "wrap", m, 64, 1, 1.18)
        lathe("hatband", [(k * 1.0, .50), (k * 1.02, .52), (k * 1.005, .68), (k * .975, .70)], "metal", m, 64, 1, 1.18)
        for s in (-1, 1):
            c = Vector((s * .345, hit(s * .30, 0)[0].y - .30 if hit(s * .30, 0)[0] else -.6, -.02))
            m = Matrix.Translation(c) @ Matrix.Rotation(math.radians(s * 9), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X")
            lathe(f"lens{s}", [(0, .07), (.15, .055), (.27, 0)], "lens", m)
            lathe(f"rim{s}", [(.28 + .03 * math.cos(t), .03 * math.sin(t)) for t in (2 * math.pi * i / 8 for i in range(9))], "metal", m)
            tubes(f"arm{s}", [[c + Vector((s * .27, .02, .06)), Vector((s * (wide + .02), c.y + .45, .05)), Vector((s * (wide + .04), mid + .1, .02))]], .025, "metal", 1)
        y = hit(0, .02)[0].y - .06
        tubes("bridge", [[(-.10, y - .10, .05), (0, y - .13, .10), (.10, y - .10, .05)]], .025, "metal", 1)
        for i in range(50):
            t = 2 * math.pi * i / 50
            q = Vector((1.15 * math.cos(t), mid - .05 + 1.02 * math.sin(t), -2.02 - .5 * max(0, -math.sin(t)) ** 1.5))
            blob("ch", q, (.085, .05, .06), "metal")
    return top


def main():
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(CAST)
    os.makedirs(SRC, exist_ok=True)
    for who in want:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.render.engine = "BLENDER_EEVEE"
        sc.render.film_transparent = True
        sc.render.resolution_x, sc.render.resolution_y = 1560, 1200
        sc.view_settings.view_transform = "Standard"
        sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
        w = sc.world = bpy.data.worlds.new("w")
        w.use_nodes = True
        next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[1].default_value = .0
        build(who)
        def light(loc, e, size):
            l = bpy.data.lights.new("l", "AREA")
            l.energy, l.size = e, size
            o = bpy.data.objects.new("l", l)
            sc.collection.objects.link(o)
            o.location = loc
            o.rotation_euler = (Vector((0, 0, -.3)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        light((-5.5, -7, 2.6), 620, 1.2)      # key, high left
        light((6, 3.0, 2.0), 800, 2.0)        # rim from behind right
        light((5, -7, -2), 70, 4)
        cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
        sc.collection.objects.link(cam)
        sc.camera = cam
        cam.data.sensor_fit, cam.data.sensor_height = "VERTICAL", 39.3
        cam.data.lens = 104
        for view, ang, up in (("front", 0, -.4), ("side", -28, -.3)):
            t = Vector((0, .1, -.55 if who != "vuma" else -.12))
            d = Vector((math.sin(math.radians(ang)) * 12, -math.cos(math.radians(ang)) * 12, up))
            cam.location = t + d
            cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
            ims = {}
            for ps in ("lit", "id"):
                for o in sc.objects:
                    if "kind" in o:
                        o.data.materials[0] = mat(o["kind"], ps)
                sc.view_settings.view_transform = "Standard" if ps == "lit" else "Raw"
                sc.eevee.taa_render_samples = 32 if ps == "lit" else 1
                sc.render.filter_size = 1.5 if ps == "lit" else 0.01
                sc.render.filepath = os.path.join(SRC, f"{who}_{view}_{ps}.png")
                bpy.ops.render.render(write_still=True)


main()
