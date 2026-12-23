"""Build the Episode 1 animatic scene in Blender.

Run:  blender --python blender/import_animatic.py
(or open Blender, Scripting tab, open this file, Run Script)

Reads (from this folder):
  bob.glb             Bob's sculpt as rigid parts; node origins are joint pivots
  bob-joints.json     rest-pose joint table (for building the armature)
  ep1-animatic.json   per-frame cameras for every shot + Bob's per-frame props for Acts 2-6
  ../out/ep1-v1.mp4   the animatic render (optional, loaded into an "Animatic Ref" scene)

Makes:
  - scene "Ep1" at 1080x1920, 30 fps, frames 1..N
  - one camera per shot, keyed every frame, bound to a timeline marker at the shot start
  - "Bob_root" empty carrying Bob, keyed to his animatic position + facing in the room acts,
    with his pose values (sit, lean, reach, phone, hands, twist, lips, lighter, ...) as
    keyed custom properties: reference curves for the real animation, not the animation itself
  - Act 1 shots get cameras only: block Bob from the reference video there
"""

import json
import math
import os

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "ep1-animatic.json")))
FPS = DATA["fps"]


def v3(a):
    """three.js Y-up -> Blender Z-up."""
    return Vector((a[0], -a[2], a[1]))


def look_quat(pos, target, roll):
    """three.js lookAt: the roll tilts the up vector first (as CameraRig.tsx does), it is not added afterwards."""
    z = (pos - target).normalized()
    x = v3((math.sin(roll), math.cos(roll), 0)).cross(z).normalized()
    return Matrix((x, z.cross(x), z)).transposed().to_quaternion()


# ---------- scene ----------
scene = bpy.context.scene
scene.name = "Ep1"
scene.render.resolution_x = DATA["width"]
scene.render.resolution_y = DATA["height"]
scene.render.fps = FPS
scene.frame_start = 1
scene.frame_end = DATA["totalFrames"]
for o in list(bpy.data.objects):  # start clean (default cube, camera, light)
    bpy.data.objects.remove(o, do_unlink=True)
scene.timeline_markers.clear()

col_cams = bpy.data.collections.new("Cameras")
scene.collection.children.link(col_cams)

# ---------- cameras ----------
SENSOR_H = 24.0
for shot in DATA["shots"]:
    cam_data = shot.get("camera")
    if not cam_data:
        continue
    name = f"{shot['n']:02d} {shot['name']}"
    cd = bpy.data.cameras.new(name)
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = SENSOR_H
    cam = bpy.data.objects.new(name, cd)
    col_cams.objects.link(cam)
    cam.rotation_mode = "QUATERNION"
    cam["action"] = shot["action"]
    cam["move"] = shot["cam"]
    prev = None
    for i, row in enumerate(cam_data["frames"]):
        f = shot["start"] + i + 1
        p = v3(row[0:3])
        q = look_quat(p, v3(row[3:6]), row[7])
        if prev is not None and q.dot(prev) < 0:
            q.negate()  # keep the quaternion on one hemisphere so keys interpolate the short way
        prev = q
        cam.location = p
        cam.rotation_quaternion = q
        cd.lens = (SENSOR_H / 2) / math.tan(math.radians(row[6]) / 2)
        cd.clip_start = row[8]
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cd.keyframe_insert("lens", frame=f)
        cd.keyframe_insert("clip_start", frame=f)
    # hide outside its own shot so the viewport stays readable
    for f, hidden in ((1, True), (shot["start"] + 1, False), (shot["start"] + shot["frames"] + 1, True)):
        cam.hide_viewport = hidden
        cam.keyframe_insert("hide_viewport", frame=max(1, f))
    m = scene.timeline_markers.new(name, frame=shot["start"] + 1)
    m.camera = cam
    print("camera", name)

# ---------- Bob ----------
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "bob.glb"))
bob = bpy.data.objects.get("Bob")
for hat in ("fedora", "beanie"):
    o = bpy.data.objects.get(hat)
    if o:
        o.hide_viewport = o.hide_render = True

root = bpy.data.objects.new("Bob_root", None)
root.empty_display_type = "ARROWS"
scene.collection.objects.link(root)
if bob:
    bob.parent = root

POSE_KEYS = set()
for shot in DATA["shots"]:
    for b in shot.get("bob") or []:
        if b:
            POSE_KEYS.update(k for k, v in b.items() if isinstance(v, (int, float, bool)))
for k in sorted(POSE_KEYS):
    root[k] = 0.0

for shot in DATA["shots"]:
    frames = shot.get("bob")
    if not frames:
        continue
    for i, b in enumerate(frames):
        f = shot["start"] + i + 1
        if not b:
            continue
        pos = b.get("position", [0, 0, 0])
        rot = b.get("rotation", [0, 0, 0])
        root.location = v3(pos)
        root.rotation_euler = (0, 0, rot[1])  # three yaw about +Y == Blender yaw about +Z
        root.keyframe_insert("location", frame=f)
        root.keyframe_insert("rotation_euler", frame=f)
        for k in POSE_KEYS:
            v = b.get(k, 0)
            root[k] = float(v)
            root.keyframe_insert(f'["{k}"]', frame=f)
    print("bob path", shot["name"])

# ---------- reference video ----------
ref = os.path.normpath(os.path.join(HERE, "..", "out", "ep1-v1.mp4"))
if os.path.exists(ref):
    rs = bpy.data.scenes.new("Animatic Ref")
    rs.render.resolution_x, rs.render.resolution_y, rs.render.fps = DATA["width"], DATA["height"], FPS
    rs.sequence_editor_create()
    # Blender 5 only has .strips; an empty collection is falsy, so test the attribute, not its value
    ed = rs.sequence_editor
    strips = ed.strips if hasattr(ed, "strips") else ed.sequences
    strips.new_movie("animatic", ref, channel=1, frame_start=1)
    rs.frame_end = DATA["totalFrames"]

bpy.context.window.scene = scene
scene.frame_set(1)
print("Ep1 animatic built:", len(DATA["shots"]), "shots,", DATA["totalFrames"], "frames")
