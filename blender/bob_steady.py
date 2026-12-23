"""Take the frame-to-frame vibration out of baked cloth and keep the slow swing.

blender -b <baked>.blend --python bob_steady.py -- <out>.blend [window frames]

The cloth's offset from the skeleton-driven shape is averaged over time, written to
cache/<name>_<object>.pc2, and played back by a Mesh Cache modifier in place of the simulation.
"""
import os
import struct
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
a = sys.argv[sys.argv.index("--") + 1:]
out, W = os.path.abspath(a[0]), int(a[1]) if len(a) > 1 else 9
scene = bpy.context.scene
obs = [o for o in bpy.data.objects if any(m.type == "CLOTH" for m in o.modifiers)]
shown = [(m, m.show_viewport) for o in bpy.data.objects for m in o.modifiers]
for m, _ in shown:
    m.show_viewport = m.type in ("ARMATURE", "CLOTH", "COLLISION")


def grab(o):
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    return v.reshape(-1, 3)


def record():
    rec = {o.name: [] for o in obs}
    for f in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(f)
        for o in obs:
            rec[o.name].append(grab(o))
    return {n: np.array(v) for n, v in rec.items()}


shake = lambda d: np.linalg.norm(np.diff(d, 2, axis=0), axis=2).mean() * 1000
swing = lambda d: np.linalg.norm(d - d.mean(0), axis=2).mean() * 1000
cloth = record()
for o in obs:
    for m in o.modifiers:
        if m.type == "CLOTH":
            m.show_viewport = False
body = record()
k = np.hanning(W + 2)[1:-1]
k /= k.sum()
os.makedirs(os.path.join(HERE, "cache"), exist_ok=True)
for o in obs:
    d = cloth[o.name] - body[o.name]
    pad = np.concatenate([np.repeat(d[:1], W // 2, 0), d, np.repeat(d[-1:], W // 2, 0)])
    calm = sum(w * pad[i:i + len(d)] for i, w in enumerate(k))
    print("STEADY %s shake %.2f -> %.2f mm, swing %.1f -> %.1f mm" % (o.name, shake(d), shake(calm), swing(d), swing(calm)))
    path = os.path.join(HERE, "cache", os.path.splitext(os.path.basename(out))[0] + "_" + o.name + ".pc2")
    with open(path, "wb") as fh:
        fh.write(struct.pack("<12siiffi", b"POINTCACHE2\0", 1, d.shape[1], float(scene.frame_start), 1.0, len(d)))
        fh.write((body[o.name] + calm).astype("<f4").tobytes())
    at = next(i for i, m in enumerate(o.modifiers) if m.type == "CLOTH")
    o.modifiers.remove(o.modifiers[at])
    mc = o.modifiers.new("Steady cloth", "MESH_CACHE")
    mc.cache_format, mc.filepath, mc.frame_start = "PC2", path, scene.frame_start
    o.modifiers.move(len(o.modifiers) - 1, at)
    mc.show_viewport = True
    worst = 0
    for f in (scene.frame_start, (scene.frame_start + scene.frame_end) // 2, scene.frame_end):
        scene.frame_set(f)
        for m in o.modifiers:
            m.show_viewport = m.type in ("ARMATURE", "MESH_CACHE")
        bpy.context.view_layer.update()
        worst = max(worst, np.abs(grab(o) - (body[o.name] + calm)[f - scene.frame_start]).max() * 1000)
    print("PLAYBACK error %.3f mm" % worst)
for m, v in shown:
    try:
        m.show_viewport = v
    except ReferenceError:
        pass
for o in obs:
    for m in o.modifiers:
        m.show_viewport = True
scene.frame_set(scene.frame_start)
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
print("DONE")
