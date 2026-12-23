"""Background people for the Nairobi street: light bodies, walk cycles, poses, crowd.

  blender -b --factory-startup --python blender/crowd.py -- lineup|poses|street|clip|perf|slide|giant|heads

A person is a root Empty at ground level, facing -Y (yaw 0; yaw is in radians, counter-clockwise, pi/2 faces +X),
holding a 28-bone rig and one skinned mesh. Meshes and actions are shared between people; colours are custom
properties on the mesh object. Move, turn and scale the root only.
Faces sit in painted shadow (vertex attribute "shade"), so features do not read.
"""

import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bob_lib import MH, add_target, load_base, material, smooth  # noqa: E402
from bvh import Bvh  # noqa: E402

FPS = 30
HEAD = 1.19  # a touch more head than real life, to sit next to Bob
UP, AHEAD, LEFT = Vector((0, 0, 1)), Vector((0, -1, 0)), Vector((1, 0, 0))

# ---------------------------------------------------------------- people
_MALE = {"macro/african-male-young": 1.0, "arms/l-upperarm-shoulder-muscle-decr": 0.7, "arms/r-upperarm-shoulder-muscle-decr": 0.7, "torso/measure-shoulder-dist-decr": 0.65, "arms/measure-upperarm-circ-decr": 0.45}


def _build(muscle, weight, amount=1.0):
    """Muscle min/average/max and weight min/average/max; `amount` mixes with the average body."""
    d = {f"macro/universal-male-young-{muscle}muscle-{weight}weight": amount}
    if amount < 1:
        k = "macro/universal-male-young-averagemuscle-averageweight"
        d[k] = d.get(k, 0) + 1 - amount
    return d


_WOMAN = {**_MALE, "torso/measure-shoulder-dist-decr": 1.0, "torso/torso-scale-horiz-decr": 0.35, "torso/measure-waist-circ-decr": 0.45,
          "torso/measure-hips-circ-incr": 0.35, "hip/hip-scale-horiz-incr": 0.25, "torso/torso-vshape-decr": 0.6, "neck/measure-neck-circ-decr": 0.8,
          "torso/torso-muscle-dorsi-decr": 0.7, "legs/measure-thigh-circ-incr": 0.35, "chin/chin-width-decr": 0.7, "chin/chin-height-decr": 0.4,
          "head/head-oval": 0.5, "arms/measure-upperarm-circ-decr": 0.4}

VARIANTS = {
    "office_man": dict(height=1.76, shape={**_MALE, **_build("average", "average")}, top="shirt", sleeve="long", tuck=True, legs="trousers", hair="short"),
    "jacket_man": dict(height=1.73, shape={**_MALE, **_build("average", "max", 0.6), "head/head-round": 0.4, "neck/neck-double-incr": 0.3}, top="jacket", sleeve="long", legs="trousers", hair="bald", hat="flatcap", spread=7),
    "dress_woman": dict(height=1.62, woman=1.0, shape={**_WOMAN, **_build("min", "max", 0.65)}, top="dress", sleeve="short", legs="bare", skirt=(0.50, 1.25), hair="short", hat="turban", spread=6),
    "braids_woman": dict(height=1.67, woman=0.8, shape={**_WOMAN, **_build("min", "average", 0.8)}, top="blouse", sleeve="short", legs="jeans", hair="braids"),
    "scarf_woman": dict(height=1.60, woman=0.7, shape={**_WOMAN, **_build("min", "average", 0.6)}, top="blouse", sleeve="long", legs="bare", skirt=(0.11, 1.45), hair="bald", hat="scarf"),
    "hoodie_man": dict(height=1.79, shape={**_MALE, **_build("average", "min", 0.7)}, top="hoodie", sleeve="long", legs="jeans", hair="short", hat="hood"),
    "tee_man": dict(height=1.82, shape={**_MALE, **_build("max", "average", 0.6)}, top="tee", sleeve="short", legs="jeans", hair="short", hat="cap", spread=4),
    "vest_man": dict(height=1.70, shape={**_MALE, **_build("average", "min", 0.35)}, top="vest", sleeve="long", legs="trousers", hair="short", hat="beanie"),
}
NAMES = list(VARIANTS)
SKINS = [(0.135, 0.054, 0.027), (0.095, 0.038, 0.020), (0.19, 0.082, 0.042), (0.060, 0.026, 0.016), (0.15, 0.066, 0.035)]
JEANS = [(0.045, 0.065, 0.13), (0.03, 0.035, 0.06), (0.09, 0.13, 0.21), (0.02, 0.02, 0.025)]
SUIT = [(0.03, 0.03, 0.038), (0.075, 0.06, 0.045), (0.06, 0.065, 0.075), (0.16, 0.125, 0.08), (0.02, 0.028, 0.05)]
# per variant: tops, bottoms, extras (hat, scarf, inner shirt)
COLOURS = {
    "office_man": ([(0.42, 0.52, 0.68), (0.68, 0.67, 0.63), (0.55, 0.40, 0.42), (0.30, 0.42, 0.36)], SUIT, [(0.2, 0.03, 0.03)]),
    "jacket_man": ([(0.10, 0.075, 0.05), (0.035, 0.045, 0.075), (0.11, 0.12, 0.075), (0.05, 0.05, 0.05)], SUIT, [(0.55, 0.5, 0.42), (0.15, 0.12, 0.10), (0.35, 0.1, 0.07)]),
    "dress_woman": ([(0.48, 0.11, 0.05), (0.08, 0.20, 0.32), (0.42, 0.25, 0.04), (0.23, 0.05, 0.19)], SUIT, [(0.55, 0.30, 0.04), (0.35, 0.05, 0.08), (0.06, 0.25, 0.25)]),
    "braids_woman": ([(0.55, 0.36, 0.08), (0.50, 0.10, 0.14), (0.62, 0.58, 0.52), (0.10, 0.28, 0.24)], JEANS, [(0.5, 0.4, 0.2)]),
    "scarf_woman": ([(0.09, 0.07, 0.12), (0.16, 0.06, 0.08), (0.05, 0.10, 0.12)], [(0.05, 0.045, 0.07), (0.12, 0.05, 0.07), (0.04, 0.075, 0.09)], [(0.34, 0.24, 0.30), (0.42, 0.34, 0.22), (0.09, 0.20, 0.24), (0.05, 0.05, 0.06)]),
    "hoodie_man": ([(0.24, 0.05, 0.045), (0.13, 0.14, 0.15), (0.055, 0.10, 0.075), (0.30, 0.22, 0.08)], JEANS, [(0.6, 0.6, 0.6)]),
    "tee_man": ([(0.60, 0.58, 0.54), (0.45, 0.08, 0.05), (0.05, 0.16, 0.30), (0.07, 0.24, 0.10)], JEANS, [(0.04, 0.05, 0.09), (0.35, 0.05, 0.05), (0.45, 0.42, 0.36)]),
    "vest_man": ([(0.16, 0.18, 0.24), (0.25, 0.22, 0.18), (0.08, 0.10, 0.15)], SUIT, [(0.05, 0.05, 0.06), (0.25, 0.06, 0.04)]),
}
MATS = ["skin", "top", "bottom", "extra", "shoe", "sole", "hair", "hivis", "tape"]
SHOES = {"office_man": (0.02, 0.014, 0.012), "jacket_man": (0.05, 0.028, 0.017), "tee_man": (0.5, 0.49, 0.46), "hoodie_man": (0.30, 0.30, 0.31), "braids_woman": (0.52, 0.48, 0.45)}

# full MakeHuman bone -> crowd bone; first match wins
_MERGE = [("spine05", "pelvis"), ("spine04", "spine"), ("spine03", "spine"), ("spine0", "chest"), ("breast", "chest"), ("neck03", "head_mix"), ("neck", "neck"),
          ("clavicle", "shoulder"), ("shoulder01", "shoulder"), ("upperarm", "arm"), ("lowerarm01", "fore"), ("lowerarm02", "fore2"), ("wrist", "hand"), ("metacarpal", "hand"),
          ("finger1", "hand"), ("finger", "fingers"), ("upperleg", "thigh"), ("lowerleg", "shin"), ("foot", "foot"), ("toe", "toes"), ("root", "pelvis"), ("pelvis", "pelvis")]
_SPOT = {"pelvis": "root", "spine": "spine04", "chest": "spine02", "neck": "neck01", "head": "head", "shoulder": "clavicle", "arm": "upperarm01", "fore": "lowerarm01",
         "fore2": "lowerarm02", "hand": "wrist", "thigh": "upperleg01", "shin": "lowerleg01", "foot": "foot"}
# `twist`, `look1` and `look2` carry no skin and are never keyed by the cycles: they are free for crowd() and turn_heads()
PARENT = {"pelvis": None, "twist": "pelvis", "spine": "twist", "chest": "spine", "look1": "chest", "neck": "look1", "look2": "neck", "head": "look2"}
for _s in "LR":
    PARENT.update({f"shoulder.{_s}": "chest", f"arm.{_s}": f"shoulder.{_s}", f"fore.{_s}": f"arm.{_s}", f"fore2.{_s}": f"fore.{_s}", f"hand.{_s}": f"fore2.{_s}", f"fingers.{_s}": f"hand.{_s}",
                   f"thigh.{_s}": "pelvis", f"shin.{_s}": f"thigh.{_s}", f"foot.{_s}": f"shin.{_s}", f"toes.{_s}": f"foot.{_s}"})
FREE = ("twist", "look1", "look2")

_BASE = {}


def _base():
    if not _BASE:
        v, faces = load_base()
        group = {}
        for g, f in faces:
            group.setdefault(g, set()).update(f)
        rows = {}
        for bone, r in json.load(open(os.path.join(MH, "rigs", "weights.default.json")))["weights"].items():
            for i, w in r:
                rows.setdefault(i, []).append((bone, w))
        near = {}
        for g, f in faces:
            if g == "body":
                for a, c in zip(f, f[1:] + f[:1]):
                    near.setdefault(a, set()).add(c)
                    near.setdefault(c, set()).add(a)
        _BASE.update(v=v, faces=faces, group=group, rows=rows, near=near, rig=json.load(open(os.path.join(MH, "rigs", "rig.default.json"))),
                     main={i: max(r, key=lambda x: x[1])[0] for i, r in rows.items()})
    return _BASE


def _merge(rows):
    out = {}
    for bone, w in rows:
        name, _, s = bone.partition(".")
        for start, to in _MERGE:
            if name.startswith(start):
                break
        else:
            to = "head"
        if to == "head_mix":
            for k in ("neck", "head"):
                out[k] = out.get(k, 0) + w / 2
            continue
        to = f"{to}.{s}" if f"{to}.{s}" in PARENT else to
        out[to] = out.get(to, 0) + w
    return sorted(out.items(), key=lambda r: -r[1])[:4]


def frame3(a, n):
    """Rotation matrix with columns a, n (made square to a) and their cross product."""
    a = a.normalized()
    n = (n - a * n.dot(a)).normalized()
    return Matrix((a, n, a.cross(n))).transposed()


def _between(a0, n0, a1, n1):
    return (frame3(a1, n1) @ frame3(a0, n0).transposed()).to_quaternion()


class Body:
    """Shaped base mesh of one variant in metres, joints, and everything the solver needs."""

    def __init__(self, name):
        self.name, self.spec = name, VARIANTS[name]
        b, spec = _base(), self.spec
        v = [p.copy() for p in b["v"]]
        for key, w in spec["shape"].items():
            add_target(v, key, w)
        body = b["group"]["body"]

        def joint(n):
            ids = b["group"]["joint-" + n]
            return sum((v[i] for i in ids), Vector()) / len(ids)
        neck_y, head = joint("neck").y, joint("head")
        pivot = Vector((0, neck_y + 0.1, joint("neck").z))
        for p in v:
            k = smooth(neck_y - 0.1, head.y - 0.35, p.y) if abs(p.x) < 1.4 else 0
            if k:
                p += (p - pivot) * (HEAD - 1) * k
        bust = spec.get("woman", 0)
        if bust:
            y = 3.35
            for p in v:
                if p.z > 0.2:
                    d = ((abs(p.x) - 0.72) / 0.50) ** 2 + ((p.y - y) / 0.52) ** 2
                    p.z += 0.42 * bust * math.exp(-d) * smooth(0.2, 0.9, p.z)
        low, top = min(v[i].y for i in body), max(v[i].y for i in body)
        k = (spec["height"] - 0.02) / (top - low)
        self.p = P = [Vector((q.x * k, -q.z * k, (q.y - low) * k + 0.02)) for q in v]
        self.height, self.unit = spec["height"], k
        self.s = spec["height"] / 1.75

        def spot(d):
            ids = b["group"][d["cube_name"]] if d["strategy"] == "CUBE" else [d["vertex_index"]] if d["strategy"] == "VERTEX" else d["vertex_indices"]
            return sum((P[i] for i in ids), Vector()) / len(ids)
        self.full = full = {n: spot(d["head"]) for n, d in b["rig"].items()}
        self.at = at = {}
        for n in PARENT:
            stem, _, s = n.partition(".")
            if stem in _SPOT:
                at[n] = full[_SPOT[stem] + ("." + s if s else "")]
        for s, l in (("L", "l"), ("R", "r")):
            at[f"toes.{s}"] = sum((spot({"strategy": "CUBE", "cube_name": f"joint-{l}-toe-{i}-1"}) for i in range(1, 6)), Vector()) / 5
            at[f"fingers.{s}"] = sum((full[f"finger{i}-1.{s}"] for i in range(2, 6)), Vector()) / 4
        at["twist"], at["look1"], at["look2"] = at["spine"], at["neck"], at["head"]
        self.hip = (at["thigh.L"] + at["thigh.R"]) / 2
        self.leg = (at["shin.L"] - at["thigh.L"]).length + (at["foot.L"] - at["shin.L"]).length
        self.palm, self.along, self.thumb, self.grip = {}, {}, {}, {}
        for s in "LR":
            i, p, w = full[f"finger2-1.{s}"], full[f"finger5-1.{s}"], full[f"wrist.{s}"]
            a = ((i + p) / 2 - w).normalized()
            n = (i - p).cross(a).normalized()
            n = n if n.z < 0 else -n
            n = (n - a * n.dot(a)).normalized()
            self.along[s], self.palm[s] = a, n
            t = i - p
            self.thumb[s] = (t - a * t.dot(a) - n * t.dot(n)).normalized()
            self.grip[s] = at[f"fingers.{s}"] + n * 0.028 * self.s + a * 0.012
        self._curl()
        self.neck_z = Vector(P[next(iter(b["group"]["joint-neck"]))]).z
        self.rows = {i: _merge(r) for i, r in b["rows"].items()}

    def _curl(self):
        """Loose fingers, bent into the rest shape itself."""
        b, P, full = _base(), self.p, self.full
        for s in "LR":
            palm = self.palm[s]
            mid = (full[f"finger3-2.{s}"] - full[f"finger3-1.{s}"]).normalized()
            mats = {}
            for f in range(1, 6):
                m = Matrix()
                for g in range(1, 4):
                    n, h = f"finger{f}-{g}.{s}", full[f"finger{f}-{g}.{s}"]
                    d = ((full[f"finger{f}-{g + 1}.{s}"] - h) if g < 3 else (h - full[f"finger{f}-2.{s}"])).normalized()
                    deg = (8, 10, 10)[g - 1] if f == 1 else (16, 26, 16)[g - 1] * (0.8 + 0.14 * (f - 2))
                    q = Quaternion(d.cross(palm).normalized(), math.radians(deg))
                    if g == 1:
                        q = q @ Quaternion().slerp((d - palm * d.dot(palm)).rotation_difference(mid - palm * mid.dot(palm)), 0.8 if f > 1 else 0.5)
                    m = m @ (Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h))
                    mats[n] = m
            for i, rows in b["rows"].items():
                if any(r[0] in mats for r in rows):
                    t = sum(w for _, w in rows)
                    P[i] = sum(((mats[n] @ P[i] if n in mats else P[i]) * (w / t) for n, w in rows), Vector())


_BODY = {}


def body(name):
    if name not in _BODY:
        _BODY[name] = Body(name)
    return _BODY[name]


# ---------------------------------------------------------------- mesh
class _Mesh:
    def __init__(self):
        self.v, self.f, self.m, self.w, self.shade, self.hair = [], [], [], [], [], []

    def add(self, verts, faces, mat, weights, shade=None, hair=None):
        """`weights`: bone name, one row list for all, or one row list per vertex. `mat`: name or one per face."""
        n = len(self.v)
        self.v += [Vector(p) for p in verts]
        self.f += [tuple(n + i for i in f) for f in faces]
        self.m += [MATS.index(mat)] * len(faces) if isinstance(mat, str) else [MATS.index(x) for x in mat]
        if isinstance(weights, str):
            weights = [[(weights, 1.0)]] * len(verts)
        self.w += weights
        self.shade += shade or [0.0] * len(verts)
        self.hair += hair or [0.0] * len(verts)


def _part(faces, pos):
    used = sorted({k for f in faces for k in f})
    re = {k: n for n, k in enumerate(used)}
    return used, [pos[k] for k in used], [tuple(re[k] for k in f) for f in faces]


def _decimate(verts, faces, tris):
    """Fewer triangles, same surface."""
    me = bpy.data.meshes.new("tmp")
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new("tmp", me)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new("d", "DECIMATE")
    md.ratio = min(1, tris / sum(len(f) - 2 for f in faces))
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m2 = ev.to_mesh()
    out = [v.co.copy() for v in m2.vertices], [tuple(p.vertices) for p in m2.polygons]
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return out


def _grid(rows, cols, close=True):
    n = cols if close else cols - 1
    return [(i * cols + j, i * cols + (j + 1) % cols, (i + 1) * cols + (j + 1) % cols, (i + 1) * cols + j) for i in range(rows - 1) for j in range(n)]


class _Dresser:
    """Cuts clothes for one body out of the base mesh's body suit and a few lofted shells."""

    def __init__(self, b, sit=False):
        self.sit, self.b, self.P, base = sit, b, b.p, _base()
        self.main, self.near = base["main"], base["near"]
        P = self.P
        self.suit = [f for g, f in base["faces"] if g == "helper-tights"]
        used, pts, fs = _part(self.suit, P)
        me = bpy.data.meshes.new("tmp")
        me.from_pydata(pts, [], fs)
        self.N = {k: n.vector.copy() for k, n in zip(used, me.vertex_normals)}
        bpy.data.meshes.remove(me)
        body_ids = base["group"]["body"]
        self.tree = KDTree(len(body_ids))
        for i in body_ids:
            self.tree.insert(P[i], i)
        self.tree.balance()
        trunk = [f for f in self.suit if not any(self.arm(k) for k in f)]
        self.trunk = BVHTree.FromPolygons(P, trunk)
        self.head_faces = [f for g, f in base["faces"] if g == "body" and all(P[k].z > b.neck_z - 0.09 and abs(P[k].x) < 0.13 for k in f)]
        self.skull = BVHTree.FromPolygons(P, self.head_faces)
        self.hip_z, self.ankle_z = b.at["thigh.L"].z, b.at["foot.L"].z
        eyes = base["group"]["helper-l-eye"]
        self.eye = sum((P[i] for i in eyes), Vector()) / len(eyes)
        hs = [P[i] for i in body_ids if P[i].z > b.at["head"].z + 0.02 and abs(P[i].x) < 0.12]
        self.head_y = (min(p.y for p in hs) + max(p.y for p in hs)) / 2
        self.top = max(p.z for p in hs)
        self.centre = Vector((0, self.head_y + 0.004, self.eye.z + 0.030))
        self.chin = b.at["head"].z - 0.045 * b.s
        self.out = _Mesh()

    arm = lambda self, k: self.main[k].startswith(("upperarm", "lowerarm", "wrist"))

    def sleeve(self, k):
        """0 at the shoulder joint, 1 at the elbow, 2 at the wrist."""
        s = "L" if self.P[k].x > 0 else "R"
        a, e, w = (self.b.at[f"{n}.{s}"] for n in ("arm", "fore", "hand"))
        d = (e - a)
        t = (self.P[k] - a).dot(d) / d.length_squared
        if t < 1:
            return t
        d = (w - e)
        return 1 + max(0, (self.P[k] - e).dot(d) / d.length_squared)

    def rows(self, p):
        return self.b.rows[self.tree.find(p)[1]]

    def shell(self, select, offset, relax, mat, hem=None, neck=False, lip=0.007, tris=None):
        """Garment from the suit faces whose corners all pass `select`, held `offset(k)` metres off the skin."""
        P, N = self.P, self.N
        fs = [f for f in self.suit if all(select(k) for k in f)]
        ids = {k for f in fs for k in f}
        pos = {k: P[k] + N[k] * offset(k) for k in ids}
        ring, count = {}, {}
        for f in fs:
            for a, c in zip(f, f[1:] + f[:1]):
                ring.setdefault(a, set()).add(c)
                ring.setdefault(c, set()).add(a)
                count.setdefault(frozenset((a, c)), []).append((a, c))
        for _ in range(relax):
            new = {k: p.lerp(sum((pos[q] for q in ring[k]), Vector()) / len(ring[k]), 0.45) for k, p in pos.items()}
            for k, p in new.items():
                d, floor = (p - P[k]).dot(N[k]), offset(k) * 0.7
                pos[k] = p + N[k] * (floor - d) if d < floor else p
        edge = [e[0] for e in count.values() if len(e) == 1]
        rim = {k for e in edge for k in e}
        if hem is not None:
            for k in rim:
                if not self.arm(k) and abs(pos[k].z - hem) < 0.10:
                    pos[k].z = hem
        side = {}
        for a, c in edge:
            side.setdefault(a, []).append(c)
            side.setdefault(c, []).append(a)
        for _ in range(6):  # cut edges run smoothly instead of along the mesh's steps
            new = {k: pos[k].lerp(sum((pos[q] for q in side[k]), Vector()) / len(side[k]), 0.5) for k in rim}
            pos.update({k: p for k, p in new.items() if hem is None or abs(pos[k].z - hem) > 1e-6})
        if neck:
            for k in rim:
                if P[k].z > self.b.neck_z - 0.10 and not self.arm(k):
                    pos[k] = self.neck_point(math.atan2(pos[k].y - self.neck_c, pos[k].x), 0.004, -0.014)
            for k in ids - rim:
                if not self.arm(k) and P[k].z > self.b.neck_z - 0.09:
                    top = self.neck_point(math.atan2(pos[k].y - self.neck_c, pos[k].x), 0, -0.005)
                    if math.hypot(pos[k].x / self.neck_r[0], (pos[k].y - self.neck_c) / self.neck_r[1]) < 1.35:
                        pos[k].z = min(pos[k].z, top.z)
        used, pts, faces = _part(fs, pos)
        w = [self.b.rows[k] for k in used]
        if lip:  # turn the edge inwards, so cloth looks thick
            re = {k: n for n, k in enumerate(used)}
            inner = {}
            for k in rim:
                inner[k] = len(pts)
                pts.append(pos[k] - N[k] * lip)
                w.append(self.b.rows[k])
            faces += [(re[c], re[a], inner[a], inner[c]) for a, c in edge]
        if tris:
            tree = KDTree(len(pts))
            for i, p in enumerate(pts):
                tree.insert(p, i)
            tree.balance()
            pts, faces = _decimate(pts, faces, tris)
            self.out.add(pts, faces, mat, [w[tree.find(p)[1]] for p in pts])
            return BVHTree.FromPolygons(pts, faces)
        self.out.add(pts, faces, mat, w)
        return BVHTree.FromPolygons(pts, faces)

    def neck_ring(self):
        z = self.b.neck_z
        nk = [self.P[i] for i in _base()["group"]["body"] if abs(self.P[i].z - z) < 0.02 and abs(self.P[i].x) < 0.1]
        self.neck_c = (min(p.y for p in nk) + max(p.y for p in nk)) / 2
        self.neck_r = max(abs(p.x) for p in nk), (max(p.y for p in nk) - min(p.y for p in nk)) / 2

    def neck_point(self, a, grow, lift):
        c, s = math.cos(a), math.sin(a)
        return Vector(((self.neck_r[0] + grow) * c, self.neck_c + (self.neck_r[1] + grow) * s, self.b.neck_z - 0.018 + 0.026 * s + lift))

    def collar(self, mat, rise=0.026, n=20):
        vs = []
        for grow, lift in ((0.024, -0.030), (0.004, rise), (0.009, rise + 0.002), (0.019 if rise > 0.015 else 0.013, rise * 0.1 - 0.004)):
            vs += [self.neck_point(2 * math.pi * j / n, grow, lift * (1 - 0.5 * max(0, -math.sin(2 * math.pi * j / n)))) for j in range(n)]
        self.out.add(vs, _grid(4, n), mat, [[("chest", 0.6), ("neck", 0.4)]] * len(vs))

    def patch(self, surface, outline, mat, lift=0.004, rows=7, cols=5):
        """Flat piece lying on a garment's front. `outline(t)` gives (x left, x right, z) for t 0..1."""
        vs, w = [], []
        for i in range(rows):
            a, c, z = outline(i / (rows - 1))
            for j in range(cols):
                x = a + (c - a) * j / (cols - 1)
                hit = surface.ray_cast(Vector((x, -0.7, z)), Vector((0, 1, 0)))
                p = (hit[0] or Vector((x, -0.1, z))) + Vector((0, -lift, 0))
                vs.append(p)
                w.append(self.rows(p))
        self.out.add(vs, _grid(rows, cols, False), mat, w)

    def belt(self, surface, z0, z1, mat, lift=0.008, n=28):
        """Horizontal band round the trunk."""
        vs, w, cy = [], [], self.b.at["spine"].y
        for z in (z0, z1):
            r = []
            for j in range(n):
                d = Vector((math.cos(2 * math.pi * j / n), math.sin(2 * math.pi * j / n), 0))
                hit = surface.ray_cast(Vector((0, cy, z)) + d * 0.6, -d)
                r.append((hit[0] - Vector((0, cy, z))).length if hit[0] else 0.16)
            for j in range(n):
                a = 2 * math.pi * j / n
                p = Vector((0, cy, z)) + Vector((math.cos(a), math.sin(a), 0)) * (r[j] + lift)
                vs.append(p)
                w.append(self.rows(p))
        self.out.add(vs, _grid(2, n), mat, w)

    def skirt(self, waist, hem, flare, n=26, rows=11, sit=False):
        """Cone of cloth from the waist; it never narrows on the way down. `sit`: close round the legs, so it lies on the lap."""
        b, vs, w = self.b, [], []
        cy, last = b.at["pelvis"].y * 0.4 + self.b.hip.y * 0.6, [0.0] * n
        legs = self.trunk
        for i in range(rows):
            t = i / (rows - 1)
            z = waist + (hem - waist) * t
            r = []
            for j in range(n):
                a = 2 * math.pi * j / n
                d = Vector((math.cos(a), math.sin(a), 0))
                hit = legs.ray_cast(Vector((0, cy, z)) + d * 0.6, -d)
                got = (hit[0] - Vector((0, cy, z))).length if hit[0] else 0
                below = max(0, (self.hip_z - z) / (self.hip_z - self.ankle_z))
                keep = last[j] * (0.90 if sit else 1 - 0.10 * below) if z < self.hip_z else 0
                r.append(max(got + 0.014, keep))
            for _ in range(5):  # hangs over hollows, never dips into them
                r = [max(r[j], (r[j - 1] + r[(j + 1) % n]) / 2) for j in range(n)]
            last = r
            for j in range(n):
                a = 2 * math.pi * j / n
                fold = 1 + 0.035 * smooth(0.45, 1, t) * math.cos(a * 7 + 0.6)
                grow = 1 + (flare - 1) * 0.35 * smooth(self.hip_z, hem, z)
                p = Vector((r[j] * fold * grow * math.cos(a), cy + r[j] * fold * grow * math.sin(a), z))
                vs.append(p)
                left = smooth(-0.12, 0.12, p.x)
                leg = smooth(self.hip_z + 0.07, self.hip_z - 0.20, z)
                knee = b.at["shin.L"].z
                shin = (1.0 if sit else 0.55) * smooth(knee + 0.06, knee - 0.25, z)
                rows_ = [("pelvis", 1 - leg)]
                for s, share in (("L", left), ("R", 1 - left)):
                    rows_ += [(f"thigh.{s}", leg * share * (1 - shin)), (f"shin.{s}", leg * share * shin)]
                w.append([x for x in rows_ if x[1] > 0.005])
        lip = [p + Vector((0, 0, 0.004)) + (Vector((0, cy, p.z)) - p) * 0.05 for p in vs[-n:]]
        self.out.add(vs + lip, _grid(rows + 1, n), "bottom" if self.b.spec["top"] != "dress" else "top", w + w[-n:])

    # ---- head
    def skin_head(self):
        b, base, P = self.b, _base(), self.P
        hair = b.spec["hair"]
        eye, top, ear_x = self.eye, self.top, 0.80 * max(abs(P[k].x) for f in self.head_faces for k in f if P[k].z > self.eye.z - 0.03)
        u = b.unit

        def hairline(p):
            if p.z < b.neck_z:
                return 0.0
            f = -(p.y - self.head_y) / u  # decimetre-like units, forwards from mid head
            line, ear = eye.z + 0.52 * (top - eye.z), eye.z + 0.10 * u
            limit = line + (ear - line) * smooth(0.75, -0.02, f) if f > -0.02 else ear + (b.neck_z + 0.55 * u - ear) * smooth(0.0, -0.5, f)
            if abs(p.x) > ear_x and p.z < ear + 0.12 * u and -0.35 < f < 0.45:
                return 0.0
            return smooth(limit - 0.006, limit + 0.008, p.z)
        pos = {k: P[k] for f in self.head_faces for k in f}
        if hair != "bald":
            thick = 0.003 if b.spec.get("hat") else 0.011 if hair == "short" else 0.006
            for k in pos:
                h = hairline(P[k])
                if h:
                    pos[k] = P[k] + (P[k] - self.centre).normalized() * thick * h
        faces = self.head_faces + [f for g, f in base["faces"] if g in ("helper-l-eye", "helper-r-eye")]
        pos.update({k: P[k] for f in faces for k in f if k not in pos})
        _, pts, fs = _part(faces, pos)
        pts, fs = _decimate(pts, fs, 1500)
        mid = Vector((0, 0, (self.chin + eye.z + 0.45 * (top - eye.z)) / 2 + 0.004))
        half = (top - self.chin) * 0.40

        def shade(p):
            d = math.sqrt((p.x / 0.074) ** 2 + ((p.z - mid.z) / half) ** 2)
            return smooth(1.45, 0.50, d) * smooth(self.head_y + 0.012, self.head_y - 0.045, p.y)
        self.shade = shade
        self.out.add(pts, fs, "skin", [self.rows(p) for p in pts], [shade(p) for p in pts], [hairline(p) if hair != "bald" else 0.0 for p in pts])

    def dome(self, front, back, lift, mat, n=22, rows=7, slouch=0.0, cuff=None, bump=None):
        """Cap following the skull. `front`/`back` are edge heights over the eye line."""
        c = self.centre
        R = [[0.0] * n for _ in range(rows + 1)]

        def way(i, j):
            a, t = 2 * math.pi * j / n, i / rows
            h = back + (front - back) * (0.5 - 0.5 * math.sin(a)) + self.eye.z - c.z
            el = math.asin(max(-0.95, min(0.95, h / 0.105)))
            el += (math.pi / 2 - el) * t
            return Vector((math.cos(el) * math.cos(a), math.cos(el) * math.sin(a), math.sin(el)))
        for i in range(rows + 1):
            for j in range(n):
                d = way(i, j)
                hit = self.skull.ray_cast(c + d * 0.4, -d)
                R[i][j] = (hit[0] - c).length if hit[0] else 0.09
        for _ in range(4):
            R = [[(2 * R[i][j] + R[i][j - 1] + R[i][(j + 1) % n] + R[max(0, i - 1)][j] + R[min(rows, i + 1)][j]) / 6 for j in range(n)] for i in range(rows + 1)]

        def point(i, j, l):
            return c + way(i, j) * (R[i][j] + l) + Vector((0, 0.012, 0.022)) * slouch * smooth(0.4, 1, i / rows)
        L = lambda i, j: lift + (bump(i / rows, 2 * math.pi * j / n) if bump else 0)
        vs = [point(0, j, 0.002) for j in range(n)] + [point(i, j, L(i, j)) for i in range(rows) for j in range(n)]
        vs.append(sum((point(rows, j, L(rows, j)) for j in range(n)), Vector()) / n)
        e = rows * n
        self.out.add(vs, _grid(rows + 1, n) + [(e + j, e + (j + 1) % n, len(vs) - 1) for j in range(n)], mat, "head")
        if cuff:
            vs = [point(0, j, l) + Vector((0, 0, z)) for l, z in ((0.004, -0.004), (cuff + lift, -0.002), (cuff + lift, 0.032), (lift, 0.038)) for j in range(n)]
            self.out.add(vs, _grid(4, n), mat, "head")
        return point

    def brim(self, point, length, mat, half=62, droop=0.014, n=11, rise=0.0):
        """Peak at the front of a cap."""
        m, top, low = 22, [], []
        for row in range(4):
            t = row / 3
            for j in range(n):
                a = math.radians(-90 - half + 2 * half * j / (n - 1))
                g = (a % (2 * math.pi)) / (2 * math.pi) * m
                k = int(g)
                e = point(0, k % m, 0.006).lerp(point(0, (k + 1) % m, 0.006), g - k)
                w = math.cos((j / (n - 1) - 0.5) * math.pi) ** 0.5
                p = e + Vector((0, -1, 0)) * length * t * w + Vector((0, 0, rise + 0.006 - droop * t * t - 0.10 * abs(e.x) * t))
                top.append(p)
                low.append(p - Vector((0, 0, 0.005)))
        q = _grid(4, n, False)
        k = len(top)
        edge = [3 * n + j for j in range(n)]
        self.out.add(top + low, q + [tuple(k + i for i in reversed(f)) for f in q] + [(a, c, k + c, k + a) for a, c in zip(edge, edge[1:])], mat, "head")

    def drape(self, bottom, opening, middle, tall, mat, lift=0.012, out=0.010, n=26, rows=15, inward=0.45, flare=0.0):
        """Cloth over the head with an oval face opening (half angle in degrees): headscarf or raised hood."""
        c, vs, w, sh = self.centre, [], [], []
        levels = [c.z + (self.top - c.z) * math.sin(math.radians(x)) for x in (80, 66, 50, 34, 17)]
        levels += [c.z + (bottom - c.z) * i / (rows - 6) for i in range(rows - 5)]
        prev, prev_z = None, self.top
        zc, W = middle, math.radians(opening)
        cols = [2 * math.pi * j / 40 for j in range(40)]
        tube = []
        for z in levels:
            t = smooth(self.b.neck_z + 0.03, bottom, z)
            cy = c.y + (self.b.at["neck"].y + 0.012 - c.y) * t
            r = []
            for a in cols:
                d = Vector((math.cos(a), math.sin(a), 0))
                o = Vector((0, cy, z)) + d * 0.5
                got = [(h[0] - Vector((0, cy, z))).length for h in (self.skull.ray_cast(o, -d), self.trunk.ray_cast(o, -d)) if h[0]]
                r.append(max(got or [0]) + lift + flare * t)
            for _ in range(3):
                r = [(r[j - 1] + 2 * r[j] + r[(j + 1) % 40]) / 4 for j in range(40)]
            if prev:
                r = [max(x, q - inward * (prev_z - z)) for x, q in zip(r, prev)]
            prev, prev_z = r, z
            tube.append((z, cy, r))
        for z, cy, r in tube:
            k = 1 - ((z - zc) / tall) ** 2
            open_ = W * math.sqrt(k) if k > 0 else 0.0
            for j in range(n):
                a = -math.pi / 2 + open_ + (2 * math.pi - 2 * open_) * j / (n - 1)
                g = (a % (2 * math.pi)) / (2 * math.pi) * 40
                i = int(g)
                x = r[i % 40] + (r[(i + 1) % 40] - r[i % 40]) * (g - i)
                near = min(j, n - 1 - j)
                x += out * (1 - near / 3) if near < 3 and open_ > 0 else 0
                p = Vector((x * math.cos(a), cy + x * math.sin(a), z))
                vs.append(p)
                h = smooth(self.b.neck_z + 0.01, self.chin + 0.03, z)
                w.append([("head", h), ("neck", (1 - h) * 0.4), ("chest", (1 - h) * 0.6)] if z > self.b.neck_z - 0.05 else [("chest", 0.9), ("neck", 0.1)])
        vs.append(Vector((0, c.y, self.top + lift)))
        w.append([("head", 1.0)])
        fs = _grid(len(tube), n, False) + [(j, j + 1, len(vs) - 1) for j in range(n - 1)] + [(n - 1, 0, len(vs) - 1)]
        self.out.add(vs, fs, mat, w)

    def braids(self):
        """Thin ropes from the back and sides of the head to the shoulder blades."""
        rnd = random.Random(4)
        N = 17
        for i in range(N):
            a = math.radians(6 + 168 * i / (N - 1))
            d = Vector((math.cos(a), math.sin(a), 0))
            hit = self.skull.ray_cast(self.centre + Vector((0, 0, 0.012)) + d * 0.3, -d)
            p = (hit[0] or self.centre + d * 0.09) + d * 0.004
            length = (0.33 + 0.05 * math.sin(a)) * (1 + 0.10 * rnd.uniform(-1, 1))
            vs, w, r0, line = [], [], 0.0105, []
            for k in range(7):
                t = k / 6
                q = p + Vector((0, 0, -length * t)) + d * 0.012 * math.sin(math.pi * min(1, t * 2))
                for _ in range(3):  # lie on the back and shoulders
                    loc, nor, _, dist = self.trunk.find_nearest(q)
                    if loc and ((q - loc).dot(nor) < 0.026):
                        q = loc + nor * 0.026
                    loc, nor, _, dist = self.skull.find_nearest(q)
                    if loc and k and (q - loc).dot(nor) < 0.008 and dist < 0.05:
                        q = loc + nor * 0.008
                line.append(q)
            for _ in range(2):
                line = [line[0]] + [(a + b_ * 2 + c) / 4 for a, b_, c in zip(line, line[1:], line[2:])] + [line[-1]]
            for k, q in enumerate(line):
                r = r0 * (1.0 - 0.45 * k / 6)
                vs += [q + Vector((math.cos(g), math.sin(g), 0)) * r for g in (2 * math.pi * m / 5 for m in range(5))]
                h = smooth(self.b.neck_z - 0.02, self.chin + 0.03, q.z)
                w += [[("head", 0.15 + 0.85 * h), ("chest", 0.85 * (1 - h))]] * 5
            self.out.add(vs, _grid(7, 5) + [tuple(range(30, 35))], "hair", w)

    def hand(self, s):
        base, P = _base(), self.P
        start = ("wrist", "metacarpal", "finger")
        fs = [f for g, f in base["faces"] if g == "body" and all((self.main[k].startswith(start) or self.arm(k) and self.sleeve(k) > 1.6) and (P[k].x > 0) == (s == "L") for k in f)]
        _, pts, fs = _part(fs, P)
        pts, fs = _decimate(pts, fs, 340)
        self.out.add(pts, fs, "skin", [self.rows(p) for p in pts])

    def shoe(self, s, low):
        b, P = self.b, self.P
        ank, toe = b.at[f"foot.{s}"], b.at[f"toes.{s}"]
        turn = Matrix.Rotation(math.atan2(toe.x - ank.x, -(toe.y - ank.y)), 3, "Z")
        inv, base = turn.inverted(), Vector((ank.x, ank.y, 0))
        foot = [inv @ (P[i] - base) for i in _base()["group"]["body"] if (P[i].x > 0) == (s == "L") and P[i].z < 0.075]
        heel, tip = max(p.y for p in foot) + 0.008, min(p.y for p in foot) - 0.012
        mid, size = (max(p.x for p in foot) + min(p.x for p in foot)) / 2, (heel - tip) / 0.29
        inner = -1 if s == "L" else 1
        vs, w, ball = [], [], (inv @ (toe - base)).y
        U = [0.0, 0.03, 0.10, 0.20, 0.32, 0.45, 0.58, 0.70, 0.82, 0.92, 0.98, 1.0]
        for u in U:
            half = (0.034 + 0.016 * smooth(0.25, 0.68, u)) * math.sqrt(max(0.02, 1 - max(0, 1 - u / 0.14) ** 2)) * math.sqrt(max(0.02, 1 - max(0, (u - 0.66) / 0.34) ** 2.2)) * size
            roof = (0.095 if not low else 0.066) - (0.052 if not low else 0.030) * smooth(0.30, 0.72, u)
            roof = (roof * math.sqrt(max(0.10, 1 - max(0, (u - 0.80) / 0.2) ** 2.4)) * (0.72 + 0.28 * smooth(0, 0.06, u))) * size
            roof = max(roof, 0.030)
            spring, cx = 0.012 * smooth(0.75, 1, u) ** 2, mid + inner * 0.007 * smooth(0.5, 1, u)
            ring = [(-0.92, 0.0), (0.92, 0.0), (1.06, 0.006), (1.06, 0.022), (0.98, 0.024), (0.90, 0.024 + (roof - 0.024) * 0.55), (0.50, 0.024 + (roof - 0.024) * 0.92),
                    (0.0, roof), (-0.50, 0.024 + (roof - 0.024) * 0.92), (-0.90, 0.024 + (roof - 0.024) * 0.55), (-0.98, 0.024), (-1.06, 0.022), (-1.06, 0.006)]
            for x, z in ring:
                y = heel - u * (heel - tip)
                vs.append(turn @ Vector((cx + x * half, y, z + spring)) + base)
                t = smooth(ball + 0.022, ball - 0.022, y)
                w.append([(f"foot.{s}", 1 - t), (f"toes.{s}", t)])
        n = 13
        fs = _grid(len(U), n) + [tuple(range(n)), tuple(range(len(vs) - n, len(vs)))]
        mats = ["sole" if j in (0, 1, 2, 3, 10, 11, 12) else "shoe" for _ in range(len(U) - 1) for j in range(n)] + ["sole", "sole"]
        self.out.add(vs, fs, mats, w)

    # ---- outfits
    def dress(self):
        b, spec, P = self.b, self.b.spec, self.P
        hip, ankle, nz = self.hip_z, self.ankle_z, b.neck_z
        self.neck_ring()
        self.skin_head()
        self.hand("L")
        self.hand("R")
        top, long_ = spec["top"], spec["sleeve"] == "long"
        end = 2.02 if long_ else 0.62
        if not long_:
            self.shell(lambda k: self.arm(k) and self.sleeve(k) > end - 0.30, lambda k: 0.0, 0, "skin", lip=0, tris=420)
        woman = spec.get("woman", 0)
        waist = hip + 0.13 * b.s
        thick = {"jacket": 0.022, "hoodie": 0.020, "shirt": 0.010, "vest": 0.010}.get(top, 0.007)
        hem = {"jacket": hip - 0.09, "hoodie": hip - 0.02, "tee": hip - 0.03, "blouse": hip + 0.01, "dress": hip + 0.04, "shirt": hip + 0.075, "vest": hip - 0.02}[top]
        if spec.get("skirt") and top == "blouse":
            hem = hip + 0.02
        loose = {"tee": 0.010, "hoodie": 0.010, "jacket": 0.004}.get(top, 0.004)

        def off(k):
            if self.arm(k):
                t = self.sleeve(k)
                slim_ = 1 - 0.45 * smooth(0.45, 0.1, t)
                if long_:
                    return slim_ * thick * (0.75 if t > 1.9 else 1.0) + (0.006 * math.exp(-((t - 1.72) / 0.12) ** 2) if top in ("hoodie", "jacket") else 0)
                return thick * slim_ + 0.010 * smooth(0.2, end, t)
            d = P[k].z - hem
            return thick + loose * smooth(0.30, 0.05, d) - (0.6 * thick if top == "hoodie" and d < 0.03 else 0)
        body_ = lambda k: P[k].z < nz + 0.012 and (self.sleeve(k) < end if self.arm(k) else P[k].z > hem - 0.012)
        shirt = self.shell(body_, off, {"jacket": 9, "hoodie": 9, "tee": 7}.get(top, 5) if not woman else 3, "top", hem, neck=True, tris=2000)
        if top in ("tee", "blouse", "dress", "hoodie"):
            self.collar("top", 0.008)
        # legs
        if spec["legs"] == "bare":
            self.shell(lambda k: not self.arm(k) and P[k].z < (hip - 0.25 if spec["skirt"][0] > 0.3 else 0.3), lambda k: 0.0, 0, "skin", lip=0, tris=800)
            self.skirt(waist if top == "dress" else waist + 0.02, (spec["skirt"][0] - (0.10 if self.sit and spec["skirt"][0] > 0.3 else 0)) * b.s, 1.0 if self.sit else spec["skirt"][1], sit=self.sit)
        else:
            fit = 0.012 if spec["legs"] == "trousers" else 0.007
            slim = 0.6 if woman else 1.0
            over = 0.0065 if spec.get("tuck") else 0.0
            self.shell(lambda k: not self.arm(k) and P[k].z < hem + (0.045 if spec.get("tuck") else 0.05) and P[k].z > ankle - 0.03,
                       lambda k: 0.003 + (0.010 + over if spec.get("tuck") and P[k].z > hip else 0) + slim * (fit * smooth(hip - 0.05, hip - 0.2, P[k].z) + 0.012 * smooth(hip - 0.2, ankle + 0.1, P[k].z)), 4, "bottom", ankle - 0.028, tris=1600)
        for s in "LR":
            self.shoe(s, bool(woman))
        # what makes each outfit itself
        chest = b.at["chest"].z
        if top == "shirt":
            self.collar("top")
            self.belt(shirt, hip + 0.088, hip + 0.120, "shoe", 0.011)
        elif top == "jacket":
            self.collar("top", 0.022)
            z1, z0 = nz - 0.062, chest - 0.02
            self.patch(shirt, lambda t: (-0.050 * t - 0.004, 0.050 * t + 0.004, z0 + (z1 - z0) * t), "extra", 0.003, 8, 5)
            for sx in (-1, 1):
                self.patch(shirt, lambda t, sx=sx: tuple(sorted((sx * (0.050 * t + 0.002), sx * (0.050 * t + 0.010 + 0.042 * math.sin(math.pi * min(1, t * 0.8 + 0.08)))))) + (z0 + (z1 - z0) * t,), "top", 0.009, 8, 3)
            self.patch(shirt, lambda t: (-0.005, 0.005, hem + 0.01 + (z0 - hem - 0.01) * t), "shoe", 0.004, 8, 2)
        elif top == "hoodie":
            z0 = hem + 0.055
            self.patch(shirt, lambda t: (-0.12 + 0.045 * smooth(0.35, 1, t), 0.12 - 0.045 * smooth(0.35, 1, t), z0 + 0.15 * t), "top", 0.010, 6, 7)
            for sx in (-1, 1):
                self.patch(shirt, lambda t, sx=sx: (sx * 0.032 - 0.0035, sx * 0.032 + 0.0035, nz - 0.055 - 0.15 * t), "extra", 0.007, 7, 2)
        elif top == "vest":
            self.collar("top")
            low = hip + 0.02
            vest = self.shell(lambda k: not self.arm(k) and low - 0.012 < P[k].z < nz - 0.012 and abs(P[k].x) < b.at["arm.L"].x - 0.012, lambda k: 0.026, 5, "hivis", low, tris=700)
            self.belt(vest, low + 0.07, low + 0.12, "tape")
            self.belt(vest, low + 0.20, low + 0.25, "tape")
            self.patch(vest, lambda t: (-0.006, 0.006, low + 0.01 + (nz - 0.13 - low) * t), "tape", 0.004, 8, 2)
        # headwear
        hat, ez = spec.get("hat"), self.eye.z
        if spec["hair"] == "braids":
            self.braids()
        if hat == "beanie":
            self.dome(0.042, -0.018, 0.013, "extra", slouch=0.8, cuff=0.006)
        elif hat == "cap":
            pt = self.dome(0.052, 0.012, 0.015, "extra", slouch=0.2)
            self.brim(pt, 0.078, "extra")
        elif hat == "flatcap":
            pt = self.dome(0.050, 0.010, 0.012, "extra", bump=lambda t, a: 0.014 * math.sin(math.pi * min(1, t * 1.3)) * (0.5 - 0.5 * math.sin(a)))
            self.brim(pt, 0.042, "extra", 55, 0.018)
        elif hat == "turban":
            self.dome(0.052, -0.035, 0.012, "extra", n=26, rows=9, slouch=0.9,
                      bump=lambda t, a: 0.034 * math.sin(math.pi * min(1, t * 1.05 + 0.12)) * (0.62 + 0.38 * math.sin(a)) + 0.005 * math.cos(3 * a + 9 * t))
            vs, n = [], 26  # the twisted roll round the forehead
            for j in range(n):
                a = 2 * math.pi * j / n
                d = Vector((math.cos(a), math.sin(a), 0))
                z = ez + 0.012 + 0.047 * (0.5 - 0.5 * math.sin(a))
                hit = self.skull.ray_cast(Vector((0, self.centre.y, z)) + d * 0.4, -d)
                m = (hit[0] or Vector((0, self.centre.y, z)) + d * 0.085) + d * 0.013
                if abs(m.x) > 0.085:
                    m.x = math.copysign(0.085 + (abs(m.x) - 0.085) * 0.4, m.x)
                r = 0.016 + 0.003 * math.cos(a * 5)
                vs += [m + d * r * 0.8 * math.cos(g) + UP * r * 1.15 * math.sin(g) for g in (2 * math.pi * q / 6 for q in range(6))]
            self.out.add(vs, _grid(n, 6) + [((n - 1) * 6 + q, (n - 1) * 6 + (q + 1) % 6, (q + 1) % 6, q) for q in range(6)], "extra", "head")
        elif hat == "scarf":
            m = (self.chin + ez + 0.05) / 2
            self.drape(nz - 0.13 * b.s, 47, m, (ez + 0.062 - self.chin) / 2 + 0.002, "extra", 0.011, 0.004, inward=0.30, flare=0.030)
        elif hat == "hood":
            m = (self.chin - 0.02 + ez + 0.065) / 2
            self.drape(nz - 0.045, 50, m, (ez + 0.066 - self.chin + 0.03) / 2, "top", 0.020, 0.022, inward=0.55, flare=0.006)
        return self.out


SHADE = (0.30, 0.32, 0.37)  # how much of the skin colour is left in the shadowed face, slightly cooler


def _materials():
    """Shared materials. Colours come from the mesh object's own properties, so one mesh dresses many people."""
    found = [bpy.data.materials.get("Crowd " + n) for n in MATS]
    if all(found):
        return found
    fixed = {"sole": ((0.055, 0.052, 0.05), 0.8), "hair": ((0.011, 0.009, 0.009), 0.9), "hivis": ((0.80, 0.27, 0.02), 0.7), "tape": ((0.62, 0.64, 0.62), 0.35)}
    out = []
    for n in MATS:
        col, rough = fixed.get(n, ((0.2, 0.2, 0.2), {"skin": 0.58, "shoe": 0.55}.get(n, 0.88)))
        m = material("Crowd " + n, col, rough)
        nt = m.node_tree
        pr = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
        if n == "hivis":
            pr.inputs["Emission Color"].default_value, pr.inputs["Emission Strength"].default_value = (*col, 1), 0.10
        if n not in fixed:
            at = nt.nodes.new("ShaderNodeAttribute")
            at.attribute_type, at.attribute_name = "OBJECT", n
            last = at.outputs["Color"]
            if n == "skin":
                def attr(name):
                    x = nt.nodes.new("ShaderNodeAttribute")
                    x.attribute_name = name
                    return x.outputs["Fac"]

                def mix(kind, fac, a, b_):
                    x = nt.nodes.new("ShaderNodeMix")
                    x.data_type = kind
                    want = {"RGBA": "RGBA", "FLOAT": "VALUE"}[kind]
                    ins = [s for s in x.inputs if s.type == want and s.enabled]
                    if kind == "FLOAT":
                        f, p, q = ins
                    else:
                        f, (p, q) = next(s for s in x.inputs if s.type == "VALUE" and s.enabled), ins
                    nt.links.new(fac, f)
                    for sock, val in ((p, a), (q, b_)):
                        if hasattr(val, "node"):
                            nt.links.new(val, sock)
                        else:
                            sock.default_value = val
                    return next(s for s in x.outputs if s.type == want and s.enabled)
                shade, hair = attr("shade"), attr("hair")
                last = mix("RGBA", hair, last, (0.011, 0.009, 0.009, 1))
                dim = nt.nodes.new("ShaderNodeVectorMath")
                dim.operation = "MULTIPLY"
                dim.inputs[1].default_value = SHADE
                nt.links.new(last, dim.inputs[0])
                last = mix("RGBA", shade, last, dim.outputs[0])
                nt.links.new(mix("FLOAT", shade, 0.40, 0.0), pr.inputs["Specular IOR Level"])
                nt.links.new(mix("FLOAT", shade, mix("FLOAT", hair, 0.58, 0.92), 1.0), pr.inputs["Roughness"])
            nt.links.new(last, pr.inputs["Base Color"])
        out.append(m)
    return out


def _mesh(name, lod, sit=False):
    """Shared mesh of a variant, plus the vertex-group order it needs."""
    sit = sit and bool(VARIANTS[name].get("skirt"))
    key = f"Crowd_{name}_{'low' if lod else 'mid'}{'_sit' if sit else ''}"
    me = bpy.data.meshes.get(key)
    if me:
        return me
    if lod:
        src = _mesh(name, 0, sit)
        ob = bpy.data.objects.new("tmp", src)
        for b in PARENT:
            ob.vertex_groups.new(name=b)
        bpy.context.scene.collection.objects.link(ob)
        md = ob.modifiers.new("d", "DECIMATE")
        md.ratio = 0.30
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
        me.name = key
        bpy.data.objects.remove(ob)
        return me
    g = _Dresser(body(name), sit).dress()
    me = bpy.data.meshes.new(key)
    me.from_pydata(g.v, [], g.f)
    for m in _materials():
        me.materials.append(m)
    me.polygons.foreach_set("material_index", g.m)
    me.polygons.foreach_set("use_smooth", [True] * len(g.f))
    for n, vals in (("shade", g.shade), ("hair", g.hair)):
        me.attributes.new(n, "FLOAT", "POINT").data.foreach_set("value", vals)
    order = list(PARENT)
    ob = bpy.data.objects.new("tmp", me)
    groups = [ob.vertex_groups.new(name=b) for b in order]
    for i, rows in enumerate(g.w):
        t = sum(w for _, w in rows) or 1
        for b, w in rows:
            groups[order.index(b)].add([i], w / t, "REPLACE")
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    bpy.data.objects.remove(ob)
    return me


def _armature(name):
    key = f"Crowd_{name}_rig"
    arm = bpy.data.armatures.get(key)
    if arm:
        return arm
    b = body(name)
    arm = bpy.data.armatures.new(key)
    ob = bpy.data.objects.new("tmp", arm)
    bpy.context.scene.collection.objects.link(ob)
    old = bpy.context.view_layer.objects.active
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for n, p in PARENT.items():  # every bone points along +Y, so pose rotations are plain body-space rotations
        e = arm.edit_bones.new(n)
        e.head, e.tail, e.roll = b.at[n], b.at[n] + Vector((0, 0.05, 0)), 0
        if p:
            e.parent = arm.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = old
    bpy.data.objects.remove(ob)
    return arm


def rig_of(person):
    return next(o for o in person.children if o.type == "ARMATURE")


def mesh_of(person):
    return next(o for o in rig_of(person).children if o.get("crowd_body"))


def person(variant, detail="grey", col=None, seed=0, lod=0, scale=1.0, name=None, sit=False):
    """One person in rest pose. Returns the root Empty. `variant`: name or number. lod=1 is a third of the triangles, for far away."""
    variant = NAMES[variant % len(NAMES)] if isinstance(variant, int) else variant
    col = col or bpy.context.scene.collection
    me, arm = _mesh(variant, lod, sit), _armature(variant)
    name = name or "Person_" + variant
    root, rig, ob = bpy.data.objects.new(name, None), bpy.data.objects.new(name + "_rig", arm), bpy.data.objects.new(name + "_body", me)
    root.empty_display_size = 0.3
    rig.parent, ob.parent = root, rig
    rig.hide_render = True
    arm.display_type = "STICK"
    for b in PARENT:
        if b not in ob.vertex_groups:
            ob.vertex_groups.new(name=b)
    ob.modifiers.new("Rig", "ARMATURE").object = rig
    rnd = random.Random(f"{variant}{seed}")
    tops, bottoms, extras = COLOURS[variant]
    ob["crowd_body"] = True
    ob["skin"], ob["top"], ob["bottom"], ob["extra"] = (list(rnd.choice(x)) for x in (SKINS, tops, bottoms, extras))
    ob["shoe"] = list(SHOES.get(variant, (0.035, 0.022, 0.018)))
    root["variant"], root["speed"] = variant, 0.0
    root.scale = (scale,) * 3
    for o in (root, rig, ob):
        col.objects.link(o)
    if rig.pose is None:  # a new object gets its pose on the first update
        bpy.context.view_layer.update()
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return root


# ---------------------------------------------------------------- solver
def turned(pitch=0, yaw=0, roll=0):
    """Degrees: pitch forward, yaw to the left, roll to the left side."""
    return Quaternion(UP, math.radians(yaw)) @ Quaternion(LEFT, math.radians(pitch)) @ Quaternion((0, 1, 0), math.radians(roll))


def _limb(h, t, r1, r2, pole0, pole):
    """Two-bone reach from h to t. r1, r2: rest vectors. Returns both rotations and the end point."""
    l1, l2 = r1.length, r2.length
    d = t - h
    L = max(abs(l1 - l2) + 0.02, min(d.length, (l1 + l2) * 0.997))
    u = d.normalized()
    pole = (pole - u * pole.dot(u)).normalized()
    x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    mid = u * x + pole * math.sqrt(max(0, l1 * l1 - x * x))
    axis0, axis = (r1 + r2).cross(pole0), u.cross(pole)
    a = lambda r, v: _between(r, axis0, v, axis)
    return a(r1, mid), a(r2, u * L - mid), h + u * L


def solve(b, D, hip, feet, hands, curl=None):
    """Body-space rotations -> {bone: local rotation}, pelvis offset.

    D: rotations for pelvis, spine, chest, neck, head, shoulder.L/R (missing ones follow). hip: middle of the hip joints.
    feet[s] = (ankle, rotation, toe bend, knee direction). hands[s] = dict(to=wrist or None, arm=, fore= directions, along=, palm=, pole=).
    """
    at, D = b.at, dict(D)
    for n in ("spine", "chest", "neck", "head", "shoulder.L", "shoulder.R"):
        D.setdefault(n, D[{"spine": "pelvis", "chest": "spine", "neck": "chest", "head": "neck"}.get(n, "chest")])
    for s, side in (("L", 1), ("R", -1)):  # a hanging arm lets the shoulder sink
        if hands[s].get("to") is None or hands[s]["to"].z < hip.z + 0.1:
            D["shoulder." + s] = D["shoulder." + s] @ Quaternion((0, 1, 0), math.radians(7 * side))
    D["twist"], D["look1"], D["look2"] = D["pelvis"], D["chest"], D["neck"]
    pos = {"pelvis": hip - D["pelvis"] @ (b.hip - at["pelvis"])}

    def place(n):
        if n not in pos:
            p = PARENT[n]
            pos[n] = place(p) + D[p] @ (at[n] - at[p])
        return pos[n]
    for s, side in (("L", 1), ("R", -1)):
        a, foot, bend, knee = feet[s]
        r1, r2 = at[f"shin.{s}"] - at[f"thigh.{s}"], at[f"foot.{s}"] - at[f"shin.{s}"]
        D[f"thigh.{s}"], D[f"shin.{s}"], _ = _limb(place(f"thigh.{s}"), a, r1, r2, AHEAD, knee)
        D[f"foot.{s}"] = foot
        D[f"toes.{s}"] = Quaternion(foot @ LEFT, -bend) @ foot
        h = hands[s]
        r1, r2 = at[f"fore.{s}"] - at[f"arm.{s}"], at[f"hand.{s}"] - at[f"fore.{s}"]
        u0 = (r1 + r2).normalized()
        pole0 = r1 - u0 * r1.dot(u0)
        sh = place(f"arm.{s}")
        to = h.get("to")
        if to is None:
            e = h["arm"].normalized() * r1.length
            to = sh + e + h["fore"].normalized() * r2.length
            u = (to - sh).normalized()
            back = D["chest"] @ Vector((side * 0.35, 1, 0))
            pole = (e - u * e.dot(u)) + back * 0.03
        else:
            pole = h.get("pole") or D["chest"] @ Vector((side * 0.5, 0.7, -0.6))
        D[f"arm.{s}"], fore, _ = _limb(sh, to, r1, r2, pole0, pole)
        ax = (fore @ r2).normalized()
        along = h.get("along") or ax
        palm = h.get("palm") or D["chest"] @ Vector((-side, 0.30, 0))
        hand = _between(b.along[s], b.palm[s], along, palm)
        rel = hand @ fore.inverted()
        if rel.w < 0:
            rel.negate()
        tw = 2 * math.atan2(Vector((rel.x, rel.y, rel.z)).dot(ax), rel.w)
        tw = (tw + math.pi) % (2 * math.pi) - math.pi
        D[f"fore.{s}"], D[f"fore2.{s}"], D[f"hand.{s}"] = Quaternion(ax, tw * 0.3) @ fore, Quaternion(ax, tw * 0.7) @ fore, hand
        c = h.get("curl", 0)
        D[f"fingers.{s}"] = hand @ Quaternion(b.along[s].cross(b.palm[s]), math.radians(c))
    local = {n: (D[PARENT[n]].inverted() @ D[n] if PARENT[n] else D[n]) for n in PARENT if n not in FREE}
    return local, pos["pelvis"] - at["pelvis"]


def _action(name, frames, loop=True):
    """Action from solved frames (list of solve() results), one key per frame. Last key repeats the first."""
    act = bpy.data.actions.new(name)
    act.use_fake_user = False
    slot = act.slots.new(id_type="OBJECT", name="rig")
    bag = act.layers.new("Layer").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
    rows = frames + frames[:1] if loop else frames
    n = len(rows)

    def curve(path, i, vals):
        fc = bag.fcurves.new(path, index=i)
        fc.keyframe_points.add(n)
        fc.keyframe_points.foreach_set("co", np.stack([np.arange(n), vals], 1).ravel())
        fc.keyframe_points.foreach_set("interpolation", [1] * n)
        fc.update()
    for b in rows[0][0]:
        q = np.array([tuple(r[0][b]) for r in rows])
        for i in range(1, n):
            if q[i] @ q[i - 1] < 0:
                q[i] *= -1
        for i in range(4):
            curve(f'pose.bones["{b}"].rotation_quaternion', i, q[:, i])
    loc = np.array([tuple(r[1]) for r in rows])
    for i in range(3):
        curve('pose.bones["pelvis"].location', i, loc[:, i])
    return act


# ---------------------------------------------------------------- walks
_C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
CLIPS = {"brisk": ("35_01", 2, 356), "stride": ("07_01", 2, 314), "street": ("02_01", 2, 342), "casual": ("105_22", 1202, 1682), "slow": ("105_23", 442, 1042), "tired": ("105_13", 1822, 2422)}
_CYCLE = {}


def _ring_soft(x, w):
    k = np.hanning(w + 2)[1:-1]
    k /= k.sum()
    n = len(x)
    return sum(k[i] * np.roll(x, i - w // 2, axis=0) for i in range(w)) if n else x


def _cycle(clip):
    """A seamless two-step or four-step loop from a recording, walking to -Y, with the forward travel taken out."""
    if clip in _CYCLE:
        return _CYCLE[clip]
    file, first, last = CLIPS[clip]
    bv = Bvh(os.path.join(HERE, "mocap", file + ".bvh"))
    J = {n: i for i, n in enumerate(bv.names)}
    pos, rot = bv.frames(np.round(np.arange(first, last, 1 / (FPS * bv.dt))).astype(int))
    pos, rot = pos @ _C.T, _C @ rot @ _C.T
    hips, w = J["Hips"], 8
    F, ground = len(pos), pos[:, hips] * np.array([1, 1, 0])
    rel = pos - ground[:, None]
    # turn-free comparison: same heading matters too, so the raw offsets are compared
    best = None
    for a in range(w, F - 24):
        for e in range(a + 24, min(F, a + 80)):
            gap = np.linalg.norm(rel[a - w // 2:a + 1] - rel[e - w // 2:e + 1], axis=2).mean() * (1.0 if e - a > 48 else 1.35)
            if best is None or gap < best[0]:
                best = gap, a, e
    gap, a, e = best
    move = ground[e] - ground[a]
    p, r = pos[a:e].copy(), rot[a:e].copy()
    n = e - a
    for i in range(w):
        t = (i + 1) / (w + 1)
        t = t * t * (3 - 2 * t)
        p[n - w + i] = (1 - t) * p[n - w + i] + t * (pos[a - w + i] + move)
        u, _, v = np.linalg.svd((1 - t) * r[n - w + i] + t * rot[a - w + i])
        r[n - w + i] = u @ v
    turn = -math.atan2(move[0], -move[1])
    z = np.array(Matrix.Rotation(turn, 3, "Z"))
    p, r, move = (p - ground[a]) @ z.T, z @ r, z @ move
    p = p - move * (np.arange(n) / n)[:, None, None]
    p[:, :, :2] -= p[:, hips, :2].mean(0)
    off = {k: _C @ bv.offset[i] for k, i in J.items()}
    _CYCLE[clip] = dict(n=n, pos=p, rot=r, step=-move[1], J=J, off=off, gap=gap)
    return _CYCLE[clip]


PUSH_GRIP = Vector((0.25, -0.60, 0.98))  # wrists on a cart's push bar, for a 1.75 m person
HOLDS = (None, "phone", "umbrella", "bag", "sack", "push")


def _hold(b, hold, D, chest):
    """Arm targets while carrying something, relative to the moving chest. Returns {side: hand dict}."""
    s, turn = b.s, D["chest"]
    level = Quaternion(UP, math.atan2((turn @ LEFT).y, (turn @ LEFT).x))
    q = level.slerp(turn, 0.35)  # mostly upright
    P = lambda x, y, z: chest + q @ (Vector((x, y, z)) * s)
    V = lambda x, y, z: q @ Vector((x, y, z))
    if hold == "phone":
        return {"R": dict(to=P(-0.09, -0.31, -0.03), along=V(0.30, -0.55, 0.75), palm=V(0.05, 0.85, 0.5), pole=V(-0.5, 0.3, -0.8), curl=25)}
    if hold == "umbrella":
        return {"R": dict(to=P(-0.17, -0.25, 0.10), along=V(0.25, -0.95, 0.1), palm=V(0.95, 0.25, 0), pole=V(-0.55, 0.3, -0.8), curl=58)}
    if hold == "bag":
        return {"L": dict(to=P(0.255, -0.01, -0.36), along=V(0.05, -0.06, -1), palm=V(-1, 0.1, 0), pole=V(0.4, 1, 0), curl=60)}
    if hold == "sack":
        return {"R": dict(to=P(-0.20, -0.17, 0.235), along=V(0.25, 0.42, 0.85), palm=V(0.35, 0.8, -0.5), pole=V(-0.55, -0.65, -0.5), curl=50)}
    if hold == "push":
        return {k: dict(to=chest + Vector((m * 0.24, -0.46, -0.22)) * s, along=Vector((-m * 0.1, -0.92, -0.35)), palm=Vector((-m * 0.35, -0.3, -0.9)), pole=Vector((m * 0.7, 0.4, -0.7)), curl=55) for k, m in (("L", 1), ("R", -1))}
    return {}


def _chest(b, D, hip):
    p = hip - D["pelvis"] @ (b.hip - b.at["pelvis"])
    p = p + D["pelvis"] @ (b.at["spine"] - b.at["pelvis"])
    p = p + D["spine"] @ (b.at["chest"] - b.at["spine"])
    return p + D["chest"] @ (Vector((0, b.at["chest"].y, b.at["arm.L"].z - 0.09 * b.s)) - b.at["chest"])


def walk_action(variant, clip="brisk", hold=None):
    """Looping walk on the spot. Returns (action, frames, metres travelled per loop at scale 1)."""
    key = f"Crowd_{variant}_{clip}_{hold or 'free'}"
    act = bpy.data.actions.get(key)
    b, c = body(variant), _cycle(clip)
    J, n, off, rot = c["J"], c["n"], c["off"], c["rot"]
    size = b.leg / sum(np.linalg.norm(off[x]) for x in ("LeftLeg", "LeftFoot"))
    step = c["step"] * size
    if act:
        return act, n, step
    pos = c["pos"] * size
    quat = lambda m: Matrix(m.tolist()).to_quaternion()
    vec = lambda a: Vector([float(x) for x in a])
    lean = {"sack": 13, "push": 22}.get(hold, 0)
    # trunk: the recorded movement around an average pose that is mostly our own, so nobody inherits a stoop
    trunk = {}
    for bone, joint, keep, pitch in (("pelvis", "Hips", 0.5, 0.3), ("spine", "Spine", 0.35, 0.8), ("chest", "Spine1", 0.3, 1.0), ("neck", "Neck", 0.25, 0.7), ("head", "Head", 0.2, 0.35),
                                     ("shoulder.L", "LeftShoulder", 0.3, 1.0), ("shoulder.R", "RightShoulder", 0.3, 1.0)):
        m = rot[:, J[joint]]
        u, _, v = np.linalg.svd(m.mean(0))
        mean = quat(u @ v)
        goal = turned(lean * pitch + (3 if bone == "head" else 0)) @ Quaternion().slerp(mean, keep)
        if bone in ("pelvis", "spine", "chest", "neck", "head"):  # no constant turn or sideways tilt
            f = goal @ AHEAD
            goal = turned(math.degrees(math.asin(max(-1, min(1, -f.z)))))
        trunk[bone] = [quat(x) @ mean.inverted() @ goal for x in m]
    # feet
    feet, contact = {}, {}
    drift = step / n
    for s, S in (("L", "Left"), ("R", "Right")):
        a, t = pos[:, J[S + "Foot"]], pos[:, J[S + "ToeBase"]]
        world = lambda x: np.linalg.norm((np.roll(x, -1, 0) - np.roll(x, 1, 0)) / 2 + np.array([0, -drift, 0]), axis=1) * FPS
        ref = int(np.argmin(world(a) + world(t) + 6 * np.clip(a[:, 2] - np.percentile(a[:, 2], 10), 0, None)))
        d = t[ref] - a[ref]
        yaw = math.atan2(d[0], -d[1])
        yaw = max(-0.35, min(0.35, yaw))
        r0 = b.at[f"toes.{s}"] - b.at[f"foot.{s}"]
        flat = Quaternion(UP, yaw - math.atan2(r0.x, -r0.y))
        back = quat(rot[ref, J[S + "Foot"]]).inverted()
        q = [quat(m) @ back @ flat for m in rot[:, J[S + "Foot"]]]
        ank = a.copy()
        ank[:, 2] += b.at[f"foot.{s}"].z - a[ref, 2]
        ball = np.array([ank[i] + np.array(q[i] @ r0) for i in range(n)])
        floor = b.at[f"toes.{s}"].z
        down = (world(ball) < 0.55) & (ball[:, 2] < floor + 0.05)
        shift = np.full((n, 3), np.nan)
        start = next((i for i in range(n) if not down[i]), 0)
        i = 0
        while i < n:  # each planted spell slides back at exactly walking speed
            if down[(start + i) % n]:
                e = i
                while e + 1 < n and down[(start + e + 1) % n]:
                    e += 1
                if e - i >= 3:
                    ids = [(start + k) % n for k in range(i, e + 1)]
                    travel = np.array([[0, -drift * k, 0] for k in range(len(ids))])
                    spot = np.median(ball[ids] + travel, axis=0)
                    spot[2] = floor
                    shift[ids] = spot - travel - ball[ids]
                i = e + 1
            else:
                i += 1
        good = ~np.isnan(shift[:, 0])
        ix, g = np.arange(n), np.where(good)[0]
        full = np.stack([np.interp(ix, np.r_[g - n, g, g + n], np.tile(shift[g, k], 3)) for k in range(3)], 1)
        soft = _ring_soft(full, 5)
        full = np.where(good[:, None], full, soft)
        gap = 0.012 * b.s if VARIANTS[variant].get("woman") is None else 0.0
        full[:, 0] += gap if s == "L" else -gap
        full[:, 2] += np.clip(floor - (ball + full)[:, 2], 0, None)
        height = np.clip((ball + full)[:, 2] - floor, 0, None)
        bend = []
        for i in range(n):
            nose = (q[i] @ flat.inverted()) @ Vector((math.sin(yaw), -math.cos(yaw), 0))
            bend.append(max(0.0, min(0.85, -math.asin(max(-1, min(1, nose.z))))) * (1 - min(1, height[i] / 0.05)))
        feet[s] = dict(q=q, ankle=ank + full, bend=_ring_soft(np.array(bend), 3))
        contact[s] = good
    drop = np.mean([feet[s]["ankle"][:, 2].min() - pos[:, J[S + "Foot"], 2].min() for s, S in (("L", "Left"), ("R", "Right"))])
    mid = (pos[:, J["LeftUpLeg"]] + pos[:, J["RightUpLeg"]]) / 2 + np.array([0, 0, drop])
    dips = np.zeros((n, 1))
    for i in range(n):
        for s in "LR":
            h = vec(mid[i]) + trunk["pelvis"][i] @ (b.at[f"thigh.{s}"] - b.hip)
            a = vec(feet[s]["ankle"][i])
            flat_d = math.hypot(a.x - h.x, a.y - h.y)
            dips[i] = max(dips[i], h.z - a.z - math.sqrt(max(0, (b.leg * 0.992) ** 2 - flat_d ** 2)))
    dips = _ring_soft(np.max([np.roll(dips, k, 0) for k in range(-4, 5)], 0), 9)[:, 0]
    dips = 0.5 * dips + 0.5 * np.maximum(dips, dips.mean())
    # arms
    fix, spread = {}, math.radians(VARIANTS[variant].get("spread", 1.5))
    dirs = {}
    for s, S, side in (("L", "Left", 1), ("R", "Right", -1)):
        for part, joint, child in (("arm", "Arm", "ForeArm"), ("fore", "ForeArm", "Hand")):
            v = off[S + child]
            d = rot[:, J[S + joint]] @ (v / np.linalg.norm(v))
            dirs[part, s] = [Quaternion((0, 1, 0), -side * spread) @ vec(x) for x in d]
    frames = []
    for i in range(n):
        D = {k: v[i] for k, v in trunk.items()}
        hip = vec(mid[i]) - Vector((0, 0, dips[i]))
        over = _hold(b, hold, D, _chest(b, D, hip))
        if hold == "push":  # the handles stay put
            for k, m in (("L", 1), ("R", -1)):
                over[k]["to"] = PUSH_GRIP * b.s
                over[k]["to"].x *= m
        hands = {s: over.get(s) or dict(arm=dirs["arm", s][i], fore=dirs["fore", s][i]) for s in "LR"}
        fs = {}
        for s, S in (("L", "Left"), ("R", "Right")):
            knee = vec(pos[i, J[S + "Leg"]] - (pos[i, J[S + "UpLeg"]] + pos[i, J[S + "Foot"]]) / 2) + (D["pelvis"] @ AHEAD) * 0.06
            fs[s] = vec(feet[s]["ankle"][i]), feet[s]["q"][i], float(feet[s]["bend"][i]), knee
        frames.append(solve(b, D, hip, fs, hands))
    act = _action(key, frames)
    act["contact_L"], act["contact_R"] = [int(x) for x in contact["L"]], [int(x) for x in contact["R"]]
    return act, n, step


# ---------------------------------------------------------------- props
def _tube(points, r, seg=6):
    vs = []
    for i, p in enumerate(points):
        d = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        a = d.orthogonal().normalized()
        c, rr = d.cross(a), r[i] if isinstance(r, (list, tuple)) else r
        vs += [p + (a * math.cos(g) + c * math.sin(g)) * rr for g in (2 * math.pi * j / seg for j in range(seg))]
    return vs, _grid(len(points), seg) + [tuple(range(seg)), tuple(range(len(vs) - seg, len(vs)))]


def _prop(root, kind, seed=0):
    """Thing in the hand or on the back, skinned to one bone."""
    b, rig = body(root["variant"]), rig_of(root)
    rnd = random.Random(f"{kind}{seed}")
    side = "L" if kind == "bag" else "R"
    key = f"Crowd_{b.name}_{kind}"
    me = bpy.data.meshes.get(key)
    g, a, n, t = b.grip[side], b.along[side], b.palm[side], b.thumb[side]
    bone = "chest" if kind == "sack" else f"hand.{side}"
    if not me:
        vs, fs, ix = [], [], []

        def put(v, f, m=0):
            k = len(vs)
            vs.extend(v)
            fs.extend(tuple(k + i for i in x) for x in f)
            ix.extend([m] * len(f))
        if kind == "phone":
            c = g - n * 0.004 + a * 0.015
            put([c + a * x * 0.075 + t * y * 0.037 + n * z * 0.004 for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4)], 0)
            put([c + a * x * 0.070 + t * y * 0.033 + n * 0.0046 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3)], 1)
        elif kind == "umbrella":
            lean = t
            put(*_tube([g - lean * 0.10, g + lean * 0.78], 0.006), 1)
            put(*_tube([g - lean * 0.10, g + lean * 0.03], 0.013), 1)
            top, m, rings = g + lean * 0.78, 16, 5
            u = lean.orthogonal().normalized()
            v = lean.cross(u)
            dome = []
            for i in range(1, rings + 1):
                q = i / rings
                for j in range(m):
                    w = 2 * math.pi * j / m
                    scallop = 1 - 0.05 * q * (j % 2)
                    dome.append(top + (u * math.cos(w) + v * math.sin(w)) * 0.52 * math.sin(q * 1.25) / math.sin(1.25) * scallop - lean * (0.24 * q ** 2.0 - 0.012 * (j % 2) * q))
            put(dome + [top + lean * 0.004], _grid(rings, m) + [(j, (j + 1) % m, rings * m) for j in range(m)], 0)
        elif kind == "bag":
            down = a
            w = t
            for sx in (-1, 1):
                put(*_tube([g + n * 0.012 * sx, g + down * 0.10 + w * 0.05 + n * 0.02 * sx, g + down * 0.17 + w * 0.09 + n * 0.02 * sx], 0.004, 4), 0)
                put(*_tube([g + n * 0.012 * sx, g + down * 0.10 - w * 0.05 + n * 0.02 * sx, g + down * 0.17 - w * 0.09 + n * 0.02 * sx], 0.004, 4), 0)
            loop = []
            for z, wide, deep in ((0.16, 0.12, 0.018), (0.20, 0.135, 0.050), (0.30, 0.150, 0.070), (0.40, 0.145, 0.075), (0.445, 0.115, 0.055)):
                loop += [g + down * z + w * wide * math.copysign(abs(math.cos(q)) ** 0.6, math.cos(q)) + n * deep * math.copysign(abs(math.sin(q)) ** 0.7, math.sin(q)) for q in (2 * math.pi * j / 12 for j in range(12))]
            put(loop, _grid(5, 12) + [tuple(range(12)), tuple(range(48, 60))], 0)
        elif kind == "sack":
            sh = b.at["arm.R"]
            c = Vector((sh.x * 0.55, b.at["chest"].y + 0.235 * b.s, sh.z - 0.13 * b.s))
            ax = Vector((-0.22, 0.10, 1)).normalized()
            pts, rad = [], []
            for z, r in ((-0.33, 0.07), (-0.30, 0.13), (-0.20, 0.175), (-0.05, 0.185), (0.10, 0.165), (0.20, 0.11), (0.245, 0.045), (0.265, 0.035), (0.29, 0.055)):
                bend = Vector((0, -0.16, 0)) * smooth(0.05, 0.29, z)
                pts.append(c + ax * z * b.s + bend * b.s)
                rad.append(r * b.s)
            put(*_tube(pts, rad, 12), 0)
        me = bpy.data.meshes.new(key)
        me.from_pydata(vs, [], fs)
        me.polygons.foreach_set("material_index", ix)
        me.polygons.foreach_set("use_smooth", [kind != "phone"] * len(fs))
        for name, col, rough in (("Crowd prop", None, 0.75), ("Crowd screen", (0.30, 0.42, 0.55), 0.3) if kind == "phone" else ("Crowd stick", (0.03, 0.03, 0.03), 0.4)):
            m = bpy.data.materials.get(name)
            if not m:
                m = material(name, col or (0.3, 0.3, 0.3), rough)
                pr = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
                if col is None:
                    at = m.node_tree.nodes.new("ShaderNodeAttribute")
                    at.attribute_type, at.attribute_name = "OBJECT", "tint"
                    m.node_tree.links.new(at.outputs["Color"], pr.inputs["Base Color"])
                elif name == "Crowd screen":
                    pr.inputs["Emission Color"].default_value, pr.inputs["Emission Strength"].default_value = (*col, 1), 1.2
            me.materials.append(m)
    ob = bpy.data.objects.new(f"{root.name}_{kind}", me)
    tint = {"phone": [(0.01, 0.01, 0.012)], "umbrella": [(0.02, 0.022, 0.03), (0.28, 0.03, 0.03), (0.04, 0.10, 0.22), (0.36, 0.26, 0.05), (0.08, 0.20, 0.12)],
            "bag": [(0.03, 0.03, 0.035), (0.16, 0.24, 0.42), (0.42, 0.38, 0.30)], "sack": [(0.42, 0.34, 0.22), (0.50, 0.48, 0.42)]}[kind]
    ob["tint"] = list(rnd.choice(tint))
    ob.parent = rig
    ob.vertex_groups.new(name=bone).add(range(len(me.vertices)), 1.0, "REPLACE")
    ob.modifiers.new("Rig", "ARMATURE").object = rig
    for c in root.users_collection:
        c.objects.link(ob)
    return ob


# ---------------------------------------------------------------- playing cycles
def _strip(root, act, n, tempo=1.0, phase=0.0, start=1, times=None):
    """Loop an action on a person. `times`: [(frame, loops done)] gives full control over the playback position."""
    rig = rig_of(root)
    ad = rig.animation_data or rig.animation_data_create()
    for tr in list(ad.nla_tracks):
        ad.nla_tracks.remove(tr)
    tr = ad.nla_tracks.new()
    tr.name = "cycle"
    st = tr.strips.new("cycle", 0, act)
    st.action_slot = act.slots[0]
    st.action_frame_start, st.action_frame_end = 0, n
    st.extrapolation = "HOLD"
    if times is None:
        st.scale = 1 / tempo
        st.repeat = 400
        st.frame_start = start - phase * n / tempo - 3 * n / tempo
        return st
    st.frame_start, st.frame_end = times[0][0] - 1, times[-1][0] + 1
    st.use_animated_time, st.use_animated_time_cyclic = True, True
    st.strip_time = 0
    st.keyframe_insert("strip_time", frame=times[0][0])
    fc = next(c for c in st.fcurves if c.data_path.endswith("strip_time"))
    _fill(fc, times, n)
    return st


def _fill(fc, rows, gain=1.0, step=False):
    pts = fc.keyframe_points
    pts.clear()
    pts.add(len(rows))
    pts.foreach_set("co", [x for f, v in rows for x in (f, v * gain)])
    pts.foreach_set("interpolation", [0 if step else 1] * len(rows))
    fc.update()


def _curves(ob):
    """F-curve container of an object's own action."""
    ad = ob.animation_data or ob.animation_data_create()
    if not ad.action:
        act = bpy.data.actions.new(ob.name)
        slot = act.slots.new(id_type="OBJECT", name=ob.name)
        act.layers.new("Layer").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
        ad.action, ad.action_slot = act, slot
    return ad.action.layers[0].strips[0].channelbag(ad.action_slot, ensure=True).fcurves


def _track(ob, path, index, rows, gain=1.0, step=False):
    fcs = _curves(ob)
    fc = fcs.find(path, index=index) or fcs.new(path, index=index)
    _fill(fc, rows, gain, step)


def walker(variant, clip="brisk", detail="grey", start=(0, 0), end=None, frames=(1, 900), tempo=1.0, phase=0.0, hold=None, scale=1.0, col=None, seed=0, lod=0):
    """A person walking from `start` towards `end` in a straight line at the clip's own speed times `tempo`.

    Without `end` they walk on the spot and you move the root yourself at root["speed"] metres per second.
    """
    root = person(variant, detail, col, seed, lod, scale)
    act, n, step = walk_action(root["variant"], clip, hold)
    if hold and hold != "push":
        _prop(root, hold, seed)
    _strip(root, act, n, tempo, phase, frames[0])
    root["speed"] = step / n * FPS * tempo * scale
    root["clip"] = clip
    root.location = (*start[:2], start[2] if len(start) > 2 else 0)
    if end is not None:
        d = Vector((end[0] - start[0], end[1] - start[1]))
        root.rotation_euler.z = math.atan2(d.x, -d.y)
        go = d.normalized() * root["speed"] / FPS
        for i in (0, 1):
            _track(root, "location", i, [(f, start[i] + go[i] * (f - frames[0])) for f in frames])
    return root


# ---------------------------------------------------------------- poses
def _wave(t, k=1, p=0.0):
    return math.sin(2 * math.pi * (k * t + p))


def _stand(b, t, shift=0.02, wide=0.10):
    """Feet and hips of somebody standing, weight drifting slowly."""
    s = b.s
    feet = {k: (Vector((m * wide * s, (0.02 if m > 0 else -0.03) * s, b.at["foot.L"].z)), Quaternion(UP, m * 0.12), 0.0, Vector((m * 0.15, -1, 0))) for k, m in (("L", 1), ("R", -1))}
    x = shift * (0.8 + 0.5 * _wave(t))
    hip = Vector((x, 0.005, b.hip.z - 0.018 * s - 0.004 * _wave(t, 1, 0.25)))
    return feet, hip


def _pose_spec(b, kind, t, **kw):
    """(D, hip, feet, hands) of a pose at loop position t (0..1)."""
    s = b.s
    breath = _wave(t, 3)
    V = lambda x, y, z: Vector((x, y, z)) * s
    hang = lambda m: dict(arm=Vector((m * (0.10 + math.radians(b.spec.get("spread", 1.5))), 0.04, -1)), fore=Vector((m * 0.05, -0.16, -1)))
    if kind in ("stand", "phone", "umbrella", "bag", "sack"):
        feet, hip = _stand(b, t)
        lean = 11 if kind == "sack" else 0
        look = {"phone": (30, 0), "stand": (2, 14 * _wave(t))}.get(kind, (3, 10 * _wave(t, 1, 0.3)))
        D = {"pelvis": turned(lean * 0.4, 0, -2), "spine": turned(lean * 0.8 + 1, 0, 0), "chest": turned(lean + 1 + 0.6 * breath + (5 if kind == "phone" else 0), 2 * _wave(t), 1.5),
             "neck": turned(lean * 0.5 + 0.55 * look[0], 0.5 * look[1]), "head": turned(*look)}
        over = _hold(b, None if kind == "stand" else kind, D, _chest(b, D, hip))
        if kind == "phone":
            over["R"]["curl"] += 4 * _wave(t, 5)
        return D, hip, feet, {k: over.get(k) or hang(m) for k, m in (("L", 1), ("R", -1))}
    if kind == "seated":
        h = kw.get("seat", 0.30)
        hip = Vector((0.004 * _wave(t), 0.10 * s, h + 0.085 * s))
        wide = 0.45 if b.spec.get("skirt") else 1.0
        feet = {k: (V(m * 0.17 * (0.5 + wide / 2), -0.36 - (0.05 if m > 0 else 0), 0) + Vector((0, 0, b.at["foot.L"].z)), Quaternion(UP, m * 0.25 * wide), 0.0, Vector((m * 0.42 * wide, -0.6, 0.9))) for k, m in (("L", 1), ("R", -1))}
        nod = 12 + 10 * _wave(t, 1, 0.1)
        D = {"pelvis": turned(-4), "spine": turned(14 + 2 * _wave(t)), "chest": turned(25 + 3 * _wave(t) + 0.6 * breath, 4 * _wave(t, 1, 0.2)), "neck": turned(20 + nod * 0.3), "head": turned(nod, 18 * _wave(t, 1, 0.35))}
        r = 0.5 + 0.5 * _wave(t, 2)
        hands = {"L": dict(to=V(0.10 + 0.09 * wide, -0.33, 0) + Vector((0, 0, h + 0.27 * s)), along=Vector((-0.35, -0.75, -0.55)), palm=Vector((-0.2, 0.2, -1)), pole=Vector((0.8, 0.2, -0.3))),
                 "R": dict(to=V(-0.12 - 0.05 * r, -0.44 - 0.07 * r, 0) + Vector((0, 0, h + (0.10 + 0.07 * _wave(t, 2, 0.25)) * s)), along=Vector((0.15, -0.8, -0.6)), palm=Vector((0.35, 0.1, -0.9)), pole=Vector((-0.8, 0.3, 0.1)), curl=15 + 20 * r)}
        return D, hip, feet, hands
    if kind == "buyer":
        feet = {k: (V(m * 0.15, -0.05 * m, 0) + Vector((0, 0, b.at["foot.L"].z)), Quaternion(UP, m * 0.2), 0.0, Vector((m * 0.2, -1, 0))) for k, m in (("L", 1), ("R", -1))}
        a, c = _wave(t, 2), _wave(t, 2, 0.5)
        hip = Vector((0.015 * _wave(t), 0.17 * s, b.hip.z - 0.12 * s + 0.01 * _wave(t, 1, 0.3)))
        z = kw.get("heap", 0.30)
        k = 1 - 0.72 * smooth(0.35, 0.85, z)  # goods on a table need much less bending
        hip = hip.lerp(Vector((hip.x, 0.03 * s, b.hip.z - 0.02 * s)), 1 - k)
        D = {"pelvis": turned(42 * k), "spine": turned(58 * k + 2 * a), "chest": turned(70 * k + 3 * a, 5 * a), "neck": turned(66 * k + 8 * (1 - k)), "head": turned(58 * k + 28 * (1 - k) + 5 * _wave(t, 1), 9 * _wave(t, 1, 0.2)),
             "shoulder.L": turned(74 * k + 3 * a, 5 * a), "shoulder.R": turned(74 * k + 3 * a, 5 * a)}
        hands = {side: dict(to=V(m * 0.13 + 0.05 * q, -0.40 - 0.10 * k - 0.05 * _wave(t, 1), 0) + Vector((0, 0, z + (0.17 + 0.08 * max(0, q)) * s)), along=Vector((-m * 0.2, -0.55, -0.85)), palm=Vector((-m * 0.7, 0.4, -0.3)), pole=Vector((m * 0.9, 0.5, 0.3)), curl=30 + 15 * q)
                 for side, m, q in (("L", 1, a), ("R", -1, c))}
        return D, hip, feet, hands
    if kind == "tout":
        # stands on the sill, right hand on the door rail behind him, hangs outwards (to the front) and waves people in
        w, shout = _wave(t, 4), 0.5 + 0.5 * _wave(t, 2)
        feet = {"L": (V(0.10, -0.06, 0) + Vector((0, 0, b.at["foot.L"].z)), Quaternion(UP, 0.25), 0.0, Vector((0.3, -1, 0))), "R": (V(-0.12, 0.05, 0) + Vector((0, 0, b.at["foot.L"].z)), Quaternion(UP, -0.3), 0.0, Vector((-0.3, -1, 0)))}
        hip = Vector((0.03 * s, -0.13 * s, b.hip.z - 0.075 * s + 0.012 * w))
        D = {"pelvis": turned(8, 8, 3), "spine": turned(16, 14, 6), "chest": turned(24 + 2 * w, 22, 9), "neck": turned(12, 26, 6), "head": turned(-6 - 7 * shout, 32 + 8 * _wave(t), 4)}
        hands = {"R": dict(to=V(-0.36, 0.13, 1.52), along=Vector((-0.35, 0.35, 0.85)), palm=Vector((-0.8, 0.5, 0)), pole=Vector((-0.6, 0.2, -1)), curl=62),
                 "L": dict(to=V(0.40 + 0.03 * w, -0.52 + 0.04 * w, 1.36 + 0.10 * w), along=Vector((0.35, -0.65 + 0.30 * w, 0.55 + 0.45 * w)), palm=Vector((-0.4, 0.5, 0.6)), pole=Vector((0.6, 0.2, -0.9)), curl=10 + 12 * w)}
        return D, hip, feet, hands
    raise ValueError(f"unknown pose {kind!r}; use one of {POSES}")


POSES = ("stand", "seated", "buyer", "phone", "umbrella", "bag", "sack", "tout", "push")
LOOP = 150  # frames of a pose loop


def pose_action(variant, kind, **kw):
    key = f"Crowd_{variant}_pose_{kind}" + "".join(f"_{k}{v:.2f}" for k, v in sorted(kw.items()))
    act = bpy.data.actions.get(key)
    if act:
        return act
    b = body(variant)
    return _action(key, [solve(b, *_pose_spec(b, kind, i / LOOP, **kw)) for i in range(LOOP)])


def pose(variant, kind, detail="grey", at=(0, 0, 0), facing=0.0, phase=0.0, tempo=1.0, scale=1.0, col=None, seed=0, lod=0, **kw):
    """A person holding a gently moving pose. seated: seat=height; buyer: heap=height of the goods; push: walks on the spot, move the root at root["speed"]."""
    if kind == "push":
        root = walker(variant, "street", detail, at, None, (1, 900), 0.8 * tempo, phase, "push", scale, col, seed, lod)
    else:
        root = person(variant, detail, col, seed, lod, scale, sit=kind == "seated")
        _strip(root, pose_action(root["variant"], kind, **kw), LOOP, tempo, phase)
        if kind in ("phone", "umbrella", "bag", "sack"):
            _prop(root, kind, seed)
    root["pose"] = kind
    root.location = (at[0], at[1], at[2] if len(at) > 2 else 0)
    root.rotation_euler.z = facing
    return root


def _where(root, f):
    """Position, yaw and scale of a root at a frame, without changing the scene's frame."""
    loc, yaw = root.location.copy(), root.rotation_euler.z
    if root.animation_data and root.animation_data.action:
        for fc in _curves(root):
            if fc.data_path == "location":
                loc[fc.array_index] = fc.evaluate(f)
            elif fc.data_path == "rotation_euler" and fc.array_index == 2:
                yaw = fc.evaluate(f)
    return loc, yaw


def turn_heads(person, frame_start, frame_end, target, ease=14, amount=1.0, limit=75):
    """Turn a person's (or list of people's) head towards `target` from frame_start to frame_end, easing in and out.

    target: (x, y, z), an object, or a function frame -> (x, y) or (x, y, z). Keys only the two free neck bones,
    so it layers over any walk or pose and can be called again for a later stretch.
    """
    if isinstance(person, (list, tuple)):
        for p in person:
            turn_heads(p, frame_start, frame_end, target, ease, amount, limit)
        return
    rig, b = rig_of(person), body(person["variant"])
    if hasattr(target, "matrix_world"):
        ob = target
        target = (lambda f: _where(ob, f)[0]) if ob.animation_data else (lambda f: ob.matrix_world.translation)
    rows = []
    last = None
    for f in sorted(set(range(int(frame_start), int(frame_end), 3)) | {int(frame_end)}):
        p = Vector(target(f)) if callable(target) else Vector(target)
        loc, yaw = _where(person, f)
        k = person.scale.x
        if len(p) == 2:
            p = Vector((p.x, p.y, 1.6))
        d = p - loc - Vector((0, 0, b.at["head"].z * k + 0.07))
        a = math.atan2(d.x, -d.y) - yaw
        a = (a + math.pi) % (2 * math.pi) - math.pi
        if last is not None:  # do not flip sides when the target passes behind
            a += 2 * math.pi * round((last - a) / (2 * math.pi))
        last = a
        lim = math.radians(limit)
        on = smooth(0, ease, f - frame_start) * smooth(0, ease, frame_end - f) * amount
        behind = smooth(math.radians(165), math.radians(115), abs(a))  # gives up once the target is well behind
        side = max(-lim, min(lim, a)) * on * behind
        down = max(-0.35, min(0.5, math.atan2(-d.z, math.hypot(d.x, d.y)))) * on * behind
        rows.append((f, side, down))
    for bone, share, dip in (("look1", 0.4, 0.3), ("look2", 0.6, 0.7)):
        q = [Quaternion(UP, a * share) @ Quaternion(LEFT, e * dip) for _, a, e in rows]
        path = f'pose.bones["{bone}"].rotation_quaternion'
        fcs = _curves(rig)
        for i in range(4):
            fc = fcs.find(path, index=i) or fcs.new(path, index=i)
            old = [(k.co.x, k.co.y) for k in fc.keyframe_points if not rows[0][0] <= k.co.x <= rows[-1][0]]
            _fill(fc, sorted(old + [(r[0], x[i]) for r, x in zip(rows, q)]))


# ---------------------------------------------------------------- the street
NORTH, SOUTH = 18.0, -42.0
BLOCK = NORTH - SOUTH
KEEP = 0.55
FAST = ("brisk", "stride", "street", "brisk", "stride", "casual")


def _lane(rnd, count, clips, frames, roofed=False):
    """Walkers in single file on a ring as long as the block. Returns [(variant, clip, hold, metres walked per frame)]."""
    people = []
    names = [NAMES[i % len(NAMES)] for i in range(count + len(NAMES))]
    names = [x for k in range(0, len(names), len(NAMES)) for x in rnd.sample(names[k:k + len(NAMES)], len(names[k:k + len(NAMES)]))][:count]
    for v in names:
        clip = rnd.choice(clips)
        hold = rnd.choices((None, "phone", "umbrella", "bag", "sack"), (62, 9, 8, 16, 5))[0]
        if hold == "umbrella" and (roofed or VARIANTS[v].get("hat") == "hood"):  # goods hang low under the canopy
            hold = None
        _, n, step = walk_action(v, clip, hold)
        people.append(dict(variant=v, clip=clip, hold=hold, n=n, step=step, want=step / n * FPS * rnd.uniform(0.96, 1.10)))
    gap = BLOCK / count
    d = np.array([gap * (i + rnd.uniform(-0.28, 0.28)) for i in range(count)])
    v = np.array([p["want"] for p in people])
    want, room = v.copy(), 0.95
    out = []
    lead = 240
    for f in range(frames[0] - lead, frames[1] + 1):
        front = np.roll(d, -1)
        front[-1] += BLOCK
        goal = np.minimum(want, np.maximum(0.25, (front - d - room) * 1.1))
        v += np.clip(goal - v, -0.06, 0.03)
        d = d + v / FPS
        if f >= frames[0]:
            out.append(d.copy())
    d = np.array(out)
    for i, p in enumerate(people):
        p["d"] = d[:, i]
    return people


def crowd(scene, detail="grey", frames=(1, 900), avoid=None, seats=None, buyers=None, standing=None, extras=(), density=1.0, far=True, seed=7):
    """Fill the street. Returns Collection "Crowd".

    avoid     function frame -> (x, y): Bob. Nobody's centre comes within 0.55 m.
    seats     [(x, y, facing)] or [(x, y, facing, seat height)] of sellers (standing where x > 0); None places a default row, [] none
    buyers    [(x, y, facing)] of people bending over a heap; None for a default set
    standing  [(x, y, facing, pose)] with pose "stand", "phone", "bag", "umbrella" or "sack"; None for a default set,
              or for nobody when seats or buyers are given    [(pose, variant, (x, y, z), facing)] for anything else, for example touts in bus doors
    """
    col = bpy.data.collections.new("Crowd")
    scene.collection.children.link(col)
    rnd = random.Random(seed)
    f0, f1 = frames
    F = np.arange(f0, f1 + 1)
    bob = np.array([avoid(int(f))[:2] for f in F]) if avoid else None
    near = max(2, int(round(18 * density)))
    # walkways: x of the lane, direction of travel in y, how many, clips, level of detail, ground height
    lanes = [(0.34, -1, near, FAST, 0, 0.0), (-0.34, 1, near, FAST, 0, 0.0)]
    if far:
        lanes += [(-5.05, -1, 3, FAST, 1, -0.15), (-5.40, 1, 3, FAST, 1, -0.15), (-11.9, -1, int(9 * density), FAST + ("slow", "tired"), 1, 0.0), (-12.8, 1, int(9 * density), FAST, 1, 0.0)]
    planned = []
    for x0, way, count, clips, lod, z in lanes:
        for p in _lane(rnd, count, clips, frames, abs(x0) < 1):
            p.update(x0=x0 + rnd.uniform(-0.05, 0.05), way=way, lod=lod, z=z)
            s = p["d"] % BLOCK
            p["y"] = SOUTH + s if way > 0 else NORTH - s
            planned.append(p)
    path = [p for p in planned if abs(p["x0"]) < 1]
    dropped = []
    for p in planned:
        x, squeeze = np.full(len(F), p["x0"]), np.zeros(len(F))
        if p in path:
            side = np.sign(p["x0"])
            for q in path:  # a small step aside for somebody coming the other way
                if q["way"] != p["way"]:
                    dy = np.abs(q["y"] - p["y"])
                    b = 0.5 + 0.5 * np.cos(np.pi * np.clip(dy / 1.3, 0, 1))
                    x += side * 0.045 * b
                    squeeze = np.maximum(squeeze, 0.35 * b)
            if bob is not None:
                dy = np.abs(bob[:, 1] - p["y"])
                t = np.clip((1.9 - dy) / 1.3, 0, 1)
                b = t * t * (3 - 2 * t)
                clear = bob[:, 0] + side * (KEEP + 0.035)
                x = x + b * side * np.maximum(0, side * (clear - x))
                squeeze = np.maximum(squeeze, b)
                dist = np.hypot(bob[:, 0] - x, bob[:, 1] - p["y"])
                if dist.min() < KEEP or np.abs(x).max() > 0.80:
                    dropped.append(p)
                    continue
        p["x"], p["squeeze"] = x, squeeze
    planned = [p for p in planned if "x" in p]
    for i, p in enumerate(planned):
        root = person(p["variant"], detail, col, seed * 100 + i, p["lod"], name=f"Walker_{i:02d}_{p['variant']}")
        act, n, step = walk_action(p["variant"], p["clip"], p["hold"])
        if p["hold"]:
            _prop(root, p["hold"], i)
        ph = rnd.random()
        dx = np.gradient(p["x"])
        move = np.hypot(dx, np.gradient(p["d"]))
        run = np.concatenate([[0], np.cumsum(move[1:])])
        pick = np.unique(np.r_[np.arange(0, len(F), 2), len(F) - 1])
        _strip(root, act, n, times=[(int(F[k]), float(run[k] / step + ph)) for k in pick])
        head = math.pi if p["way"] > 0 else 0.0
        veer = np.convolve(np.pad(np.arctan2(dx * -p["way"], np.gradient(p["d"])) if p["way"] < 0 else np.arctan2(-dx, np.gradient(p["d"])), 6, "edge"), np.ones(13) / 13, "valid")
        wrap = np.where(np.abs(np.diff(p["y"])) > 5)[0]
        ks = sorted(set(pick.tolist()) | {int(w) for w in wrap} | {int(w) + 1 for w in wrap})
        _track(root, "location", 0, [(int(F[k]), float(p["x"][k])) for k in ks])
        _track(root, "location", 1, [(int(F[k]), float(p["y"][k])) for k in ks])
        _track(root, "rotation_euler", 2, [(int(F[k]), head + float(veer[k])) for k in pick[::2]] + ([(int(F[-1]), head + float(veer[-1]))]))
        root.location.z, root["speed"], root["clip"] = p["z"], float(np.mean(np.gradient(p["d"])) * FPS), p["clip"]
        if len(wrap):  # steps out at one end of the block and in at the other, unseen
            for ob in [o for o in rig_of(root).children]:
                rows = [(f0, 0)] + [r for w in wrap for r in ((max(f0, int(F[w]) - 1), 1), (int(F[w]) + 3, 0))]
                _track(ob, "hide_render", 0, rows, step=True)
                _track(ob, "hide_viewport", 0, rows, step=True)
        if p["squeeze"].max() > 0.02:  # lead with the inner shoulder where it is tight
            side = np.sign(p["x0"])
            rig = rig_of(root)
            rows = [(int(F[k]), math.radians(24) * float(p["squeeze"][k])) for k in pick[::2]]
            sign = -1 if (side > 0) == (p["way"] < 0) else 1
            for j, g in ((0, lambda a: math.cos(a / 2)), (3, lambda a: math.sin(a / 2) * sign)):
                _track(rig, 'pose.bones["twist"].rotation_quaternion', j, [(f, g(a)) for f, a in rows])
    # sellers and buyers on the kerb side
    # seats and buyers on the shop side (x > 0) are at tables: the seller stands, the buyer hardly bends
    half = math.pi / 2
    if standing is None and (seats is not None or buyers is not None):
        standing = []  # the caller knows where there is room, the default spots do not
    spots = [NORTH - 3.0 - 3.3 * k for k in range(int((BLOCK - 5) / 3.3))]
    if seats is None:
        seats = [(-1.42, y, half + rnd.uniform(-0.25, 0.25)) for i, y in enumerate(spots) if i % 2 == 0 or rnd.random() < 0.35 * density]
    if buyers is None:
        buyers = [(-1.12, y - 1.15, rnd.choice((0.0, 0.0, math.pi)) + rnd.uniform(-0.2, 0.2)) for y in spots if rnd.random() < 0.55 * density]
    if standing is None:
        standing = [(-1.30, y - 1.9, half * rnd.uniform(0.4, 1.4), rnd.choice(("stand", "phone", "bag", "umbrella"))) for y in spots if rnd.random() < 0.4 * density]
        standing += [(1.02, y - 0.6, half + rnd.uniform(-0.3, 0.3), rnd.choice(("stand", "phone", "bag"))) for y in spots if rnd.random() < 0.35 * density and not -20 < y < -15]
    taken = []

    def free(x, y, r=0.52):
        if any(math.hypot(x - a, y - c) < r for a, c in taken):
            return False
        if bob is not None and np.hypot(bob[:, 0] - x, bob[:, 1] - y).min() < KEEP:
            return False
        taken.append((x, y))
        return True
    skipped = 0
    still = [("seated" if s[0] < 0 else "stand", s) for s in seats] + [("buyer" if s[0] < 0 or abs(math.cos(s[2])) > 0.7 else "stand", s) for s in buyers] + [(s[3], s) for s in standing]
    for i, (kind, s) in enumerate(still):
        if not free(s[0], s[1]):
            skipped += 1
            continue
        pool = ("dress_woman", "scarf_woman", "vest_man", "jacket_man", "tee_man", "office_man") if kind == "seated" else [v for v in NAMES if not (kind == "umbrella" and v == "hoodie_man")]
        kw = {"seat": s[3]} if kind == "seated" and len(s) > 3 else {}
        if kind == "buyer" and s[0] > 0:
            kw = {"heap": 0.72}
        root = pose(rnd.choice(pool), kind, detail, (s[0], s[1], 0), s[2], rnd.random(), rnd.uniform(0.85, 1.15), 1.0, col, seed * 100 + 50 + i, 0, **kw)
        root.name = f"{kind.capitalize()}_{i:02d}"
    for i, (kind, v, where, facing) in enumerate(extras):
        pose(v, kind, detail, where, facing, rnd.random(), col=col, seed=seed * 100 + 90 + i).name = f"{kind.capitalize()}_x{i:02d}"
    closest = min((float(np.hypot(p["x"] - q["x"], p["y"] - q["y"]).min()) for i, p in enumerate(planned) for q in planned[:i] if p in path and q in path), default=9)
    still_gap = min((float(np.hypot(p["x"] - a, p["y"] - c).min()) for p in path if "x" in p for a, c in taken), default=9)
    space = min((float(np.hypot(bob[:, 0] - p["x"], bob[:, 1] - p["y"]).min()) for p in planned if p in path), default=9) if bob is not None else None
    col["closest_pair"], col["closest_to_bob"], col["dropped"], col["closest_still"] = closest, space if space is not None else -1.0, len(dropped), still_gap
    print("CROWD walkers %d still %d | closest two walkers %.2f m, walker to still person %.2f m | closest to Bob %s | dropped for Bob %d | still spots skipped %d" % (len(planned), len(still) - skipped + len(extras), closest, still_gap, "%.2f m" % space if space is not None else "-", len(dropped), skipped))
    return col


def people(col):
    """Root Empties in a crowd collection."""
    return [o for o in col.objects if o.type == "EMPTY" and "variant" in o]


def triangles(objects):
    n = 0
    for o in objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            n += len(o.data.loop_triangles)
    return n


# ---------------------------------------------------------------- demo
def _demo(what):
    import time
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from bob_stage import stage
    scene = bpy.context.scene
    out = os.path.join(HERE, "..", "out", "blender", "act1", "crowd")
    os.makedirs(out, exist_ok=True)
    cam, _ = stage(scene, 960, 540, 16)
    scene.frame_start, scene.frame_end = 1, 900

    def shot(name, at, to, lens, size=(960, 540), frame=1):
        cam.location, cam.data.lens = at, lens
        cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = os.path.join(out, name + ".png")
        scene.frame_set(frame)
        bpy.ops.render.render(write_still=True)

    def bob(f):  # stand-in for his walk: 1.0 m/s along x = 0, swaying a little
        return 0.05 * math.sin(f / 40), 12 - 25 * (f - 1) / 750
    t0 = time.time()
    if what == "lineup":
        for i, v in enumerate(NAMES):
            r = pose(v, "stand", at=((i - 3.5) * 0.82, 0, 0), phase=i / 8)
            print("PERSON", v, "triangles", triangles([mesh_of(r)]), "far", triangles([bpy.data.objects.new("x", _mesh(v, 1))]))
        print("BUILD %.1f s" % (time.time() - t0))
        shot("lineup_front", (0, -9, 1.3), (0, 0, 0.92), 48, (960, 420))
        shot("lineup_back", (0, 9, 1.3), (0, 0, 0.92), 48, (960, 420))
        shot("lineup_close_a", (-1.64, -3.6, 1.55), (-1.64, 0, 1.35), 42)
        shot("lineup_close_b", (1.64, -3.6, 1.55), (1.64, 0, 1.35), 42)
        shot("lineup_side", (-6.5, -4.5, 1.5), (0, 0, 0.95), 45, (960, 420))
    elif what == "poses":
        who = ("dress_woman", "tee_man", "office_man", "scarf_woman", "braids_woman", "vest_man", "hoodie_man", "jacket_man")
        kinds = ("seated", "buyer", "phone", "umbrella", "bag", "sack", "tout", "push")
        for i, (v, k) in enumerate(zip(who, kinds)):
            pose(v, k, at=((i - 3.5) * 1.15, 0, 0), phase=0.1 * i, seed=i)
        shot("poses_front", (-1.5, -11.5, 1.6), (0, 0, 0.95), 45, (960, 420), 20)
        shot("poses_side", (-9.5, -6.5, 1.7), (-0.2, 0, 0.9), 42, (960, 420), 60)
        shot("poses_a", (-3.6, -4.6, 1.5), (-2.3, 0, 0.9), 36, (960, 540), 20)
        shot("poses_b", (1.4, -4.6, 1.5), (2.3, 0, 0.95), 36, (960, 540), 20)
    elif what in ("street", "clip"):
        col = crowd(scene, avoid=bob)
        ps = people(col)
        print("BUILD %.1f s" % (time.time() - t0), "people", len(ps), "objects", len(col.objects), "triangles", triangles(col.objects), "unique meshes", len({o.data for o in col.objects if o.type == "MESH"}))
        t1 = time.time()
        for f in range(2, 52):
            scene.frame_set(f)
        print("PERF whole crowd %.1f ms per frame" % ((time.time() - t1) * 20))
        if what == "street":
            for f in (1, 300):
                shot(f"street_{f:03d}", (0, 6, 1.6), (0, -6, 1.25), 28, (540, 960), f)
            shot("street_top", (-3, 6, 15), (-3, -1, 0), 24, (540, 960), 300)
            shot("street_wide", (0, 6, 1.6), (-3, -6, 1.2), 24, (960, 540), 450)
        else:
            shot("clip_check", (0, 6, 1.6), (0, -6, 1.25), 28, (360, 640), 1)
            scene.frame_start, scene.frame_end = 200, 320
            scene.eevee.taa_render_samples = 8
            os.makedirs(os.path.join(out, "clip"), exist_ok=True)
            scene.render.filepath = os.path.join(out, "clip", "")
            t1 = time.time()
            bpy.ops.render.render(animation=True)
            print("CLIP %.2f s per frame" % ((time.time() - t1) / 121))
    elif what == "inset":  # in the real street, if that module is there
        import set_street
        set_street.build(scene, "grey")
        col = crowd(scene, avoid=bob, seats=set_street.SELLER_SPOTS, buyers=set_street.BUYER_SPOTS)
        print("INSET people", len(people(col)), "crowd triangles", triangles(col.objects))
        for f in (1, 300):
            shot(f"inset_{f:03d}", (0, 7, 1.6), (0, -6, 1.2), 26, (540, 960), f)
        shot("inset_floor", (0.55, 14.5, 1.75), (-1.5, 9, 0.5), 26, (960, 540), 120)
        shot("inset_stall", (-0.6, 14, 1.7), (1.3, 9, 0.9), 26, (960, 540), 120)
    elif what == "avoid":  # Bob turning off into the side lane
        crowd(scene, avoid=lambda f: (0 if f < 700 else 3.0 * smooth(700, 850, f), 12 - min(f, 760) * 0.0385))
    elif what == "wrist":
        pose("jacket_man", "stand")
        pose("tee_man", "stand", at=(-3, 0, 0))
        shot("shoes", (-2.6, -1.5, 0.5), (-3, 0, 0.05), 70)
        pose("braids_woman", "stand", at=(3, 0, 0))
        pose("scarf_woman", "seated", at=(4, 0, 0))
        shot("back", (2.6, 1.9, 1.5), (3, 0, 1.25), 45)
        shot("sit", (2.6, -2.4, 1.0), (4, 0, 0.6), 40)
    elif what == "perf":
        for i in range(40):
            walker(i % 8, FAST[i % 6], start=((i % 8 - 4) * 0.9, (i // 8) * 1.2), end=((i % 8 - 4) * 0.9, -30), phase=i * 0.137, seed=i)
        dg = bpy.context.evaluated_depsgraph_get()
        scene.frame_set(1)
        t1 = time.time()
        for f in range(2, 102):
            scene.frame_set(f)
            dg.update()
        print("PERF 40 people, %.1f ms per frame, triangles %d" % ((time.time() - t1) * 10, triangles(scene.objects)))
    elif what == "slide":
        for v in ("office_man", "dress_woman"):
            for clip in CLIPS:
                r = walker(v, clip, start=(0, 0), end=(0, -10))
                act, n, step = walk_action(v, clip)
                rig, worst, total, count = rig_of(r), 0, 0, 0
                last = {}
                for f in range(1, 1 + 2 * n):
                    scene.frame_set(f)
                    for s in "LR":
                        p = (rig.matrix_world @ rig.pose.bones[f"toes.{s}"].matrix).translation
                        k = (f - 1) % n
                        on = act["contact_" + s][k] and act["contact_" + s][k - 1]
                        if on and s in last:
                            m = (p - last[s]).xy.length * 1000
                            worst, total, count = max(worst, m), total + m, count + 1
                        last[s] = p.copy()
                print("SLIDE %s %s loop %d frames %.2f m/s, %.0f steps/min, planted foot moves %.2f mm/frame mean, %.2f worst, loop gap %.2f, planted samples %d" % (v, clip, n, step / n * 30, 60 * 30 / n * 2, total / max(count, 1), worst, _cycle(clip)["gap"], count))
                bpy.data.objects.remove(r)
    elif what == "walks":
        for j, clip in enumerate(CLIPS):
            r = walker(j, clip, start=((j - 2.5) * 1.1, 0), hold=(None, None, "umbrella", "bag", "phone", "sack")[j], seed=j)
        for f in (1, 9, 17, 25):
            shot(f"walks_{f:02d}", (-4.5, -6.5, 1.5), (0, 0, 0.92), 42, (960, 420), f)
    elif what == "giant":
        pose("hoodie_man", "stand", at=(0, -30, 0), scale=20 / 1.79)
        pose("office_man", "stand", at=(1, 0, 0))
        shot("giant", (0, 9, 1.5), (0, -12, 6), 24, (540, 960))
    elif what == "heads":
        ps = [walker(i, "stride", start=(-1.2 + 0.8 * i, 0), end=(-1.2 + 0.8 * i, -20), phase=i * 0.3, seed=i) for i in range(4)]
        turn_heads(ps, 20, 90, lambda f: (3.0, -5.0, 1.5))
        for f in (10, 50, 100):
            y = -0.04 * f
            shot(f"heads_{f:03d}", (0, y - 5, 1.6), (0, y, 1.1), 40, (960, 540), f)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["lineup"]
    for mode in a:
        _demo(mode)
