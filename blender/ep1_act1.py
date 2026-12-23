"""Build the main Act 1 file: Bob, street, traffic, crowd and one camera per shot on a single timeline.

  blender -b bob_street_dressed.blend --python ep1_act1.py [-- nocrowd notraffic]   -> ep1_act1.blend
Render with bob_render.py. Flash slots have no camera of their own; they are filled in the edit.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import set_street  # noqa: E402
from bob_motion import ease, soften  # noqa: E402
from ep1_shots import PHONE_POV, SPAN, STOP, TAPS, STREET_END as END  # noqa: E402

skip = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
scene = bpy.context.scene
scene.name = "Act 1 Street"
T = json.load(open(os.path.join(HERE, "bob_street_track.json")))
hips, eyes = np.array(T["hips"]), np.array(T["eyes"])
at = lambda a, f: Vector(a[min(max(f, 1), END) - 1])

set_street.build(scene, "grey")
if "notraffic" not in skip:
    import nganya
    nganya.traffic(scene, "grey", frames=(1, END), check=False)
    level = SPAN["2b POV"][0] + 78
    y = at(hips, level).y
    speed = 0.16  # metres a frame, about 17 km/h
    nganya.boda_pass(scene, [(level + d, -0.30 if abs(d) < 22 else -0.12, y + speed * d) for d in (-62, -40, -20, 0, 20, 40, 60)], load="crates", name="boda_close", z=0)
if "nocrowd" not in skip:
    import crowd
    people = crowd.crowd(scene, "grey", frames=(1, END), avoid=lambda f: tuple(at(hips, int(f)))[:2], seats=set_street.SELLER_SPOTS, buyers=set_street.BUYER_SPOTS)

# the giants need open sky: no parasol between him and the road there
for x in list(bpy.data.objects):
    if "parasol" in x.name.lower() and any(set_street_col in x.users_collection for set_street_col in bpy.data.collections if set_street_col.name.startswith("Street")):
        y = x.location.y
        if -18.5 < y < -8.5:
            print("REMOVED", x.name, round(y, 1))
            bpy.data.objects.remove(x)

# ---------- dusk ----------
r = scene.render
r.engine = "BLENDER_EEVEE"
r.resolution_x, r.resolution_y, r.fps = 1080, 1920, 30
r.resolution_percentage = 50
scene.eevee.taa_render_samples = 12
scene.eevee.shadow_pool_size = "512"  # the laptop shares memory with its graphics
scene.eevee.shadow_resolution_scale = 0.5  # so every shadow fits in that
world = scene.world or bpy.data.worlds.new("Dusk")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value, bg.inputs[1].default_value = (0.20, 0.27, 0.42, 1), 0.75
sun = bpy.data.objects.new("Dusk_sky", bpy.data.lights.new("Dusk_sky", "SUN"))
sun.data.energy, sun.data.angle, sun.data.color = 0.9, math.radians(60), (0.75, 0.85, 1.0)
sun.rotation_euler = (math.radians(38), math.radians(-30), 0)
scene.collection.objects.link(sun)

# ---------- cameras ----------
cams = bpy.data.collections.new("Cameras")
scene.collection.children.link(cams)
scene.timeline_markers.clear()


def camera(name, lens, near=0.05):
    d = bpy.data.cameras.new(name)
    d.sensor_fit, d.sensor_height, d.lens, d.clip_start, d.clip_end = "VERTICAL", 24, lens, near, 300
    o = bpy.data.objects.new(name, d)
    o.rotation_mode = "QUATERNION"
    cams.objects.link(o)
    return o


def key(o, f, pos, rot, lens=None):
    prev = key.last.get(o.name)
    if prev and prev.dot(rot) < 0:
        rot.negate()
    key.last[o.name] = rot.copy()
    o.location, o.rotation_quaternion = pos, rot
    o.keyframe_insert("location", frame=f)
    o.keyframe_insert("rotation_quaternion", frame=f)
    if lens:
        o.data.lens = lens
        o.data.keyframe_insert("lens", frame=f)


key.last = {}
look = lambda p, t: (t - p).to_track_quat("-Z", "Y")


def spline(keys):
    """Camera path that never settles: Catmull-Rom through (frame, values)."""
    def value(f):
        i = max(0, min(len(keys) - 2, next((j for j in range(len(keys) - 1) if f <= keys[j + 1][0]), len(keys) - 2)))
        pts = [keys[max(0, i - 1)], keys[i], keys[i + 1], keys[min(len(keys) - 1, i + 2)]]
        a, b, c, d = (np.array(p[1], float) for p in pts)
        t = (f - pts[1][0]) / (pts[2][0] - pts[1][0])
        return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
    return value


calm = lambda a, w: soften(np.array(a), w)
hips_s, eyes_s, calm_phone = calm(hips, 21), calm(eyes, 21), calm(np.array(T["phone"]), 5)

# 1 + 2a: one move. High over the jam, down past the bus roofs, then backing away ahead of him
o = camera("1-2a Downtown to squeeze", 24)
a0, a1 = SPAN["1 Downtown"][0], SPAN["Flash 1"][1]
H = lambda f: hips_s[min(max(f, 1), END) - 1]
rel = spline([(a0, (-7.4, -9.5, 8.6, 0, -4.0, 0.8)), (45, (-5.6, -7.6, 6.6, 0, -2.2, 0.9)), (88, (-2.3, -4.7, 3.6, 0, -0.5, 1.1)), (120, (-0.55, -3.0, 1.75, 0, 0, 1.28)),
              (190, (-0.28, -2.45, 1.50, 0, 0, 1.30)), (a1, (0.22, -1.95, 1.52, 0, 0, 1.36))])  # offsets from him: camera x y, height; target x y, height
for f in range(a0, a1 + 1):
    v, h = rel(f), H(f)
    p, t = Vector((h[0] + v[0], h[1] + v[1], v[2])), Vector((h[0] + v[3], h[1] + v[4], v[5]))
    key(o, f, p, look(p, t))
scene.timeline_markers.new("1 Downtown", frame=a0).camera = o
scene.timeline_markers.new("2a Squeeze", frame=SPAN["2a Squeeze"][0]).camera = o

# 2b + 3: through his eyes. Position from the rig, most of the bounce taken out; where he looks is directed
o = camera("2b-3 POV", 19, 0.03)
b0, b1 = SPAN["2b POV"][0], SPAN["Flash 3"][1]
steady = 0.65 * eyes_s + 0.35 * calm(eyes, 5)
aim = spline([(b0, (0, -14)), (b0 + 18, (3, -10)), (b0 + 34, (-32, -36)), (b0 + 50, (-24, -30)), (b0 + 62, (8, -4)), (b0 + 78, (-16, -8)), (b0 + 94, (-34, 0)), (b0 + 114, (-30, 4)), (b0 + 134, (6, -3)),
              (SPAN["3 Giants"][0], (-6, -4)), (SPAN["3 Giants"][0] + 24, (-22, 6)), (SPAN["3 Giants"][0] + 52, (-25, 20)), (SPAN["3 Giants"][1], (-23, 27)), (b1, (-23, 28))])  # left +, up +
for f in range(b0, b1 + 1):
    yaw, pitch = aim(f)
    q = Euler((math.radians(90 + pitch), 0, math.radians(180 + yaw))).to_quaternion()
    key(o, f, Vector(steady[f - 1]) + Vector((0, -0.02, 0)), q)
scene.timeline_markers.new("2b POV", frame=b0).camera = o
scene.timeline_markers.new("3 Giants", frame=SPAN["3 Giants"][0]).camera = o

# 5: ahead of him, he stops, drift round to look over his right shoulder at the phone
o = camera("5 Quit", 26)
q0, q1 = SPAN["5 Quit"][0], SPAN["Flash 4"][1]
P = lambda f: Vector(T["phone"][min(max(f, 1), END) - 1])
s = at(hips, STOP + 30)
ph = P(STOP + 30)
path = spline([(q0, (s.x + 0.35, s.y - 2.9, 1.50)), (STOP, (s.x - 0.35, s.y - 2.0, 1.52)), (STOP + 26, (s.x - 0.95, s.y - 0.75, 1.62)), (STOP + 52, (s.x - 0.62, s.y + 0.22, 1.78)), (q1, (s.x - 0.50, s.y + 0.33, 1.80))])
mix = ease([(q0, (0,)), (STOP - 8, (0,)), (STOP + 36, (1,)), (q1, (1,))])
for f in range(q0, q1 + 1):
    p, k = Vector(path(f)), mix(f)[0]
    body = Vector((H(f)[0], H(f)[1], 1.32))
    key(o, f, p, look(p, body.lerp(ph, k)), 26 + 8 * k)
scene.timeline_markers.new("5 Quit", frame=q0).camera = o

# 5, inside: his own eyes on the phone, sinking closer once the number is there
o = camera("5 Phone POV", 25, 0.03)
v0, v1 = PHONE_POV
near = ease([(v0, (0,)), (TAPS[0], (0.12,)), (TAPS[0] + 30, (0.62,)), (v1, (1,))])
for f in range(v0, v1 + 1):
    glass = Vector([calm_phone[f - 1][i] for i in range(3)])
    e, k = Vector(steady[f - 1]), near(f)[0]
    # aimed so the balance card, not the middle of the phone, sits in the middle of the picture
    up = Vector(T["screen"][f - 1][:3])
    key(o, f, e.lerp(glass, 0.16 * k), look(e, glass + up * (0.004 + 0.030 * k)), 25 + 9 * k)
o.data.dof.use_dof = True
o.data.dof.focus_object = bpy.data.objects["Phone_screen"]
o.data.dof.aperture_fstop = 5.6
scene.timeline_markers.new("5 Phone POV", frame=v0).camera = o

# 5b: back in front, medium, still moving
o = camera("5b Jolt", 28)
j0, j1 = SPAN["5b Jolt"]
path = spline([(j0, (s.x - 0.55, s.y - 2.0, 1.5)), (j1, (s.x - 0.95, s.y - 2.75, 1.55))])
for f in range(j0, j1 + 1):
    p = Vector(path(f))
    key(o, f, p, look(p, Vector((H(f)[0], H(f)[1], 1.34))))
scene.timeline_markers.new("5b Jolt", frame=j0).camera = o
scene.camera = cams.objects[0]

# ---------- people and the cameras ----------
if "nocrowd" not in skip:
    camera_at = {}
    for o, lo, hi in ((cams.objects[0], a0, a1), (cams.objects[1], b0, b1), (cams.objects[2], q0, v0 - 1), (cams.objects[3], v0, q1), (cams.objects[4], j0, j1)):
        curves = {fc.array_index: fc for fc in crowd._curves(o) if fc.data_path == "location"}
        for f in range(lo, hi + 1):
            camera_at[f] = Vector([curves[i].evaluate(f) for i in range(3)])
    flash = {f for n in ("Flash 1", "Flash 2", "Flash 3", "Flash 4") for f in range(SPAN[n][0], SPAN[n][1] + 1)}
    gone_people = 0
    boda = bpy.data.objects.get("boda_close")
    heap = (b0 + 24, b0 + 52)
    for person in list(crowd.people(people)):
        near = block = beside = hit = 0
        for f in range(1, END + 1, 2):
            c = camera_at[f]
            if boda and not person.parent and b0 <= f <= q0:  # nobody gets ridden through
                d = crowd._where(person, f)[0] - crowd._where(boda, f)[0]
                hit += abs(d.x) < 0.42 and abs(d.y) < 1.25
            if heap[0] <= f <= heap[1]:  # he looks down at the clothes: keep that view open
                d = crowd._where(person, f)[0].to_2d() - c.to_2d()
                hit += person.get("pose") is None and d.length < 2.2 and -0.9 < d.x < -0.1 and d.y < 0.3
            if f in flash or c.z > 2.3:
                continue
            w = crowd._where(person, f)[0].to_2d()
            gap = (w - c.to_2d()).length
            if b0 <= f <= b1:  # in his own eyes, passing close is the point; walking glued to him is not
                beside += gap < 0.95
                continue
            near += gap < 0.62
            line = Vector(H(f)[:2]) - c.to_2d()
            t = (w - c.to_2d()).dot(line) / line.length_squared
            block += 0.05 < t < 0.85 and (w - c.to_2d() - line * t).length < 0.34
        if near > 1 or block > 3 or beside > 22 or hit:
            gone_people += 1
            for x in [*person.children_recursive, person]:
                bpy.data.objects.remove(x)
    print("CLEARED for the cameras", gone_people, "left", len(crowd.people(people)))

    # more people in his own view, only where there is room for them
    import random
    rnd = random.Random(12)
    fs = list(range(b0, q0 + 1, 3))
    others = np.array([[crowd._where(p, f)[0][:2] for f in fs] for p in crowd.people(people) if not p.parent])
    bike = np.array([crowd._where(boda, f)[0][:2] for f in fs]) if boda else None
    eye_at = np.array([camera_at[min(f, b1)][:2] for f in fs])
    added, used = 0, set()
    for i in range(9000):
        if added == 7:
            break
        kind, clip, way = rnd.choice(crowd.NAMES), rnd.choice(crowd.FAST), rnd.choice((-1, -1, 1))
        if kind in used:  # no twins
            continue
        _, n, step = crowd.walk_action(kind, clip, None)
        tempo, x = rnd.uniform(0.94, 1.08), rnd.uniform(0.40, 0.74) * rnd.choice((-1, 1))
        v = way * step / n * tempo
        y0 = rnd.uniform(-22, -3)
        way_xy = np.array([(x, y0 + v * (f - b0)) for f in fs])
        ahead = eye_at[:, 1] - way_xy[:, 1]
        reach = np.linalg.norm(way_xy - eye_at, axis=1)
        if ((ahead > 0.8) & (ahead < 6)).sum() < 9 or reach.min() < 2.0:  # company in the distance, the approved view stays open
            continue
        if len(others) and np.linalg.norm(others - way_xy, axis=2).min() < 0.50:
            continue
        if bike is not None and ((abs(bike[:, 0] - x) < 0.62) & (abs(bike[:, 1] - way_xy[:, 1]) < 1.5)).any():
            continue
        if any(heap[0] - 3 <= f <= heap[1] + 3 and reach[k] < 2.4 and x < 0.1 for k, f in enumerate(fs)):
            continue
        w = crowd.walker(kind, clip, "grey", (x, y0), (x, y0 + way * 40), (b0, q0 + 2), tempo, rnd.random(), col=people, seed=900 + i)
        for ob in w.children_recursive:
            if ob.type == "MESH":
                for f, hidden in ((1, True), (b0, False), (q0, True)):
                    ob.hide_render = ob.hide_viewport = hidden
                    ob.keyframe_insert("hide_render", frame=f)
                    ob.keyframe_insert("hide_viewport", frame=f)
        others = np.concatenate([others, way_xy[None]]) if len(others) else way_xy[None]
        added += 1
        used.add(kind)
        print("ADDED", kind, "x %.2f" % x, "with him" if way < 0 else "towards him")

    # faces turn to him, one after another, until he looks up
    him = lambda f: tuple(eyes_s[min(max(int(f), 1), END) - 1])
    seen = []
    for person in crowd.people(people):
        for f in range(b0 + 50, SPAN["3 Giants"][1], 6):
            w = crowd._where(person, f)[0]
            if 0.5 < him(f)[1] - w.y < 9 and abs(w.x) < 2.2:
                seen.append((f, person))
                break
    for f, person in seen:
        crowd.turn_heads(person, f, b1 + 8, him, ease=16)
    print("TURNING", len(seen))

    # giants: the passers, grown over the jam while he looks up
    black = bpy.data.materials.new("Giant silhouette")
    black.use_nodes = True
    n = next(x for x in black.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    n.inputs["Base Color"].default_value, n.inputs["Roughness"].default_value = (0.012, 0.014, 0.022, 1), 1
    g0 = SPAN["3 Giants"][0]
    giants = bpy.data.collections.new("Giants")
    scene.collection.children.link(giants)
    for i, (kind, x, y, tall, start) in enumerate(() if "giants" not in skip else (("hoodie_man", -6.3, -25.5, 13.5, 8), ("scarf_woman", -9.6, -30.5, 17.0, 16), ("office_man", -3.9, -33.5, 16.0, 24), ("tee_man", -8.8, -21.0, 10.5, 30))):
        him_xy = eyes_s[g0 + 60 - 1]
        g = crowd.pose(kind, "stand", at=(x, y, -0.15), facing=math.atan2(him_xy[0] - x, -(him_xy[1] - y)), phase=i * 31, col=giants, seed=90 + i)
        for o in g.children_recursive:
            if o.type == "MESH":
                for slot in o.material_slots:
                    slot.link = "OBJECT"
                    slot.material = black
                for f, hidden in ((1, True), (g0 + start, False), (q0, True)):
                    o.hide_render = o.hide_viewport = hidden
                    o.keyframe_insert("hide_render", frame=f)
                    o.keyframe_insert("hide_viewport", frame=f)
        for f in range(g0 + start, b1 + 1, 2):
            t = min(1, (f - g0 - start) / 44)
            g.scale = [0.6 + (tall / 1.79 - 0.6) * (1 - (1 - t) ** 3)] * 3
            g.keyframe_insert("scale", frame=f)

    if "notraffic" not in skip:  # makanga hanging from the door
        for i, (hero, kind) in enumerate((("blue", "tee_man"), ("red", "hoodie_man"), ("orange", "jacket_man"))):
            t = crowd.pose(kind, "tout", facing=math.pi / 2, phase=i * 40, col=people, seed=60 + i)
            t.parent = bpy.data.objects[f"hero_{hero}_door"]

# ---------- his head must not block his own view ----------
skin = bpy.data.objects["Bob_skin"]
g = skin.vertex_groups.new(name="not_head")
head = {v.index for v in skin.vertex_groups if v.name in ("head", "jaw", "neck01", "neck02", "neck03") or v.name.startswith(("eye", "oris", "oculi", "tongue", "levator", "temporalis", "orbicularis", "special", "risorius"))}
for v in skin.data.vertices:
    if sum(w.weight for w in v.groups if w.group in head) < 0.35:
        g.add([v.index], 1, "REPLACE")
mask = skin.modifiers.new("POV no head", "MASK")
mask.vertex_group = "not_head"
skin.modifiers.move(len(skin.modifiers) - 1, 1)
gone = [bpy.data.objects[n] for n in ("Bob_marvin", "Bob_marvin_cuff", "Bob_eye_L", "Bob_eye_R", "Bob_brow_L", "Bob_brow_R", "Bob_hood")]
for f, pov in ((1, False), (b0, True), (q0, False), (v0, True), (j0, False)):
    mask.show_render = mask.show_viewport = pov
    mask.keyframe_insert("show_render", frame=f)
    mask.keyframe_insert("show_viewport", frame=f)
    for x in gone:
        x.hide_render = x.hide_viewport = pov
        x.keyframe_insert("hide_render", frame=f)
        x.keyframe_insert("hide_viewport", frame=f)

# ---------- his thoughts ----------
# drawn on top of the finished frames by ep1_thoughts.py; pass bubbles to see the old ones in the scene
if "bubbles" in skip:
    from bubbles import add_bubbles
    eye = {c.name: c for c in cams.objects}
    add_bubbles(scene, {"squeeze": eye["1-2a Downtown to squeeze"], "pov": eye["2b-3 POV"], "phone": eye["5 Phone POV"], "jolt": eye["5b Jolt"]}, T, pov=True)

if "nolook" not in skip:
    from street_look import apply_look
    apply_look(scene)
scene.frame_start, scene.frame_end = 1, END
scene.frame_set(1)
for screen in bpy.data.screens:
    for area in screen.areas:
        for sp in area.spaces:
            if sp.type == "VIEW_3D":
                sp.shading.type = "MATERIAL"
                sp.region_3d.view_perspective = "CAMERA"
print("SCENE objects", len(scene.objects), "cameras", len(cams.objects))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "ep1_act1.blend"))
print("DONE")
