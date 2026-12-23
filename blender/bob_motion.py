"""Put CMU mocap (BVH) on Bob's skeleton.

retarget(rig, clip, first, last, start) keys the rig from scene frame `start`:
directions come from the actor, the legs are re-solved so Bob's own feet reach
the ground, and planted feet are held still.
"""

import math
import os

import numpy as np
from mathutils import Matrix, Quaternion, Vector

from bvh import Bvh

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = {"root": "Hips", "spine05": "LowerBack", "spine04": "LowerBack", "spine03": "Spine", "spine02": "Spine1", "spine01": "Spine1",
       "neck01": "Neck", "neck02": "Neck1", "neck03": "Neck1", "head": "Head"}
for s, S in (("L", "Left"), ("R", "Right")):
    MAP.update({f"clavicle.{s}": S + "Shoulder", f"shoulder01.{s}": S + "Shoulder", f"upperarm01.{s}": S + "Arm", f"upperarm02.{s}": S + "Arm",
                f"lowerarm01.{s}": S + "ForeArm", f"lowerarm02.{s}": S + "ForeArm", f"wrist.{s}": S + "Hand"})
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)  # BVH Y-up, facing +Z -> Blender Z-up, facing -Y
vec = lambda a: Vector([float(x) for x in a])
FPS = 30
HIP_SHARE = 0.4  # how far the hips follow when the shoulders turn
SQUARE = {"root": HIP_SHARE, "spine05": 0.5, "spine04": 0.6, "spine03": 0.75, "spine02": 0.9, "neck01": 0.7, "neck02": 0.45, "neck03": 0.2, "head": 0.0}


def swing(a, b):
    return Vector(a).rotation_difference(Vector(b))


def soften(x, w):
    """Moving average with held ends."""
    if w < 2:
        return x
    k = np.hanning(w + 2)[1:-1]
    k /= k.sum()
    pad = np.concatenate([np.repeat(x[:1], w, 0), x, np.repeat(x[-1:], w, 0)])
    out = np.stack([np.convolve(pad[:, i], k, "same") for i in range(x.shape[1])], 1)
    return out[w:-w]


def straighten(q, amount):
    """Take part of a deep forward bend out of a trunk rotation, keep its heading."""
    up = q @ Vector((0, 0, 1))
    lean = math.acos(max(-1, min(1, up.z)))
    e = min(1, max(0, (lean - 0.35) / 0.7))
    return Quaternion().slerp(swing(up, (0, 0, 1)), amount * e * e * (3 - 2 * e)) @ q


def grow(q, amount):
    """Make a small rotation bigger or smaller."""
    q = q if q.w >= 0 else -q
    axis, angle = q.to_axis_angle()
    return Quaternion(axis, angle * amount)


def ease(keys):
    """Smooth curve through (frame, values) keys."""
    def at(f):
        for (a, x), (b, y) in zip(keys, keys[1:]):
            if f <= b:
                t = min(1, max(0, (f - a) / (b - a)))
                t = t * t * (3 - 2 * t)
                return [p + (r - p) * t for p, r in zip(x, y)]
        return keys[-1][1]
    return at


def middle(m):
    """Average of a set of rotation matrices."""
    u, _, v = np.linalg.svd(m.mean(0))
    return Matrix((u @ v).tolist()).to_quaternion()


def palm_rest(at, s):
    """Rest direction the palm faces, and rest direction of the hand."""
    i, p, w = at[f"finger2-1.{s}"], at[f"finger5-1.{s}"], at[f"wrist.{s}"]
    along = ((i + p) / 2 - w).normalized()
    n = (i - p).cross(along).normalized()
    return (n if n.z < 0 else -n), along


def hang_palm(want, rq, at, body, s):
    """When the arm hangs, the palm faces the thigh, thumb forward. Mocap has no usable twist here."""
    n0, _ = palm_rest(at, s)
    fore0 = (at[f"wrist.{s}"] - at[f"lowerarm01.{s}"]).normalized()
    turn = want[f"lowerarm01.{s}"] @ rq[f"lowerarm01.{s}"].inverted()
    ax = turn @ fore0
    hang = min(1, max(0, (-ax.z - 0.45) / 0.35))
    if hang <= 0:
        return
    inward = -1 if s == "L" else 1
    goal = body @ Vector((inward, 0.30, 0))
    wr = want[f"wrist.{s}"] @ rq[f"wrist.{s}"].inverted()
    n = wr @ n0
    n, goal = (n - ax * n.dot(ax)).normalized(), (goal - ax * goal.dot(ax)).normalized()
    ang = math.atan2(n.cross(goal).dot(ax), n.dot(goal)) * hang
    for b, share in (("lowerarm01", 0.35), ("lowerarm02", 0.8), ("wrist", 1.0)):
        want[f"{b}.{s}"] = Quaternion(ax, ang * share) @ want[f"{b}.{s}"]


def repeat(pos, rot, frames, hips, w=8):
    """Loop the best-matching pair of strides so a short walk can go on for as long as needed."""
    F = len(pos)
    ground = pos[:, hips] * np.array([1, 1, 0])
    body = pos - ground[:, None]
    best = None
    for a in range(w, F - int(0.8 * FPS)):
        for e in range(a + int(0.8 * FPS), F):
            gap = np.linalg.norm(body[a - w // 2:a + 1] - body[e - w // 2:e + 1], axis=2).mean()
            gap *= 1.0 if e - a > 1.7 * FPS else 1.5  # two strides look less mechanical than one
            if best is None or gap < best[0]:
                best = (gap, a, e)
    gap, a, e = best
    move = ground[e] - ground[a]
    p, r = pos[a:e].copy(), rot[a:e].copy()
    for i in range(w):  # the end melts into the run-up to the start
        t = (i + 1) / (w + 1)
        t = t * t * (3 - 2 * t)
        p[-w + i] = (1 - t) * p[-w + i] + t * (pos[a - w + i] + move)
        u, _, v = np.linalg.svd((1 - t) * r[-w + i] + t * rot[a - w + i])
        r[-w + i] = u @ v
    n = -(-frames // (e - a))
    print("LOOP %d frames, pose gap %.2f recording units (about 6 cm each)" % (e - a, gap))
    return np.concatenate([p + move * j for j in range(n)])[:frames], np.concatenate([r] * n)[:frames]


def retime(pos, rot, tempo, hold, start, frames, feet):
    """Play the walk at a changing speed. At `hold` he is brought to the nearest moment with both feet down."""
    at = np.concatenate([[0], np.cumsum([tempo(start + f) for f in range(1, frames)])])
    if hold:
        h, low = hold - start, pos[:, feet, 2].sum(1)
        near = np.arange(max(1, int(at[h]) - 20), int(at[h]) + 20)
        best = near[np.argmin(low[near])]
        at = np.where(np.arange(frames) <= h, at * best / at[h], at - at[h] + best)
    i = np.clip(at.astype(int), 0, len(pos) - 2)
    t = at - i
    u, _, v = np.linalg.svd((1 - t)[:, None, None, None] * rot[i] + t[:, None, None, None] * rot[i + 1])
    return (1 - t)[:, None, None] * pos[i] + t[:, None, None] * pos[i + 1], u @ v


def hand_in_pocket(want, rq, at, par, root_p, s, place_):
    """Bend one arm so the hand disappears into the hoodie's front pocket. `place_` is (wrist position, finger direction, palm direction) in rest pose."""
    spot, into, press = place_
    turn = lambda n: want[n] @ rq[n].inverted()

    def place(n):  # where a bone starts, following the chain down from the hips
        chain = [n]
        while par[chain[-1]]:
            chain.append(par[chain[-1]])
        chain.reverse()
        p, d = root_p.copy(), turn(chain[0])
        for a, b in zip(chain, chain[1:]):
            p = p + d @ (at[b] - at[a])
            d = turn(b) if b in want else d
        return p

    up, low, wr = f"upperarm01.{s}", f"lowerarm01.{s}", f"wrist.{s}"
    belly = turn("spine04")
    goal = place("spine04") + belly @ (spot - at["spine04"])
    sh = place(up)
    out = 1 if s == "L" else -1
    l1, l2 = (at[low] - at[up]).length, (at[wr] - at[low]).length
    d = goal - sh
    L = min(d.length, (l1 + l2) * 0.995)
    u = d.normalized()
    pole = belly @ Vector((out * 0.42, 1.0, -0.1))  # elbow points back, tucked in
    pole = (pole - u * pole.dot(u)).normalized()
    x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    elbow = sh + u * x + pole * math.sqrt(max(0, l1 * l1 - x * x))
    upper = swing(turn(up) @ (at[low] - at[up]), elbow - sh) @ turn(up)
    fore = swing(upper @ (at[wr] - at[low]), sh + u * L - elbow) @ upper
    ax = (sh + u * L - elbow).normalized()
    # hand: fingers point across the belly, palm against it
    palm, along = palm_rest(at, s)
    frame = lambda a, n: Matrix((a, n, a.cross(n))).transposed()
    a1 = (belly @ (into + Vector((0, 0, -0.05)))).normalized()
    n1 = belly @ press
    n1 = (n1 - a1 * n1.dot(a1)).normalized()
    n0 = (palm - along * palm.dot(along)).normalized()
    hand = (frame(a1, n1) @ frame(along, n0).transposed()).to_quaternion()
    rel = hand @ fore.inverted()
    if rel.w < 0:
        rel.negate()
    twist = 2 * math.atan2(Vector((rel.x, rel.y, rel.z)).dot(ax), rel.w)
    twist = (twist + math.pi) % (2 * math.pi) - math.pi
    for n, q in ((up, upper), (f"upperarm02.{s}", upper), (low, Quaternion(ax, twist * 0.3) @ fore), (f"lowerarm02.{s}", Quaternion(ax, twist * 0.7) @ fore), (wr, hand)):
        want[n] = q @ rq[n]


def retarget(rig, clip, first, last, start, turn=0.0, origin=None, tilt=0.0, upright=0.0, calm=0.0, widen=0.0, loop=0, arms=1.0, pace=1.0, shame=None, head=None, loose=1.0, chin=0.0, pocket=None, side=None, square=None, flinch=None, tempo=None, hold=None):
    """Per-frame extras, each a function of the scene frame:
    side    metres moved to his left (a sidestep; planted feet still hold)
    square  degrees his shoulders turn left, hips following part-way, head staying on the road
    flinch  0..1, shoulders jump up, head ducks, knees give
    tempo   walking speed factor, 0 = standing (needs loop); hold = frame where he stands, settled on both feet
    A pocket entry may also be a function of the frame, so a hand can leave the pocket.
    """
    b = Bvh(os.path.join(HERE, "mocap", clip + ".bvh"))
    J = b.names.index
    rows = np.round(np.arange(first, last, pace / (FPS * b.dt))).astype(int)
    pos, rot = b.frames(rows)
    pos, rot = pos @ C.T, C @ rot @ C.T
    if turn is None:  # face the way he travels: towards -Y
        d = pos[-1, J("Hips")] - pos[0, J("Hips")]
        turn = -math.atan2(d[0], -d[1])
    if turn:
        z = np.array(Matrix.Rotation(turn, 3, "Z"))
        pos, rot = pos @ z.T, z @ rot
    if loop:
        pos, rot = repeat(pos, rot, int(loop * 1.4) + 40 if tempo else loop, J("Hips"))
    if tempo:
        pos, rot = retime(pos, rot, tempo, hold, start, loop, [J(S + p) for S in ("Left", "Right") for p in ("Foot", "ToeBase")])
    if arms != 1:  # smaller or bigger arm swing around the arms' own average pose
        chest = rot[:, J("Spine1")].copy()
        for S in ("Left", "Right"):
            for part in ("Arm", "ForeArm", "Hand"):
                rel = np.swapaxes(chest, 1, 2) @ rot[:, J(S + part)]
                u, _, v = np.linalg.svd((1 - arms) * rel.mean(0) + arms * rel)
                rot[:, J(S + part)] = chest @ (u @ v)
    F = len(pos)
    bones = rig.data.bones
    order = []

    def walk(x):
        order.append(x.name)
        for c in x.children:
            walk(c)
    walk(bones["root"])
    rest = {n: bones[n].matrix_local.copy() for n in order}
    rq = {n: rest[n].to_quaternion() for n in order}
    at = {n: rest[n].to_translation() for n in order}
    par = {n: bones[n].parent.name if bones[n].parent else None for n in order}
    src = lambda name: C @ b.offset[J(name)]

    # rest-pose alignment: turn Bob's limb onto the actor's rest direction
    fix = {n: Quaternion() for n in MAP}
    for s, S in (("L", "Left"), ("R", "Right")):
        arm_dir = vec(src(S + "ForeArm"))
        up = swing(at[f"lowerarm01.{s}"] - at[f"upperarm01.{s}"], arm_dir)
        # carry the forearm along with the upper arm first, so the palm keeps its natural facing
        low = swing(up @ (at[f"wrist.{s}"] - at[f"lowerarm01.{s}"]), vec(src(S + "Hand"))) @ up
        for n in ("upperarm01", "upperarm02"):
            fix[f"{n}.{s}"] = up
        for n in ("lowerarm01", "lowerarm02", "wrist"):
            fix[f"{n}.{s}"] = low
    hip0 = at["pelvis.L"]  # joint between the hips
    leg = sum((at[f"lowerleg01.{s}"] - at[f"upperleg01.{s}"]).length + (at[f"foot.{s}"] - at[f"lowerleg01.{s}"]).length for s in "LR") / 2
    sleg = sum(np.linalg.norm(b.offset[J(S + "Leg")]) + np.linalg.norm(b.offset[J(S + "Foot")]) for S in ("Left", "Right")) / 2
    k = leg / sleg
    pos = pos * k
    slide = np.array([side(f + start) if side else 0.0 for f in range(F)])
    pos[:, :, 0] += slide[:, None]
    yaws = [math.radians(square(f + start)) if square else 0.0 for f in range(F)]
    jump = [flinch(f + start) if flinch else 0.0 for f in range(F)]
    about_z = lambda a: Quaternion((0, 0, 1), a)

    # feet: find a moment each foot is flat and still, use it as "flat on the floor"
    feet = {}
    for s, S in (("L", "Left"), ("R", "Right")):
        a, t = pos[:, J(S + "Foot")], pos[:, J(S + "ToeBase")]
        va, vt = (np.linalg.norm(np.gradient(x, axis=0), axis=1) * FPS for x in (a, t))
        still = va + vt + 6 * np.clip(a[:, 2] - np.percentile(a[:, 2], 10), 0, None)
        ref = int(np.argmin(still))
        d = t[ref] - a[ref]
        yaw = math.atan2(d[0], -d[1])
        r0 = bones[f"toes.{s}"].head_local - at[f"foot.{s}"]
        ryaw = math.atan2(r0.x, -r0.y)
        flat = Matrix.Rotation(yaw - ryaw, 3, "Z").to_quaternion()
        q0 = Matrix(rot[ref, J(S + "Foot")].tolist()).to_quaternion()
        q = [Matrix(m.tolist()).to_quaternion() @ q0.inverted() @ flat for m in rot[:, J(S + "Foot")]]
        ank = a.copy()
        ank[:, 2] += at[f"foot.{s}"].z - a[ref, 2]
        ball = np.array([ank[f] + np.array(q[f] @ r0) for f in range(F)])
        still_ball = ball - np.stack([slide, 0 * slide, 0 * slide], 1)  # judge contact without the sidestep
        speed = np.linalg.norm(np.gradient(still_ball, axis=0), axis=1) * FPS
        down = (speed < 0.45) & (ball[:, 2] < at[f"toes.{s}"].z + 0.045)
        shift = np.full((F, 3), np.nan)
        f = 0
        while f < F:  # hold every planted spell at one spot
            if down[f]:
                e = f
                while e + 1 < F and down[e + 1]:
                    e += 1
                if e - f >= 3:
                    spot = np.median(ball[f:e + 1], axis=0)
                    spot[2] = at[f"toes.{s}"].z
                    shift[f:e + 1] = spot - ball[f:e + 1]
                f = e + 1
            else:
                f += 1
        good = ~np.isnan(shift[:, 0])
        if good.any():
            ix = np.arange(F)
            shift = np.stack([np.interp(ix, ix[good], shift[good, i]) for i in range(3)], 1)
            eased = soften(shift, 5)
            shift = np.where(good[:, None] & np.roll(good, 1)[:, None] & np.roll(good, -1)[:, None], shift, eased)
        else:
            shift = np.zeros((F, 3))
        ball2 = ball + shift
        lift = np.clip(at[f"toes.{s}"].z - ball2[:, 2], 0, None)  # never through the floor
        shift[:, 2] += lift
        # heel comes up, front of the shoe stays flat until the toes leave the floor
        if widen:
            across = vec(pos[-1, J("Hips")] - pos[0, J("Hips")]).cross(Vector((0, 0, 1))).normalized()  # his right
            shift = shift + np.array(across if s == "R" else -across) * widen
        height = np.clip((ball + shift)[:, 2] - at[f"toes.{s}"].z, 0, None)
        bend = []
        for f in range(F):
            nose = (q[f] @ flat.inverted()) @ Vector((math.sin(yaw), -math.cos(yaw), 0))
            down_by = -math.asin(max(-1, min(1, nose.z)))
            bend.append([max(0.0, min(0.85, down_by)) * (1 - min(1, height[f] / 0.05))])
        feet[s] = dict(q=q, ankle=ank + shift, r0=r0, down=good, yaw=yaw, bend=soften(np.array(bend), 3)[:, 0])

    drop = np.mean([feet[s]["ankle"][:, 2].min() - pos[:, J(S + "Foot"), 2].min() for s, S in (("L", "Left"), ("R", "Right"))])
    hips = pos[:, J("Hips")].copy()
    # CMU's "Hips" sits above the leg joints; move to the mid-hip point Bob uses
    hips_mid = (pos[:, J("LeftUpLeg")] + pos[:, J("RightUpLeg")]) / 2
    mid0 = (at["upperleg01.L"] + at["upperleg01.R"]) / 2
    base = np.zeros(3) if origin is None else np.array([origin[0], origin[1], 0]) - np.array([hips_mid[0, 0], hips_mid[0, 1], 0])

    keys = {n: [] for n in list(MAP) + [f"{x}.{s}" for s in "LR" for x in ("upperleg01", "upperleg02", "lowerleg01", "lowerleg02", "foot", "toes")]}
    # How far must the pelvis sink so both ankles stay in reach without locking a knee?
    # Taken as a smooth curve over time: a per-frame clamp makes the hips snap.
    if head:
        usual = {j: middle(rot[:, J(j)]) for j in ("Head", "Spine", "Spine1")}
    root_loc, prev, slack = [], {}, []
    centre, dips = [], np.zeros((F, 1))
    turns = [Matrix(rot[f, J("Hips")].tolist()).to_quaternion() for f in range(F)]
    if upright:
        turns = [straighten(x, upright) for x in turns]
    turns = [about_z(HIP_SHARE * y) @ x for y, x in zip(yaws, turns)]
    for f in range(F):
        target = vec(hips_mid[f] + base) + Vector((0, 0, drop - 0.05 * jump[f]))
        centre.append(target)
        low = target.z
        for s in "LR":
            h = target + turns[f] @ (at[f"upperleg01.{s}"] - mid0)
            a = vec(feet[s]["ankle"][f] + base)
            flat_d = math.hypot(a.x - h.x, a.y - h.y)
            reach = leg * 0.994
            if (a - h).length > reach:
                low = min(low, target.z - (h.z - a.z - math.sqrt(max(0, reach ** 2 - flat_d ** 2))))
        dips[f] = target.z - low
    wide = np.array([[dips[max(0, f - 5):f + 6].max()] for f in range(F)])
    dips = soften(wide, 11)[:, 0]
    dips = 0.5 * dips + 0.5 * np.maximum(dips, dips.mean())
    for f in range(F):
        want = {n: Matrix(rot[f, J(j)].tolist()).to_quaternion() for n, j in MAP.items()}
        if upright:
            want = {n: straighten(x, upright) if n == "root" or n.startswith(("spine", "neck")) else x for n, x in want.items()}
        want = {n: x @ fix[n] @ rq[n] for n, x in want.items()}
        if yaws[f]:
            for n in want:
                want[n] = about_z(yaws[f] * SQUARE.get(n.split(".")[0], 1.0)) @ want[n]
        delta = want["root"] @ rq["root"].inverted()
        if head:
            # Keep the recorded head and chest movement, slightly bigger, but drop the
            # recorded person's constant lean; `head` adds where he turns, as (left, down, right tilt).
            own = lambda j: grow(Matrix(rot[f, J(j)].tolist()).to_quaternion() @ usual[j].inverted(), loose - 1)
            for j, names in (("Spine", ("spine03",)), ("Spine1", ("spine02", "spine01", "clavicle.L", "clavicle.R", "shoulder01.L", "shoulder01.R"))):
                for n in names:
                    want[n] = own(j) @ want[n]
            left, dip, lean = (math.radians(x) for x in head(f + start))
            aim = Quaternion((0, 0, 1), left) @ Quaternion((1, 0, 0), dip) @ Quaternion((0, -1, 0), lean)
            face = aim @ grow(Matrix(rot[f, J("Head")].tolist()).to_quaternion() @ usual["Head"].inverted(), loose)
            chest = want["spine01"] @ rq["spine01"].inverted()
            for n, part in (("neck01", 0.25), ("neck02", 0.5), ("neck03", 0.75), ("head", 1.0)):
                want[n] = chest.slerp(face, part) @ rq[n]
        if calm:  # lift a hanging head: ease neck and head back towards the chest's line
            chest = want["spine01"] @ rq["spine01"].inverted()
            for n in ("neck01", "neck02", "neck03", "head"):
                want[n] = (want[n] @ rq[n].inverted()).slerp(chest.slerp(delta, 0.5), calm) @ rq[n]
        if tilt:  # his habit: head leans to one side; the neck shares it
            fwd = delta @ Vector((0, -1, 0))
            for n, part in (("neck02", 0.25), ("neck03", 0.5), ("head", 1.0)):
                want[n] = Quaternion(fwd, tilt * part) @ want[n]
        if chin:  # do not stare straight at the floor: ease deep nods, keep small ones
            now = want["head"] @ rq["head"].inverted()
            side = now @ Vector((1, 0, 0))
            side = Vector((side.x, side.y, 0)).normalized()
            nose = now @ Vector((0, -1, 0))
            fwd = Vector((0, 0, 1)).cross(side) * -1
            down = math.degrees(math.atan2(-nose.z, nose.dot(fwd)))
            over = max(0.0, down - 15) * chin
            for n, part in (("neck01", 0.3), ("neck02", 0.55), ("neck03", 0.8), ("head", 1.0)):
                want[n] = Quaternion(side, -math.radians(over * part)) @ want[n]
        if shame:  # chin down, upper back rounded, shoulders rolled in; legs keep walking normally
            much = shame(f + start)
            side, up = delta @ Vector((1, 0, 0)), delta @ Vector((0, 0, 1))
            for n, deg in (("spine03", 4), ("spine02", 9), ("spine01", 14), ("neck01", 19), ("neck02", 25), ("neck03", 31), ("head", 38)):
                want[n] = Quaternion(side, math.radians(deg * much)) @ want[n]
            for s, sign in (("L", -1), ("R", 1)):
                roll = Quaternion(side, math.radians(14 * much)) @ Quaternion(up, sign * math.radians(13 * much))
                for n in (f"clavicle.{s}", f"shoulder01.{s}"):
                    want[n] = roll @ want[n]
        if jump[f]:
            across, ahead = delta @ Vector((1, 0, 0)), delta @ Vector((0, 1, 0))
            for n, deg in (("spine02", 4), ("spine01", 8), ("neck01", 11), ("neck02", 13), ("neck03", 15), ("head", 17)):
                want[n] = Quaternion(across, math.radians(deg * jump[f])) @ want[n]
            for s, sign in (("L", -1), ("R", 1)):
                for n in (f"clavicle.{s}", f"shoulder01.{s}"):
                    want[n] = Quaternion(ahead, sign * math.radians(15 * jump[f])) @ want[n]
        for s in "LR":
            hang_palm(want, rq, at, delta, s)
        q, p, basis = {}, {}, {}
        target = centre[f] - Vector((0, 0, dips[f]))
        slack.append(target.z - hips_mid[f, 2] - drop)
        root_p = target - delta @ (mid0 - at["root"])
        for s in pocket or ():
            hand_in_pocket(want, rq, at, par, root_p, s, pocket[s](f + start) if callable(pocket[s]) else pocket[s])
        for s, S in (("L", "Left"), ("R", "Right")):
            h = target + delta @ (at[f"upperleg01.{s}"] - mid0)
            a = vec(feet[s]["ankle"][f] + base)
            l1 = (at[f"lowerleg01.{s}"] - at[f"upperleg01.{s}"]).length
            l2 = (at[f"foot.{s}"] - at[f"lowerleg01.{s}"]).length
            d = a - h
            L = min(d.length, (l1 + l2) * 0.9985)
            u = d.normalized()
            pole = vec(pos[f, J(S + "Leg")] - (pos[f, J(S + "UpLeg")] + pos[f, J(S + "Foot")]) / 2)
            fwd = delta @ Vector((0, -1, 0))
            pole = pole + fwd * 0.05
            pole = (pole - u * pole.dot(u)).normalized()
            x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
            knee = h + u * x + pole * math.sqrt(max(0, l1 * l1 - x * x))
            for seg, d0, d1 in (("upperleg", at[f"lowerleg01.{s}"] - at[f"upperleg01.{s}"], knee - h), ("lowerleg", at[f"foot.{s}"] - at[f"lowerleg01.{s}"], a - knee)):
                # aim the bone, then twist it so the kneecap faces the pole
                sw = swing(d0, d1)
                ax = d1.normalized()
                front = sw @ Vector((0, -1, 0))
                front = (front - ax * front.dot(ax)).normalized()
                pf = (pole - ax * pole.dot(ax)).normalized()
                ang = math.atan2(front.cross(pf).dot(ax), front.dot(pf))
                tw = Quaternion(ax, ang) @ sw
                want[f"{seg}01.{s}"], want[f"{seg}02.{s}"] = tw @ rq[f"{seg}01.{s}"], tw @ rq[f"{seg}02.{s}"]
            fq = feet[s]["q"][f]
            want[f"foot.{s}"] = fq @ rq[f"foot.{s}"]
            ax = fq @ Vector((math.cos(0), 0, 0))
            bend = float(feet[s]["bend"][f])
            want[f"toes.{s}"] = Quaternion(ax, -bend) @ fq @ rq[f"toes.{s}"]
        for n in order:
            pr = par[n]
            follow = (q[pr] @ rq[pr].inverted() @ rq[n]) if pr else rq[n]
            q[n] = want.get(n, follow)
            if n in keys:
                x = follow.inverted() @ q[n]
                if n in prev and x.dot(prev[n]) < 0:
                    x.negate()
                prev[n] = x
                keys[n].append(x)
        root_loc.append(rest["root"].to_3x3().inverted() @ (root_p - at["root"]))

    for n, qs in keys.items():
        pb = rig.pose.bones[n]
        pb.rotation_mode = "QUATERNION"
        for f, x in enumerate(qs):
            pb.rotation_quaternion = x
            pb.keyframe_insert("rotation_quaternion", frame=start + f)
    for f, x in enumerate(root_loc):
        rig.pose.bones["root"].location = x
        rig.pose.bones["root"].keyframe_insert("location", frame=start + f)
    print("CLIP", clip, "frames", F, "deepest pelvis dip %.3f" % min(slack))
    return F, {s: feet[s]["down"] for s in "LR"}


def relax_hands(rig, curl=(13, 22, 12), thumb=(10, 12, 12), gather=0.85):
    """Loose natural fingers: drawn together, a little more closed towards the little finger."""
    rest = {x.name: x.matrix_local for x in rig.data.bones}
    at = {n: x.to_translation() for n, x in rest.items()}
    way = lambda n: (rig.data.bones[n].tail_local - rig.data.bones[n].head_local).normalized()
    for s in "LR":
        palm, along = palm_rest(at, s)
        mid = way(f"finger3-1.{s}")
        for finger in range(1, 6):
            for seg in range(1, 4):
                n = f"finger{finger}-{seg}.{s}"
                d = way(n)
                amount = thumb[seg - 1] if finger == 1 else curl[seg - 1] * (0.8 + 0.14 * (finger - 2))
                turn = Quaternion(d.cross(palm).normalized(), math.radians(amount))
                if seg == 1:
                    a, b = d - palm * d.dot(palm), mid - palm * mid.dot(palm)
                    close = swing(a, b)
                    turn = turn @ Quaternion().slerp(close, gather if finger > 1 else 0.55)
                q = rest[n].to_quaternion()
                pb = rig.pose.bones[n]
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = q.inverted() @ turn @ q


def pocket_hands(rig, pocket_object):
    """Curl the hands and bulge the hoodie pocket around them. Returns where each hand goes, for retarget(pocket=...)."""
    pocket = {}
    # hands sit between the hoodie and a pocket that bulges around them
    relax_hands(rig, curl=(48, 60, 38), thumb=(24, 30, 26))
    for pb in rig.pose.bones:  # out of sight in the pocket: shorter fingers cannot poke through it
        if pb.name.startswith("finger") and "-1." in pb.name:
            pb.scale = (0.4, 0.4, 0.4)
    P_ob = pocket_object
    GX, GZ = 13, 8
    nor = [v.normal.copy() for v in P_ob.data.vertices]
    if sum(x.y for x in nor) > 0:
        nor = [-x for x in nor]
    base = [v.co.copy() for v in P_ob.data.vertices]
    for s, side in (("L", 1), ("R", -1)):
        col = GX - 1 if s == "L" else 0
        edge, inner = base[3 * GX + col], base[3 * GX + col - side * 4]
        away = nor[3 * GX + col - side * 2]
        into = (inner - edge).normalized()
        pocket[s] = (edge + away * 0.012 - into * 0.026 + Vector((0, 0, 0.010)), into, -away)
    for i, v in enumerate(P_ob.data.vertices):
        a, u = (i // GX) / (GZ - 1), abs(2 * (i % GX) / (GX - 1) - 1)
        v.co = base[i] + nor[i] * 0.047 * math.sin(math.pi * a) ** 0.55 * (0.62 + 0.38 * min(1, u / 0.5))
    return pocket, base


def act(rig, objects, beats):
    """Face acting. Each beat: (frame, dict of face shapes and look=(right, up) in degrees)."""
    eyes = {s: rig.pose.bones["eye." + s] for s in "LR"}
    for f, b in beats:
        for ob in objects:
            for name, v in b.items():
                k = ob.data.shape_keys.key_blocks.get(name)
                if k:
                    k.value = v
                    k.keyframe_insert("value", frame=f)
        if "look" in b:
            x, y = b["look"]
            turn = Quaternion((0, 0, 1), math.radians(-x)) @ Quaternion((1, 0, 0), math.radians(-y))
            for pb in eyes.values():
                q = pb.bone.matrix_local.to_quaternion()
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = q.inverted() @ turn @ q
                pb.keyframe_insert("rotation_quaternion", frame=f)


def blinks(skin, frames, rest=0.17):
    k = skin.data.shape_keys.key_blocks["blink"]
    for f in frames:
        for o, v in ((-3, rest), (0, 1), (1, 1), (5, rest)):
            k.value = v
            k.keyframe_insert("value", frame=f + o)
