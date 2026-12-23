"""Shared helpers for building Bob: CC0 MakeHuman base mesh, shape targets, materials."""

import gzip
import json
import math
import os

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MH = os.path.join(HERE, "makehuman")


def load_base():
    verts, faces = [], []
    group = None
    for line in open(os.path.join(MH, "base.obj")):
        if line.startswith("v "):
            verts.append(Vector(map(float, line.split()[1:4])))
        elif line.startswith("g "):
            group = line.split()[1]
        elif line.startswith("f "):
            faces.append((group, tuple(int(t.split("/")[0]) - 1 for t in line.split()[1:])))
    return verts, faces


def add_target(verts, name, weight):
    with gzip.open(os.path.join(MH, "targets", name + ".target.gz"), "rt") as fh:
        for line in fh:
            p = line.split()
            if len(p) == 4 and p[0][0] != "#":
                verts[int(p[0])] += weight * Vector(map(float, p[1:]))


def uv_faces(layer):
    with gzip.open(os.path.join(MH, "uv_layers", layer + ".json.gz"), "rt") as fh:
        return {int(k) for k in json.load(fh)}


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def fit_sphere(points):
    """Centre and radius of a ball from its (possibly partial) shell."""
    import numpy as np
    p = np.array([tuple(v) for v in points])
    a = np.c_[2 * p, np.ones(len(p))]
    s = np.linalg.lstsq(a, (p ** 2).sum(1), rcond=None)[0]
    return Vector(s[:3]), math.sqrt(s[3] + (s[:3] ** 2).sum())


def material(name, color, rough, sss=0.0, coat=0.0, bump=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Subsurface Weight"].default_value = sss
    p.inputs["Subsurface Radius"].default_value = (0.012, 0.004, 0.002)
    p.inputs["Subsurface Scale"].default_value = 1.0
    p.inputs["Coat Weight"].default_value = coat
    if bump:
        scale, strength = bump
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        k = nt.nodes.new("ShaderNodeBump")
        k.inputs["Strength"].default_value = strength
        k.inputs["Distance"].default_value = 0.002
        nt.links.new(n.outputs["Fac"], k.inputs["Height"])
        nt.links.new(k.outputs["Normal"], p.inputs["Normal"])
    return m
