"""Bob walks / sits on an empty floor, to judge the character and motion alone.

  blender -b blender/bob_rig.blend --python blender/bob_move.py -- walk|squeeze|sit marvin|fedora <out dir> [frames|all] [part/parts]

Saves blender/bob_<walk|sit>.blend; renders PNG frames into the out dir.
"""

import math
import os
import sys
import time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bob_lib import material, smooth  # noqa: E402
from bob_motion import act, blinks, ease, pocket_hands, relax_hands, retarget  # noqa: E402
from bob_stage import aim, stage  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
what, hat, out, which = a[0], a[1].capitalize(), a[2], a[3] if len(a) > 3 else "all"
part, parts = map(int, a[4].split("/")) if len(a) > 4 else (0, 1)
squeeze = what == "squeeze"  # the ashamed walk through a tight crowd: sidestep, shoulders through a gap, flinch
if squeeze:
    what = "walk"
    os.environ.setdefault("BOB_TAG", "_squeeze")
LENGTH = 195 if squeeze else 150
scene = bpy.context.scene
rig = bpy.data.objects["Bob_rig"]
skin = bpy.data.objects["Bob_skin"]
faces = [skin, bpy.data.objects["Bob_brow_L"], bpy.data.objects["Bob_brow_R"]]
for h in ("Marvin", "Fedora"):
    c = bpy.data.collections[h]
    c.hide_render = c.hide_viewport = h != hat


def show(kinds, on):
    """Switch modifiers in the viewport, so setup and baking skip work they do not need."""
    for o in bpy.data.objects:
        for md in o.modifiers:
            if md.type in kinds:
                md.show_viewport = on


HEAVY = ("CLOTH", "COLLISION", "SUBSURF", "SOLIDIFY", "SURFACE_DEFORM")
show(HEAVY, False)
cam, lights = stage(scene, 540, 960, 16)
relax_hands(rig)
LEAD = 20 if what == "walk" else 14  # frames before the start, so the cloth is already moving naturally
if what == "walk":
    clip, first, last, turn, loop = {"street": ("02_01", 2, 342, None, 150), "brisk": ("35_01", 2, 356, None, 150), "stride": ("07_01", 2, 314, None, 150), "sad": ("105_13", 1822, 2422, 0, 0), "casual": ("105_22", 1202, 1682, 0, 0), "cool": ("105_23", 442, 1042, math.pi, 0)}[os.environ.get("BOB_WALK", "stride")]
    ashamed = squeeze or os.environ.get("BOB_MOOD") == "ashamed"
    if ashamed:
        def shame(f):  # peeks up to see who is watching (frames 70-92), then drops lower than before
            step = lambda a, b: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (f - a) / (b - a))))
            return 1 - 0.55 * step(68, 78) + 0.65 * step(90, 104)
        # head: (turn left, down, tilt right) in degrees; it follows the eyes a few frames later
        head = ease([(1, (4, 0, 1)), (34, (-4, 2, -1)), (70, (-3, 0, 0)), (82, (-17, 0, 0)), (91, (-16, 0, 0)), (106, (11, 0, 2)), (150, (6, 2, 0))])
        extra = {}
        if squeeze:
            curve = lambda keys: (lambda c: lambda f: c(f)[0])(ease([(f, (v,)) for f, v in keys]))
            extra = dict(side=curve([(22, 0), (54, 0.36), (150, 0.36), (186, 0.12)]),
                         square=curve([(70, 0), (86, 46), (106, 46), (124, 0)]),
                         flinch=curve([(149, 0), (153, 1), (160, 0.85), (182, 0)]))
            shame = curve([(1, 1), (18, 0.6), (40, 0.75), (66, 0.5), (110, 0.7), (130, 1), (150, 0.8), (195, 1.05)])
            head = ease([(1, (3, 0, 0)), (14, (-4, 0, 0)), (24, (12, 0, 0)), (50, (4, 2, 0)), (70, (-8, 0, 0)), (90, (-14, 2, 0)), (112, (-3, 1, 0)), (148, (2, 2, 0)), (155, (24, 0, 3)), (168, (22, 0, 2)), (190, (2, 3, 0))])
        P_ob = bpy.data.objects["Bob_pocket"]
        pocket, base = pocket_hands(rig, P_ob)
        thick = P_ob.modifiers.new("Thickness", "SOLIDIFY")
        thick.thickness = 0.003
        hood = bpy.data.objects["Bob_hoodie"]
        pin = hood.vertex_groups["pin"]
        lo, hi = min(p.z for p in base), max(p.z for p in base)
        for v in hood.data.vertices:  # steady cloth behind the hands
            if v.co.y < 0 and abs(v.co.x) < 0.15 and lo - 0.02 < v.co.z < hi + 0.03:
                pin.add([v.index], 0.7, "REPLACE")
        # ashamed: heavy, quiet clothes that hang on him instead of flapping
        for ob, least in ((hood, 0.38), (bpy.data.objects["Bob_trousers"], 0.80)):
            grip = ob.vertex_groups["pin"]
            for v in ob.data.vertices:
                grip.add([v.index], max(least, grip.weight(v.index)), "REPLACE")
            cs = next(m for m in ob.modifiers if m.type == "CLOTH").settings
            cs.air_damping, cs.mass, cs.bending_stiffness, cs.bending_damping = 6.0, 0.6, 1.5, 3.0
            cs.tension_damping = cs.compression_damping = cs.shear_damping = 25
            if ob is hood:
                cs.shrink_max = -0.025
        rig.data.pose_position = "REST"
        show(("SUBSURF", "SOLIDIFY", "SURFACE_DEFORM"), True)
        P_ob.modifiers["Thickness"].show_viewport = False
        bpy.context.view_layer.update()
        with bpy.context.temp_override(object=P_ob, active_object=P_ob, selected_objects=[P_ob]):
            bpy.ops.object.surfacedeform_bind(modifier="On hoodie")
            bpy.ops.object.surfacedeform_bind(modifier="On hoodie")
        print("POCKET bound", P_ob.modifiers["On hoodie"].is_bound)
        rig.data.pose_position = "POSE"
        show(HEAVY, False)
        n, down = retarget(rig, "35_01", 106, 356, 1 - LEAD, turn=None, origin=(0, 0), widen=0.02, loop=LENGTH + LEAD, arms=0.6, pace=0.92, shame=shame, head=head, loose=1.3, pocket=pocket, **extra)
        if squeeze:
            blinks(skin, (20, 64, 112, 152, 176))
            act(rig, faces, [(1, dict(worry=0.6, smile=0, look=(0, -14))), (12, dict(look=(0, -14), worry=0.6)), (17, dict(look=(-9, 2), worry=0.8)), (48, dict(look=(-4, -6), worry=0.7)), (66, dict(look=(8, -3), worry=0.8)),
                             (108, dict(look=(6, -8), worry=0.7)), (149, dict(look=(0, -14), worry=0.7)), (153, dict(look=(-14, 4), worry=1.0)), (172, dict(look=(-12, 2), worry=1.0)), (190, dict(look=(0, -14), worry=0.8))])
        else:
            blinks(skin, (30, 66, 95, 128))
            act(rig, faces, [(1, dict(worry=0.6, smile=0, look=(0, -14))), (67, dict(look=(0, -14), worry=0.6)), (73, dict(look=(9, 4), worry=0.95)),
                             (89, dict(look=(9, 4), worry=0.95)), (95, dict(look=(-5, -16), worry=0.75)), (150, dict(look=(-5, -16), worry=0.7))])
    else:
        head = ease([(1, (2, 3, 0)), (28, (0, 2, 0)), (41, (-15, 1, -1)), (72, (-12, 3, 0)), (88, (10, 4, 0)), (104, (9, 2, 4)), (122, (7, 3, 1)), (137, (0, 1, 0)), (150, (0, 2, 0))])
        n, down = retarget(rig, clip, first, last, 1 - LEAD, turn=turn, origin=(0, 0), widen=0.02, loop=loop and loop + LEAD, arms=0.8, head=head, loose=1.35)
        blinks(skin, (27, 74, 121))
        act(rig, faces, [(1, dict(worry=0.12, smile=0.15, look=(0, 0))), (24, dict(look=(0, 0))), (29, dict(worry=0.12, look=(10, 1))),
                     (68, dict(look=(10, 1))), (75, dict(look=(-6, -2))), (118, dict(look=(-6, -2), smile=0.15)), (124, dict(look=(0, 0), worry=0.12, smile=0.3))])
else:
    n, down = retarget(rig, "14_31", 4, 1010, 1 - LEAD, origin=(0, 0), upright=0.55, chin=0.65)
    blinks(skin, (24, 88, 146, 205))
    act(rig, faces, [(1, dict(worry=0.3, smile=0.0, look=(0, -12))), (62, dict(look=(0, -12), worry=0.3)), (86, dict(look=(0, -6), worry=0.7)), (91, dict(look=(11, 0))),
                     (143, dict(look=(11, 0), worry=0.7)), (149, dict(look=(-8, -5), smile=0.0)), (185, dict(look=(-8, -5), worry=0.35, smile=0.25)), (200, dict(look=(0, -8)))])
n, down = n - LEAD, {s: d[LEAD:] for s, d in down.items()}
if os.environ.get("BOB_FRAMES"):  # short test
    n = min(n, int(os.environ["BOB_FRAMES"]))
scene.frame_start, scene.frame_end = 1, n

root = rig.pose.bones["root"]
track, toes = [], {"L": [], "R": []}
for f in range(1, n + 1):
    scene.frame_set(f)
    track.append(rig.matrix_world @ rig.pose.bones["pelvis.L"].head)
    for s in "LR":
        toes[s].append((rig.matrix_world @ rig.pose.bones["toes." + s].head).copy())
slides = []
for s in "LR":
    for f in range(1, n):
        if down[s][f] and down[s][f - 1]:
            slides.append((toes[s][f] - toes[s][f - 1]).length * 1000)
print("CHECK planted-foot slip per frame, worst: %.1f mm, middle value %.1f, share over 2 mm %.0f%%" % (max(slides), sorted(slides)[len(slides) // 2], 100 * sum(x > 2 for x in slides) / len(slides)), "| lowest toe joint %.3f" % min(p.z for s in "LR" for p in toes[s]))

if what == "sit":  # a plain block where he sits
    lowest = min(track, key=lambda p: p.z)
    top = lowest.z - 0.088
    bpy.ops.mesh.primitive_cube_add(size=1, location=(lowest.x, lowest.y + 0.10, top / 2))
    seat = bpy.context.object
    seat.name, seat.scale = "Seat", (0.55, 0.46, top)
    seat.data.materials.append(material("Seat", (0.20, 0.09, 0.05), 0.7))
    bev = seat.modifiers.new("Bevel", "BEVEL")
    bev.width, bev.segments = 0.02, 3
    print("SEAT height %.2f" % top)

if squeeze:  # grey stand-ins for the crowd, so the gaps can be judged
    grey = material("Stand-in", (0.42, 0.43, 0.45), 0.9)
    def person(f, off):
        p = track[f - 1]
        bpy.ops.mesh.primitive_cylinder_add(radius=0.21, depth=1.66, location=(off, p.y, 0.83))
        bpy.context.object.data.materials.append(grey)
    person(48, track[47].x - 0.50)  # someone standing in his line: he steps to his left
    person(96, track[95].x - 0.45)  # a gap narrower than his shoulders
    person(96, track[95].x + 0.45)

W = 15
for f in range(1, n + 1):
    near_f = track[max(0, f - 1 - W):f + W]
    c = sum(near_f, Vector()) / len(near_f)
    t = (f - 1) / (n - 1)
    if what == "walk":
        aim(cam, lights, Vector((c.x, c.y, 0.92)), math.radians(55 - 38 * t), 3.6, 50, 0.1)
    else:
        mid = sum(track, Vector()) / n
        aim(cam, lights, Vector((mid.x * 0.5 + c.x * 0.5, mid.y, 0.84)), math.radians(-48 + 22 * t), 3.9 - 0.3 * t, 50, 0.25)
    for o in (cam, lights):
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_euler", frame=f)

os.makedirs(out, exist_ok=True)
for o in bpy.data.objects:
    for md in o.modifiers:
        if md.type == "CLOTH":
            md.point_cache.frame_start, md.point_cache.frame_end = 1 - LEAD, n
t0 = time.time()
show(("CLOTH", "COLLISION"), True)
scene.frame_set(1 - LEAD)
if which != "quick":
    bpy.ops.ptcache.bake_all(bake=True)
print("BAKE %.0f s" % (time.time() - t0), flush=True)
hoodie = bpy.data.objects["Bob_hoodie"]
worst = 0
for f in range(1, n + 1, 7):  # did the cloth stay on him?
    scene.frame_set(f)
    ev = hoodie.evaluated_get(bpy.context.evaluated_depsgraph_get())
    worst = max(worst, max((ev.matrix_world @ v.co - track[f - 1]).length for v in list(ev.data.vertices)[::9]))
show(HEAVY, True)
print("CLOTH farthest point from the hips %.2f m" % worst)
if part == 0 and which == "all" or which in ("save", "quick"):
    for screen in bpy.data.screens:  # open looking through the camera, in colour
        for area in screen.areas:
            for sp in area.spaces:
                if sp.type == "VIEW_3D":
                    sp.shading.type = "MATERIAL"
                    sp.region_3d.view_perspective = "CAMERA"
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, f"bob_{what}{os.environ.get('BOB_TAG', '')}.blend"), copy=True)
if which not in ("save", "quick"):
    todo = range(1, n + 1) if which == "all" else [int(x) for x in which.split(",")]
    for f in todo:
        if f % parts != part:
            continue
        scene.frame_set(f)
        scene.render.filepath = os.path.join(out, f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)
print("DONE", what, n)
