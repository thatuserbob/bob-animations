"""Rainy dusk for the street: wet ground with reflections, rain over the road, warm shops against a cold sky, nganya light.

apply_look(scene) works on the assembled main scene and can be called again.
"""
import math
import random

import bpy

import nganya
from ep1_shots import HORN, SPAN, STREET_END

WET = {"ST_asphalt": (0.45, 0.07, 0.42), "ST_paving": (0.62, 0.10, 0.46), "ST_concrete": (0.70, 0.22, 0.60)}  # darken, roughness in the wettest and driest spots
RAIN_X, RAIN_Y, RAIN_TOP = (-11.5, -1.05), (13.0, -48.0), 8.0  # the canopy keeps the walkway dry overhead
FALL, STEPS = 8.0 / 30, 8  # metres a frame, frames until the pattern repeats


def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def wet_ground():
    for name, (dark, low, high) in WET.items():
        m = bpy.data.materials.get(name)
        if not m or m.get("wet"):
            continue
        m["wet"] = True
        nt, p = m.node_tree, _bsdf(m)
        new = nt.nodes.new
        where, big, fine = new("ShaderNodeNewGeometry"), new("ShaderNodeTexNoise"), new("ShaderNodeTexNoise")
        big.inputs["Scale"].default_value, big.inputs["Detail"].default_value = 0.55, 3
        fine.inputs["Scale"].default_value, fine.inputs["Detail"].default_value = 38, 2
        ramp = new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 0.44, 0.60
        ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = low, high
        bump = new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.12, 0.004
        for t in (big, fine):
            nt.links.new(where.outputs["Position"], t.inputs["Vector"])
        nt.links.new(big.outputs[0], ramp.inputs["Value"])
        nt.links.new(ramp.outputs[0], p.inputs["Roughness"])
        nt.links.new(fine.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs[0], p.inputs["Normal"])
        old = p.inputs["Base Color"].links[0].from_socket
        scale = new("ShaderNodeVectorMath")
        scale.operation = "SCALE"
        scale.inputs["Scale"].default_value = dark
        nt.links.new(old, scale.inputs[0])
        nt.links.new(scale.outputs[0], p.inputs["Base Color"])


def road_puddles_only():
    """On the walkway the wet paving does the job; the flat puddles there look like holes."""
    o = bpy.data.objects.get("puddles")
    if o:
        me = o.data
        keep = [p for p in me.polygons if max(me.vertices[i].co.x for i in p.vertices) + o.location.x < -1.75]
        v = [tuple(x.co) for x in me.vertices]
        new = bpy.data.meshes.new("puddles_road")
        new.from_pydata(v, [], [tuple(p.vertices) for p in keep])
        new.materials.append(me.materials[0])
        c = new.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        for x in c.data:
            x.color = (0.03, 0.035, 0.045, 1)
        o.data = new


def rain(scene, drops=5200):
    old = bpy.data.objects.get("Rain")
    if old:
        bpy.data.objects.remove(old)
    rnd, period = random.Random(4), FALL * STEPS
    v, f = [], []
    for _ in range(int(drops * period / RAIN_TOP)):
        x, y, z0, long = rnd.uniform(*RAIN_X), rnd.uniform(*RAIN_Y), rnd.uniform(0, period), rnd.uniform(0.16, 0.34)
        a = rnd.uniform(0, math.pi)
        dx, dy = 0.0016 * math.cos(a), 0.0016 * math.sin(a)
        for k in range(int(RAIN_TOP / period) + 2):
            z = z0 + k * period
            i = len(v)
            v += [(x - dx, y - dy, z), (x + dx, y + dy, z), (x + dx + 0.03 * long, y + dy, z + long), (x - dx + 0.03 * long, y - dy, z + long)]
            f.append((i, i + 1, i + 2, i + 3))
    me = bpy.data.meshes.new("Rain")
    me.from_pydata(v, [], f)
    m = bpy.data.materials.get("Rain") or bpy.data.materials.new("Rain")
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    nt = m.node_tree
    nt.nodes.clear()
    out, mix, clear, glow = (nt.nodes.new("ShaderNode" + k) for k in ("OutputMaterial", "MixShader", "BsdfTransparent", "Emission"))
    mix.inputs[0].default_value = 0.30
    glow.inputs[0].default_value, glow.inputs[1].default_value = (0.62, 0.74, 0.95, 1), 0.55
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(glow.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    me.materials.append(m)
    o = bpy.data.objects.new("Rain", me)
    o.visible_shadow = False
    scene.collection.objects.link(o)
    for fr, z in ((1, 0.0), (1 + STEPS, -period)):
        o.location.z = z
        o.keyframe_insert("location", index=2, frame=fr)
    for l in o.animation_data.action.layers:
        for st in l.strips:
            for b in st.channelbags:
                for c in b.fcurves:
                    for k in c.keyframe_points:
                        k.interpolation = "LINEAR"
                    c.modifiers.new("CYCLES")
    return o


def lights(scene):
    for o in scene.objects:
        if o.type != "LIGHT":
            continue
        d = o.data
        base = d.get("look_base") or d.energy
        if o.name.startswith(("shop_light", "lamp_light")) and not -21 < o.matrix_world.translation.y < 11:
            d.use_shadow = False  # too far from every camera to notice
        if o.name.startswith("shop_light"):
            d["look_base"], d.energy, d.color = base, base * 1.5, (1.0, 0.80, 0.56)
        elif o.name.startswith("lamp_light"):
            d["look_base"], d.energy, d.color = base, base * 1.7, (1.0, 0.62, 0.30)
        elif o.name == "Dusk_sky":
            d.energy, d.color = 0.55, (0.55, 0.70, 1.0)
            d.use_shadow = False  # an overcast sky throws no hard shadow, and this saves memory
    bg = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.105, 0.165, 0.33, 1), 0.85
    red = bpy.data.objects.get("hero_red")
    if red:  # the red one breathes beside him, and flares on the horn
        a, b = SPAN["2b POV"][0], STREET_END
        for f in range(a, b + 1, 6):
            k = 0.9 + 0.35 * math.sin(f * 0.16)
            nganya.set_hero_lights(red, k, f)
    for name in ("hero_blue", "hero_orange"):
        o = bpy.data.objects.get(name)
        if o:
            nganya.set_hero_lights(o, 0.9)
            for l in nganya.lights_of(o):
                l.data.use_shadow = False


def apply_look(scene):
    wet_ground()
    road_puddles_only()
    rain(scene)
    lights(scene)
    e = scene.eevee
    e.use_raytracing = True
    e.ray_tracing_method = "SCREEN"
    e.ray_tracing_options.resolution_scale = "2"
    e.ray_tracing_options.trace_max_roughness = 0.45
    scene.view_settings.exposure = 0.35
