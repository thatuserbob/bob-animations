"""Hoodie and trousers for the street performance, simulated only where his clothes are on screen.

  CLOTH=1 blender -b bob_rig.blend --python bob_street.py         -> bob_street_sim.blend
  blender -b bob_street_sim.blend --python bob_street_cloth.py -- 1 255      -> cache/street_cloth_1.npz
  blender -b bob_street_sim.blend --python bob_street_cloth.py -- 547 795    -> cache/street_cloth_547.npz
  blender -b bob_street.blend --python bob_street_cloth.py -- join           -> bob_street_dressed.blend
"""
import glob
import os
import struct
import sys
import time

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
END, LEAD, W = 795, 16, 9
a = sys.argv[sys.argv.index("--") + 1:]
scene = bpy.context.scene
hood, legs = bpy.data.objects["Bob_hoodie"], bpy.data.objects["Bob_trousers"]


def only(*kinds):
    for o in bpy.data.objects:
        for m in o.modifiers:
            m.show_viewport = m.type in kinds


def shape(o):
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    return v.reshape(-1, 3)


def record(first, last):
    rec = {o.name: [] for o in (hood, legs)}
    for f in range(first, last + 1):
        scene.frame_set(f)
        for o in (hood, legs):
            rec[o.name].append(shape(o))
    return {n: np.array(v) for n, v in rec.items()}


shake = lambda d: np.linalg.norm(np.diff(d, 2, axis=0), axis=2).mean() * 1000
swing = lambda d: np.linalg.norm(d - d.mean(0), axis=2).mean() * 1000

if a[0] != "join":
    first, last = int(a[0]), int(a[1])
    # heavy, quiet clothes, the settings of the approved ashamed walk
    lo, hi = scene["pocket_z"]
    pin = hood.vertex_groups["pin"]
    for v in hood.data.vertices:
        if v.co.y < 0 and abs(v.co.x) < 0.15 and lo - 0.02 < v.co.z < hi + 0.03:
            pin.add([v.index], 0.7, "REPLACE")
    for o, least in ((hood, 0.38), (legs, 0.80)):
        g = o.vertex_groups["pin"]
        for v in o.data.vertices:
            try:
                w = g.weight(v.index)
            except RuntimeError:
                w = 0
            g.add([v.index], max(least, w), "REPLACE")
        m = next(m for m in o.modifiers if m.type == "CLOTH")
        c = m.settings
        c.air_damping, c.mass, c.bending_stiffness, c.bending_damping = 6.0, 0.6, 1.5, 3.0
        c.tension_damping = c.compression_damping = c.shear_damping = 25
        if o is hood:
            c.shrink_max = -0.025
        m.point_cache.frame_start, m.point_cache.frame_end = first - LEAD, last
    scene.frame_start, scene.frame_end = first - LEAD, last
    only("ARMATURE")
    body = record(first, last)
    only("ARMATURE", "CLOTH", "COLLISION")
    scene.frame_set(first - LEAD)
    t = time.time()
    bpy.ops.ptcache.bake_all(bake=True)
    print("BAKED %.0f s" % (time.time() - t))
    cloth = record(first, last)
    k = np.hanning(W + 2)[1:-1]
    k /= k.sum()
    out = {}
    for n in cloth:
        d = cloth[n] - body[n]
        pad = np.concatenate([np.repeat(d[:1], W // 2, 0), d, np.repeat(d[-1:], W // 2, 0)])
        calm = sum(w * pad[i:i + len(d)] for i, w in enumerate(k))
        far = np.linalg.norm(calm, axis=2)
        at = np.unravel_index(far.argmax(), far.shape)
        print("STEADY %s shake %.2f -> %.2f mm, swing %.1f -> %.1f mm, farthest from the body shape %.0f mm at frame %d" % (n, shake(d), shake(calm), swing(d), swing(calm), far.max() * 1000, first + at[0]))
        out[n] = calm.astype(np.float32)
    np.savez(os.path.join(CACHE, f"street_cloth_{first}.npz"), first=first, **out)
else:
    kept = [(m, m.show_viewport) for o in bpy.data.objects for m in o.modifiers]
    only("ARMATURE")
    full = record(1, END)
    for p in sorted(glob.glob(os.path.join(CACHE, "street_cloth_*.npz"))):
        z = np.load(p)
        i = int(z["first"]) - 1
        for n in full:
            full[n][i:i + len(z[n])] += z[n]
        print("JOINED", i + 1, i + len(z[n]))
    for m, v in kept:
        m.show_viewport = v
    for o in (hood, legs):
        path = os.path.join(CACHE, f"street_{o.name}.pc2")
        with open(path, "wb") as fh:
            fh.write(struct.pack("<12siiffi", b"POINTCACHE2\0", 1, full[o.name].shape[1], 1.0, 1.0, END))
            fh.write(full[o.name].astype("<f4").tobytes())
        m = o.modifiers.new("Steady cloth", "MESH_CACHE")
        m.cache_format, m.filepath, m.frame_start = "PC2", path, 1
        at = 1 + next(i for i, x in enumerate(o.modifiers) if x.type == "ARMATURE")
        o.modifiers.move(len(o.modifiers) - 1, at)
    shown = [(m, m.show_viewport) for o in (hood, legs) for m in o.modifiers]
    only("ARMATURE", "MESH_CACHE")
    worst = 0
    for f in (1, 128, 255, 300, 600, 760, END):
        scene.frame_set(f)
        worst = max(worst, max(np.abs(shape(o) - full[o.name][f - 1]).max() for o in (hood, legs)))
    print("PLAYBACK error %.3f mm" % (worst * 1000))
    for m, v in kept + shown:
        m.show_viewport = v
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "bob_street_dressed.blend"))
print("DONE")
