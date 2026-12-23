"""Build Bob: mixed A + C face, full body, clothes, skeleton, two hats.

  blender -b --factory-startup --python blender/bob_build.py

Saves blender/bob_rig.blend. Collection "Bob" holds everything; "Marvin" and
"Fedora" are child collections, show one at a time. Bob faces -Y, feet at z = 0.
"""

import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bob_lib import MH, add_target, fit_sphere, load_base, material, smooth, uv_faces  # noqa: E402

HEIGHT = 1.80
SHAPES = {
    "macro/african-male-young": 1.0,
    "macro/universal-male-young-averagemuscle-minweight": 0.55,
    "macro/universal-male-young-averagemuscle-averageweight": 0.45,
    "head/head-oval": 0.4, "head/head-scale-vert-incr": 0.2, "head/head-back-scale-depth-decr": 0.5,
    "*cheek/{s}-cheek-bones-incr": 0.8, "*cheek/{s}-cheek-volume-decr": 0.3,
    "chin/chin-bones-incr": 0.45, "chin/chin-prominent-incr": 0.35, "chin/chin-triangle": 0.3,
    "nose/nose-scale-vert-decr": 0.2, "nose/nose-hump-decr": 0.2, "nose/nose-point-up": 0.2, "nose/nose-width1-decr": 0.25,
    "nose/nose-width2-incr": 0.2,
    "mouth/mouth-trans-backward": 0.5, "mouth/mouth-scale-depth-decr": 0.5, "mouth/mouth-scale-vert-decr": 0.4,
    "mouth/mouth-scale-horiz-incr": 0.4, "mouth/mouth-angles-up": 0.4,
    "*eyes/{s}-eye-height2-incr": 0.5, "*eyes/{s}-eye-corner2-up": 0.4,
    "expression/eye-left-opened-up": 0.6, "expression/eye-right-opened-up": 0.6,
    "neck/neck-scale-horiz-decr": 0.4,
    "*hands/{s}-hand-scale-incr": 0.35, "*hands/{s}-hand-fingers-length-incr": 0.3,
}
EYE, WIDE, TALL, JAW, CROWN, NECK, SOFTEN = 1.46, 1.02, 1.07, 0.94, 0.99, 0.84, 6
HEAD = 1.13
BROW = (0.038, -0.0012, 0.0125, 1.22)  # length, tilt, thickness, height above the eye

V, FACES = load_base()
LIPS = uv_faces("lips_solid")
for key, w in SHAPES.items():
    for s in ("l", "r") if key[0] == "*" else ("",):
        add_target(V, key.lstrip("*").format(s=s), w)

GROUP = {}
for g, f in FACES:
    GROUP.setdefault(g, set()).update(f)


def joint(name):
    ids = GROUP["joint-" + name]
    return sum((V[i] for i in ids), Vector()) / len(ids)


# ---------- cartoon push (base-mesh units: decimetres, Y up, +Z front) ----------
neck_y, head = joint("neck").y, joint("head")
chin = head.y - 0.55
top = max(V[i].y for i in GROUP["body"])
for p in V:
    k = smooth(neck_y - 0.1, chin + 0.1, p.y) if abs(p.x) < 1.4 else 0
    if k > 0:
        up = smooth(chin, top, p.y)
        p.x *= 1 + k * (WIDE * (JAW + (CROWN - JAW) * smooth(0.05, 0.6, up)) - 1)
        if p.y > chin:
            p.y += k * (p.y - chin) * (TALL - 1)
    if abs(p.x) < 0.9:
        p.x *= 1 + math.exp(-(((p.y - (neck_y + 0.25)) / 0.42) ** 2)) * (1 - k) * (NECK - 1)
pivot = Vector((0, neck_y + 0.1, joint("neck").z))
for p in V:  # a touch more head than real life
    k = smooth(neck_y - 0.1, chin + 0.2, p.y) if abs(p.x) < 1.4 else 0
    p += (p - pivot) * (HEAD - 1) * k
chin = pivot.y + (chin - pivot.y) * HEAD
EYES = {}
for side in ("l", "r"):
    c, r = fit_sphere([V[i] for i in GROUP[f"helper-{side}-eye"]])
    for p in V:
        d = (p - c).length
        if d < r * 9:
            p += (p - c) * (EYE - 1) * math.exp(-((d / (r * 2.6)) ** 2.5))
    EYES[side] = fit_sphere([V[i] for i in GROUP[f"helper-{side}-eye"]])

near = {}
for g, f in FACES:
    if g in ("body", "helper-tights"):
        for a, c in zip(f, f[1:] + f[:1]):
            near.setdefault(a, set()).add(c)
            near.setdefault(c, set()).add(a)
mouth = joint("mouth")
ear_x = 0.80 * max(abs(V[i].x) for i in GROUP["body"] if V[i].y > chin + 0.4)
mask = {}
for i in GROUP["body"]:
    p = V[i]
    if p.y < neck_y or abs(p.x) > ear_x and p.z < 0.75:
        continue
    w = 1.0
    for c, r in EYES.values():
        w *= 1 - math.exp(-(((p - c).length / (r * 1.7)) ** 4))
    if p.z > 0.6:
        w *= 1 - math.exp(-((Vector((p.x, (p.y - mouth.y + 0.05) * 1.6, 0)).length / 0.42) ** 4))
        w *= 1 - 0.75 * math.exp(-((Vector((p.x * 1.4, p.y - (mouth.y + EYES["l"][0].y) / 2, 0)).length / 0.32) ** 4))
    mask[i] = w
for _ in range(SOFTEN):
    new = {i: V[i].lerp(sum((V[k] for k in near[i]), Vector()) / len(near[i]), 0.45 * w) for i, w in mask.items()}
    for i, p in new.items():
        V[i] = p

# ---------- to Blender metres ----------
top = max(V[i].y for i in GROUP["body"])
low = min(V[i].y for i in GROUP["body"])
K = (HEIGHT - 0.02) / (top - low)


def m(v):
    return Vector((v.x, -v.z, v.y - low)) * K + Vector((0, 0, 0.02))


P = [m(v) for v in V]
NECK_Z, CHIN_Z, TOP_Z = m(Vector((0, neck_y, 0))).z, m(Vector((0, chin, 0))).z, HEIGHT
jt = lambda n: m(joint(n))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bob = bpy.data.collections.new("Bob")
scene.collection.children.link(bob)
hats = {}
for n in ("Marvin", "Fedora"):
    hats[n] = bpy.data.collections.new(n)
    bob.children.link(hats[n])

# ---------- skeleton ----------
RIG = json.load(open(os.path.join(MH, "rigs", "rig.default.json")))
WEIGHTS = json.load(open(os.path.join(MH, "rigs", "weights.default.json")))["weights"]


def spot(d):
    if d["strategy"] == "CUBE":
        ids = GROUP[d["cube_name"]]
    elif d["strategy"] == "VERTEX":
        ids = [d["vertex_index"]]
    else:
        ids = d["vertex_indices"]
    return sum((P[i] for i in ids), Vector()) / len(ids)


arm = bpy.data.armatures.new("Bob_rig")
rig = bpy.data.objects.new("Bob_rig", arm)
bob.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for n, d in RIG.items():
    e = arm.edit_bones.new(n)
    e.head, e.tail = spot(d["head"]), spot(d["tail"])
    if (e.tail - e.head).length < 0.002:
        e.tail = e.head + Vector((0, 0, 0.01))
    e.roll = d["roll"]
for n, d in RIG.items():
    if d.get("parent"):
        arm.edit_bones[n].parent = arm.edit_bones[d["parent"]]
for s, l in (("L", "l"), ("R", "r")):  # one bone for the front of the shoe
    ball = sum((jt(f"{l}-toe-{i}-1") for i in range(1, 6)), Vector()) / 5
    e = arm.edit_bones.new("toes." + s)
    d = ball - jt(f"{l}-ankle")
    e.head, e.tail = ball, ball + Vector((d.x, d.y, 0)).normalized() * 0.07
    e.parent = arm.edit_bones["foot." + s]
bpy.ops.object.mode_set(mode="OBJECT")
arm.display_type = "STICK"
rig.show_in_front = True

VW = {}
for bone, rows in WEIGHTS.items():
    for i, w in rows:
        VW.setdefault(i, []).append((bone, w))
tree = KDTree(len(GROUP["body"]))
for i in GROUP["body"]:
    tree.insert(P[i], i)
tree.balance()


def nearest_weights(p):
    return VW[tree.find(p)[1]]


def add(name, verts, faces, mats, weights, index=None, subdiv=0, col=bob):
    """Skinned mesh. `weights` is a bone name or one [(bone, weight)] list per vertex."""
    me = bpy.data.meshes.new(name)
    assert all(len(set(f)) == len(f) for f in faces), name + ': face uses a vertex twice'
    me.from_pydata(verts, [], faces)
    for x in mats:
        me.materials.append(x)
    for i, poly in enumerate(me.polygons):
        poly.use_smooth = True
        if index:
            poly.material_index = index[i]
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    if isinstance(weights, str):
        weights = [[(weights, 1.0)]] * len(verts)
    groups = {}
    for i, rows in enumerate(weights):
        total = sum(w for _, w in rows) or 1
        for bone, w in rows:
            if bone not in groups:
                groups[bone] = ob.vertex_groups.new(name=bone)
            groups[bone].add([i], w / total, "REPLACE")
    ob.parent = rig
    ob.modifiers.new("Rig", "ARMATURE").object = rig
    if subdiv:
        mod = ob.modifiers.new("Subdivision", "SUBSURF")
        mod.levels, mod.render_levels = 1, subdiv
    return ob


def part(ids_faces, pos):
    used = sorted({k for f in ids_faces for k in f})
    re = {k: n for n, k in enumerate(used)}
    return used, [pos[k] for k in used], [tuple(re[k] for k in f) for f in ids_faces], [VW[k] for k in used]


def tube_ring(points, r, seg=10):
    """Closed tube through a loop of points."""
    n = len(points)
    mid = sum(points, Vector()) / n
    verts = []
    for i, p in enumerate(points):
        t = (points[(i + 1) % n] - points[i - 1]).normalized()
        out = (p - mid)
        out = (out - t * out.dot(t)).normalized()
        up = t.cross(out)
        verts += [p + (out * math.cos(a) + up * math.sin(a)) * r for a in (2 * math.pi * j / seg for j in range(seg))]
    return verts, [(i * seg + j, ((i + 1) % n) * seg + j, ((i + 1) % n) * seg + (j + 1) % seg, i * seg + (j + 1) % seg) for i in range(n) for j in range(seg)]


# ---------- materials ----------
M = {
    "skin": material("Bob skin", (0.135, 0.054, 0.027), 0.55, 0.15),
    "lips": material("Bob lips", (0.125, 0.047, 0.027), 0.48, 0.15),
    "brow": material("Bob brows", (0.008, 0.007, 0.007), 0.85),
    "hoodie": material("Bob hoodie", (0.022, 0.022, 0.026), 0.92, bump=(500, 0.4)),
    "rib": material("Bob ribbing", (0.016, 0.016, 0.019), 0.95, bump=(700, 0.5)),
    "string": material("Bob strings", (0.62, 0.58, 0.50), 0.8),
    "denim": material("Bob trousers", (0.045, 0.055, 0.085), 0.88, bump=(800, 0.35)),
    "marvin": material("Bob marvin", (0.020, 0.021, 0.027), 0.97, bump=(420, 0.6)),
    "white": material("Eye white", (0.78, 0.74, 0.69), 0.12, coat=0.6),
    "iris": material("Eye iris", (0.07, 0.025, 0.009), 0.12, coat=1.0),
    "pupil": material("Eye pupil", (0.002, 0.002, 0.002), 0.08, coat=1.0),
    "bead_r": material("Bead red", (0.26, 0.014, 0.012), 0.38),
    "bead_w": material("Bead bone", (0.46, 0.36, 0.23), 0.42),
    "band": material("Woven band", (0.23, 0.12, 0.05), 0.85, bump=(1500, 0.8)),
    "felt": material("Hat felt", (0.105, 0.062, 0.036), 0.95, bump=(900, 0.35)),
    "ribbon": material("Hat ribbon", (0.020, 0.013, 0.011), 0.6),
    "leather": material("Sneaker leather", (0.72, 0.71, 0.68), 0.45),
    "rubber": material("Sneaker sole", (0.58, 0.56, 0.52), 0.7),
    "tab": material("Sneaker tab", (0.030, 0.032, 0.040), 0.6),
    "lace": material("Sneaker laces", (0.80, 0.79, 0.76), 0.85),
    "bead_k": material("Bead black", (0.01, 0.01, 0.01), 0.3),
}
nt = M["skin"].node_tree  # close-cropped hair is a painted mask on the skin
pr = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
at = nt.nodes.new("ShaderNodeAttribute")
at.attribute_name = "hair"
mix = nt.nodes.new("ShaderNodeMix")
mix.data_type = "RGBA"
cols = [s for s in mix.inputs if s.type == "RGBA"]
cols[0].default_value, cols[1].default_value = pr.inputs["Base Color"].default_value, (0.010, 0.008, 0.008, 1)
nt.links.new(at.outputs["Fac"], next(s for s in mix.inputs if s.type == "VALUE"))
nt.links.new(next(s for s in mix.outputs if s.type == "RGBA"), pr.inputs["Base Color"])
rough = nt.nodes.new("ShaderNodeMapRange")
rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = 0.55, 0.95
nt.links.new(at.outputs["Fac"], rough.inputs["Value"])
nt.links.new(rough.outputs["Result"], pr.inputs["Roughness"])
noise, bump = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeBump")
noise.inputs["Scale"].default_value = 1100
bump.inputs["Distance"].default_value = 0.0025
nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
nt.links.new(at.outputs["Fac"], bump.inputs["Strength"])
nt.links.new(bump.outputs["Normal"], pr.inputs["Normal"])

# ---------- skin: head, neck and hands (the rest is under clothes) ----------
main = {i: max(rows, key=lambda r: r[1])[0] for i, rows in VW.items()}
hand = ("wrist", "metacarpal", "finger", "lowerarm02")
shown = lambda i: main[i].startswith(hand) or P[i].z > NECK_Z - 0.07 and abs(P[i].x) < 0.13
fs, idx = [], []
for i, (g, f) in enumerate(FACES):
    if g == "body" and all(shown(k) for k in f):
        fs.append(f)
        idx.append(1 if i in LIPS else 0)
used, pts, tris, wts = part(fs, P)
skin = add("Bob_skin", pts, tris, [M["skin"], M["lips"]], wts, idx, 2)

ey = EYES["l"][0].y
line, ear_top, hw = ey + 0.50 * (top - ey), ey + 0.12, {}
for k in used:
    p = V[k]
    if p.y < neck_y:
        hw[k] = 0
        continue
    limit = line + (ear_top - line) * smooth(1.15, 0.35, p.z) if p.z > 0.35 else ear_top + (neck_y + 0.62 - ear_top) * smooth(0.35, -0.15, p.z)
    hw[k] = 0 if abs(p.x) > ear_x and p.y < ear_top + 0.12 and 0 < p.z < 0.75 else smooth(limit - 0.03, limit + 0.05, p.y)
for _ in range(5):
    hw = {k: 0.4 * h + 0.6 * sum(hw.get(q, h) for q in near[k]) / len(near[k]) for k, h in hw.items()}
attr = skin.data.attributes.new("hair", "FLOAT", "POINT")
for n, k in enumerate(used):
    attr.data[n].value = smooth(0.25, 0.75, hw[k])

# face shapes for acting; deltas grow with the enlarged eyes
DELTA = {}
skin.shape_key_add(name="Basis")
for name, targets, gain in (("blink", ("eye-left-closure", "eye-right-closure"), EYE), ("smile", ("mouth-corner-puller",), 1.0),
                            ("brows_up", ("eyebrows-left-up", "eyebrows-right-up"), 1.0), ("worry", ("eyebrows-left-inner-up", "eyebrows-right-inner-up"), 1.0), ("mouth_open", ("mouth-open",), 1.0)):
    delta = [Vector() for _ in V]
    for t in targets:
        add_target(delta, "expression/" + t, gain)
    key = skin.shape_key_add(name=name)
    key.value = 0
    DELTA[name] = {k: Vector((delta[k].x, -delta[k].z, delta[k].y)) * K for k in used}
    for n, k in enumerate(used):
        key.data[n].co = pts[n] + Vector((delta[k].x, -delta[k].z, delta[k].y)) * K

# ---------- eyes and brows ----------
bvh = BVHTree.FromPolygons(pts, tris)
for side, s in (("l", "L"), ("r", "R")):
    c, r = m(EYES[side][0]), EYES[side][1] * K
    sx = 1 if c.x > 0 else -1
    q = Vector((0, 0, 1)).rotation_difference(Vector((-0.03 * sx, -1, -0.02)).normalized())
    n = 40
    vs = [c + q @ (Vector((math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t))) * r * 0.985)
          for t in (math.pi * i / n for i in range(n + 1)) for a in (2 * math.pi * j / n for j in range(n))]
    qs = [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n) for i in range(n) for j in range(n)]
    add("Bob_eye_" + s, vs, qs, [M["white"], M["iris"], M["pupil"]], "eye." + s, [2 if i < 3 else 1 if i < 7 else 0 for i in range(n) for _ in range(n)])
    length, tilt, thick, rise = BROW
    rows = []
    for j in range(13):
        t = j / 12
        x = c.x + sx * (t - 0.45) * length
        z = c.z + r * rise + 0.0055 * math.sin(math.pi * min(1, t * 1.15)) + tilt * (1 - 2 * t) - 0.004 * t
        hit = bvh.ray_cast(Vector((x, -0.5, z)), Vector((0, 1, 0)))
        if hit[0] is None:
            continue
        h = thick * (0.55 + 0.45 * math.sin(math.pi * min(1, 0.25 + t * 0.6))) * (1 - 0.65 * t ** 3) / 2
        nn = hit[1] if hit[1].y < 0 else -hit[1]
        rows.append([hit[0] + nn * (0.0032 * math.sin(u) - 0.0005) + Vector((0, 0, h * math.cos(u))) for u in (2 * math.pi * a / 10 for a in range(10))])
    vs = [p for row in rows for p in row]
    qs = [(a * 10 + b, (a + 1) * 10 + b, (a + 1) * 10 + (b + 1) % 10, a * 10 + (b + 1) % 10) for a in range(len(rows) - 1) for b in range(10)]
    add("Bob_brow_" + s, vs, qs + [tuple(range(10)), tuple(range(len(vs) - 10, len(vs)))], [M["brow"]], [nearest_weights(p) for p in vs], None, 1)
    ob = bpy.data.objects["Bob_brow_" + s]
    ob.shape_key_add(name="Basis")
    for name in ("brows_up", "worry"):
        key = ob.shape_key_add(name=name)
        key.value = 0
        for i, p in enumerate(vs):
            near3 = tree.find_n(p, 4)
            key.data[i].co = p + sum((DELTA[name].get(k, Vector()) for _, k, _ in near3), Vector()) / len(near3)

# ---------- clothes, cut from the smooth body suit that comes with the base mesh ----------
suit = [f for g, f in FACES if g == "helper-tights"]
tmp = bpy.data.meshes.new("tmp")
su, sp, st, _ = part(suit, P)
tmp.from_pydata(sp, [], st)
NORMAL = {k: n.vector.copy() for k, n in zip(su, tmp.vertex_normals)}
wrist = {s: jt(f"{s}-hand") for s in "lr"}
elbow = {s: jt(f"{s}-elbow") for s in "lr"}
hip_z, ankle_z = jt("l-upper-leg").z, jt("l-ankle").z
HEM = hip_z - 0.045


def cloth(select, offset, relax, level=None):
    fs = [f for f in suit if all(select(k) for k in f)]
    ids = {k for f in fs for k in f}
    pos = {k: P[k] + NORMAL[k] * offset(k) for k in ids}
    ring = {}
    for f in fs:
        for a, c in zip(f, f[1:] + f[:1]):
            ring.setdefault(a, set()).add(c)
            ring.setdefault(c, set()).add(a)
    for _ in range(relax):
        new = {k: p.lerp(sum((pos[q] for q in ring[k]), Vector()) / len(ring[k]), 0.4) for k, p in pos.items()}
        for k, p in new.items():  # never fall back into the body
            d = (p - P[k]).dot(NORMAL[k])
            floor = offset(k) * 0.7
            pos[k] = p + NORMAL[k] * (floor - d) if d < floor else p
    if level is not None:  # straight bottom edge
        count = {}
        for f in fs:
            for a, c in zip(f, f[1:] + f[:1]):
                count[frozenset((a, c))] = count.get(frozenset((a, c)), 0) + 1
        for k in {k for e, n in count.items() if n == 1 for k in e}:
            if pos[k].z < level + 0.11 and not is_arm(k):
                pos[k].z = level
    return fs, pos


is_arm = lambda k: main[k].startswith(("upperarm", "lowerarm", "wrist"))
is_leg = lambda k: main[k].startswith(("upperleg", "lowerleg", "foot"))


def along_arm(k):
    """Distance from the wrist back up the sleeve."""
    s = "l" if P[k].x > 0 else "r"
    return (P[k] - wrist[s]).dot((elbow[s] - wrist[s]).normalized())


def hoodie_offset(k):
    if is_arm(k):
        d = along_arm(k)
        return 0.009 if d < 0.03 else 0.017 + 0.010 * math.exp(-(((d - 0.075) / 0.035) ** 2))
    d = P[k].z - HEM
    return 0.027 if d < 0.03 else 0.026 + 0.012 * math.exp(-(((d - 0.09) / 0.05) ** 2))


fs, pos = cloth(lambda k: (along_arm(k) > -0.012 if is_arm(k) else P[k].z > HEM) and P[k].z < NECK_Z + 0.01, hoodie_offset, 5, HEM - 0.005)
# neck edge: a clean ring hidden inside the hood roll
nk = [P[i] for i in GROUP["body"] if abs(P[i].z - NECK_Z) < 0.02 and abs(P[i].x) < 0.1]
cy = (min(p.y for p in nk) + max(p.y for p in nk)) / 2
rx, ry = max(abs(p.x) for p in nk) + 0.010, (max(p.y for p in nk) - min(p.y for p in nk)) / 2 + 0.010
count = {}
for f in fs:
    for a, c in zip(f, f[1:] + f[:1]):
        count[frozenset((a, c))] = count.get(frozenset((a, c)), 0) + 1
for k in {k for e, n in count.items() if n == 1 for k in e}:
    if P[k].z > NECK_Z - 0.09 and not is_arm(k):
        t = math.atan2((pos[k].y - cy) / ry, pos[k].x / rx)
        pos[k] = Vector(((rx + 0.010) * math.cos(t), cy + (ry + 0.010) * math.sin(t), NECK_Z - 0.020 + 0.028 * math.sin(t)))
hu, hp, ht, hw_ = part(fs, pos)
rib = [1 if all((along_arm(k) < 0.045 if is_arm(k) else P[k].z < HEM + 0.045) for k in f) else 0 for f in fs]
hoodie = add("Bob_hoodie", hp, ht, [M["hoodie"], M["rib"]], hw_, rib, 2)
sol = hoodie.modifiers.new("Thickness", "SOLIDIFY")
sol.thickness, sol.offset = 0.004, -1

fs, pos = cloth(lambda k: not is_arm(k) and P[k].z < HEM + 0.09 and P[k].z > ankle_z - 0.02,
                lambda k: 0.004 + 0.006 * smooth(hip_z - 0.06, hip_z - 0.16, P[k].z) + 0.016 * smooth(hip_z - 0.15, ankle_z + 0.1, P[k].z), 6, ankle_z - 0.03)
_, tp, tt, tw = part(fs, pos)
trousers = add("Bob_trousers", tp, tt, [M["denim"]], tw, None, 2)
sol = trousers.modifiers.new("Thickness", "SOLIDIFY")
sol.thickness, sol.offset = 0.003, -1

# hood lying on the shoulders
body_bvh = BVHTree.FromPolygons(hp, ht)
vs, N, S = [], 56, 14
for a in range(N):
    t = 2 * math.pi * a / N
    back = max(0, math.sin(t))  # +Y is behind him
    mid = Vector((rx * math.cos(t), cy + ry * math.sin(t), NECK_Z - 0.018 + 0.028 * math.sin(t)))
    out = Vector((math.cos(t), math.sin(t), 0))
    wide, tall = 0.009 + 0.022 * back ** 2, 0.021 + 0.012 * back
    for j in range(S):
        u = 2 * math.pi * j / S
        vs.append(mid + out * (wide * (1 + math.cos(u)) - 0.45 * wide * math.sin(u)) + Vector((0, 0, tall * math.sin(u) - 0.05 * back ** 2 * (1 + math.cos(u)) / 2)))
qs = [(a * S + j, ((a + 1) % N) * S + j, ((a + 1) % N) * S + (j + 1) % S, a * S + (j + 1) % S) for a in range(N) for j in range(S)]
add("Bob_hood", vs, qs, [M["hoodie"]], [[("spine01", 0.75), ("neck01", 0.25)]] * len(vs), None, 1)

# drawstrings and front pocket sit on the hoodie surface
for sx in (-1, 1):
    vs = []
    for i in range(14):
        z = NECK_Z - 0.045 - 0.012 * i
        x = sx * (0.028 + 0.003 * math.sin(i * 0.5 + sx))
        hit = body_bvh.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)))
        c = (hit[0] or Vector((x, -0.12, z))) + Vector((0, -0.006, 0))
        r = 0.0045 if i > 11 else 0.0030
        vs += [c + Vector((math.cos(u) * r, math.sin(u) * r, 0)) for u in (2 * math.pi * j / 8 for j in range(8))]
    qs = [(i * 8 + j, i * 8 + (j + 1) % 8, (i + 1) * 8 + (j + 1) % 8, (i + 1) * 8 + j) for i in range(13) for j in range(8)]
    add(f"Bob_string_{'L' if sx > 0 else 'R'}", vs, qs + [tuple(range(8)), tuple(range(104, 112))], [M["string"]], [nearest_weights(p) for p in vs])
GX, GZ, vs = 13, 8, []
for i in range(GZ):
    v = i / (GZ - 1)
    for j in range(GX):
        u = 2 * j / (GX - 1) - 1
        x, z = u * (0.115 - 0.045 * smooth(0.35, 1, v)), HEM + 0.055 + 0.15 * v
        hit = body_bvh.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)))
        edge = min(1, 6 * (1 - abs(u)), 6 * v, 6 * (1 - v))
        vs.append((hit[0] or Vector((x, -0.1, z))) + Vector((0, -0.002 - 0.007 * edge, 0)))
add("Bob_pocket", vs, [(i * GX + j, i * GX + j + 1, (i + 1) * GX + j + 1, (i + 1) * GX + j) for i in range(GZ - 1) for j in range(GX - 1)], [M["hoodie"]], [nearest_weights(p) for p in vs], None, 2)

# bracelets on his left wrist: two strings of beads and a woven band, each lying on the skin
axis = (elbow["l"] - wrist["l"]).normalized()
side = axis.orthogonal().normalized()
arm_bvh = BVHTree.FromPolygons(P, [f for g, f in FACES if g == "body" and all(main[k].startswith(("wrist", "lowerarm", "metacarpal")) and P[k].x > 0 for k in f)])


def on_wrist(off, a, lift, lean=0.0):
    """Point on the wrist's surface at angle a, `off` metres up the arm."""
    d = Quaternion(axis, a) @ side
    c = wrist["l"] + axis * (off + lean * math.sin(a))
    hit = arm_bvh.ray_cast(c + d * 0.08, -d)
    return (hit[0] if hit[0] else c + d * 0.028) + d * lift, d


for n, (off, count, size, lean) in enumerate(((0.004, 34, 0.0030, 0.0035), (0.0125, 30, 0.0034, -0.0030))):
    vs, qs, ix = [], [], []
    for a in range(count):
        o, d = on_wrist(off, 2 * math.pi * a / count, size * 0.75, lean)
        base = len(vs)
        vs += [o + Vector((math.sin(t) * math.cos(f), math.sin(t) * math.sin(f), math.cos(t))) * size for t in (math.pi * i / 6 for i in range(7)) for f in (2 * math.pi * j / 8 for j in range(8))]
        qs += [(base + i * 8 + j, base + (i + 1) * 8 + j, base + (i + 1) * 8 + (j + 1) % 8, base + i * 8 + (j + 1) % 8) for i in range(6) for j in range(8)]
        ix += [((0, 0, 2, 0, 1, 2) if n == 0 else (2, 2, 1, 2, 2, 0))[a % 6]] * 48
    add(f"Bob_beads_{n}", vs, qs, [M["bead_r"], M["bead_w"], M["bead_k"]], [nearest_weights(p) for p in vs], ix)
vs, n = [], 48
for a in range(n):
    twist = 0.0004 * math.cos(math.pi * a)
    for off, lift in ((0.0190, 0.0003), (0.0192, 0.0022), (0.0225, 0.0028 + twist), (0.0258, 0.0022), (0.0260, 0.0003)):
        vs.append(on_wrist(off, 2 * math.pi * a / n, lift)[0])
add("Bob_band", vs, [(a * 5 + j, a * 5 + j + 1, ((a + 1) % n) * 5 + j + 1, ((a + 1) % n) * 5 + j) for a in range(n) for j in range(4)], [M["band"]], [nearest_weights(p) for p in vs], None, 1)

# ---------- marvin: ribbed knit cap with a rolled cuff ----------
hp_ = [P[i] for i in GROUP["body"] if P[i].z > CHIN_Z]
hf = [f for g, f in FACES if g == "body" and all(P[k].z > CHIN_Z for k in f) and max(abs(V[k].x) for k in f) < ear_x + 0.02]
_, a_, b_, _ = part(hf, P)
skull = BVHTree.FromPolygons(a_, b_)
eye_z = m(EYES["l"][0]).z
centre = Vector((0, (min(p.y for p in a_) + max(p.y for p in a_)) / 2, eye_z + 0.035))


def skull_radius(d):
    hit = skull.ray_cast(centre + d * 0.4, -d)
    return (hit[0] - centre).length if hit[0] else 0.09


NA, NE = 120, 30
radius = [[0.0] * NA for _ in range(NE + 1)]
edge = lambda a: (0.026 - 0.052 * (0.5 + 0.5 * math.sin(a)))  # front edge above the brows, lower at the nape
for i in range(NE + 1):
    for j in range(NA):
        a = 2 * math.pi * j / NA
        el = math.asin(max(-1, min(1, edge(a) / 0.1))) * (1 - i / NE) + math.pi / 2 * i / NE
        d = Vector((math.cos(el) * math.cos(a), math.cos(el) * math.sin(a), math.sin(el)))
        radius[i][j] = skull_radius(d)
for _ in range(6):
    radius = [[(radius[i][j] * 2 + radius[i][j - 1] + radius[i][(j + 1) % NA] + radius[max(0, i - 1)][j] + radius[min(NE, i + 1)][j]) / 6 for j in range(NA)] for i in range(NE + 1)]


def cap_point(i, j, lift):
    a = 2 * math.pi * j / NA
    el = math.asin(max(-1, min(1, edge(a) / 0.1))) * (1 - i / NE) + math.pi / 2 * i / NE
    d = Vector((math.cos(el) * math.cos(a), math.cos(el) * math.sin(a), math.sin(el)))
    slouch = 0.022 * smooth(0.45, 1, i / NE)
    return centre + d * (radius[int(i)][j] + lift) + Vector((0, 0.010, 0.6)) * slouch


vs = [cap_point(i, j, 0.010 + 0.0016 * math.cos(math.pi * j) * (1 - (i / NE) ** 3)) for i in range(NE) for j in range(NA)]
vs.append(sum((cap_point(NE, j, 0.010) for j in range(NA)), Vector()) / NA)
qs = [(i * NA + j, i * NA + (j + 1) % NA, (i + 1) * NA + (j + 1) % NA, (i + 1) * NA + j) for i in range(NE - 1) for j in range(NA)]
qs += [((NE - 1) * NA + j, (NE - 1) * NA + (j + 1) % NA, NE * NA) for j in range(NA)]
add("Bob_marvin", vs, qs, [M["marvin"]], "head", None, 1, hats["Marvin"])
prof = [(0, 0.008), (0, 0.016), (2, 0.0185), (5, 0.0185), (7, 0.0165), (8, 0.0135), (8, 0.009)]
vs = [cap_point(i, j, l + 0.0018 * math.cos(math.pi * j)) - (Vector((0, 0, 0.004)) if i == 0 else Vector()) for i, l in prof for j in range(NA)]
qs = [(i * NA + j, i * NA + (j + 1) % NA, (i + 1) * NA + (j + 1) % NA, (i + 1) * NA + j) for i in range(len(prof) - 1) for j in range(NA)]
add("Bob_marvin_cuff", vs, qs, [M["marvin"]], "head", None, 1, hats["Marvin"])

# ---------- fedora: turned profile, pinched crown, brim dipped in front ----------
line_z = eye_z + 0.046
band = [p for p in a_ if abs(p.z - line_z) < 0.012]
hw2, hd = max(abs(p.x) for p in band) + 0.007, (max(p.y for p in band) - min(p.y for p in band)) / 2 + 0.007
hc = (max(p.y for p in band) + min(p.y for p in band)) / 2
crown = TOP_Z - line_z + 0.026
prof = [(1.00, -0.004, 0), (1.03, -0.001, 1)]  # inside edge, then the brim outwards: (radius, height, zone)
prof = [(0.96, 0.004, 0), (1.02, -0.0015, 1)] + [(1.02 + 0.56 * i / 8, -0.0015, 1) for i in range(1, 9)] + [(1.60, 0.0005, 1), (1.58, 0.0030, 1)]
prof += [(1.58 - 0.53 * i / 8, 0.0030, 1) for i in range(1, 9)] + [(1.035, 0.0045, 2), (1.035, 0.022, 2), (1.030, 0.0235, 2), (1.012, 0.0240, 0)]
prof += [(1.012 - 0.13 * (i / 9) ** 1.5, 0.024 + (crown - 0.034) * i / 9, 0) for i in range(1, 10)]
prof += [(0.85, crown - 0.004, 0), (0.78, crown, 0), (0.62, crown, 0), (0.44, crown, 0), (0.24, crown, 0), (0.08, crown, 0)]
NS, vs, zone = 96, [], []
tiltq = Matrix.Rotation(math.radians(-5), 3, "X") @ Matrix.Rotation(math.radians(5), 3, "Y")
for rad, z, zn in prof:
    for j in range(NS):
        a = 2 * math.pi * j / NS
        c, s_ = math.cos(a), math.sin(a)  # s_ < 0 is the front
        x, y, h = hw2 * rad * c, hd * rad * s_, z
        if zn == 1:
            out = (rad - 1.02) / 0.56
            h += out ** 2 * (0.016 * abs(c) ** 2 + 0.012 * max(0, s_) ** 2 - 0.012 * max(0, -s_) ** 2)
        up = min(1, max(0, (z - 0.03) / (crown - 0.03)))
        # long crease on top and two pinches at the front
        h -= 0.020 * math.exp(-((x / 0.022) ** 2)) * smooth(0.80, 1.0, up) * smooth(1.0, 0.4, abs(y) / hd)
        pinch = math.exp(-(((abs(c) - 0.70) / 0.26) ** 2)) * max(0, -s_) * math.sin(math.pi * min(1, up * 0.62)) * up
        x *= 1 - 0.24 * pinch
        y *= 1 - 0.10 * pinch
        h += 0.006 * up * max(0, -s_)
        vs.append(tiltq @ Vector((x, y, h)) + Vector((0, hc, line_z)))
vs.append(sum(vs[-NS:], Vector()) / NS)
R_ = len(prof)
qs, ix = [], []
for i in range(R_ - 1):
    for j in range(NS):
        qs.append((i * NS + j, (i + 1) * NS + j, (i + 1) * NS + (j + 1) % NS, i * NS + (j + 1) % NS))
        ix.append(1 if prof[i][2] == 2 and prof[i + 1][2] == 2 else 0)
qs += [((R_ - 1) * NS + j, R_ * NS, (R_ - 1) * NS + (j + 1) % NS) for j in range(NS)]
add("Bob_fedora", vs, qs, [M["felt"], M["ribbon"]], "head", ix + [0] * NS, 1, hats["Fedora"])


# ---------- sneakers ----------
def sneaker(s, l):
    ank, toe = jt(f"{l}-ankle"), arm.bones["toes." + s].head_local
    yaw = math.atan2(toe.x - ank.x, -(toe.y - ank.y))
    turn = Matrix.Rotation(yaw, 3, "Z")
    foot = [turn.inverted() @ (P[i] - Vector((ank.x, ank.y, 0))) for i in GROUP["body"] if (P[i].x > 0) == (s == "L") and P[i].z < 0.075]
    heel, tip = max(p.y for p in foot) + 0.010, min(p.y for p in foot) - 0.016
    length, inner = heel - tip, -1 if s == "L" else 1
    mid = (max(p.x for p in foot) + min(p.x for p in foot)) / 2

    def half(u):  # half width along the foot, 0 heel to 1 toe
        body_w = 0.033 + 0.017 * smooth(0.25, 0.68, u) - 0.004 * math.exp(-(((u - 0.42) / 0.14) ** 2))
        ends = math.sqrt(max(0, 1 - max(0, 1 - u / 0.14) ** 2)) * math.sqrt(max(0, 1 - max(0, (u - 0.66) / 0.34) ** 2.2))
        return body_w * ends

    def bend(u):  # centre line curves towards the big toe
        return mid + inner * 0.007 * smooth(0.5, 1.0, u)

    def spring(u):
        return 0.012 * smooth(0.78, 1.0, u) ** 2 + 0.003 * smooth(0.10, 0.0, u)

    def roof(u):  # top line: heel counter, ankle, tongue slope, toe box
        h = 0.082 - 0.006 * math.exp(-(((u - 0.18) / 0.10) ** 2)) + 0.016 * math.exp(-(((u - 0.36) / 0.09) ** 2))
        h -= 0.045 * smooth(0.36, 0.74, u)
        return h * (0.55 + 0.45 * math.sqrt(max(0, 1 - max(0, 1 - u / 0.05) ** 2))) * math.sqrt(max(0, 1 - max(0, (u - 0.80) / 0.2) ** 2.4)) + 0.004

    def world(x, u, z):
        return turn @ Vector((x, heel - u * length, 0)) + Vector((ank.x, ank.y, z + spring(u)))

    def weights(points):
        out = []
        for p in points:
            q = turn.inverted() @ (p - Vector((ank.x, ank.y, 0)))
            ball = (turn.inverted() @ (toe - Vector((ank.x, ank.y, 0)))).y
            t = smooth(ball + 0.022, ball - 0.022, q.y)
            out.append([("foot." + s, 1 - t), ("toes." + s, t)])
        return out

    U = [0.5 - 0.5 * math.cos(math.pi * i / 40) for i in range(41)]
    # sole: a rounded slab slightly wider than the upper
    loop = [(u, 1) for u in U] + [(u, -1) for u in U[-2:0:-1]]
    rings = ((0.90, 0.0), (0.985, 0.002), (1.0, 0.007), (1.0, 0.021), (0.975, 0.025), (0.90, 0.0255))
    vs = []
    for scale, z in rings:
        vs += [world(bend(u) + sd * (half(u) + 0.0045 * min(1, half(u) / 0.01)) * scale, 0.5 + (u - 0.5) * (0.985 + 0.015 * scale), z) for u, sd in loop]
    n = len(loop)
    qs = [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n) for i in range(len(rings) - 1) for j in range(n)]
    for base in (0, (len(rings) - 1) * n):
        qs += [(base + i, base + i + 1, base + n - i - 1, base + n - i) for i in range(1, 39)]
        qs += [(base, base + 1, base + n - 1), (base + 39, base + 40, base + 41)]
    add("Bob_sole_" + s, vs, qs, [M["rubber"]], weights(vs), None, 1)

    # upper: arches from one side of the sole to the other
    def arch(u, k, lift=0.0):
        a = math.pi * k
        w, h = half(u) + lift, roof(u) - 0.02 + lift
        c, d = math.cos(a), math.sin(a)
        full = 0.62 + 0.10 * smooth(0.6, 0.9, u)
        return world(bend(u) + w * math.copysign(abs(c) ** full, c) * (1 - 0.16 * d * smooth(0.75, 0.3, u)), u, 0.020 + h * d ** 0.80)

    A = 22
    vs = [arch(u, k / A) for u in U[1:-1] for k in range(A + 1)]
    qs = [(i * (A + 1) + k, i * (A + 1) + k + 1, (i + 1) * (A + 1) + k + 1, (i + 1) * (A + 1) + k) for i in range(38) for k in range(A)]
    ix = [1 if U[i + 1] < 0.10 and 7 <= k <= 14 else 0 for i in range(38) for k in range(A)]
    e = 38 * (A + 1)
    add("Bob_shoe_" + s, vs, qs + [tuple(range(A + 1)), tuple(range(e, e + A + 1))], [M["leather"], M["tab"]], weights(vs), ix + [0, 0], 1)
    vs, qs = [], []
    for i in range(5):  # laces
        u0, base = 0.45 + 0.060 * i, len(vs)
        for j in range(13):
            k = 0.33 + 0.34 * j / 12
            c = arch(u0 + 0.010 * math.sin(math.pi * j / 12), k, 0.0016)
            c2 = arch(u0 + 0.012, k, 0.0016)
            f, up = (c2 - c).normalized() if (c2 - c).length > 1e-5 else Vector((0, -1, 0)), Vector((0, 0, 1))
            vs += [c + f * 0.0042 * math.cos(q) + up * 0.0024 * math.sin(q) for q in (2 * math.pi * v / 8 for v in range(8))]
        qs += [(base + j * 8 + v, base + j * 8 + (v + 1) % 8, base + (j + 1) * 8 + (v + 1) % 8, base + (j + 1) * 8 + v) for j in range(12) for v in range(8)]
    add("Bob_laces_" + s, vs, qs, [M["lace"]], weights(vs))


for s, l in (("L", "l"), ("R", "r")):
    sneaker(s, l)

# ---------- cloth: loose parts are simulated, tight parts follow the skeleton ----------
fs = [f for f in suit if all(P[k].z < NECK_Z - 0.01 for k in f)]
_, cp, ct, cw = part(fs, {k: P[k].copy() for f in fs for k in f})
body = add("Bob_collider", cp, ct, [], cw)
body.hide_render, body.display_type = True, "WIRE"
body.modifiers.new("Collision", "COLLISION")
body.collision.thickness_outer, body.collision.cloth_friction = 0.004, 12


def simulate(ob, grip, gap, **kw):
    fine = ob.modifiers.new("Fine", "SUBSURF")  # folds need points about 14 mm apart, not 28
    fine.levels = fine.render_levels = 1
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
        bpy.ops.object.modifier_move_to_index(modifier="Fine", index=0)
        bpy.ops.object.modifier_apply(modifier="Fine")
    for m_ in ob.modifiers:
        if m_.type == "SUBSURF":
            m_.levels = m_.render_levels = 1
    g = ob.vertex_groups.new(name="pin")
    for v in ob.data.vertices:
        g.add([v.index], grip(v.co), "REPLACE")
    c = ob.modifiers.new("Cloth", "CLOTH")
    ob.modifiers.move(len(ob.modifiers) - 1, 1)  # straight after the skeleton
    s = c.settings
    s.vertex_group_mass, s.pin_stiffness, s.quality, s.mass, s.air_damping = "pin", 1.0, 7, 0.35, 1.2
    s.tension_stiffness = s.compression_stiffness = 18
    s.shear_stiffness, s.bending_stiffness = 6, 0.35
    s.tension_damping = s.compression_damping = 8
    s.bending_damping = 0.5
    for a, b_ in kw.items():
        setattr(s, a, b_)
    c.collision_settings.distance_min, c.collision_settings.collision_quality = gap, 3


def hoodie_grip(p):
    if abs(p.x) > jt("l-shoulder").x + 0.01:
        s = "l" if p.x > 0 else "r"
        d = (p - wrist[s]).dot((elbow[s] - wrist[s]).normalized())
        return 0.95 if d < 0.045 else 0.55 + 0.40 * smooth(0.28, 0.44, d)  # cuff holds, sleeve hangs
    rib_hold = 0.45 * smooth(HEM + 0.055, HEM + 0.03, p.z)  # snug hem, cloth bunches above it
    return max(rib_hold, 0.04 + 0.96 * smooth(HEM + 0.22, NECK_Z - 0.10, p.z))


slack = hoodie.vertex_groups.new(name="slack")  # spare cloth in the body, much less in the sleeves
for v in hoodie.data.vertices:
    slack.add([v.index], 0.25 if abs(v.co.x) > jt("l-shoulder").x - 0.02 else smooth(NECK_Z - 0.10, NECK_Z - 0.25, v.co.z), "REPLACE")
simulate(hoodie, hoodie_grip, 0.010, shrink_min=0.0, shrink_max=-0.05, vertex_group_shrink="slack")  # stays outside the jeans
calm = hoodie.vertex_groups.new(name="sleeves")  # iron out knots where a sleeve is squeezed against the body
for v in hoodie.data.vertices:
    calm.add([v.index], smooth(jt("l-shoulder").x - 0.05, jt("l-shoulder").x + 0.02, abs(v.co.x)), "REPLACE")
iron = hoodie.modifiers.new("Iron", "SMOOTH")
iron.factor, iron.iterations, iron.vertex_group = 0.5, 3, "sleeves"
hoodie.modifiers.move(len(hoodie.modifiers) - 1, 2)
print("HOODIE", [m_.name for m_ in hoodie.modifiers])
simulate(trousers, lambda p: 0.50 + 0.50 * smooth(hip_z - 0.40, hip_z - 0.06, p.z), 0.002, bending_stiffness=0.8, shrink_min=-0.02)
for m_ in hoodie.modifiers:
    if m_.type == "SUBSURF":
        m_.levels = m_.render_levels
bpy.context.view_layer.update()
for n in ("Bob_pocket", "Bob_string_L", "Bob_string_R"):  # these ride on the hoodie's moving surface
    ob = bpy.data.objects[n]
    ob.modifiers.remove(ob.modifiers["Rig"])
    d = ob.modifiers.new("On hoodie", "SURFACE_DEFORM")
    ob.modifiers.move(len(ob.modifiers) - 1, 0)
    d.target = hoodie
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
        bpy.ops.object.surfacedeform_bind(modifier=d.name)
    print("BOUND", n, d.is_bound)

hats["Fedora"].hide_render = hats["Fedora"].hide_viewport = True
rig["eye_height"] = eye_z
for x in list(bpy.data.meshes):
    if x.users == 0:
        bpy.data.meshes.remove(x)
bad = [(o.name, sum(1 for v in o.data.vertices if not v.groups)) for o in bob.all_objects if o.type == "MESH"]
print("UNWEIGHTED", [b for b in bad if b[1]])
for o in list(bob.all_objects):  # consistent outward faces
    if o.type == "MESH":
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(o.data)
        bm.free()
print("BOB", {o.name: len(o.data.vertices) for o in bob.all_objects if o.type == "MESH"})
print("SIZE", {n: tuple(round(x, 3) for x in jt(n)) for n in ("l-shoulder", "l-elbow", "l-hand", "l-upper-leg", "l-knee", "l-ankle", "head", "neck")})
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "bob_rig.blend"))
