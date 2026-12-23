"""Plain studio: floor, lights and camera for looking at Bob on his own."""

import math

import bpy
from mathutils import Vector

from bob_lib import material


def stage(scene, w, h, samples=16):
    r = scene.render
    r.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = samples
    scene.eevee.use_raytracing = False
    r.resolution_x, r.resolution_y, r.fps = w, h, 30
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.32, 0.35, 0.40, 1), 0.7
    me = bpy.data.meshes.new("Floor")
    me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(material("Studio floor", (0.17, 0.17, 0.18), 0.8))
    scene.collection.objects.link(bpy.data.objects.new("Floor", me))
    rigs = bpy.data.objects.new("Light_rig", None)
    scene.collection.objects.link(rigs)
    # suns light the whole floor evenly, so there is no pool of light to walk out of
    for name, pos, power, angle, col in (("Key", (-2.2, -3.0, 3.4), 3.0, 9, (1, 0.88, 0.76)), ("Fill", (3.2, -2.2, 1.4), 0.8, 40, (0.72, 0.82, 1)), ("Rim", (1.8, 3.0, 2.2), 1.5, 12, (1, 0.78, 0.58))):
        d = bpy.data.lights.new(name, "SUN")
        d.energy, d.angle, d.color = power, math.radians(angle), col
        o = bpy.data.objects.new(name, d)
        o.location = pos
        o.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        o.parent = rigs
        scene.collection.objects.link(o)
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam, rigs


def aim(cam, rigs, target, yaw, dist, lens, rise=0.0):
    cam.data.lens = lens
    cam.location = target + Vector((math.sin(yaw) * dist, -math.cos(yaw) * dist, rise))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    rigs.location = (target.x, target.y, 0)
    rigs.rotation_euler.z = yaw
