"""Render a share of a saved move: blender -b bob_walk.blend --python bob_render.py -- <out dir> all|1,20,40 [part/parts]"""
import os
import sys

import bpy

a = sys.argv[sys.argv.index("--") + 1:]
scene = bpy.context.scene
if "lite" in a or "preview" in a:  # previews: same picture, far less memory
    pools = [i.identifier for i in scene.eevee.bl_rna.properties["shadow_pool_size"].enum_items]
    scene.eevee.shadow_pool_size = "512" if "512" in pools else pools[-1]
    scene.render.use_simplify, scene.render.simplify_subdivision_render = True, 1
    for im in bpy.data.images:
        if im.source == "FILE" and max(im.size) > 1500 and not im.name.startswith("phone"):
            k = 1400 / max(im.size)
            im.scale(int(im.size[0] * k), int(im.size[1] * k))
if "final" in a:  # the finished picture: full size, clean, moving things blurred like a real camera
    scene.render.resolution_percentage = 100
    scene.eevee.taa_render_samples = 32
if "final" in a or "preview" in a:
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.5 if "Office" in scene.name else 0.4
    scene.eevee.motion_blur_steps = 1
part, parts = map(int, a[2].split("/")) if len(a) > 2 else (0, 1)
todo = range(scene.frame_start, scene.frame_end + 1) if a[1] == "all" else [int(x) for x in a[1].split(",")]
for f in todo:
    path = os.path.join(a[0], f"{f:04d}.png")
    if f % parts == part and not ("new" in a and os.path.exists(path)):  # new: only frames not there yet
        scene.frame_set(f)
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
print("DONE")
