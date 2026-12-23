"""How Bob really holds a phone: across the fingers, edge in the palm, fingertips round the far side, thumb free.

grip(rig, skin) solves the finger joints against the phone in the rig's rest pose and returns
everything a shot needs: finger rotations, thumb poses, and the wrist placement for a wanted phone placement.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from bob_motion import palm_rest

W, H, T = 0.074, 0.155, 0.009
SLANT = math.radians(28)  # fingers point this much upwards across the back
CENTRE = (0.106, 0.012)  # phone centre from the wrist: along the hand, towards the thumb
JOINTS = {1: 70, 2: 85, 3: 60}


def _box(p, half):
    q = np.abs(p) - half
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0)


def grip(rig, skin, s="R"):
    bones = rig.data.bones
    rest = {b.name: b.matrix_local.copy() for b in bones}
    at = {b.name: b.head_local.copy() for b in bones}
    tail = {b.name: b.tail_local.copy() for b in bones}
    palm, along = palm_rest(at, s)
    palm = (palm - along * palm.dot(along)).normalized()
    side = at[f"finger2-1.{s}"] - at[f"finger5-1.{s}"]
    side = (side - along * side.dot(along) - palm * side.dot(palm)).normalized()  # towards the thumb
    c, n = math.cos(SLANT), math.sin(SLANT)
    x, y = -c * along + n * side, n * along + c * side
    assert x.cross(y).dot(palm) > 0.99, "hand is mirrored"
    R = Matrix((x, y, palm)).transposed()
    wrist = at[f"wrist.{s}"]

    groups = {g.index: g.name for g in skin.vertex_groups}
    owner = {}
    for v in skin.data.vertices:
        if v.groups:
            w = max(v.groups, key=lambda g: g.weight)
            owner.setdefault(groups[w.group], []).append(v.co)
    flat = wrist + along * CENTRE[0] + side * CENTRE[1]
    under = [(p - flat).dot(palm) for name in owner if name.endswith("." + s) and (name.startswith("metacarpal") or name.startswith("wrist"))
             for p in owner[name] if abs((p - flat).dot(x)) < W / 2 and abs((p - flat).dot(y)) < H / 2]
    lift = max(under) + T / 2 - 0.002  # skin gives a little
    centre = flat + palm * lift
    into = lambda p: np.array(R.transposed() @ (p - centre))
    half = np.array([W / 2, H / 2, T / 2])

    thick = {}
    for f in range(1, 6):
        for k in range(1, 4):
            name = f"finger{f}-{k}.{s}"
            a, d = at[name], (tail[name] - at[name]).normalized()
            r = [((p - a) - d * (p - a).dot(d)).length for p in owner.get(name, []) if 0.15 < (p - a).dot(d) / (tail[name] - a).length < 0.85]
            thick[name] = float(np.median(r)) if r else 0.008

    def chain(f, turns):
        """Joint positions of a finger for its three rest-space turns, plus the clearance of each bone."""
        name = f"finger{f}-1.{s}"
        p, D, pts, gap = at[name].copy(), Quaternion(), [], []
        for k in range(1, 4):
            name = f"finger{f}-{k}.{s}"
            D = D @ turns[k - 1]
            e = p + D @ (tail[name] - at[name])
            line = np.array([into(p.lerp(e, t)) for t in np.linspace(0.1, 1.0, 9)])
            gap.append(float((_box(line, half) - thick[name]).min()))
            pts.append(p)
            p = e
        return pts + [p], gap

    turns, report = {}, {}
    mid = (tail[f"finger3-1.{s}"] - at[f"finger3-1.{s}"]).normalized()
    for f in range(2, 6):  # close each joint until it meets the phone
        way = [(tail[f"finger{f}-{k}.{s}"] - at[f"finger{f}-{k}.{s}"]).normalized() for k in range(1, 4)]
        axis = [d.cross(palm).normalized() for d in way]
        a, b = way[0] - palm * way[0].dot(palm), mid - palm * mid.dot(palm)
        close = Quaternion().slerp(a.rotation_difference(b), 0.55)
        if f == 2:  # the index finger stays next to the middle finger and hooks over the edge
            close = Quaternion(a.cross(y).normalized(), math.radians(-14)) @ close
        ang = [-25.0, 0.0, 0.0]
        q = lambda: [Quaternion(axis[0], math.radians(ang[0])) @ close, Quaternion(axis[1], math.radians(ang[1])), Quaternion(axis[2], math.radians(ang[2]))]
        for k in range(3):
            while k and chain(f, q())[1][k] < -0.0012 and ang[0] > -25:  # this joint starts inside: open the finger a little
                ang[0] -= 1
            while ang[k] < (JOINTS[k + 1] + (28 if f == 2 and k == 2 else 0)):
                ang[k] += 1
                if chain(f, q())[1][k] < -0.0012:
                    ang[k] -= 1
                    break
        turns[f] = q()
        report[f] = ([round(v) for v in ang], [round(g * 1000, 1) for g in chain(f, q())[1]])

    def thumb(target, start=None):
        """Thumb joints that put its tip on a point of the glass (x right, y up from the middle, height above it)."""
        way = [(tail[f"finger1-{k}.{s}"] - at[f"finger1-{k}.{s}"]).normalized() for k in range(1, 4)]
        bend = [d.cross(palm).normalized() for d in way]
        spread = [b.cross(d).normalized() for b, d in zip(bend, way)]
        goal = np.array([target[0], target[1], T / 2 + target[2] + thick[f"finger1-3.{s}"]])

        def q(v):
            return [Quaternion(spread[0], v[1]) @ Quaternion(bend[0], v[0]), Quaternion(spread[1], v[3] * 0.4) @ Quaternion(bend[1], v[2]), Quaternion(bend[2], v[4])]

        def cost(v):
            pts, gap = chain(1, q(v))
            far = np.linalg.norm(into(pts[3]) - goal)
            return far + 6 * sum(max(0, -g - 0.0008) for g in gap) + 0.0015 * float(np.dot(v, v)) + 0.05 * (4 * max(0, abs(v[3]) - 0.7) + max(0, v[2] - 0.2) + max(0, -v[2] - 1.0) + max(0, v[4] - 0.1) + max(0, -v[4] - 1.2) + max(0, abs(v[0]) - 0.9) + max(0, abs(v[1]) - 0.9))
        def search(v):
            best, step = cost(v), 0.3
            while step > 0.004:
                better = False
                for i in range(5):
                    for d in (step, -step):
                        t = v.copy()
                        t[i] += d
                        c_ = cost(t)
                        if c_ < best:
                            v, best, better = t, c_, True
                if not better:
                    step *= 0.5
            return best, tuple(v)
        starts = [start] if start is not None else [(a, b_, c_, 0, e) for a in (-0.5, 0.2) for b_ in (-0.6, 0.0, 0.5) for c_ in (-0.1, -0.6) for e in (-0.6,)]
        v = np.array(min(search(np.array(x, float)) for x in starts)[1])
        pts, gap = chain(1, q(v))
        miss = np.linalg.norm(into(pts[3]) - goal) * 1000
        return q(v), v, (round(float(miss), 1), [round(g * 1000, 1) for g in gap])

    def pose(f, turn):
        """Rest-space turns of a finger as pose rotations."""
        out = {}
        for k in range(1, 4):
            name = f"finger{f}-{k}.{s}"
            r = rest[name].to_quaternion()
            out[name] = r.inverted() @ turn[k - 1] @ r
        return out

    M = R.to_4x4()
    M.translation = centre
    fingers = {}
    for f in range(2, 6):
        fingers.update(pose(f, turns[f]))

    def wrist_for(where, up, facing):
        """(wrist position, finger direction, palm direction) for a phone centre, its up axis and the way the screen faces."""
        z = Vector(facing).normalized()
        yy = Vector(up)
        yy = (yy - z * yy.dot(z)).normalized()
        turn = Matrix((yy.cross(z), yy, z)).transposed() @ R.transposed()
        return Vector(where) + turn @ (wrist - centre), (turn @ along).normalized(), (turn @ palm).normalized()

    return dict(phone=M, fingers=fingers, thumb=thumb, pose=pose, wrist_for=wrist_for, report=report, lift=lift)
