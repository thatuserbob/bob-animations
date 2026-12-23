"""After moving the project to another folder or computer: make every scene find its textures, cloth and linked files again.

    blender -b --factory-startup --python relocate.py            # all scenes in this folder and cache/
    blender -b --factory-startup --python relocate.py -- check   # only report what is missing
"""
import glob
import os
import re
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = "check" in sys.argv


def here(path):
    """The same file inside this copy of the project, or None if the path is not one of ours."""
    m = re.search(r"bob-animations[/\\]blender[/\\](.+)$", path)
    return os.path.join(HERE, *re.split(r"[/\\]", m.group(1))) if m else None


def holders():
    for im in bpy.data.images:
        if im.library is None and im.source in {"FILE", "SEQUENCE", "MOVIE"} and not im.packed_file and im.filepath:
            yield im, "filepath"
    for lib in bpy.data.libraries:
        yield lib, "filepath"
    for f in bpy.data.fonts:
        if f.filepath != "<builtin>" and f.library is None:
            yield f, "filepath"
    for c in bpy.data.cache_files:
        yield c, "filepath"
    for o in bpy.data.objects:
        if o.library is None:
            for m in o.modifiers:
                if m.type == "MESH_CACHE":
                    yield m, "filepath"


bad = 0
# linked files first, so the scenes that use them read good ones
for path in sorted(glob.glob(os.path.join(HERE, "cache", "*.blend"))) + sorted(glob.glob(os.path.join(HERE, "*.blend"))):
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
    moved = 0
    for owner, key in list(holders()):
        old = bpy.path.abspath(getattr(owner, key))
        new = here(old)
        if new and os.path.normpath(old) != os.path.normpath(new) and not CHECK:
            setattr(owner, key, new)
            moved += 1
            old = new
        if not os.path.exists(old) or (new and os.path.normpath(old) != os.path.normpath(new)):
            bad += 1
            print("MISSING", os.path.basename(path), old)
    if moved:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=path, relative_remap=False)
    print("SCENE", os.path.basename(path), "paths moved:", moved)
print("ALL GOOD" if not bad else f"{bad} PROBLEMS")
