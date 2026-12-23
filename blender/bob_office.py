"""Bob's four office flashes on the street's frame numbers.

  blender -b bob_rig.blend --python bob_office.py          -> bob_office.blend
  blender -b bob_office.blend --python bob_render.py -- <dir> 256,260
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crowd  # noqa: E402
import set_office as office  # noqa: E402
from bob_lib import material, smooth  # noqa: E402
from bob_motion import act, palm_rest, swing  # noqa: E402
from ep1_shots import OFFICE  # noqa: E402

STREET_END = 1400

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
rot = lambda axis, deg: Quaternion(axis, math.radians(deg))
TRUNK = ("root", "spine05", "spine04", "spine03", "spine02", "spine01")
NECK = ("neck01", "neck02", "neck03", "head")
CHEST_SHARE = dict(zip(TRUNK, (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)))  # how far each trunk bone has gone from the pelvis turn to the chest turn
NECK_SHARE = dict(zip(NECK, (0.25, 0.5, 0.75, 1.0)))


def curve(*keys):
    """Smooth curve through (frame, value) keys; value may be a number or a tuple."""
    def at(f):
        if f <= keys[0][0]:
            return keys[0][1]
        for (a, x), (b, y) in zip(keys, keys[1:]):
            if f <= b:
                t = smooth(a, b, f)
                return tuple(p + (q - p) * t for p, q in zip(x, y)) if isinstance(x, tuple) else x + (y - x) * t
        return keys[-1][1]
    return at


def glide(*keys):
    """Path through (frame, tuple) keys that keeps moving at every key and never stops."""
    def at(f):
        n = len(keys)
        i = max(0, min(n - 2, next((j for j in range(n - 1) if f <= keys[j + 1][0]), n - 2)))
        P = lambda j: np.array(keys[j][1], float)
        T = lambda j: float(keys[j][0])
        slope = lambda j: (P(min(n - 1, j + 1)) - P(max(0, j - 1))) / (T(min(n - 1, j + 1)) - T(max(0, j - 1)))
        h = T(i + 1) - T(i)
        t = (f - T(i)) / h
        return (2 * t ** 3 - 3 * t ** 2 + 1) * P(i) + (t ** 3 - 2 * t ** 2 + t) * h * slope(i) + (3 * t ** 2 - 2 * t ** 3) * P(i + 1) + (t ** 3 - t ** 2) * h * slope(i + 1)
    return at


# ---------------------------------------------------------------- Bob's body
class Bob:
    """Seated poses in world space: trunk and head angles, hands and feet by where they are."""

    def __init__(self, rig):
        self.rig = rig
        bones = rig.data.bones
        self.order = []

        def walk(b):
            self.order.append(b.name)
            for c in b.children:
                walk(c)
        walk(bones["root"])
        self.rest = {n: bones[n].matrix_local.copy() for n in self.order}
        self.rq = {n: m.to_quaternion() for n, m in self.rest.items()}
        self.at = {n: m.to_translation() for n, m in self.rest.items()}
        self.tail = {n: bones[n].tail_local.copy() for n in self.order}
        self.par = {n: bones[n].parent.name if bones[n].parent else None for n in self.order}
        self.mid = (self.at["upperleg01.L"] + self.at["upperleg01.R"]) / 2
        self.last, self.thigh = {}, {}
        for pb in rig.pose.bones:
            pb.rotation_mode = "QUATERNION"

    def fingers(self, s, curl, thumb, gather=0.85, spread=0.0, each=None):
        """World-free finger turns, relative to the hand. curl/thumb: degrees per joint; each: {finger: (a, b, c)} overrides."""
        palm, along = palm_rest(self.at, s)
        way = lambda n: (self.tail[n] - self.at[n]).normalized()
        mid = way(f"finger3-1.{s}")
        out = {}
        for i in range(1, 6):
            for g in range(1, 4):
                n = f"finger{i}-{g}.{s}"
                d = way(n)
                if each and i in each:
                    a = each[i][g - 1]
                else:
                    a = thumb[g - 1] if i == 1 else curl[g - 1] * (0.8 + 0.14 * (i - 2))
                q = rot(d.cross(palm).normalized(), a)
                if g == 1:
                    u, v = d - palm * d.dot(palm), mid - palm * mid.dot(palm)
                    q = q @ Quaternion().slerp(swing(u, v), gather if i > 1 else 0.55)
                    if i == 1 and spread:
                        q = rot(palm, spread) @ q
                out[n] = q
        return out

    def solve(self, p):
        """p: hip, pelvis/chest/head as (pitch forward, yaw left, roll) degrees, shrug, feet, hands. Returns {bone: body-space turn}, root position."""
        at, par = self.at, self.par
        q3 = lambda v: rot(Z, v[1]) @ rot(X, v[0]) @ rot(Y, v[2])
        pel, che, hea = q3(p["pelvis"]), q3(p["chest"]), q3(p["head"])
        T = {n: pel.slerp(che, k) for n, k in CHEST_SHARE.items()}
        T.update({n: che.slerp(hea, k) for n, k in NECK_SHARE.items()})
        for s, side in (("L", -1), ("R", 1)):
            up, ahead = p.get("shrug", (0, 0)) if not isinstance(p.get("shrug"), dict) else p["shrug"][s]
            T[f"clavicle.{s}"] = T[f"shoulder01.{s}"] = rot(che @ Y, side * up) @ rot(che @ Z, side * ahead) @ che
        root = p["hip"] - pel @ (self.mid - at["root"])
        pos = {"root": root}

        def place(n):
            if n not in pos:
                pos[n] = place(par[n]) + turn(par[n]) @ (at[n] - at[par[n]])
            return pos[n]

        def turn(n):
            while n not in T:
                n = par[n]
            return T[n]
        for s, side in (("L", 1), ("R", -1)):
            # leg
            foot = p["feet"][s]
            flat = rot(Z, foot.get("yaw", 0))
            lift = rot(flat @ X, foot.get("heel", 0))
            ball0 = at[f"toes.{s}"]
            ball = Vector((*foot["ball"], ball0.z + foot.get("up", 0)))
            ank = ball + lift @ flat @ (at[f"foot.{s}"] - ball0)
            hip = place(f"upperleg01.{s}")
            knee, _ = self._bend(hip, ank, (at[f"lowerleg01.{s}"] - at[f"upperleg01.{s}"]).length, (at[f"foot.{s}"] - at[f"lowerleg01.{s}"]).length, Vector((side * foot.get("out", 0.10), -0.7, 0.8)))
            pole = knee - hip - (ank - hip) * ((knee - hip).dot(ank - hip) / (ank - hip).length_squared)
            self.thigh[s] = hip, knee
            for seg, d0, d1 in (("upperleg", at[f"lowerleg01.{s}"] - at[f"upperleg01.{s}"], knee - hip), ("lowerleg", at[f"foot.{s}"] - at[f"lowerleg01.{s}"], ank - knee)):
                sw, ax = swing(d0, d1), d1.normalized()
                front = sw @ -Y
                front, pf = (front - ax * front.dot(ax)).normalized(), (pole - ax * pole.dot(ax)).normalized()
                T[f"{seg}01.{s}"] = T[f"{seg}02.{s}"] = Quaternion(ax, math.atan2(front.cross(pf).dot(ax), front.dot(pf))) @ sw
            T[f"foot.{s}"], T[f"toes.{s}"] = lift @ flat, flat
            for n in self.order:
                if n.startswith("toe") and n.endswith("-1." + s):
                    T[n] = flat
            # arm
            h = p["hands"][s]
            up, low, wr = f"upperarm01.{s}", f"lowerarm01.{s}", f"wrist.{s}"
            sh, goal = place(up), h["to"]
            pole = h.get("pole") or che @ Vector((side * 0.55, 0.8, -0.6))
            elbow, end = self._bend(sh, goal, (at[low] - at[up]).length, (at[wr] - at[low]).length, pole)
            base = turn(f"shoulder01.{s}")
            upper = swing(base @ (at[low] - at[up]), elbow - sh) @ base
            fore = swing(upper @ (at[wr] - at[low]), end - elbow) @ upper
            ax = (end - elbow).normalized()
            palm, along = palm_rest(at, s)
            fr = lambda a, n: Matrix((a, n, a.cross(n))).transposed()
            a1 = h["along"].normalized()
            n1 = (h["palm"] - a1 * h["palm"].dot(a1)).normalized()
            n0 = (palm - along * palm.dot(along)).normalized()
            hand = (fr(a1, n1) @ fr(along, n0).transposed()).to_quaternion()
            rel = hand @ fore.inverted()
            if rel.w < 0:
                rel.negate()
            tw = 2 * math.atan2(Vector((rel.x, rel.y, rel.z)).dot(ax), rel.w)
            tw = (tw + math.pi) % (2 * math.pi) - math.pi
            T[up] = T[f"upperarm02.{s}"] = upper
            T[low], T[f"lowerarm02.{s}"], T[wr] = Quaternion(ax, tw * 0.3) @ fore, Quaternion(ax, tw * 0.7) @ fore, hand
            for n, q in h["fingers"].items():  # joints add up along each finger
                pr = par[n]
                T[n] = (T[pr] if pr in h["fingers"] else hand) @ q
        self.reach = {s: (place(f"wrist.{s}") - p["hands"][s]["to"]).length for s in "LR"}
        return T, root

    @staticmethod
    def _bend(a, b, l1, l2, pole):
        d = b - a
        L = max(abs(l1 - l2) + 0.01, min(d.length, (l1 + l2) * 0.997))
        u = d.normalized()
        pole = (pole - u * pole.dot(u)).normalized()
        x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
        return a + u * x + pole * math.sqrt(max(0, l1 * l1 - x * x)), a + u * L

    def key(self, f, p):
        T, root = self.solve(p)
        q = {}
        for n in self.order:
            pr = self.par[n]
            follow = (q[pr] @ self.rq[pr].inverted() @ self.rq[n]) if pr else self.rq[n]
            q[n] = T[n] @ self.rq[n] if n in T else follow
            if n in T:
                x = follow.inverted() @ q[n]
                if n in self.last and x.dot(self.last[n]) < 0:
                    x.negate()
                self.last[n] = x
                pb = self.rig.pose.bones[n]
                pb.rotation_quaternion = x
                pb.keyframe_insert("rotation_quaternion", frame=f)
        pb = self.rig.pose.bones["root"]
        pb.location = self.rest["root"].to_3x3().inverted() @ (root - self.at["root"])
        pb.keyframe_insert("location", frame=f)


class Palm:
    """The skin of one hand as points, so a pose can be laid on a surface instead of through it."""

    def __init__(self, bob, skin, s):
        self.bob, self.s = bob, s
        names = {g.index: g.name for g in skin.vertex_groups}
        bones = [n for n in bob.order if n.endswith("." + s) and n.startswith(("wrist", "metacarpal", "finger"))]
        self.bones, rows, co = bones, [], []
        for v in skin.data.vertices:
            w = np.zeros(len(bones))
            for g in v.groups:
                if names[g.group] in bones:
                    w[bones.index(names[g.group])] += g.weight
            if w.sum() > 0.6:
                rows.append(w / w.sum())
                co.append([*v.co, 1])
        self.w, self.co = np.array(rows), np.array(co)

    def points(self, h):
        """World positions of the skin for a hand description."""
        bob, s = self.bob, self.s
        p0, a0 = palm_rest(bob.at, s)
        fr = lambda a, n: Matrix((a, n, a.cross(n))).transposed()
        a1 = h["along"].normalized()
        n1 = (h["palm"] - a1 * h["palm"].dot(a1)).normalized()
        n0 = (p0 - a0 * p0.dot(a0)).normalized()
        H = (fr(a1, n1) @ fr(a0, n0).transposed()).to_4x4()
        hand = Matrix.Translation(h["to"]) @ H @ Matrix.Translation(-bob.at[f"wrist.{s}"])
        M = {}
        for n in bob.order:
            if n in h["fingers"]:
                c = bob.at[n]
                M[n] = M.get(bob.par[n], hand) @ (Matrix.Translation(c) @ h["fingers"][n].to_matrix().to_4x4() @ Matrix.Translation(-c))
        A = np.array([np.array(M.get(n, hand)) for n in self.bones])
        return np.einsum("vb,bij,vj->vi", self.w, A, self.co)[:, :3]

    def lay(self, h, top):
        """Lift or lower the hand until its lowest skin just meets the surface."""
        h = dict(h)
        h["to"] = h["to"] + Vector((0, 0, top - self.points(h)[:, 2].min() - 0.001))
        return h


# ---------------------------------------------------------------- pencil in the fist
PENCIL_R, PENCIL_L = 0.0040, 0.190
BREAK, LOW, HIGH = 0.0560, -0.0665, PENCIL_L - 0.0665  # along the pencil from the middle of the fist
AHEAD = HIGH - 0.128  # the pads hold it here while he taps: 128 mm in front of them


class Grip:
    """Closes the right hand round a pencil: each finger bends until its skin touches the wood, the thumb is laid along it above the index finger."""

    def __init__(self, bob, skin):
        self.bob, at = bob, bob.at
        palm, along = palm_rest(at, "R")
        along = (along - palm * along.dot(palm)).normalized()
        self.palm, self.along = palm, along
        self.up = (at["finger2-1.R"] - at["finger5-1.R"])
        self.up = (self.up - palm * self.up.dot(palm) - along * self.up.dot(along)).normalized()  # little finger -> index finger
        self.axis = (self.up + along * 0.10).normalized()
        self.mid = (at["finger3-1.R"] + at["finger4-1.R"]) / 2 + palm * 0.0235 + along * 0.010  # on the pencil, middle of the fist
        me = skin.data
        names = {g.index: g.name for g in skin.vertex_groups}
        self.co = np.array([v.co[:] for v in me.vertices])
        self.weights = [[(names[g.group], g.weight) for g in v.groups if g.weight > 0.001 and names[g.group] in bob.rest] for v in me.vertices]
        self.verts = {i: [k for k, w in enumerate(self.weights) if sum(x for n, x in w if n.startswith(f"finger{i}-") and n.endswith(".R")) > 0.6] for i in range(1, 6)}
        hand = lambda n: n.endswith(".R") and n.startswith(("wrist", "metacarpal"))
        self.verts[0] = [k for k, w in enumerate(self.weights) if sum(x for n, x in w if hand(n)) > 0.55]
        # the pencil goes where a closing fist leaves the most room
        shut = self.turns({i: self._curl(i, 0.86) for i in range(2, 6)})
        flesh = np.concatenate([self.skin(i, shut) for i in (0, 2, 3, 4, 5)])
        base, ax = (at["finger3-1.R"] + at["finger4-1.R"]) / 2, np.array(self.axis)
        best = None
        for a in np.arange(0.012, 0.042, 0.002):
            for b in np.arange(-0.034, -0.006, 0.002):
                c = base + palm * float(a) + along * float(b)
                q = flesh - np.array(c)
                h = q @ ax
                q = q[np.abs(h) < 0.05] - h[np.abs(h) < 0.05][:, None] * ax
                room = float(np.linalg.norm(q, axis=1).min())
                if best is None or room > best[0]:
                    best = room, a, b, c
        self.room, self.mid = best[0], best[3]
        print("GRIP room %.1f mm at palm %.3f along %.3f" % (best[0] * 1000, best[1], best[2]))
        self.each, self.shut = {}, {}
        for i in range(2, 6):
            lo = 0.70
            for k in range(60):  # close until the skin meets the wood
                t = 0.70 + k * 0.01
                if self.gap(i, self._curl(i, t)) < 0:
                    break
                lo = t
            self.each[i], self.shut[i] = self._curl(i, lo), lo
        self.palm_gap = self.gap(0, (0, 0, 0))
        self.thumb = self._thumb()
        self._pinch()

    def _pinch(self):
        """The tapping hold: pencil between the pads of thumb and index finger, most of it sticking out in front, the tail under the palm."""
        end = lambda i, tu: (lambda p: p[np.argsort(-((p - self._last(i, tu)[0]) @ self._last(i, tu)[1]))[:int(len(p) * 0.45)]])(self.skin(i, tu))
        best, along, palm = None, np.array(self.along), np.array(self.palm)
        bends = {}
        for name, c in (("a", (34, 42, 18)), ("b", (42, 50, 22)), ("c", (50, 56, 26))):
            bends[name] = c, end(2, self.turns({2: c, 3: tuple(x + 5 for x in c), 4: tuple(x * 0.95 for x in c), 5: tuple(x * 0.8 for x in c)}))
        for x1 in range(-20, 31, 10):
            for x2 in range(-5, 36, 10):
                for x3 in range(0, 41, 20):
                    for sp in range(-40, 31, 10):
                        for tw in (-25, 0, 25):
                            T = end(1, self.turns({1: (x1, x2, x3)}, sp, tw))[::3]
                            for name, (c, I) in bends.items():
                                d = np.linalg.norm(T[:, None] - I[None, ::3], axis=2)
                                k = np.unravel_index(d.argmin(), d.shape)
                                off = abs(d[k] - 2 * PENCIL_R)
                                if off > 0.004:
                                    continue
                                a, b = T[k[0]], I[::3][k[1]]
                                n = (b - a) / np.linalg.norm(b - a)
                                score = off * 4000 + 14 * abs(n @ along) + 0.08 * abs(x2) + 0.05 * abs(x1) + 0.08 * abs(sp) + 0.04 * abs(tw)
                                if best is None or score < best[0]:
                                    best = score, (x1, x2, x3), sp, tw, c, (a + b) / 2, n, d[k]
        _, self.p_thumb, self.p_spread, self.p_twist, c, mid, n, gap = best
        self.pinch = Vector(mid)
        self.pads = Vector(n)
        rest = {2: c, 4: tuple(x * 0.95 for x in c), 5: tuple(x * 0.8 for x in c)}
        flesh = np.concatenate([self.skin(0, self.turns({}))] + [self.skin(i, self.turns(rest)) for i in (4, 5)])
        # turn it in the plane between the pads until the tail runs free under the palm
        pick, base = None, (self.along - self.pads * self.along.dot(self.pads)).normalized()
        for deg in range(-50, 51, 5):
            ax = rot(self.pads, deg) @ base
            q = flesh - mid
            h = q @ np.array(ax)
            near = (h < 0.0) & (h > -0.062)
            room = float(np.linalg.norm(q[near] - h[near][:, None] * np.array(ax), axis=1).min()) if near.any() else 0.05
            score = min(room, 0.016) * 1000 - 0.12 * abs(deg)
            if pick is None or score > pick[0]:
                pick = score, ax, room, deg
        self.p_axis = pick[1]
        keep = self.mid, self.axis
        self.mid, self.axis = self.pinch, self.p_axis
        lo = tuple(x * 0.6 for x in c)
        for k in range(60):  # middle finger comes up beside the index finger until it touches the wood
            t = tuple(x * (0.6 + 0.012 * k) for x in c)
            if self.gap(3, None, self.turns({**rest, 3: t})) < 0:
                break
            lo = t
        self.mid, self.axis = keep
        self.p_fingers = self.turns({**rest, 3: lo, 1: self.p_thumb}, self.p_spread, self.p_twist)
        z = self.p_axis
        x = (self.pads - z * self.pads.dot(z)).normalized()
        self.p_local = Matrix((x, z.cross(x), z)).transposed().to_4x4()
        self.p_local.translation = self.pinch + z * (BREAK - AHEAD)
        print("PINCH thumb", self.p_thumb, self.p_spread, self.p_twist, "index", c, "pads apart %.1f mm" % (gap * 1000), "tail room %.0f mm at %d degrees" % (pick[2] * 1000, pick[3]))

    def _last(self, i, turns):
        n = f"finger{i}-3.R"
        M = self.matrices(turns)[n]
        a, b = M @ self.bob.at[n], M @ self.bob.tail[n]
        return np.array(a), np.array((b - a).normalized())

    def rock(self, deg):
        """The pencil's own swing between the two pads, tip up, as a matrix in the hand's rest space."""
        up = 1 if (rot(self.pads, 5) @ self.p_axis).dot(-self.palm) > self.p_axis.dot(-self.palm) else -1
        return Matrix.Translation(self.pinch) @ rot(self.pads, up * deg).to_matrix().to_4x4() @ Matrix.Translation(-self.pinch)

    def _curl(self, i, t):
        return (80 * t + 2 * (i - 3), 112 * t, 66 * t)

    def turns(self, each, spread=0.0, twist=0.0):
        d = self.bob.fingers("R", (0, 0, 0), (0, 0, 0), 0.9, spread, each)
        if twist:
            n = "finger1-1.R"
            way = (self.bob.tail[n] - self.bob.at[n]).normalized()
            d[n] = d[n] @ rot(way, twist)
        return d

    def matrices(self, turns):
        """Deforming matrices of the hand bones, hand itself at rest."""
        M = {}
        for n in self.bob.order:
            if n.endswith(".R") and n in turns:
                p = M.get(self.bob.par[n], Matrix())
                h = self.bob.at[n]
                M[n] = p @ (Matrix.Translation(h) @ turns[n].to_matrix().to_4x4() @ Matrix.Translation(-h))
        return M

    def skin(self, i, turns):
        M = {n: np.array(m) for n, m in self.matrices(turns).items()}
        one = np.eye(4)
        out = []
        for k in self.verts[i]:
            v = np.append(self.co[k], 1)
            t = sum(w for _, w in self.weights[k])
            out.append(sum(w / t * (M.get(n, one) @ v)[:3] for n, w in self.weights[k]))
        return np.array(out)

    def gap(self, i, angles, turns=None):
        """Smallest distance between the skin of finger i and the pencil's surface."""
        p = self.skin(i, turns or self.turns({i: angles})) - np.array(self.mid)
        a = np.array(self.axis)
        s = p @ a
        d = np.linalg.norm(p - s[:, None] * a, axis=1)
        return float(d.min()) - PENCIL_R

    def _thumb(self):
        """Search natural thumb poses: skin just on the wood, contact as high above the index finger as it will go."""
        a, best = np.array(self.axis), None
        self.push = (self.along * 0.45 - self.palm * 0.89).normalized()  # the way the thumb drives the top of the pencil
        for x1 in range(-32, 13, 6):
            for x2 in (-12, 0, 12):
                for x3 in (-8, 6, 20):
                    for sp in range(-36, 25, 6):
                        for tw in (-22, 0):
                            p = self.skin(1, self.turns({1: (x1, x2, x3)}, sp, tw)) - np.array(self.mid)
                            s = p @ a
                            r = p - s[:, None] * a
                            d = np.linalg.norm(r, axis=1)
                            k = int(d.argmin())
                            g = (d[k] - PENCIL_R) * 1000
                            if not -1.6 < g < 0.4 or r[k] @ np.array(self.push) > -0.5 * d[k]:
                                continue
                            score = min(s[k], 0.066) * 1000 - 0.10 * abs(x1) - 0.08 * abs(x2) - 0.15 * abs(sp) - 0.1 * abs(tw)
                            if best is None or score > best[0]:
                                best = score, (x1, x2, x3, sp, tw), s[k], g
        self.thumb_at, self.thumb_miss = best[2], best[3]
        return best[1]


def close_wrists(skin):
    """The skin mesh ends in a ragged edge at the wrist, seen in close-ups: draw that edge up into the sleeve."""
    import bmesh
    me = skin.data
    names = {g.index: g.name for g in skin.vertex_groups}
    at = {b.name: b.head_local for b in bpy.data.objects["Bob_rig"].data.bones}
    bm = bmesh.new()
    bm.from_mesh(me)
    dl = bm.verts.layers.deform.active
    shapes = list(bm.verts.layers.shape.values())
    for s in "LR":
        up = (at[f"lowerarm01.{s}"] - at[f"wrist.{s}"]).normalized()
        near = lambda v: (v.co - at[f"wrist.{s}"]).length < 0.09 and any(names[i].endswith("." + s) and names[i].startswith(("wrist", "lowerarm")) for i in v[dl].keys())
        edge = [e for e in bm.edges if e.is_boundary and all(near(v) for v in e.verts)]
        got = bmesh.ops.extrude_edge_only(bm, edges=edge)["geom"]
        new = [g for g in got if isinstance(g, bmesh.types.BMVert)]
        for v in new:
            d = up * (0.065 - (v.co - at[f"wrist.{s}"]).dot(up))
            v.co += d
            for k in shapes:
                v[k] = v[k] + d
        for g in got:
            if isinstance(g, bmesh.types.BMFace):
                g.smooth = True
        print("WRIST", s, "edges", len(edge))
    bm.to_mesh(me)
    bm.free()
    me.update()


# ---------------------------------------------------------------- the four flashes
F1, F2, F3, F4 = (OFFICE[f"Flash {i}"] for i in range(1, 5))


def clock(*pairs):
    """Acting was timed on a short clock. pairs (new offset, old offset) give it more time; returns old(f) and new(k), both from the flash's first frame."""
    n, o = (np.array(x, float) for x in zip(*pairs))
    h, d = np.diff(n), np.diff(o) / np.diff(n)
    m = np.concatenate([[d[0]], [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d, d[1:])], [d[-1]]])

    def old(f):
        i = int(np.clip(np.searchsorted(n, f, "right") - 1, 0, len(h) - 1))
        t = (f - n[i]) / h[i]
        return float((2 * t ** 3 - 3 * t ** 2 + 1) * o[i] + (t ** 3 - 2 * t ** 2 + t) * h[i] * m[i] + (3 * t ** 2 - 2 * t ** 3) * o[i + 1] + (t ** 3 - t ** 2) * h[i] * m[i + 1])
    return old, lambda k: float(np.interp(k, o, n))


OLD2, NEW2 = clock((-3, -3), (8, 0), (20, 8), (62, 13), (80, 23), (93, 26))  # working, looks over, watches them, sinks
OLD3, NEW3 = clock((-3, -3), (4, 1), (22, 7), (34, 10), (60, 13), (65, 15.5), (69, 18.6), (76, 23.5), (95, 26))  # hand to the pocket, feels them looking, slams the drawer
SNAP = F4[0] + 98  # first frame with the pencil in two
# nervous tapping: frames where the tip hits the desk, faster and faster, and how high it bounces before the next hit (metres)
HITS = [F4[0] + k for k in (-4, 3, 10, 17, 24, 30, 40, 47, 54, 60, 66, 71, 75, 79)]
BOUNCE = (0.040, 0.044, 0.038, 0.042, 0.034, 0.050, 0.040, 0.044, 0.036, 0.040, 0.034, 0.026, 0.026)
CLENCH = (F4[0] + 80, F4[0] + 89)  # the last hit stays down, the hand rolls upright and closes round the pencil


DESK = office.DESK
noise = lambda name, f: random.Random(f"{name}{f}").uniform(-1, 1)


def shiver(name, f, size):
    """Fast uneven tremble. Real waves of 4 to 7 a second, so every frame leads into the next; random jumps read as lag."""
    ph = random.Random(name).uniform(0, 6.28)
    return size * 0.55 * (math.sin(f * math.tau * 4.3 / 30 + ph) + 0.6 * math.sin(f * math.tau * 6.7 / 30 + 2.3 * ph))


def mix(a, b, t):
    """Blend two hand descriptions."""
    out = {k: a[k].lerp(b[k], t) for k in ("to", "along", "palm")}
    pa, pb = a.get("pole"), b.get("pole")
    if pa is not None and pb is not None:
        out["pole"] = pa.lerp(pb, t)
    out["fingers"] = {n: a["fingers"][n].slerp(b["fingers"][n], t) for n in a["fingers"]}
    return out


class Performance:
    def __init__(self, bob, grip, skin):
        self.skin = {s: Palm(bob, skin, s) for s in "LR"}
        self.bob, self.grip = bob, grip
        fin = bob.fingers
        self.soft = {s: fin(s, (18, 26, 14), (12, 12, 10)) for s in "LR"}
        self.flat = {s: fin(s, (6, 12, 8), (6, 8, 6)) for s in "LR"}
        self.hook = {s: fin(s, (34, 44, 24), (16, 20, 14)) for s in "LR"}
        self.fist = {t: grip.turns({**grip.each, 1: grip.thumb[:3]}, grip.thumb[3], grip.thumb[4]) for t in (0,)}[0]
        loose = {i: tuple(a * k for a, k in zip(v, (0.88, 0.86, 0.9))) for i, v in grip.each.items()}
        t = grip.thumb
        self.loose = grip.turns({**loose, 1: (t[0] + 4, t[1], t[2])}, t[3] - 6, t[4])
        self.after = grip.turns({**grip.each, 1: (t[0] + 20, t[1] + 10, t[2] + 26)}, t[3] + 4, t[4])

    def keys(self, s, dx=0.0, dy=0.0, dz=0.0):
        """Hand resting at the laptop's keyboard."""
        m = 1 if s == "L" else -1
        h = dict(to=Vector((0.03 + m * 0.088 + dx, -0.515 + dy, 0)), along=Vector((-m * 0.18, -1, -0.16)), palm=Vector((-m * 0.12, 0.1, -1)), pole=Vector((m * 0.75, 0.55, -0.45)), fingers=self.soft[s])
        h = self.skin[s].lay(h, DESK + 0.0185)
        h["to"].z += dz
        return h

    def on_thigh(self, p, amount=1.0):
        """Keep the right hand on his side of the desk edge and raise it until its skin lies on top of the trousers."""
        h = p["hands"]["R"]
        h["to"] = h["to"] + Vector((0, max(0.0, office.NEAR + 0.008 - self.skin["R"].points(h)[:, 1].min()) * amount, 0))
        self.bob.solve(p)
        a, b = (np.array(v) for v in self.bob.thigh["R"])
        h = p["hands"]["R"]
        q = self.skin["R"].points(h)
        d = b - a
        lift = 0.0
        while lift < 0.2:
            t = np.clip((q - a) @ d / (d @ d), 0, 1.05)
            if np.linalg.norm(q - a - t[:, None] * d, axis=1).min() >= self.leg:
                break
            q[:, 2] += 0.002
            lift += 0.002
        h["to"] = h["to"] + Vector((0, 0, lift * amount))

    def hand_turn(self, along, palm):
        """Rotation that takes the right hand from rest to this direction."""
        p0, a0 = palm_rest(self.bob.at, "R")
        fr = lambda a, n: Matrix((a, n, a.cross(n))).transposed()
        a1 = along.normalized()
        n1 = (palm - a1 * palm.dot(a1)).normalized()
        n0 = (p0 - a0 * p0.dot(a0)).normalized()
        return (fr(a1, n1) @ fr(a0, n0).transposed()).to_quaternion()

    def tap_at(self, f):
        """Tapping: returns the hand's turn, where its wrist goes, and the pencil's swing between the pads."""
        g = self.grip
        d, flat = Vector((0.42, -0.91, 0)).normalized(), None
        level = d.cross(Z).normalized()
        w = self.bob.at["wrist.R"]
        a0 = g.p_axis
        n0 = (g.pads - a0 * g.pads.dot(a0)).normalized()
        fr = lambda a, n: Matrix((a, n, a.cross(n))).transposed()

        def hand(tilt, lift):
            a = d * math.cos(tilt) - Z * math.sin(tilt)
            H = min(((fr(a, k * level) @ fr(a0, n0).transposed()).to_quaternion() for k in (1, -1)), key=lambda q: (q @ g.palm).z)  # palm down
            to = Vector((-0.345, -0.560, self.rest_z + lift)) - H @ (g.pinch - w)
            return H, to, Matrix.Translation(to) @ H.to_matrix().to_4x4() @ Matrix.Translation(-w)
        tip = lambda M, deg: (M @ g.rock(deg) @ (g.pinch + g.p_axis * (HIGH - AHEAD))).z - DESK
        if not hasattr(self, "rest_z"):  # the hand rests on the desk, the tip just touches it
            self.rest_z, self.touch = DESK + 0.05, 0.35
            for _ in range(8):
                H, to, M = hand(self.touch, 0)
                h = dict(to=to, along=H @ palm_rest(self.bob.at, "R")[1], palm=H @ palm_rest(self.bob.at, "R")[0], fingers=g.p_fingers)
                self.rest_z += DESK + 0.001 - float(self.skin["R"].points(h)[:, 2].min())
                lo, hi = -0.2, 1.2
                for _ in range(40):
                    c = (lo + hi) / 2
                    lo, hi = (c, hi) if tip(hand(c, 0)[2], 0) > 0.0006 else (lo, c)
                self.touch = (lo + hi) / 2
            print("TAP pads %.0f mm over the desk, pencil leaning %.0f degrees at contact" % ((self.rest_z - DESK) * 1000, math.degrees(self.touch)))
        i = next((k for k in range(len(HITS) - 1) if HITS[k] <= f < HITS[k + 1]), None)
        high = swing_ = 0.0
        if i is not None:
            u = (f - HITS[i]) / (HITS[i + 1] - HITS[i])
            high = BOUNCE[i] * 4 * u * (1 - u)  # thrown up by the desk, slows at the top, falls faster and faster
            swing_ = 0.55 * BOUNCE[i] * math.sin(math.pi * u) ** 2  # the hand follows late and stays low around the hit
        H, to, M = hand(self.touch - 0.7 * swing_ / 0.128, 0.3 * swing_)
        deg = 0.0
        for _ in range(4):
            deg = max(0.0, deg + math.degrees((high + 0.0006 - tip(M, deg)) / 0.128))
        return H, to, deg

    def fist_at(self, f):
        """The fist round the pencil, standing on the desk. Returns the hand and the hand's rest-to-world matrix."""
        g = self.grip
        k = smooth(CLENCH[1] - 3, SNAP - 1, f)
        shake = 0.0003 + 0.0021 * k if f < SNAP else 0.0015 * math.exp(-(f - SNAP) / 12) + 0.0006
        jolt = math.exp(-(f - SNAP) / 2.6) if f >= SNAP else 0.0
        along = Vector((0.16, -1, -0.10 - 0.05 * k + 0.14 * jolt))
        palm = Vector((1.0, 0.16, -0.06 - 0.10 * jolt))
        mid = Vector((-0.335 - 0.016 * jolt, -0.600 - 0.012 * jolt, DESK + 0.0675))
        mid += Vector((shiver("x", f, shake), shiver("y", f, shake), abs(shiver("z", f, shake))))
        H = self.hand_turn(along, palm)
        w = self.bob.at["wrist.R"]
        to = mid - H @ (g.mid - w)
        fingers = self.loose
        if f < SNAP:
            H0, to0, self.swing = self.tap_at(f)
            H1, to1 = H, mid - H @ (g.mid - w)
            c = self.closed = smooth(*CLENCH, f)
            H = H0.slerp(H1, c)
            to = to0.lerp(to1, c) + Vector((0, 0, 0.015 * math.sin(math.pi * c)))
            p0, a0 = palm_rest(self.bob.at, "R")
            along, palm = H @ a0, H @ p0
            fingers = {n: g.p_fingers[n].slerp(self.fist[n], c) for n in self.fist}
            low = float(self.skin["R"].points(dict(to=to, along=along, palm=palm, fingers=fingers))[:, 2].min())
            if f > HITS[-1]:  # rolling on the desk, never through it
                to = to + Vector((0, 0, max(0.0, DESK + 0.0008 - low)))
        else:
            self.swing, self.closed = 0.0, 1.0
            c = min(1, (f - SNAP + 1) / 2)
            fingers = {n: self.fist[n].slerp(self.after[n], c) for n in self.fist}
        M = Matrix.Translation(to) @ H.to_matrix().to_4x4() @ Matrix.Translation(-w)
        return dict(to=to, along=along, palm=palm, pole=Vector((-0.95, 0.35, -0.25)), fingers=fingers), M

    def base(self, f):
        breath = math.sin(f * 2 * math.pi / 52)
        ball = {s: ((0.155 if s == "L" else -0.150), (-0.47 if s == "L" else -0.49)) for s in "LR"}
        return dict(hip=Vector((0, 0.055, office.SEAT + 0.083)), pelvis=(4, 0, 0), chest=(21 + 0.7 * breath, 0, 0), head=(20, 0, 0), shrug=(5 + breath, 6),
                    feet={s: dict(ball=ball[s], heel=0, yaw=8 if s == "L" else -8) for s in "LR"}, hands={s: self.keys(s) for s in "LR"})

    def at(self, f):
        p, now = self.base(f), f
        if f <= F1[1] + 2:
            t = f - F1[0]
            wave = 0.5 - 0.5 * math.cos(2 * math.pi * t / 6.0 + 2.2)  # five bounces a second
            p["feet"]["R"]["heel"] = 7 + 17 * wave
            p["feet"]["L"]["heel"] = 2
            p["hip"].z += 0.0025 * wave
            p["chest"] = (25 + 0.5 * wave, 0, 0)
            p["head"] = curve((F1[0], (17, 0, 0)), (F1[0] + 24, (23, 4, 2)), (F1[0] + 40, (13, 17, 0)), (F1[0] + 50, (14, 14, 0)), (F1[0] + 66, (14, -16, 0)), (F1[1], (26, -3, -1)))(f)
            p["shrug"] = (11, 8)
            tap = max(0.0, math.sin(2 * math.pi * t / 9)) ** 2  # a finger lifts and falls, never pops
            p["hands"]["L"] = self.keys("L", 0, 0, 0.004 * tap)
            p["hands"]["R"] = dict(to=Vector((-0.265, -0.125, office.SEAT + 0.100)), along=Vector((0.70, -0.70, 0.02)), palm=Vector((0.05, 0.0, -1)), pole=Vector((-0.8, 0.9, 0.1)), fingers=self.flat["R"])
            self.on_thigh(p)
        elif f <= F2[1] + 2:
            a = F2[0]
            f = a + OLD2(f - a)
            p["head"] = curve((a + 5, (20, 0, 0)), (a + 19, (3, -52, 3)), (a + 32, (4, -55, 3)), (a + 45, (25, -22, 0)), (a + 58, (4, -52, 4)), (a + 66, (5, -50, 4)), (a + 84, (37, -8, 0)))(now)  # looks, looks down, cannot help looking again
            p["chest"] = curve((a - 2, (19, 0, 0)), (a + 9, (13, -17, 0)), (a + 13, (13, -17, 0)), (a + 24, (26, -2, 0)))(f)
            p["shrug"] = curve((a, (7, 6)), (a + 9, (7, 0)), (a + 24, (-5, 14)))(f)
            for s in "LR":
                p["hands"][s] = self.keys(s, 0, 0.012 * smooth(a + 14, a + 24, f))
            back = smooth(a - 2, a + 7, f) * (1 - smooth(a + 15, a + 24, f))  # turning draws the hand back along the desk
            p["hands"]["R"] = self.keys("R", -0.03 * back, 0.075 * back + 0.012 * smooth(a + 14, a + 24, f))
        elif f <= F3[1] + 2:
            a = F3[0]
            f = a + OLD3(f - a)
            lean = curve((a, (17, -4, 0)), (a + 6, (19, -6, 0)), (a + 11, (17, -4, 0)), (a + 16, (21, -20, 5)), (a + 18, (22, -21, 5)), (a + 23, (5, -2, 0)))(f)
            p["chest"] = lean
            p["pelvis"] = curve((a + 11, (4, 0, 0)), (a + 16, (6, -5, 0)), (a + 23, (0, 0, 0)))(f)
            p["head"] = curve((a, (24, -6, 0)), (a + 6, (27, -8, 0)), (a + 10, (9, 14, 0)), (a + 13, (9, 15, 0)), (a + 17, (25, -24, 0)), (a + 23, (3, 6, 0)))(f)
            p["head"] = (p["head"][0], p["head"][1] - 20 * math.sin(math.pi * smooth(a + 35, a + 59, now)), 0)  # who saw that?
            p["shrug"] = curve((a, (4, 6)), (a + 7, (6, 8)), (a + 10, (17, 6)), (a + 23, (13, 2)))(f)
            p["hands"]["R"] = self.sneak(f, p)
            if f < a + 15:
                self.on_thigh(p, 1 - smooth(a + 11, a + 15, f))
            back = smooth(a + 16, a + 23, f)
            p["hands"]["L"] = self.keys("L", 0.02 * back, 0.05 * back)
        else:
            k = smooth(F4[0], SNAP, f)
            hit = math.exp(-(f - SNAP) / 4) if f >= SNAP else 0.0
            tense = shiver("body", f, 0.5 * k)
            p["chest"] = (24 + 5 * k - 3 * hit + tense, -3, 0)
            p["head"] = curve((F4[0], (15, -3, 0)), (F4[0] + 18, (18, -5, 1)), (F4[0] + 33, (12, 16, 2)), (F4[0] + 39, (12, 17, 2)), (F4[0] + 54, (20, -6, 1)), (SNAP - 2, (25, -8, 2)), (SNAP + 3, (18, -14, 0)), (F4[1], (30, -18, 2)))(f)
            p["shrug"] = (9 + 9 * k - 8 * smooth(SNAP + 4, F4[1], f), 9 + 5 * k)
            p["hands"]["R"], self.world = self.fist_at(f)
            p["hands"]["L"] = self.skin["L"].lay(dict(self.keys("L", 0.150, 0.03), fingers={n: self.flat["L"][n].slerp(self.hook["L"][n], 0.35 + 0.4 * k) for n in self.flat["L"]}), DESK)
        # nobody ever holds a pose: small slow sway on top of the acting, on the real clock
        sway = lambda hz, ph: math.sin(now * math.tau * hz / 30 + ph)
        p["head"] = tuple(v + d for v, d in zip(p["head"], (1.6 * sway(0.55, 0.4), 2.2 * sway(0.42, 1.9), 1.0 * sway(0.35, 0.0))))
        p["chest"] = tuple(v + d for v, d in zip(p["chest"], (0.8 * sway(0.45, 2.2), 0.9 * sway(0.33, 0.8), 0.0)))
        return p

    def slide(self, f):
        """How far the drawer stands open."""
        a = F3[0]
        t = (f - (a + 15.5)) / 3.0
        return 0.15 * (1 - min(1, max(0, t)) ** 1.6)

    def sneak(self, f, p):
        a = F3[0]
        # sitting, the pocket lies folded in his lap; the fingertips come to its upper corner and wait there
        pocket = dict(to=Vector((-0.2, -0.2, 0.7)), along=Vector((0.88, 0.30, -0.24)), palm=Vector((0.0, 0.80, -0.60)), pole=Vector((-1, 0.6, -0.1)), fingers=self.flat["R"])
        tip = max(self.skin["R"].points(pocket), key=lambda q: q[0])
        pocket["to"] = pocket["to"] + p["hip"] + Vector((-0.058, -0.205, 0.140)) - Vector(tip)
        lap = dict(to=Vector((-0.265, -0.150, office.SEAT + 0.200)), along=Vector((0.65, -0.70, -0.08)), palm=Vector((-0.1, 0.2, -1)), pole=Vector((-1, 0.8, 0)), fingers=self.soft["R"])
        front = -0.284 + self.slide(f)
        push = dict(to=Vector((-0.450, front + 0.075, 0.735)), along=Vector((-0.05, -0.42, -0.90)), palm=Vector((0.10, 0.90, -0.42)), pole=Vector((-1, 0.8, 0.2)), fingers=self.hook["R"])  # knuckles against the drawer front
        rest = self.skin["R"].lay(self.keys("R", -0.13, 0.05), DESK)

        def outside(h):  # never through the drawer front: the skin stops at its face
            q = self.skin["R"].points(h)
            q = q[(q[:, 2] < 0.70) & (q[:, 0] < -0.285)]
            h["to"].y += max(0.0, front + 0.001 - q[:, 1].min()) if len(q) else 0.0
            return h
        if f <= a + 11:
            return outside(mix(lap, pocket, smooth(a - 3, a + 7, f)))
        if f <= a + 18.6:
            h = mix(pocket, push, smooth(a + 11, a + 15.5, f))
            h["to"] = h["to"] + Vector((-0.06, 0.03, 0.02)) * math.sin(math.pi * smooth(a + 11, a + 15.5, f))
            return outside(h)
        h = mix(push, rest, smooth(a + 18.5, a + 23.5, f))
        h["to"] = h["to"] + Vector((-0.02, 0.10, 0.09)) * math.sin(math.pi * smooth(a + 18.5, a + 23.5, f))  # back round the edge of the desk
        q = self.skin["R"].points(h)
        over = q[q[:, 1] < office.NEAR + 0.004]
        if len(over):
            h["to"].z += max(0.0, DESK - over[:, 2].min())
        return h


# ---------------------------------------------------------------- pencil

def pencil(col, seed=5):
    """Two halves that fit together, plus loose splinters. Local Z runs along the pencil, 0 = the break; +X is the side that tears open."""
    r = random.Random(seed)
    paint, wood, lead = material("Pencil paint", (0.85, 0.36, 0.02), 0.32, coat=0.4), material("Pencil wood", (0.72, 0.47, 0.27), 0.8), material("Pencil lead", (0.03, 0.03, 0.035), 0.4)
    metal, rubber = material("Pencil ferrule", (0.55, 0.50, 0.42), 0.3), material("Pencil rubber", (0.62, 0.20, 0.20), 0.8)
    next(n for n in metal.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Metallic"].default_value = 0.9
    six = [(math.cos(a) * PENCIL_R * 1.06, math.sin(a) * PENCIL_R * 1.06) for a in (math.pi * i / 3 for i in range(6))]
    n = 24
    rim = [Vector(six[i // 4]).lerp(Vector(six[(i // 4 + 1) % 6]), (i % 4) / 4) for i in range(n)]
    teeth = [r.uniform(-0.002, 0.002) + (0.0035 if i % 2 else -0.0015) + 0.0045 * math.cos(2 * math.pi * i / n) for i in range(n)]
    core = [r.uniform(-0.002, 0.003) for _ in range(n)]

    def make(name, rows, mats, spikes=()):
        """rows: (radius factor or list, z or list of z, material of the band that ends here)"""
        v, f, m = [], [], []
        for k, z, _ in rows:
            for i in range(n):
                zz = z[i] if isinstance(z, list) else z
                v.append((rim[i].x * k, rim[i].y * k, zz))
        for j in range(1, len(rows)):
            for i in range(n):
                f.append((n * (j - 1) + i, n * (j - 1) + (i + 1) % n, n * j + (i + 1) % n, n * j + i))
                m.append(rows[j][2])
        for j, flip in ((0, True), (len(rows) - 1, False)):
            ring = [n * j + i for i in range(n)]
            f.append(tuple(reversed(ring)) if flip else tuple(ring))
            m.append(rows[j][2])
        for base, tip, w in spikes:
            d = (tip - base).normalized()
            x = d.orthogonal().normalized()
            y = d.cross(x)
            b = len(v)
            v += [tuple(base + x * w), tuple(base - x * w * 0.6 + y * w), tuple(base - x * w * 0.6 - y * w), tuple(tip)]
            f += [(b, b + 1, b + 3), (b + 1, b + 2, b + 3), (b + 2, b, b + 3)]
            m += [1, 1, 1]
        me = bpy.data.meshes.new(name)
        me.from_pydata(v, [], f)
        for x in mats:
            me.materials.append(x)
        me.polygons.foreach_set("material_index", m)
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(name, me)
        o.rotation_mode = "QUATERNION"
        col.objects.link(o)
        return o

    def spikes(sign, count):
        """Long fibres on the side in tension, stubs on the other."""
        out = []
        for _ in range(count):
            a = r.gauss(0, 0.9)
            k = r.uniform(0.45, 0.95) * PENCIL_R
            b = Vector((math.cos(a) * k, math.sin(a) * k, -sign * 0.004))
            long = r.uniform(0.005, 0.010) + (r.uniform(0.004, 0.013) if abs(a) < 0.9 else 0)
            out.append((b, b + Vector((r.uniform(-0.1, 0.45) * long * 0.45, r.uniform(-0.25, 0.25) * long * 0.5, sign * long + sign * 0.004)), r.uniform(0.0005, 0.0010)))
        return out
    mats = [paint, wood, lead, metal, rubber]
    lo, hi = LOW - BREAK, HIGH - BREAK
    rough = [t + c for t, c in zip(teeth, core)]
    low = make("Pencil_low", [(0.92, lo, 4), (1.02, lo + 0.0015, 4), (1.02, lo + 0.008, 4), (1.10, lo + 0.0081, 3), (1.10, lo + 0.019, 3), (1.0, lo + 0.0191, 3), (1.0, teeth, 0), (0.80, rough, 1), (0.30, [x * 0.4 for x in core], 1), (0.27, 0.0016, 2)], mats)
    low_s = make("Pencil_low_splinters", [(0.5, -0.004, 1), (0.5, -0.0035, 1)], mats, spikes(1, 16))
    top = make("Pencil_top", [(0.27, 0.0016, 2), (0.30, [x * 0.4 for x in core], 1), (0.80, rough, 1), (1.0, teeth, 1), (1.0, hi - 0.021, 0), (0.30, hi - 0.006, 1), (0.05, hi, 2)], mats)
    top_s = make("Pencil_top_splinters", [(0.5, 0.004, 1), (0.5, 0.0035, 1)], mats, spikes(-1, 13))
    chips = []
    for i in range(16):
        L, w = r.uniform(0.004, 0.015), r.uniform(0.0005, 0.0013)
        o = make(f"Pencil_chip_{i}", [(0.01, 0, 1), (0.01, 0.0001, 1)], mats, [(Vector((0, 0, -L / 2)), Vector((w, 0, L / 2)), w)])
        chips.append(o)
    return low, low_s, top, top_s, chips


def seen(objs, *spans):
    """Show objects only inside these frame ranges (inclusive)."""
    for o in objs:
        keys = {1: True}
        for a, b in spans:
            keys[a], keys[b + 1] = False, True
        for f, hidden in sorted(keys.items()):
            o.hide_render = o.hide_viewport = hidden
            o.keyframe_insert("hide_render", frame=f)
            o.keyframe_insert("hide_viewport", frame=f)


def hidden_during(objs, *spans):
    rows, start = [], 1
    for a, b in sorted(spans):
        rows.append((start, a - 1))
        start = b + 1
    seen(objs, *rows, (start, STREET_END))


def key_matrix(o, f, m):
    q = m.to_quaternion()
    if o.get("q") and q.dot(Quaternion(o["q"])) < 0:
        q.negate()
    o["q"] = list(q)
    o.location, o.rotation_quaternion = m.translation, q
    o.keyframe_insert("location", frame=f)
    o.keyframe_insert("rotation_quaternion", frame=f)


def snap_pencil(col, perf):
    g = perf.grip
    low, low_s, top, top_s, chips = pencil(col)
    # pencil frame inside the resting hand: Z along the pencil, X away from the thumb's push (the side that tears)
    z = g.axis.normalized()
    x = -(g.push - z * g.push.dot(z)).normalized()
    local = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    local.translation = g.mid + z * BREAK
    desk = DESK + PENCIL_R
    half = (HIGH - BREAK) / 2
    base = perf.fist_at(SNAP - 1)[1] @ local
    side = (base.to_3x3() @ Vector((-1, 0, 0)))
    side.z = 0
    side.normalize()
    side = Vector((-0.80, -0.60, 0))
    across = Vector((0.55, -0.83, 0)).normalized()  # how it lies in the end, seen from the camera
    centre0 = base @ Vector((0, 0, half))
    spin = Z.cross(side).normalized()
    q0 = base.to_quaternion()
    lie = None
    where = {}
    for f in range(F4[0] - 2, F4[1] + 3):
        M = perf.fist_at(f)[1]
        if perf.closed < 1:  # from between the pads into the fist
            held = g.rock(perf.swing) @ g.p_local
            M = M @ held.lerp(local, perf.closed)
            low_end = min((M @ Vector((0, 0, z_))).z for z_ in (LOW - BREAK, HIGH - BREAK)) - DESK - 0.0005
            if perf.closed > 0 and low_end < 0:
                M = Matrix.Translation((0, 0, -low_end)) @ M
        else:
            M = M @ local
        for o in (low, low_s):
            key_matrix(o, f, M)
        if f < SNAP:
            bend = 3.2 * smooth(CLENCH[1] - 2, SNAP - 2, f) + (5.5 if f == SNAP - 1 else 0)  # it gives a little, cracks for one frame, then goes at once
            T = M @ Matrix.Rotation(math.radians(-bend), 4, "Y")
        else:
            t = (f - SNAP + 1) / 30
            fall, up, g_ = centre0.z - desk, 0.42, 9.81
            hit = (up + math.sqrt(up * up + 2 * g_ * fall)) / g_
            if t < hit:
                h, travel = fall + up * t - g_ * t * t / 2, 0.30 * t
            else:
                u = t - hit
                v2 = 0.38
                air = 2 * v2 / g_
                h = max(0.0, v2 * u - g_ * u * u / 2) if u < air else max(0.0, 0.12 * (u - air) - g_ * (u - air) ** 2 / 2)
                travel = 0.30 * hit + 0.040 * (1 - math.exp(-u * 6))
            turn_ = 270 * min(1, t / hit) ** 0.9
            rock = 0.0 if t < hit else 14 * math.exp(-(t - hit) * 11) * math.cos((t - hit) * 42)
            q = rot(spin, turn_ + rock) @ q0
            # lie flat at the end, with one flat side down
            axis = q @ Z
            settle = smooth(hit * 0.55, hit + 0.12, t)
            level = Vector((axis.x, axis.y, axis.z * (1 - settle))).normalized()
            q = swing(axis, level) @ q
            now = q @ Z
            goal = across if now.dot(across) > 0 else -across
            q = Quaternion().slerp(swing(Vector((now.x, now.y, 0)), goal), smooth(hit * 0.6, hit + 0.30, t)) @ q
            c = centre0 + side * travel
            need = abs((q @ Z).z) * half * 0.96
            c.z = desk + max(h, need)
            T = Matrix.Translation(c) @ q.to_matrix().to_4x4() @ Matrix.Translation((0, 0, -half))
        for o in (top, top_s):
            key_matrix(o, f, T)
        where[f] = (M.translation.copy(), (T @ Vector((0, 0, half))))
    r = random.Random(3)
    p0 = base.translation
    for i, o in enumerate(chips):
        way = (side * r.uniform(-0.1, 1.0) + Vector((r.uniform(-0.8, 0.5), r.uniform(-0.8, 0.4), 0)) * 0.8)
        v = way * r.uniform(0.25, 0.75) + Z * r.uniform(0.5, 1.7)
        ax = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))).normalized()
        q1, rate = rot(ax, r.uniform(0, 360)), r.uniform(700, 1700)
        fall = p0.z - DESK - 0.001
        land = (v.z + math.sqrt(v.z ** 2 + 2 * 9.81 * fall)) / 9.81
        for f in range(SNAP, F4[1] + 3):
            t = min((f - SNAP + 0.6) / 30, land)
            c = p0 + v * t - Z * (9.81 * t * t / 2)
            q = rot(ax, rate * t) @ q1
            if t >= land:
                a = q @ Z
                q = swing(a, Vector((a.x, a.y, 0.001)).normalized()) @ q
                c.z = DESK + 0.0012
                if c.x < -0.69 or c.y < -1.0:  # over the edge
                    c.z = 0.002
            key_matrix(o, f, Matrix.Translation(c) @ q.to_matrix().to_4x4())
    seen([low, top], F4)
    tips = []
    for f in range(F4[0], SNAP):
        m = perf.fist_at(f)[1]
        q = m @ (g.rock(perf.swing) @ g.p_local).lerp(local, perf.closed)
        tips.append((f - F4[0], round(((q @ Vector((0, 0, HIGH - BREAK))).z - DESK) * 1000), round(((q @ Vector((0, 0, LOW - BREAK))).z - DESK) * 1000), round(perf.swing)))
    print("TAPS frame, tip height mm, rubber height mm, swing between the pads", tips)
    seen([low_s, top_s], (SNAP - 1, F4[1]))
    seen(chips, (SNAP, F4[1]))
    return where


# ---------------------------------------------------------------- the others
WHO = {"blue": ("office_man", 0), "gold": ("braids_woman", 1), "tee": ("tee_man", 2), "scarf": ("scarf_woman", 3), "jacket": ("jacket_man", 4), "white": ("office_man", 5)}
LOOKS = {"blue": (0.20, 0.30, 0.50), "gold": (0.50, 0.30, 0.07), "tee": (0.05, 0.19, 0.15), "scarf": (0.17, 0.07, 0.10), "jacket": (0.10, 0.085, 0.07), "white": (0.50, 0.49, 0.45)}
V = Vector
wave = lambda f, hz, ph=0.0: math.sin(2 * math.pi * (f * hz / 30 + ph))


def cast(col, who, span, at, yaw, spec, sit=False):
    """One coworker for one flash; spec(f, body, local) gives crowd.solve's pose, local() brings a world point into the person's own space."""
    kind, seed = WHO[who]
    root = crowd.person(kind, "full", col, seed, sit=sit, name=f"Peer_{who}_{span[0]}")
    root.location, root.rotation_euler.z = at, yaw
    crowd.mesh_of(root)["top"] = list(LOOKS[who])
    crowd.mesh_of(root)["extra"] = [0.10, 0.09, 0.10] if who != "scarf" else [0.22, 0.13, 0.16]
    b = crowd.body(root["variant"])
    back = Matrix.Rotation(-yaw, 3, "Z")
    local = lambda p: back @ (Vector(p) - Vector(at))
    a, z = span[0] - 2, span[1] + 2
    action = crowd._action(f"Peer {who} {span[0]}", [crowd.solve(b, *spec(f, b, local)) for f in range(a, z + 1)], loop=False)
    rig = crowd.rig_of(root)
    ad = rig.animation_data or rig.animation_data_create()
    st = ad.nla_tracks.new().strips.new("flash", a, action)
    st.action_slot = action.slots[0]
    st.action_frame_start, st.action_frame_end = 0, z - a
    st.frame_start, st.frame_end, st.extrapolation = a, z, "HOLD"
    seen([crowd.mesh_of(root)], span)
    return root


def at_desk(name, busy=1.0, look=0.0, nod=20):
    """Sitting at a laptop, fingers going fast."""
    def spec(f, b, local):
        s, T = b.s, crowd.turned
        sway = wave(f, 0.5, len(name) * 0.21)
        hip = V((0, 0.055, office.SEAT + 0.088 * s))
        feet = {k: (V((m * 0.15, -0.37 - 0.05 * (m > 0), b.at["foot.L"].z)), rot(Z, m * 8), 0.0, V((m * 0.1, -0.7, 0.9))) for k, m in (("L", 1), ("R", -1))}
        D = {"pelvis": T(3), "spine": T(10), "chest": T(18 + sway, 2 * sway), "neck": T(16), "head": T(nod + 2 * sway, look)}
        hands = {}
        for k, m in (("L", 1), ("R", -1)):
            ph = len(name) * 0.37 + 0.21 * m
            hit = 0.6 * (wave(f, 5.3, ph) + wave(f, 3.1, 2 * ph)) * busy  # fast, but every frame leads into the next
            hands[k] = dict(to=V((m * (0.085 + 0.012 * wave(f, 1.3, ph) * busy), -0.505, DESK + 0.062 + 0.007 * hit)), along=V((-m * 0.16, -1, -0.12 + 0.10 * hit)), palm=V((-m * 0.1, 0.1, -1)),
                            pole=V((m * 0.8, 0.5, -0.4)), curl=16 + 16 * wave(f, 4.4, 3 * ph) * busy)
        return D, hip, feet, hands
    return spec


def upright(b, f, lean=0.0, ph=0.0, turn=0.0):
    """Feet, hips and trunk of somebody standing and bending forward from the hips."""
    T = crowd.turned
    sway = wave(f, 0.35, ph)
    feet, _ = crowd._stand(b, 0.0)
    hip = V((0.012 * sway, 0.005 + 0.0045 * lean, b.hip.z - 0.018 - 0.0009 * lean))
    D = {"pelvis": T(0.45 * lean), "spine": T(0.8 * lean, 0.3 * turn), "chest": T(lean + 1, turn, 0.8 * sway), "neck": T(0.7 * lean + 4, turn), "head": T(0.55 * lean + 6, turn)}
    return D, hip, feet


def watching(ph, arms="hang", lean=(8, 27)):
    """Standing behind him, bending closer and closer."""
    def spec(f, b, local):
        k = lean[0] + (lean[1] - lean[0]) * smooth(F4[0] - 12, SNAP + 14, f) if lean else 0
        D, hip, feet = upright(b, f, k, ph)
        sh = b.s
        hang = lambda m: dict(arm=V((m * 0.14, -0.05, -1)), fore=V((m * 0.03, -0.22, -1)))
        hands = {"L": hang(1), "R": hang(-1)}
        fw = math.sin(math.radians(k))
        if arms == "chin":
            hands["R"] = dict(to=V((-0.05, -0.27 - 0.50 * fw, (1.27 - 0.13 * fw) * sh)), along=V((0.25, -0.25, 1)), palm=V((0.3, 1, 0.2)), pole=V((-0.7, 0.2, -1)), curl=45)
            hands["L"] = dict(to=V((-0.10, -0.25 - 0.36 * fw, (1.06 - 0.07 * fw) * sh)), along=V((-1, -0.1, 0.1)), palm=V((0, 1, -0.2)), pole=V((0.8, 0.3, -0.6)), curl=30)
        elif arms == "knees":
            for s_, m in (("L", 1), ("R", -1)):
                hands[s_] = dict(to=V((m * 0.15, -0.09 - 0.10 * fw, 0.80 * sh)), along=V((-m * 0.2, -0.45, -0.8)), palm=V((0, 0.7, -0.7)), pole=V((m, 0.7, 0)), curl=18)
        elif arms == "crossed":
            hands["R"] = dict(to=V((0.10, -0.25 - 0.42 * fw, (1.13 - 0.08 * fw) * sh)), along=V((1, 0.15, 0.1)), palm=V((0, 1, 0)), pole=V((-0.8, 0.2, -0.7)), curl=20)
            hands["L"] = dict(to=V((-0.10, -0.29 - 0.42 * fw, (1.08 - 0.08 * fw) * sh)), along=V((-1, 0.1, 0.05)), palm=V((0, 1, 0)), pole=V((0.8, 0.2, -0.7)), curl=20)
        return D, hip, feet, hands
    return spec


def clapping(ph):
    def spec(f, b, local):
        D, hip, feet = upright(b, f, 4, ph)
        o = 0.5 + 0.5 * wave(f, 3.7, ph)
        hands = {s: dict(to=V((m * (0.045 + 0.085 * o), -0.30, 1.13 * b.s)), along=V((-m * 0.25, -0.75, 0.75)), palm=V((-m, -0.1, 0.1)), pole=V((m * 0.9, 0.3, -0.8)), curl=4) for s, m in (("L", 1), ("R", -1))}
        return D, hip, feet, hands
    return spec


def patting(ph, hand, spot):
    """One hand claps the colleague's back at a world point."""
    def spec(f, b, local):
        m = 1 if hand == "L" else -1
        D, hip, feet = upright(b, f, 9, ph, turn=m * -14)
        o = max(0.0, wave(f, 2.7, ph))
        t = local(spot)
        n = t.normalized()
        other = "R" if hand == "L" else "L"
        hands = {hand: dict(to=t - V((n.x, n.y, 0)).normalized() * (0.10 + 0.10 * o) + V((0, 0, 0.03 * o)), along=V((n.x * 0.9, n.y, 0.18)), palm=V((-m * 0.7, -0.6, -0.5)), pole=V((m * 0.8, 0.4, -0.7)), curl=6),
                 other: dict(arm=V((-m * 0.16, -0.10, -1)), fore=V((-m * 0.02, -0.5, -0.9)))}
        return D, hip, feet, hands
    return spec


def proud(f, b, local):
    """The colleague who did well."""
    D, hip, feet = upright(b, f, 1, 0.3)
    T = crowd.turned
    k = smooth(F2[0] - 4, F2[0] + 8, f)
    jog = 0.012 * max(0.0, wave(f, 2.7))
    hip.y -= jog
    D["head"], D["neck"] = T(2 + 7 * wave(f, 1.1), 8 * wave(f, 0.8)), T(4)
    hands = {s: dict(to=V((m * 0.25, -0.24, (1.24 + 0.16 * k + (0.02 if m > 0 else 0.05) * wave(f, 2.2, 0.2 * m)) * b.s)), along=V((-m * 0.12, -0.15, 1)), palm=V((-m * 0.7, 0.5, 0)), pole=V((m * 0.8, 0.1, -1)), curl=85) for s, m in (("L", 1), ("R", -1))}
    return D, hip, feet, hands


def others(scene, eyes):
    col = bpy.data.collections.new("Peers")
    scene.collection.children.link(col)
    W, back = office.WIDE, math.pi
    # 1: everyone around him types
    for who, x, row in (("tee", -W + 0.10, 0), ("blue", W, 0), ("gold", -W, 1), ("white", 0, 1), ("jacket", W, 1)):
        cast(col, who, F1, (x, office.FAR_SEAT if row else 0, 0), back if row else 0.0, at_desk(who + "1", 1.0), sit=True)
    # 2: the others round a colleague
    C = V((-1.75, 1.78, 0))
    cast(col, "blue", F2, C, 0.62, proud)
    cast(col, "tee", F2, C + V((-0.56, 0.02, 0)), 1.35, patting(0.0, "L", C + V((-0.13, 0.12, 1.36))))
    cast(col, "gold", F2, C + V((0.20, 0.55, 0)), -0.25, patting(0.45, "R", C + V((0.05, 0.16, 1.28))))
    cast(col, "jacket", F2, C + V((-0.62, -0.62, 0)), 2.2, clapping(0.1))
    cast(col, "scarf", F2, C + V((0.86, 0.42, 0)), -1.15, clapping(0.55))
    # 3: heads turn to him
    def turned_to(f):
        return eyes
    group = [cast(col, "blue", F3, (W, 0, 0), 0.0, at_desk("blue3", 0.25), sit=True), cast(col, "white", F3, (2 * W, 0, 0), 0.0, at_desk("white3", 0.25), sit=True),
             cast(col, "gold", F3, (1.35, 1.50, 0), 0.35, lambda f, b, local: (*upright(b, f, 2, 0.1), {"L": dict(arm=V((0.14, 0, -1)), fore=V((0.03, -0.2, -1))), "R": dict(to=V((-0.12, -0.27, 1.05)), along=V((0.5, -0.8, 0.4)), palm=V((0.3, 0.5, 0.8)), curl=20)})),
             cast(col, "tee", F3, (2.02, 1.52, 0), -0.75, lambda f, b, local: (*upright(b, f, 1, 0.6), {s: dict(arm=V((m * 0.12, 0, -1)), fore=V((m * 0.03, -0.2, -1))) for s, m in (("L", 1), ("R", -1))}))]
    for i, p in enumerate(group):
        crowd.turn_heads(p, F3[0] + 18 + 6 * i, F3[1] + 40, turned_to, ease=10, limit=85)
    # 4: behind his chair
    for who, x, y, yaw, arms, lean, ph in (("blue", 0.05, 1.02, -0.02, "chin", (8, 22), 0.0), ("gold", 0.62, 0.86, -0.45, "knees", (16, 31), 0.3), ("tee", -0.52, 0.94, 0.42, "crossed", (6, 19), 0.6), ("jacket", 1.12, 0.52, -0.85, "hang", (8, 20), 0.8)):
        p = cast(col, who, F4, (x, y, 0), yaw, watching(ph, arms, lean))
        crowd.turn_heads(p, F4[0] - 30, F4[1] + 30, lambda f: tuple(V(eyes).lerp(V((-0.33, -0.6, 0.85)), smooth(F4[0] + 58, F4[0] + 80, f))), ease=10, limit=70)
    return col


# ---------------------------------------------------------------- cameras
def cameras(scene, perf):
    col = bpy.data.collections.new("Cameras")
    scene.collection.children.link(col)
    look = lambda p, t: (t - p).to_track_quat("-Z", "Y")
    scene.timeline_markers.clear()

    def shot(name, span, path, focus=None, near=0.03):
        """path: glide of (camera xyz, target xyz, lens)"""
        d = bpy.data.cameras.new(name)
        d.sensor_fit, d.sensor_height, d.clip_start, d.clip_end = "VERTICAL", 24, near, 60
        o = bpy.data.objects.new(name, d)
        o.rotation_mode = "QUATERNION"
        col.objects.link(o)
        if focus:
            d.dof.use_dof = True
        for f in range(span[0] - 1, span[1] + 2):
            v = path(f)
            p, t = Vector(v[:3]), Vector(v[3:6])
            key_matrix(o, f, Matrix.Translation(p) @ look(p, t).to_matrix().to_4x4())
            d.lens = v[6]
            d.keyframe_insert("lens", frame=f)
            if focus:
                dist, d.dof.aperture_fstop = focus(f, p)
                d.dof.focus_distance = dist
                d.dof.keyframe_insert("focus_distance", frame=f)
                d.dof.keyframe_insert("aperture_fstop", frame=f)
        scene.timeline_markers.new(name, frame=span[0]).camera = o
        return o
    a, z = F1
    shot("Flash 1 Error", F1, glide((a, (-0.27, -0.10, 1.10, 0.03, -0.74, 0.86, 24)), (a + 18, (-0.36, 0.02, 1.13, 0.01, -0.74, 0.85, 22)), (a + 40, (-0.64, 0.50, 1.18, -0.14, -0.68, 0.76, 18)),
                                    (a + 62, (-0.70, 1.02, 1.40, -0.42, -0.88, 0.71, 15.8)), (z, (-0.66, 1.25, 1.54, -0.51, -0.95, 0.72, 15))))
    a, z = F2
    shot("Flash 2 They cheer", F2, glide((a, (0.66, -1.66, 1.40, -0.50, 0.35, 1.05, 20)), (z, (0.36, -1.26, 1.30, -0.40, 0.05, 1.00, 22))))
    a, z = F3
    shot("Flash 3 Drawer", F3, glide((a, (-1.42, -0.78, 1.46, 0.02, -0.03, 0.84, 20)), (z, (-0.95, -0.50, 1.29, -0.03, -0.07, 0.90, 21))))
    a, z = F4
    fist = V((-0.335, -0.60, 0.85))

    def focus(f, p):
        k = smooth(a + 34, a + 58, f)
        return (V((-0.08, -0.12, 1.15)) - p).length * (1 - k) + (fist - p).length * k, 0.45 + 1.5 * k
    shot("Flash 4 Pencil", F4, glide((a, (-2.30, -1.55, 1.38, 0.02, 0.10, 0.92, 21)), (a + 26, (-1.90, -1.37, 1.32, -0.07, -0.06, 0.92, 22.5)), (a + 46, (-1.38, -1.17, 1.22, -0.21, -0.36, 0.89, 27)),
                                     (a + 64, (-1.09, -1.06, 1.15, -0.31, -0.58, 0.835, 34)), (SNAP, (-0.98, -1.03, 1.13, -0.345, -0.602, 0.826, 37.5)), (z, (-0.80, -1.00, 1.02, -0.362, -0.632, 0.794, 41))), focus)
    scene.camera = col.objects[0]


# ---------------------------------------------------------------- build
def main():
    scene = bpy.context.scene
    scene.name = "Act 1 Office"
    rig, skin = bpy.data.objects["Bob_rig"], bpy.data.objects["Bob_skin"]
    faces = [bpy.data.objects[n] for n in ("Bob_skin", "Bob_brow_L", "Bob_brow_R")]
    for h, on in (("Fedora", False), ("Marvin", True)):
        c = bpy.data.collections[h]
        c.hide_render = c.hide_viewport = not on
    for o in bpy.data.objects:
        for m in list(o.modifiers):
            if m.type in ("CLOTH", "COLLISION"):
                o.modifiers.remove(m)
    close_wrists(skin)
    bob = Bob(rig)
    grip = Grip(bob, skin)
    P = bpy.data.objects["Bob_pocket"]
    perf = Performance(bob, grip, skin)
    a, d = bob.at["upperleg02.R"], bob.at["lowerleg01.R"] - bob.at["upperleg02.R"]
    around = []
    for v in bpy.data.objects["Bob_trousers"].data.vertices:
        t = (v.co - a).dot(d) / d.length_squared
        if v.co.x < 0 and 0.25 < t < 0.85 and (v.co - a - d * t).normalized().y < -0.93:  # front of the thigh, on top when he sits
            around.append((v.co - a - d * t).length)
    perf.leg = float(np.median(around)) - 0.002
    print("THIGH radius %.3f" % perf.leg)
    if not P.modifiers["On hoodie"].is_bound:
        rig.data.pose_position = "REST"
        bpy.context.view_layer.update()
        with bpy.context.temp_override(object=P, active_object=P, selected_objects=[P]):
            bpy.ops.object.surfacedeform_bind(modifier="On hoodie")
        rig.data.pose_position = "POSE"
    print("POCKET bound", P.modifiers["On hoodie"].is_bound)

    for span in (F1, F2, F3, F4):
        worst = {'L': (0, 0), 'R': (0, 0)}
        for f in range(span[0] - 2, span[1] + 3):
            bob.key(f, perf.at(f))
            worst = {k: max(worst[k], (round(bob.reach[k] * 1000, 1), f)) for k in worst}
        print('REACH worst miss in mm, frame', worst)
    a2, a3, a4 = F2[0], F3[0], F4[0]
    act(rig, faces, [(F1[0], dict(worry=0.9, smile=0, brows_up=0, look=(0, -8))), (F1[0] + 30, dict(look=(2, -8))), (F1[0] + 38, dict(look=(-16, 2))), (F1[0] + 52, dict(look=(-14, 2))), (F1[0] + 62, dict(look=(16, 2))), (F1[1], dict(worry=1.0, look=(2, -8))),
                     (round(a2 + NEW2(-2)), dict(worry=0.7, look=(6, -10))), (round(a2 + NEW2(+4)), dict(look=(24, 4), worry=0.75)), (a2 + 34, dict(look=(24, 3), worry=0.8)), (a2 + 45, dict(look=(2, -14), worry=0.9)), (a2 + 57, dict(look=(24, 4), worry=0.9)), (a2 + 66, dict(look=(24, 3), worry=0.9)), (round(a2 + NEW2(+19)), dict(look=(2, -16), worry=1.0)), (F2[1], dict(look=(0, -20), worry=1.0)),
                     (round(a3 + NEW3(-1)), dict(look=(8, -20), worry=0.7)), (round(a3 + NEW3(+6)), dict(look=(6, -20), worry=0.7)), (round(a3 + NEW3(+8)), dict(look=(-20, 4), worry=1.0)), (round(a3 + NEW3(+12)), dict(look=(-22, 4), worry=1.0)), (round(a3 + NEW3(+14)), dict(look=(12, -18), worry=1.0)), (round(a3 + NEW3(+18)), dict(look=(10, -16))), (round(a3 + NEW3(+21)), dict(look=(-6, 2), worry=0.9)), (F3[1], dict(look=(0, 0), worry=0.9)),
                     (a4, dict(look=(0, -8), worry=0.7)), (a4 + 18, dict(look=(4, -10), worry=0.8)), (a4 + 30, dict(look=(-18, 4), worry=1.0)), (a4 + 41, dict(look=(-18, 4), worry=1.0)), (a4 + 52, dict(look=(4, -12), worry=1.0)), (SNAP - 1, dict(look=(10, -16), worry=1.0)), (F4[1], dict(look=(8, -14), worry=0.9))])
    blink = skin.data.shape_keys.key_blocks["blink"]
    for f, v in ((F1[0], 0.12), (F2[0], 0.17), (a2 + 42, 0.17), (a2 + 44, 1), (a2 + 47, 0.25), (a2 + 70, 0.2), (a2 + 73, 1), (a2 + 77, 0.35), (F2[1], 0.38), (F3[0], 0.2), (round(a3 + NEW3(8)), 0.0), (F3[1], 0.05), (F4[0], 0.17), (a4 + 20, 0.17), (a4 + 22, 1), (a4 + 23, 1), (a4 + 26, 0.2), (SNAP - 2, 0.45), (SNAP, 1), (SNAP + 2, 1), (SNAP + 6, 0.1), (F4[1], 0.15)):
        blink.value = v
        blink.keyframe_insert("value", frame=f)

    room = office.build(scene, "full")
    part = lambda *n: office.parts(room, *n)
    hidden_during(part("wing_near", "wing_far"), F3, F4)
    hidden_during([bpy.data.objects["Office_pedestal"], *part("drawer")], F1, F4)  # keeps his legs in view
    hidden_during(part("chair_b0"), F2)
    hidden_during(part("chair_a1"), F4)
    low = bpy.data.lights.new('Under the desk', 'AREA')
    low.size, low.energy, low.color = 0.5, 5, (1.0, 0.80, 0.60)
    u = bpy.data.objects.new('Under the desk', low)
    u.location, u.rotation_euler = (-1.0, 0.1, 0.9), (Vector((0.85, -0.45, -0.45))).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(u)
    seen([u], F1)
    hidden_during([o for o in part("desk_b0") if "desk" not in o.name], F2)
    drawer = part("drawer")[0]
    for f in range(F3[0] - 1, F3[1] + 2):
        drawer.location.y = perf.slide(F3[0] + OLD3(f - F3[0]))
        drawer.keyframe_insert("location", index=1, frame=f)
    for f in (F3[0] - 2, F3[1] + 3):
        drawer.location.y = 0
        drawer.keyframe_insert("location", index=1, frame=f)
    props = bpy.data.collections.new("Pencil")
    scene.collection.children.link(props)
    where = snap_pencil(props, perf)
    print("PENCIL top half lands at", [round(x, 3) for x in where[F4[1]][1]], "stump", [round(x, 3) for x in where[F4[1]][0]])
    others(scene, (0.0, -0.12, 1.22))
    cameras(scene, perf)

    key_light = bpy.data.lights.new("Bob key", "AREA")
    key_light.size, key_light.energy, key_light.color = 0.9, 13, (1.0, 0.80, 0.58)
    o = bpy.data.objects.new("Bob key", key_light)
    o.location = (-0.95, -1.15, 2.05)
    o.rotation_euler = (Vector((0, -0.1, 1.05)) - o.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(o)

    r = scene.render
    r.engine = "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y, r.fps, r.resolution_percentage = 1080, 1920, 30, 50
    scene.eevee.taa_render_samples, scene.eevee.use_raytracing = 16, False
    looks = [i.identifier for i in scene.view_settings.bl_rna.properties["look"].enum_items]
    print("LOOKS", looks[:12])
    scene.view_settings.look, scene.view_settings.exposure = "AgX - Medium High Contrast", 0.25
    scene.eevee.shadow_pool_size = "512"
    scene.frame_start, scene.frame_end = F1[0], F4[1]
    scene.frame_set(F1[0])
    print("SCENE objects %d, office triangles %d, peers %d" % (len(scene.objects), office.triangles(room), crowd.triangles(bpy.data.collections["Peers"].all_objects)))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "bob_office.blend"))
    print("DONE")


if __name__ == "__main__":
    main()
