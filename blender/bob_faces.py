"""Three cartoon face directions for the new Bob, on the CC0 MakeHuman base mesh.

  blender -b --factory-startup --python blender/bob_faces.py -- <out dir> [variant ...]

Writes <variant>_<view>.png and saves blender/bob_faces.blend.
Works in base-mesh units (decimetres, Y up, face towards +Z) and converts to
Blender metres (x, -z, y) at the end.
"""

import gzip
import json
import math
import os
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
MH = os.path.join(HERE, "makehuman")
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = args[0] if args else os.path.join(HERE, "..", "out", "blender", "faces")
os.makedirs(OUT, exist_ok=True)

# Shapes shared by all three: slim young Kenyan man, long face, high cheekbones, full lips.
COMMON = {
    "macro/african-male-young": 1.0,
    "macro/universal-male-young-averagemuscle-minweight": 0.4,
    "macro/universal-male-young-averagemuscle-averageweight": 0.6,
    "head/head-oval": 0.4,
    "head/head-scale-vert-incr": 0.25,
    "*cheek/{s}-cheek-bones-incr": 0.6,
    "mouth/mouth-trans-backward": 0.5,
    "mouth/mouth-scale-depth-decr": 0.5,
    "mouth/mouth-scale-vert-decr": 0.5,
    "mouth/mouth-scale-horiz-incr": 0.4,
    "nose/nose-width2-incr": 0.2,
}
VARIANTS = {
    # soft, appealing, rounded planes, big calm eyes
    "A_soft": dict(
        shapes={"head/head-round": 0.3, "chin/chin-width-decr": 0.3, "nose/nose-scale-vert-decr": 0.6, "nose/nose-hump-decr": 0.4,
                "nose/nose-point-up": 0.5, "neck/neck-scale-horiz-decr": 0.5, "mouth/mouth-angles-up": 0.7, "expression/eye-left-opened-up": 0.8, "expression/eye-right-opened-up": 0.8,
                "*eyes/{s}-eye-height2-incr": 0.8},
        eye=1.55, wide=1.10, tall=1.06, jaw=0.90, crown=1.06, neck=0.80, soften=10, brow=(0.036, 0.001, 0.0125), rise=1.32),
    # exaggerated silhouette: long egg head, huge eyes, small chin, thin neck
    "B_bold": dict(
        shapes={"chin/chin-width-decr": 0.6, "chin/chin-height-incr": 0.3, "nose/nose-scale-vert-incr": 0.3,
                "nose/nose-volume-incr": 0.8, "nose/nose-hump-decr": 0.5, "*ears/{s}-ear-scale-incr": 0.8,
                "neck/neck-scale-horiz-decr": 0.8, "mouth/mouth-scale-horiz-incr": 0.9, "mouth/mouth-angles-up": 0.9, "expression/eye-left-opened-up": 1.0, "expression/eye-right-opened-up": 1.0,
                "*eyes/{s}-eye-height2-incr": 0.8},
        eye=1.80, wide=1.06, tall=1.22, jaw=0.76, crown=1.12, neck=0.62, soften=14, brow=(0.044, 0.003, 0.016), rise=1.30),
    # sharp and serious: narrow eyes, hard jaw and cheekbones, low angled brows
    "C_sharp": dict(
        shapes={"*cheek/{s}-cheek-bones-incr": 1.0, "*cheek/{s}-cheek-volume-decr": 0.7, "chin/chin-bones-incr": 0.8,
                "chin/chin-prominent-incr": 0.5, "chin/chin-triangle": 0.5, "nose/nose-scale-vert-incr": 0.3,
                "nose/nose-width1-decr": 0.5, "nose/nose-greek-incr": 0.3, "*eyes/{s}-eye-corner2-up": 0.8,
                "neck/neck-scale-horiz-decr": 0.4, "expression/eye-left-opened-up": 0.35, "expression/eye-right-opened-up": 0.35},
        eye=1.36, wide=1.0, tall=1.10, jaw=0.94, crown=1.0, neck=0.80, soften=3, brow=(0.040, -0.0045, 0.0125), rise=1.12),
}


def load_base():
    verts, faces = [], []
    group = None
    for line in open(os.path.join(MH, "base.obj")):
        if line.startswith("v "):
            verts.append(Vector(map(float, line.split()[1:4])))
        elif line.startswith("g "):
            group = line.split()[1]
        elif line.startswith("f "):
            faces.append((group, tuple(int(t.split("/")[0]) - 1 for t in line.split()[1:])))
    return verts, faces


def add_target(verts, name, weight):
    with gzip.open(os.path.join(MH, "targets", name + ".target.gz"), "rt") as fh:
        for line in fh:
            p = line.split()
            if len(p) == 4 and p[0][0] != "#":
                verts[int(p[0])] += weight * Vector(map(float, p[1:]))


def uv_faces(layer):
    with gzip.open(os.path.join(MH, "uv_layers", layer + ".json.gz"), "rt") as fh:
        return {int(k) for k in json.load(fh)}


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def fit_sphere(points):
    """Centre and radius of a ball from its (possibly partial) shell."""
    import numpy as np
    p = np.array([tuple(v) for v in points])
    a = np.c_[2 * p, np.ones(len(p))]
    s = np.linalg.lstsq(a, (p ** 2).sum(1), rcond=None)[0]
    return Vector(s[:3]), math.sqrt(s[3] + (s[:3] ** 2).sum())


def b(v):
    """Base-mesh decimetres to Blender metres."""
    return Vector((v.x, -v.z, v.y)) * 0.1


def material(name, color, rough, sss=0.0, coat=0.0, bump=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Subsurface Weight"].default_value = sss
    p.inputs["Subsurface Radius"].default_value = (0.012, 0.004, 0.002)
    p.inputs["Subsurface Scale"].default_value = 1.0
    p.inputs["Coat Weight"].default_value = coat
    if bump:
        scale, strength = bump
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        k = nt.nodes.new("ShaderNodeBump")
        k.inputs["Strength"].default_value = strength
        k.inputs["Distance"].default_value = 0.002
        nt.links.new(n.outputs["Fac"], k.inputs["Height"])
        nt.links.new(k.outputs["Normal"], p.inputs["Normal"])
    return m


def mesh_object(name, verts, faces, mats, parent, index=None, subdiv=0):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    for i, poly in enumerate(me.polygons):
        poly.use_smooth = True
        if index:
            poly.material_index = index[i]
    ob = bpy.data.objects.new(name, me)
    ob.parent = parent
    bpy.context.scene.collection.objects.link(ob)
    if subdiv:
        mod = ob.modifiers.new("Subdivision", "SUBSURF")
        mod.levels = mod.render_levels = subdiv
    return ob


def ball(name, centre, radius, mats, parent, forward):
    """Eyeball: iris and pupil are rings of faces around the forward axis."""
    seg, rings = 48, 48
    q = Vector((0, 0, 1)).rotation_difference(forward)
    verts = [centre + q @ (Vector((math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t))) * radius)
             for t in (math.pi * r / rings for r in range(rings + 1)) for a in (2 * math.pi * s / seg for s in range(seg))]
    faces, idx = [], []
    for r in range(rings):
        for s in range(seg):
            n = (s + 1) % seg
            faces.append((r * seg + s, (r + 1) * seg + s, (r + 1) * seg + n, r * seg + n))
            idx.append(2 if r < 4 else 1 if r < 9 else 0)
    return mesh_object(name, verts, faces, mats, parent, idx)


BASE, FACES = load_base()
LIPS = uv_faces("lips_solid")
MATS = None


def build(name, spec, offset):
    v = [p.copy() for p in BASE]
    shapes = {**COMMON, **spec["shapes"]}
    for key, w in shapes.items():
        for s in ("l", "r") if key[0] == "*" else ("",):
            add_target(v, key.lstrip("*").format(s=s), w)

    members = {}
    for g, f in FACES:
        members.setdefault(g, set()).update(f)
    mean = lambda g: sum((v[i] for i in members[g]), Vector()) / len(members[g])
    neck_y, head = mean("joint-neck").y, mean("joint-head")
    top = max(v[i].y for i in members["body"])
    chin = head.y - 0.55

    # cartoon push: whole-head proportions first
    for p in v:
        k = smooth(neck_y - 0.1, chin + 0.1, p.y)  # 0 on the body, 1 on the head
        if k > 0:
            up = smooth(chin, top, p.y)
            width = spec["wide"] * (spec["jaw"] + (spec["crown"] - spec["jaw"]) * smooth(0.05, 0.6, up))
            p.x *= 1 + k * (width - 1)
            p.y += k * (p.y - chin) * (spec["tall"] - 1) if p.y > chin else 0
        n = math.exp(-(((p.y - (neck_y + 0.25)) / 0.42) ** 2))  # neck band
        if abs(p.x) < 0.9:
            p.x *= 1 + n * (1 - k) * (spec["neck"] - 1)

    # then grow the eyes, dragging the lids and sockets along
    eyes = []
    for side in ("l", "r"):
        c, r = fit_sphere([v[i] for i in members[f"helper-{side}-eye"]])
        for p in v:
            d = (p - c).length
            p += (p - c) * (spec["eye"] - 1) * math.exp(-((d / (r * 2.6)) ** 2.5))
        eyes.append((fit_sphere([v[i] for i in members[f"helper-{side}-eye"]])))

    # simplify the planes: relax the skin everywhere except eyes, nose, mouth and ears
    near = {}
    for g, f in FACES:
        if g == "body":
            for a, c in zip(f, f[1:] + f[:1]):
                near.setdefault(a, set()).add(c)
                near.setdefault(c, set()).add(a)
    mouth = mean("joint-mouth")
    ear_x = 0.80 * max(abs(v[i].x) for i in members["body"] if v[i].y > chin + 0.4)
    mask = {}
    for i in near:
        p = v[i]
        if p.y < neck_y or abs(p.x) > ear_x and p.z < 0.75:
            continue
        w = 1.0
        for c, r in eyes:
            w *= 1 - math.exp(-(((p - c).length / (r * 1.7)) ** 4))
        w *= 1 - math.exp(-((Vector((p.x, (p.y - mouth.y + 0.05) * 1.6, 0)).length / 0.42) ** 4)) if p.z > 0.6 else 1
        w *= 1 - 0.75 * math.exp(-((Vector((p.x * 1.4, p.y - (mouth.y + eyes[0][0].y) / 2, 0)).length / 0.32) ** 4)) if p.z > 0.6 else 1
        mask[i] = w
    for _ in range(spec["soften"]):
        new = {i: v[i].lerp(sum((v[k] for k in near[i]), Vector()) / len(near[i]), 0.45 * w) for i, w in mask.items()}
        for i, p in new.items():
            v[i] = p
    top = max(v[i].y for i in members["body"])

    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    root.location.x = offset

    # skin, lips, hoodie-coloured shoulders
    cut, collar = neck_y - 1.9, neck_y + 0.02
    faces, idx = [], []
    for i, (g, f) in enumerate(FACES):
        if g != "body" or min(v[k].y for k in f) < cut or max(abs(v[k].x) for k in f) > 2.3:
            continue
        faces.append(f)
        idx.append(1 if i in LIPS else 0)
    used = sorted({k for f in faces for k in f})
    remap = {k: n for n, k in enumerate(used)}
    pts = [b(v[k]) for k in used]
    tris = [tuple(remap[k] for k in f) for f in faces]
    low = [max(pts[k].z for k in f) < neck_y * 0.1 - 0.045 for f in tris]  # hidden under the hoodie
    whole = bpy.data.meshes.new("tmp")
    whole.from_pydata(pts, [], tris)
    normals = [n.vector.copy() for n in whole.vertex_normals]
    skin = mesh_object(name + "_skin", pts, [f for f, h in zip(tris, low) if not h], [MATS["skin"], MATS["lips"]], root, [m for m, h in zip(idx, low) if not h], 2)

    # hoodie: shoulders pushed off the body, plus a soft collar roll
    hood = [t for t in tris if max(pts[k].z for k in t) < collar * 0.1 - 0.010]
    hu = sorted({k for t in hood for k in t})
    hm = {k: n for n, k in enumerate(hu)}
    mesh_object(name + "_hoodie", [pts[k] + normals[k] * 0.016 for k in hu], [tuple(hm[k] for k in t) for t in hood], [MATS["cloth"]], root, None, 2)
    nk = [p for p in pts if abs(p.z - neck_y * 0.1) < 0.02 and abs(p.x) < 0.09]
    cx, cy = 0.0, (min(p.y for p in nk) + max(p.y for p in nk)) / 2
    rx, ry = max(abs(p.x) for p in nk) + 0.016, (max(p.y for p in nk) - min(p.y for p in nk)) / 2 + 0.014
    ring = []
    for a in range(48):
        t = 2 * math.pi * a / 48
        fold = 1 + 0.05 * math.sin(3 * t + 0.6)
        mid = Vector((cx + rx * math.cos(t), cy + ry * math.sin(t), neck_y * 0.1 - 0.014 + 0.024 * math.sin(t)))
        out = Vector((math.cos(t), math.sin(t), 0))
        ring += [mid + out * (0.013 + 0.016 * max(0, math.sin(t))) * fold * (math.cos(u) - 0.5 * math.sin(u)) + Vector((0, 0, 0.026 * fold * math.sin(u))) for u in (2 * math.pi * j / 12 for j in range(12))]
    mesh_object(name + "_collar", ring, [(a * 12 + j, ((a + 1) % 48) * 12 + j, ((a + 1) % 48) * 12 + (j + 1) % 12, a * 12 + (j + 1) % 12) for a in range(48) for j in range(12)], [MATS["cloth"]], root, None, 1)

    # close-cropped hair: painted on the scalp with a soft hairline
    ey = eyes[0][0].y
    line = ey + 0.50 * (top - ey)
    ear_top = ey + 0.12
    hair_w = {}
    attr = skin.data.attributes.new("hair", "FLOAT", "POINT")
    for n, k in enumerate(used):
        p = v[k]
        # the hairline drops from the forehead to the ear, then to the nape
        side_t = smooth(1.15, 0.35, p.z)
        limit = line + (ear_top - line) * side_t if p.z > 0.35 else ear_top + (neck_y + 0.62 - ear_top) * smooth(0.35, -0.15, p.z)
        h = smooth(limit - 0.03, limit + 0.05, p.y)
        if abs(p.x) > ear_x and p.y < ear_top + 0.12 and 0.0 < p.z < 0.75:
            h = 0
        hair_w[k] = h
    for _ in range(5):  # soften the mesh-shaped steps in the hairline
        hair_w = {k: 0.4 * h + 0.6 * sum(hair_w.get(q, h) for q in near[k]) / len(near[k]) for k, h in hair_w.items()}
    for n, k in enumerate(used):
        attr.data[n].value = smooth(0.25, 0.75, hair_w[k])

    # eyes and brows
    bvh = BVHTree.FromPolygons(pts, tris)
    length, tilt, thick = spec["brow"]
    for side in ("l", "r"):
        c, r = fit_sphere([v[i] for i in members[f"helper-{side}-eye"]])
        c, r = b(c), r * 0.1
        sx = 1 if c.x > 0 else -1
        ball(f"{name}_eye_{side}", c, r * 0.985, [MATS["white"], MATS["iris"], MATS["pupil"]], root, Vector((-0.03 * sx, -1, -0.02)).normalized())
        rows = []
        for j in range(13):
            t = j / 12
            x = c.x + sx * (-0.45 * length + t * length)
            z = c.z + r * spec["rise"] + 0.006 * math.sin(math.pi * min(1, t * 1.15)) + tilt * (1 - 2 * t) - 0.004 * t
            hit = bvh.ray_cast(Vector((x, -0.4, z)), Vector((0, 1, 0)))
            if hit[0] is None:
                continue
            h = thick * (0.55 + 0.45 * math.sin(math.pi * min(1, 0.25 + t * 0.6))) * (1 - 0.65 * t ** 3) / 2
            n = hit[1] if hit[1].y < 0 else -hit[1]
            rows.append([hit[0] + n * (0.0035 * math.sin(u) - 0.0005) + Vector((0, 0, h * math.cos(u))) for u in (2 * math.pi * q / 10 for q in range(10))])
        flat = [p for row in rows for p in row]
        quads = [(a * 10 + q, (a + 1) * 10 + q, (a + 1) * 10 + (q + 1) % 10, a * 10 + (q + 1) % 10) for a in range(len(rows) - 1) for q in range(10)]
        quads += [tuple(range(10)), tuple(range(len(flat) - 10, len(flat)))]
        mesh_object(f"{name}_brow_{side}", flat, quads, [MATS["hair"]], root, None, 1)
    return root, Vector((offset, b(head).y - 0.02, (chin * 0.1 + top * 0.1) / 2 - 0.02))


# ---------- scene ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
MATS = {
    "skin": material("Bob skin", (0.135, 0.054, 0.027), 0.55, 0.15),
    "lips": material("Bob lips", (0.125, 0.047, 0.027), 0.48, 0.15),
    "hair": material("Bob hair", (0.008, 0.007, 0.007), 0.85, bump=(900, 0.8)),
    "cloth": material("Bob hoodie", (0.018, 0.018, 0.021), 0.9, bump=(500, 0.4)),
    "white": material("Eye white", (0.78, 0.74, 0.69), 0.12, coat=0.6),
    "iris": material("Eye iris", (0.07, 0.025, 0.009), 0.12, coat=1.0),
    "pupil": material("Eye pupil", (0.002, 0.002, 0.002), 0.08, coat=1.0),
}
nt = MATS["skin"].node_tree  # hair is a painted mask on the skin material
pr = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
at = nt.nodes.new("ShaderNodeAttribute")
at.attribute_name = "hair"
mix = nt.nodes.new("ShaderNodeMix")
mix.data_type = "RGBA"
cols = [s for s in mix.inputs if s.type == "RGBA"]
cols[0].default_value = pr.inputs["Base Color"].default_value
cols[1].default_value = (0.010, 0.008, 0.008, 1)
nt.links.new(at.outputs["Fac"], next(s for s in mix.inputs if s.type == "VALUE"))
nt.links.new(next(s for s in mix.outputs if s.type == "RGBA"), pr.inputs["Base Color"])
rough = nt.nodes.new("ShaderNodeMapRange")
rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = 0.55, 0.95
nt.links.new(at.outputs["Fac"], rough.inputs["Value"])
nt.links.new(rough.outputs["Result"], pr.inputs["Roughness"])
noise = nt.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 1100
bump = nt.nodes.new("ShaderNodeBump")
bump.inputs["Distance"].default_value = 0.0025
nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
nt.links.new(at.outputs["Fac"], bump.inputs["Strength"])
nt.links.new(bump.outputs["Normal"], pr.inputs["Normal"])
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 24
scene.eevee.use_raytracing = True
scene.render.resolution_x, scene.render.resolution_y = 480, 600
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (0.30, 0.33, 0.38, 1)
bg.inputs[1].default_value = 0.55

views = {"front": (0, -1, 0.02), "three_quarter": (0.72, -0.72, 0.05), "side": (1, 0, 0.02)}
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
cam.data.lens = 70
scene.collection.objects.link(cam)
scene.camera = cam
lights = []
for nm, pos, power, size, col in (("key", (-0.9, -1.3, 0.8), 34, 0.7, (1, 0.86, 0.72)), ("fill", (1.3, -0.9, 0.1), 10, 1.2, (0.7, 0.8, 1)), ("rim", (0.7, 1.1, 0.9), 46, 0.5, (1, 0.72, 0.5))):
    d = bpy.data.lights.new(nm, "AREA")
    d.energy, d.size, d.color = power, size, col
    lo = bpy.data.objects.new(nm, d)
    scene.collection.objects.link(lo)
    lights.append((lo, Vector(pos)))

roots = {}
for i, (nm, spec) in enumerate(VARIANTS.items()):
    if not args[1:] or nm in args[1:]:
        roots[nm] = build(nm, spec, i * 1.0)
for nm, (root, mid) in roots.items():
    for other, (r2, _) in roots.items():
        for o in r2.children:
            o.hide_render = other != nm
    for view, d in views.items():
        cam.location = mid + Vector(d).normalized() * 0.92
        cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
        # lights turn with the camera so every view is lit alike
        turn = math.atan2(d[0], -d[1])
        for lo, p in lights:
            q = Vector((p.x * math.cos(turn) - p.y * math.sin(turn), p.x * math.sin(turn) + p.y * math.cos(turn), p.z))
            lo.location = mid + q
            lo.rotation_euler = (-q).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(OUT, f"{nm}_{view}.png")
        bpy.ops.render.render(write_still=True)
for root, _ in roots.values():
    for o in root.children:
        o.hide_render = False
# open on the three faces, coloured, seen from the front
centre = sum((m for _, m in roots.values()), Vector()) / len(roots)
for screen in bpy.data.screens:
    for area in screen.areas:
        for sp in area.spaces:
            if sp.type == "VIEW_3D":
                sp.shading.type = "MATERIAL"
                sp.overlay.show_overlays = False
                rv = sp.region_3d
                rv.view_perspective = "PERSP"
                rv.view_location, rv.view_distance = centre, 3.2
                rv.view_rotation = Vector((0, 1, 0)).to_track_quat("-Z", "Y")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "bob_faces.blend"))
print("FACES", list(roots))
