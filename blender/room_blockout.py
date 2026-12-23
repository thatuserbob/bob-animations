"""Grey-box living room at the animatic's coordinates, to check cameras and block shots.

Sizes come from src/sets/LivingRoom.tsx and src/sets/flat.tsx (three.js Y-up).
Run after import_animatic.py, in the same Blender session.
"""

import bpy

RW, RD, RH = 3, 2.5, 2.7
WIN = (0.4, 2.4, 0.85, 2.35)  # x0, x1, y0, y1 on the back wall
DOOR_X, DOOR_W, DOOR_H = -2.1, 0.98, 2.16
SWITCH = (-1.3, 1.35, RD)
BULB = (-0.6, RH, -0.5)
DROP = 0.55

scene = bpy.data.scenes["Ep1"]
col = bpy.data.collections.new("Room_blockout")
scene.collection.children.link(col)


def box(name, pos, size, color):
    """Box from a three.js centre and size."""
    x, y, z = (s / 2 for s in size)
    verts = [(a * x, b * z, c * y) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new(name, me)
    ob.location = (pos[0], -pos[2], pos[1])
    ob.color = (*color, 1)
    col.objects.link(ob)
    return ob


WALL, TRIM, WHITE = (0.33, 0.35, 0.3), (0.75, 0.68, 0.55), (0.9, 0.9, 0.86)
dl, dr = DOOR_X - DOOR_W / 2, DOOR_X + DOOR_W / 2
x0, x1, y0, y1 = WIN
box("floor", (0, -0.05, 0), (RW * 2, 0.1, RD * 2), (0.45, 0.42, 0.4))
box("ceiling", (0, RH + 0.05, 0), (RW * 2, 0.1, RD * 2), (0.3, 0.28, 0.28))
box("wall_left", (-RW - 0.05, RH / 2, 0), (0.1, RH, RD * 2), WALL)
box("wall_right", (RW + 0.05, RH / 2, 0), (0.1, RH, RD * 2), WALL)
box("front_a", ((-RW + dl) / 2, RH / 2, RD + 0.05), (dl + RW, RH, 0.1), WALL)
box("front_b", ((RW + dr) / 2, RH / 2, RD + 0.05), (RW - dr, RH, 0.1), WALL)
box("front_top", (DOOR_X, (DOOR_H + RH) / 2, RD + 0.05), (DOOR_W, RH - DOOR_H, 0.1), WALL)
box("back_a", ((-RW + x0) / 2, RH / 2, -RD - 0.05), (x0 + RW, RH, 0.1), WALL)
box("back_b", ((RW + x1) / 2, RH / 2, -RD - 0.05), (RW - x1, RH, 0.1), WALL)
box("back_low", ((x0 + x1) / 2, y0 / 2, -RD - 0.05), (x1 - x0, y0, 0.1), WALL)
box("back_top", ((x0 + x1) / 2, (y1 + RH) / 2, -RD - 0.05), (x1 - x0, RH - y1, 0.1), WALL)
box("door", (DOOR_X, DOOR_H / 2, RD + 0.03), (DOOR_W, DOOR_H, 0.04), (0.12, 0.16, 0.15))
for s in (-1, 1):
    box(f"architrave_{s}", (DOOR_X + s * (DOOR_W / 2 + 0.04), DOOR_H / 2 + 0.02, RD - 0.015), (0.08, DOOR_H + 0.04, 0.03), TRIM)
box("architrave_top", (DOOR_X, DOOR_H + 0.04, RD - 0.015), (DOOR_W + 0.16, 0.08, 0.03), TRIM)
box("switch", (SWITCH[0], SWITCH[1], SWITCH[2] - 0.007), (0.086, 0.086, 0.014), WHITE)
box("bulb_flex", (BULB[0], RH - DROP / 2, BULB[2]), (0.008, DROP, 0.008), WHITE)
box("bulb", (BULB[0], RH - DROP - 0.1, BULB[2]), (0.07, 0.07, 0.07), (1, 0.8, 0.3))
print("room blockout:", len(col.objects), "objects")
