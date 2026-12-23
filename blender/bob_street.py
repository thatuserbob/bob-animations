"""Bob's whole street performance as one take: ashamed walk, sidestep for a boda, stop, phone, flinch, off again.

  blender -b bob_rig.blend --python bob_street.py      -> bob_street.blend (preview: no cloth simulation)
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bob_lib import material  # noqa: E402
from bob_motion import act, blinks, ease, palm_rest, pocket_hands, relax_hands, retarget  # noqa: E402
from bob_phone import H, T, W, grip  # noqa: E402
from ep1_shots import GO, HORN, SPAN, STOP, STREET_END as END, TAPS  # noqa: E402

START_Y = 9.5
CLOTH = bool(os.environ.get("CLOTH"))  # keep the cloth for bob_street_cloth.py; same performance, saved as bob_street_sim.blend
scene = bpy.context.scene
scene.render.fps = 30
rig = bpy.data.objects["Bob_rig"]
faces = [bpy.data.objects[n] for n in ("Bob_skin", "Bob_brow_L", "Bob_brow_R")]
bpy.data.collections["Fedora"].hide_render = bpy.data.collections["Fedora"].hide_viewport = True
bpy.data.collections["Marvin"].hide_render = bpy.data.collections["Marvin"].hide_viewport = False
curve = lambda keys: (lambda c: lambda f: c(f)[0])(ease([(f, (v,)) for f, v in keys]))
for o in bpy.data.objects:
    for m in list(o.modifiers):
        if m.type in ("CLOTH", "COLLISION"):
            if CLOTH:
                m.show_viewport = False
            else:
                o.modifiers.remove(m)

relax_hands(rig, curl=(48, 60, 38), thumb=(24, 30, 26))
P = bpy.data.objects["Bob_pocket"]
in_pocket, pocket_base = pocket_hands(rig, P)
rig.data.pose_position = "REST"
bpy.context.view_layer.update()
with bpy.context.temp_override(object=P, active_object=P, selected_objects=[P]):
    for _ in range(1 if not P.modifiers["On hoodie"].is_bound else 2):
        bpy.ops.object.surfacedeform_bind(modifier="On hoodie")
print("POCKET bound", P.modifiers["On hoodie"].is_bound)
rig.data.pose_position = "POSE"

# right hand: out of the pocket, phone up, back in after the flinch
quit0, jolt0 = SPAN["5 Quit"][0], SPAN["5b Jolt"][0]
lift = curve([(STOP - 8, 0), (STOP + 21, 1), (HORN + 9, 1), (HORN + 28, 0)])
hold = grip(rig, bpy.data.objects["Bob_skin"])
print("GRIP", hold["report"])
# where the phone sits in front of his chest (rest-pose space, he faces -Y), its up axis and where the glass looks
PHONE_AT, PHONE_UP, PHONE_FACES = Vector((-0.045, -0.43, 1.335)), Vector((0.05, -0.62, 0.80)), Vector((0.10, 0.80, 0.60))
kick = curve([(HORN, 0), (HORN + 3, 1), (HORN + 8, -0.35), (HORN + 13, 0)])  # the flinch goes through the phone too
press = curve([(1, 0)] + [k for t in TAPS for k in ((t - 5, 0), (t, 1), (t + 5, 0))])
sink = curve([(TAPS[0] + 6, 0), (TAPS[0] + 34, 1), (HORN, 1.3), (HORN + 4, 0.2)])  # the arm gets heavy after the number


def right(f):
    t, (a, b, c) = lift(f), in_pocket["R"]
    u = t - 0.10 * math.sin(2 * math.pi * t) * (f < HORN)  # the wrist turns the glass up late, so the phone feels heavy
    sway = 0.0025 * math.sin(f * 0.21) + 0.0015 * math.sin(f * 0.47 + 1)
    where = PHONE_AT + Vector((0.02, -0.03, 0.045)) * kick(f) + Vector((sway, 0, sway * 0.6 - 0.014 * sink(f) + 0.0015 * press(f)))
    p, fingers, press_dir = hold["wrist_for"](where, PHONE_UP + Vector((0.12, 0, 0)) * kick(f), PHONE_FACES + Vector((0, -0.10, 0.06)) * sink(f))
    out = Vector((-0.13, -0.13, 0.0)) * math.sin(math.pi * t)  # swing clear of the pocket opening
    return a.lerp(p, t) + out, b.lerp(fingers, u).normalized(), c.lerp(press_dir, u).normalized()


boda = SPAN["2b POV"][0] + 78  # the moment it is level with him
shame = curve([(1, 0.95), (130, 0.9), (150, 0.45), (180, 0.5), (205, 1.0), (300, 0.8), (400, 0.6), (440, 0.1), (520, 0.1), (548, 0.9), (STOP, 0.8), (END, 1.0)])
head = ease([(1, (3, 2, 0)), (60, (-5, 1, 0)), (130, (2, 2, 0)), (150, (-16, 0, 0)), (180, (12, 0, 0)), (205, (0, 3, 0)), (255, (-4, 2, 0)), (430, (0, 0, 0)), (460, (-12, -25, 0)), (520, (-12, -25, 0)), (548, (0, 3, 0)),
             (STOP + 10, (-2, 6, 0)), (jolt0 + 2, (-2, 6, 0)), (jolt0 + 8, (-26, -4, 0)), (jolt0 + 24, (-22, 0, 0)), (END, (22, 0, 0))])
count, down = retarget(rig, "35_01", 106, 356, 1, turn=None, origin=(0, START_Y), widen=0.02, loop=END, arms=0.6, pace=0.92, shame=shame, head=head, loose=1.3,
                   pocket={"L": in_pocket["L"], "R": right},
                   tempo=curve([(1, 1.12), (270, 1.12), (300, 1.0), (430, 0.95), (460, 0.9), (548, 1.08), (570, 1.0), (STOP, 0.0), (GO - 6, 0.0), (GO + 14, 1.25), (END, 1.25)]), hold=STOP,
                   side=curve([(60, 0), (95, 0.16), (130, 0.12), (165, -0.08), (225, 0.2), (boda - 34, 0.14), (boda - 8, 0.46), (boda + 12, 0.46), (boda + 48, 0.2), (STOP - 20, 0.28), (END, 0.28)]),
                   square=curve([(140, 0), (156, 30), (176, 30), (194, 0), (212, -28), (232, -28), (250, 0), (boda - 22, 0), (boda - 6, 40), (boda + 10, 40), (boda + 30, 0), (GO, 0), (END, 42)]),
                   flinch=curve([(jolt0 + 2, 0), (jolt0 + 6, 1), (jolt0 + 14, 0.8), (jolt0 + 34, 0)]))
blinks(faces[0], (40, 110, 178, 240, 560, 622, 660, jolt0 + 4, 785))
act(rig, faces, [(1, dict(worry=0.6, smile=0, look=(0, -14))), (145, dict(look=(0, -14), worry=0.6)), (151, dict(look=(10, 3), worry=0.9)), (172, dict(look=(10, 3))), (178, dict(look=(-9, 2), worry=0.9)), (200, dict(look=(-9, 2))), (206, dict(look=(0, -14), worry=0.7)),
                 (STOP, dict(look=(0, -14), worry=0.7)), (STOP + 22, dict(look=(0, -20), worry=0.9)), (jolt0 + 2, dict(look=(0, -20), worry=0.9)), (jolt0 + 6, dict(look=(14, 4), worry=1.0)), (jolt0 + 26, dict(look=(12, 2), worry=1.0)), (END, dict(look=(-6, -6), worry=0.8))])

for pb in rig.pose.bones:  # full-size fingers again once the right hand is out
    if pb.name.startswith("finger") and pb.name.endswith("-1.R"):
        for f in range(STOP - 6, jolt0 + 30, 2):
            k = min(1, lift(f) * 2.5)
            pb.scale = [0.4 + 0.6 * k] * 3
            pb.keyframe_insert("scale", frame=f)

# fingers: loose in the pocket, closed round the phone while it is out, thumb hovering and tapping the eye button
EYE = (0.0227, 0.0435)
tq, tv, tr = hold["thumb"]((*EYE, 0.0))
hq, _, hr = hold["thumb"]((EYE[0] + 0.002, EYE[1] - 0.012, 0.013), start=tv)
print("THUMB tap", tr, "hover", hr)
tap, hover = hold["pose"](1, tq), hold["pose"](1, hq)
loose = {n: rig.pose.bones[n].rotation_quaternion.copy() for n in [*hold["fingers"], *tap]}
slack = curve([(HORN, 0), (HORN + 3, 1), (HORN + 9, 0)])
for f in [1, *range(STOP - 10, HORN + 34)]:
    k = min(1, lift(f) * 3)
    for n, q0 in loose.items():
        want = hover[n].slerp(tap[n], press(f)) if n in tap else hold["fingers"][n].slerp(q0, 0.12 * slack(f))
        pb = rig.pose.bones[n]
        pb.rotation_quaternion = q0.slerp(want, k)
        pb.keyframe_insert("rotation_quaternion", frame=f)

# phone: rides on the right hand, only seen while it is out
bones = rig.data.bones
bpy.ops.mesh.primitive_cube_add(size=1)
phone = bpy.context.object
phone.name = "Phone"
phone.data.materials.append(material("Phone body", (0.01, 0.01, 0.012), 0.3))
phone.scale = (W, H, T)
bpy.ops.object.transform_apply(scale=True)
soft = phone.modifiers.new("Round", "BEVEL")
soft.width, soft.segments = 0.0032, 4
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.0052))
screen = bpy.context.object
screen.name = "Phone_screen"
screen.scale = (0.066, 0.142, 1)
glow = bpy.data.materials.new("Phone screen")
glow.use_nodes = True
nt = glow.node_tree
nt.nodes.clear()
out, light, mix = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeMixRGB")
for i, name in enumerate(("hidden", "shown")):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(HERE, "textures", f"phone_{name}.png"))
    nt.links.new(t.outputs[0], mix.inputs[1 + i])
nt.links.new(mix.outputs[0], light.inputs[0])
nt.links.new(light.outputs[0], out.inputs[0])
wake = STOP + 12
for f, v in ((1, 0), (TAPS[0], 1), (TAPS[1], 0), (TAPS[2], 1)):
    mix.inputs[0].default_value = v
    mix.inputs[0].keyframe_insert("default_value", frame=f)
for f, v in ((1, 0), (wake, 0), (wake + 4, 0.95), (TAPS[0], 0.95), (TAPS[0] + 4, 1.35), (TAPS[0] + 12, 0.95), (TAPS[2], 0.95), (TAPS[2] + 4, 1.35), (TAPS[2] + 12, 0.95), (HORN + 9, 0.95), (HORN + 12, 0)):
    light.inputs[1].default_value = v
    light.inputs[1].keyframe_insert("default_value", frame=f)
for c in [c for l in nt.animation_data.action.layers for st in l.strips for b in st.channelbags for c in b.fcurves]:
    if "Mix" in c.data_path:
        for kp in c.keyframe_points:
            kp.interpolation = "CONSTANT"
lamp = bpy.data.objects.new("Phone_light", bpy.data.lights.new("Phone_light", "AREA"))  # the glass on his face and fingers
lamp.data.size, lamp.data.color, lamp.data.use_shadow = 0.09, (0.86, 0.95, 1.0), False
lamp.location, lamp.rotation_euler = (0, 0, 0.012), (math.pi, 0, 0)
lamp.parent = phone
bpy.context.scene.collection.objects.link(lamp)
for f, v in ((1, 0), (wake, 0), (wake + 4, 0.13), (HORN + 9, 0.13), (HORN + 12, 0)):
    lamp.data.energy = v
    lamp.data.keyframe_insert("energy", frame=f)
screen.data.materials.append(glow)
screen.parent = phone
bone = rig.pose.bones["wrist.R"]
phone.parent, phone.parent_type, phone.parent_bone = rig, "BONE", "wrist.R"
tail = bones["wrist.R"].matrix_local @ Matrix.Translation((0, bones["wrist.R"].length, 0))
phone.matrix_parent_inverse = Matrix()
slip = curve([(HORN + 1, 0), (HORN + 5, 1), (HORN + 11, 0)])  # it jumps in his grip and he catches it
for f in [1, *range(HORN, HORN + 13)]:
    phone.matrix_basis = tail.inverted() @ hold["phone"] @ Matrix.Translation((0, -0.012 * slip(f), 0.002 * slip(f))) @ Matrix.Rotation(-0.10 * slip(f), 4, "Z")
    phone.keyframe_insert("location", frame=f)
    phone.keyframe_insert("rotation_euler", frame=f)
for o in (phone, screen):
    for f, hidden in ((1, True), (STOP - 3, False), (HORN + 24, True)):
        o.hide_render = o.hide_viewport = hidden
        o.keyframe_insert("hide_render", frame=f)
        o.keyframe_insert("hide_viewport", frame=f)

# where he is, for cameras and for the crowd to keep clear of
scene.frame_start, scene.frame_end = 1, END
hidden = [(m, m.show_viewport) for o in bpy.data.objects for m in o.modifiers]
for m, _ in hidden:
    m.show_viewport = False
track = {"hips": [], "eyes": [], "phone": [], "screen": []}
toes = {"L": [], "R": []}
for f in range(1, END + 1):
    scene.frame_set(f)
    w = rig.matrix_world
    e = [w @ rig.pose.bones["eye." + s].head for s in "LR"]
    track["hips"].append([round(x, 4) for x in w @ rig.pose.bones["pelvis.L"].head])
    track["eyes"].append([round(x, 4) for x in (e[0] + e[1]) / 2])
    track["phone"].append([round(x, 4) for x in phone.matrix_world.translation])
    track["screen"].append([round(x, 4) for a in (1, 2) for x in phone.matrix_world.col[a][:3]])
    for s in "LR":
        toes[s].append((w @ rig.pose.bones["toes." + s].head).copy())
for m, v in hidden:
    m.show_viewport = v
slip = sorted((toes[s][f] - toes[s][f - 1]).length * 1000 for s in "LR" for f in range(1, count) if down[s][f] and down[s][f - 1])
e, p, up, face = (Vector(track["eyes"][639]), Vector(track["phone"][639]), Vector(track["screen"][639][:3]), Vector(track["screen"][639][3:]))
print("PHONE eyes to glass %.3f m, glass turned away from his eyes %.0f deg, offset %s" % ((e - p).length, math.degrees((e - p).angle(face)), [round(v, 3) for v in p - e]), "up", [round(v, 2) for v in up])
print("CHECK slip middle %.1f mm, 90%% under %.1f, worst %.1f" % (slip[len(slip) // 2], slip[int(len(slip) * 0.9)], slip[-1]))
for f in (1, 120, 255, 274, 352, 433, 522, STOP, jolt0, END):
    print("TRACK", f, track["hips"][f - 1], "eyes", track["eyes"][f - 1])
if CLOTH:
    old = json.load(open(os.path.join(HERE, "bob_street_track.json")))
    print("SAME performance, worst difference %.4f m" % max(abs(x - y) for k in track for p, q in zip(track[k], old[k]) for x, y in zip(p, q)))
    scene["pocket_z"] = [min(p.z for p in pocket_base), max(p.z for p in pocket_base)]
else:
    json.dump(track, open(os.path.join(HERE, "bob_street_track.json"), "w"))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "bob_street_sim.blend" if CLOTH else "bob_street.blend"))
print("DONE")
