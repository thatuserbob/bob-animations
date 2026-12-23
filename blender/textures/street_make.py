"""Draws the street_*.png textures for mtumba.py. Plain python3 with PIL and numpy, seeded."""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from mtumba import ATLAS, CARDS, CELLS, PATTERNS, window  # noqa: E402

N = 512
save = lambda im, n: im.save(os.path.join(HERE, f"street_{n}.png"), optimize=True)


def noise(n, cells, seed, octaves=4):
    """Tileable smooth noise 0..1."""
    r = np.random.default_rng(seed)
    out, amp, tot = np.zeros((n, n)), 1.0, 0
    for o in range(octaves):
        c = cells * 2 ** o
        g = r.random((c, c))
        t = np.arange(n) * c / n
        i = t.astype(int)
        f = t - i
        f = f * f * (3 - 2 * f)
        a = g[np.ix_(i % c, i % c)] * (1 - f)[None] + g[np.ix_(i % c, (i + 1) % c)] * f[None]
        b = g[np.ix_((i + 1) % c, i % c)] * (1 - f)[None] + g[np.ix_((i + 1) % c, (i + 1) % c)] * f[None]
        out += amp * (a * (1 - f)[:, None] + b * f[:, None])
        tot += amp
        amp *= .5
    return out / tot


def img(a):
    a = np.asarray(a, float)
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, 2)
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype("uint8"))


hexc = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
fade = .86 + .14 * noise(N, 3, 1)                      # uneven wash
y, x = np.mgrid[0:N, 0:N] / N
weave = .97 + .03 * np.sin(x * 2 * np.pi * 128) * np.sin(y * 2 * np.pi * 128)
save(img(fade * weave), "print_plain")
save(img((.80 + .2 * noise(N, 64, 2, 2)) * fade), "print_heather")
rib = np.abs((x * 24) % 1 - .5) * 2
save(img((.72 + .28 * rib ** .6) * (.88 + .12 * np.cos(2 * np.pi * (y * 24 + rib * .5)))), "print_knit")
twill = .5 + .5 * np.sin(2 * np.pi * (x * 90 + y * 90))
save(img((.70 + .30 * noise(N, 4, 3, 5))[..., None] * (.86 + .14 * twill)[..., None] * (.93 + .07 * noise(N, 100, 4, 1))[..., None]
         * np.array([1, 1, 1])), "print_denim")


def bands(v, spec):
    out = np.ones((N, N, 3))
    for a, b, c in spec:
        out[(v >= a) & (v < b)] = hexc(c)
    return out


save(img(bands(y, [(0, .22, "#ffffff"), (.22, .30, "#4a4a52"), (.30, .55, "#ffffff"), (.55, .72, "#6a6a70"), (.72, .78, "#ffffff"), (.78, .82, "#30303a")]) * (fade * weave)[..., None]), "print_stripe")
save(img(bands(y * 4 % 1, [(0, .62, "#efeade"), (.62, 1, "#22304e")]) * (fade * weave)[..., None]), "print_breton")


def tart(v):
    s = np.full((N, N), .85)
    for a, b, k in ((0, .30, .42), (.36, .40, 1.25), (.62, .92, .42), (.74, .78, 1.3)):
        s[(v >= a) & (v < b)] = k
    return s


tl = (tart(x) + tart(y)) / 2
hatch = np.where(((x * 128 + y * 128) % 1) < .5, tart(x), tart(y))
save(img((.35 * tl + .65 * hatch) * .8 * fade), "print_tartan")
g = ((x * 4 % 1) < .5).astype(float) + ((y * 4 % 1) < .5)
save(img((1 - .26 * g) * fade * weave), "print_gingham")


def tiled(draw_one, base, items, seed, n=N):
    """Scatter shapes with wrap-around."""
    r = random.Random(seed)
    im = Image.new("RGB", (n, n), base)
    d = ImageDraw.Draw(im)
    for k in range(items):
        px, py, s = r.uniform(0, n), r.uniform(0, n), r.random()
        st = r.getstate()
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                r.setstate(st)
                draw_one(d, px + ox, py + oy, s, r)
    return im


def flower(d, px, py, s, r):
    R = 13 + 26 * s
    for k in range(2):
        a = r.uniform(0, 6.3)
        q = (px + math.cos(a) * R * 1.4, py + math.sin(a) * R * 1.4)
        d.ellipse((q[0] - R * .5, q[1] - R * .3, q[0] + R * .5, q[1] + R * .3), fill=r.choice(["#55704a", "#7f9460", "#3f5a48"]))
    c, a0 = r.choice(["#c2504f", "#dfa0a6", "#e2c25e", "#7a5c98", "#f0e8dc"]), r.uniform(0, 1)
    for k in range(5):
        a = a0 + k * 2 * math.pi / 5
        q, w = (px + math.cos(a) * R * .55, py + math.sin(a) * R * .55), R * .48
        d.ellipse((q[0] - w, q[1] - w, q[0] + w, q[1] + w), fill=c)
    d.ellipse((px - R * .25, py - R * .25, px + R * .25, py + R * .25), fill="#5a3b22")


save(Image.composite(tiled(flower, "#ece6da", 70, 5), Image.new("RGB", (N, N), "#ece6da"), Image.new("L", (N, N), 235)), "print_floral")
save(tiled(lambda d, a, b, s, r: d.polygon([(a + math.cos(t * .7) * (22 + 40 * s) * r.uniform(.6, 1.2), b + math.sin(t * .7) * (18 + 30 * s) * r.uniform(.6, 1.2)) for t in range(9)],
                                            fill=r.choice(["#5b5f3c", "#3d4231", "#8a7f5c", "#2c2d25"])), "#777551", 90, 6).filter(ImageFilter.ModeFilter(9)), "print_camo")
im = Image.new("RGB", (N, N), "#f4f2ee")
d = ImageDraw.Draw(im)
for i in range(4):
    for j in range(4):
        a, b = (i + .5 * (j % 2)) * 128 + 32, j * 128 + 64
        for o in (0, -N):
            d.ellipse((a + o - 24, b - 24, a + o + 24, b + 24), fill="#3a3a44")
save(im, "print_polka")
# kitenge-like: concentric fans on ochre, and a leaf lattice on indigo
im = Image.new("RGB", (N, N), "#c98a1e")
d = ImageDraw.Draw(im)
for i in range(-1, 3):
    for j in range(-1, 5):
        a, b = (i + .5 * (j % 2)) * 256 + 64, j * 128 + 20
        for R, c in ((118, "#7d1f1c"), (100, "#e6c04a"), (82, "#17364f"), (60, "#d8662a"), (38, "#f2e3b4"), (18, "#17364f")):
            d.pieslice((a - R, b - R, a + R, b + R), 0, 180, fill=c)
        for k in range(9):
            t = math.pi * k / 8
            d.line((a + 60 * math.cos(t), b + 60 * math.sin(t), a + 116 * math.cos(t), b + 116 * math.sin(t)), fill="#f2e3b4", width=3)
save(img(np.asarray(im) / 255 * fade[..., None]), "print_kitenge")
im = Image.new("RGB", (N, N), "#1d2c5c")
d = ImageDraw.Draw(im)
for i in range(5):
    for j in range(5):
        a, b = i * 128, j * 128
        for k in range(4):
            t = math.pi / 4 + k * math.pi / 2
            p = [(a + r_ * math.cos(t + o), b + r_ * math.sin(t + o)) for r_, o in ((10, 0), (45, .32), (84, 0), (45, -.32))]
            d.polygon(p, fill=("#d9a035", "#c9493a")[k % 2])
            d.line((p[0], p[2]), fill="#f0e6cf", width=3)
        d.ellipse((a - 11, b - 11, a + 11, b + 11), fill="#f0e6cf")
        d.ellipse((a + 64 - 15, b - 15, a + 64 + 15, b + 15), outline="#5fa39c", width=5)
        d.ellipse((a - 15, b + 64 - 15, a + 15, b + 64 + 15), outline="#5fa39c", width=5)
save(img(np.asarray(im) / 255 * fade[..., None]), "print_kitenge2")

# creases: height map, long soft ridges plus small rumples
a, b = noise(N, 5, 21, 4), noise(N, 9, 22, 3)
ridge = (1 - np.abs(2 * a - 1) * 1.7).clip(0, 1) ** 1.5 * .4 + .45 * b + .08 * noise(N, 40, 23, 2)
save(img(ridge).convert("L").filter(ImageFilter.GaussianBlur(3)), "crease")
# woven plastic sacking
u, v = (x * 48) % 1, (y * 48) % 1
over = ((np.floor(x * 48) + np.floor(y * 48)) % 2) > 0
w = np.where(over, np.sin(np.pi * u), np.sin(np.pi * v)) ** .5
sack = (.74 + .26 * w)[..., None] * np.ones(3)
for c0, c1, col in ((.18, .23, "#7f9ad0"), (.25, .27, "#7f9ad0"), (.70, .75, "#d08a86")):
    m = (x >= c0) & (x < c1)
    sack[m] *= hexc(col)
save(img(sack * (.85 + .15 * noise(N, 4, 9))[..., None]), "sack")

# ------------------------------------------------------------------ garment details
C, SS = 640, 2                                          # cell size, supersampling


def outline(pat, back):
    pts, front, rear, extra = PATTERNS[pat]
    drop = rear if back else front
    half = [(p[0], p[1]) for p in pts]
    neck = [(half[0][0] * math.cos(t), -drop * math.sin(t)) for t in (math.pi * k / 12 for k in range(1, 12))]
    return neck, half


def cell(name, back):
    pat, _ = CELLS[name]
    cx, cz, size = window(pat)
    n = C * SS
    P = lambda px, pz: (((px - cx) / size + .5) * n, (.5 - (pz - cz) / size) * n)
    mm = n / size / 1000
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    neck, half = outline(pat, back)
    r = random.Random(name + str(back))

    def line(pts, width, col, both=False, dash=0):
        for s in ((1, -1) if both else (1,)):
            q = [P(s * a, b) for a, b in pts]
            if not dash:
                d.line(q, fill=col, width=max(1, round(width * mm)), joint="curve")
                continue
            for (x0, y0), (x1, y1) in zip(q, q[1:]):
                L = math.hypot(x1 - x0, y1 - y0)
                k = 0
                while k * dash * mm < L:
                    a, b = k * dash * mm / L, min(1, (k + .62) * dash * mm / L)
                    d.line((x0 + (x1 - x0) * a, y0 + (y1 - y0) * a, x0 + (x1 - x0) * b, y0 + (y1 - y0) * b), fill=col,
                           width=max(1, round(width * mm)))
                    k += 1

    def poly(pts, fill, both=False):
        for s in ((1, -1) if both else (1,)):
            d.polygon([P(s * a, b) for a, b in pts], fill=fill)
    DK, MD, LT = (0, 0, 0, 120), (0, 0, 0, 60), (255, 255, 255, 60)
    full = [(-a, b) for a, b in half[::-1]] + half
    line(full + full[:1], 9, (0, 0, 0, 45))              # soft dark along every seam
    armpit = {"tee": 4, "jumper": 6, "shirt": 6, "hoodie": 6, "jacket": 6}.get(pat)
    if armpit:                                          # sleeve seam
        line([half[1], ((half[1][0] + half[armpit][0]) / 2 - .012, (half[1][1] + half[armpit][1]) / 2), half[armpit]], 3, DK, True)
    hem = [i for i, p in enumerate(PATTERNS[pat][0]) if p[2]]
    for i in hem:                                       # double stitching above hems and cuffs
        a, b = half[i], half[(i + 1) % len(half)]
        inward = (half[i - 1][0] - a[0], half[i - 1][1] - a[1])
        L = math.hypot(*inward) or 1
        for o in (.022, .028):
            q = (inward[0] / L * o, inward[1] / L * o)
            line([(a[0] + q[0], a[1] + q[1]), (b[0] + q[0], b[1] + q[1])], 1.4, DK, True)
    if pat in ("tee", "jumper", "hoodie", "dress", "vest"):  # neck band
        drop = (PATTERNS[pat][2] if back else PATTERNS[pat][1]) + .022
        w = half[0][0] + .02
        line([(w * math.cos(t), -drop * math.sin(t)) for t in (math.pi * k / 24 for k in range(25))], 3, DK)
    if pat in ("jumper", "hoodie"):                     # ribbed cuffs and hem
        (ax, az), (bx, bz) = half[3], half[4]
        ux, uz = half[2][0] - ax, half[2][1] - az
        L = math.hypot(ux, uz)
        ux, uz = ux / L * .06, uz / L * .06
        poly([(ax, az), (bx, bz), (bx + ux, bz + uz), (ax + ux, az + uz)], (0, 0, 0, 40), True)
        line([(ax + ux, az + uz), (bx + ux, bz + uz)], 3, DK, True)
        for k in range(7):
            t = k / 6
            p = (ax + (bx - ax) * t, az + (bz - az) * t)
            line([p, (p[0] + ux, p[1] + uz)], 1.5, MD, True)
        poly([(-.26, -.67), (.26, -.67), (.26, -.60), (-.26, -.60)], (0, 0, 0, 40))
        line([(-.27, -.60), (.27, -.60)], 3, DK)
        for k in range(44):
            t = -.255 + k * .51 / 43
            line([(t, -.60), (t, -.67)], 1.5, MD)
    if pat == "hoodie" and not back:
        pk = [(-.08, -.36), (.08, -.36), (.155, -.50), (.155, -.60), (-.155, -.60), (-.155, -.50)]
        poly(pk, (0, 0, 0, 26))
        line(pk + pk[:1], 3, DK)
        for s in (-1, 1):                               # drawstrings
            line([(s * .035, -.09), (s * .05, -.17), (s * .042, -.27)], 6, (235, 232, 222, 235))
            line([(s * .042, -.27), (s * .042, -.29)], 7, (60, 60, 60, 255))
        if name == "hoodie":
            d.arc((*P(-.09, -.20), *P(.09, -.33)), 200, 340, fill=(240, 236, 224, 210), width=round(14 * mm))
    if pat in ("shirt", "jacket"):
        jk = pat == "jacket"
        th = (208, 142, 62, 235) if jk else (0, 0, 0, 90)
        bot = half[-1][1]
        if not back:
            poly([(-.018, -.06), (.018, -.06), (.018, bot), (-.018, bot)], (0, 0, 0, 22))
            line([(.018, -.05), (.018, bot)], 2, DK)
            for s in (-.017, .013):
                line([(s, -.06), (s, bot)], 1.3, th, dash=5 if jk else 0)
            for k in range(6 if jk else 8):
                q = P(0, -.095 - k * (.095 if jk else .085))
                R = (8.5 if jk else 5.5) * mm
                d.ellipse((q[0] - R - mm, q[1] - R + mm, q[0] + R + mm, q[1] + R + 2 * mm), fill=(0, 0, 0, 110))
                d.ellipse((q[0] - R, q[1] - R, q[0] + R, q[1] + R), fill=(176, 128, 72, 255) if jk else (238, 234, 224, 255))
                d.ellipse((q[0] - R * .3, q[1] - R * .3, q[0] + R * .3, q[1] + R * .3), fill=(70, 60, 50, 255))
            for s in ((1, -1) if jk else (1,)):         # chest pocket with flap
                pk = [(s * .065, -.20), (s * .175, -.20), (s * .175, -.31), (s * .12, -.335), (s * .065, -.31)]
                poly(pk, (0, 0, 0, 20))
                line(pk + pk[:1], 2.4, DK)
                line([(a * .985 + s * .002, b + .004) for a, b in pk[1:]], 1.3, th, dash=5 if jk else 0)
                if jk:
                    line([(s * .06, -.235), (s * .12, -.255), (s * .18, -.235)], 2.4, DK)
                    line([(s * .09, -.33), (s * .07, -.56)], 2.4, DK)
                    line([(s * .097, -.33), (s * .077, -.56)], 1.3, th, dash=5)
        line([(-.24, -.10), (.24, -.10)] if back else [(-.0, -.13), (0, -.13)], 2.4, DK)
        if jk:
            for z in (-.565, -.57):
                line([(-.26, z), (.26, z)], 2 if z > -.57 else 1.3, DK if z > -.57 else th, dash=0 if z > -.57 else 5)
        (ax, az), (bx, bz) = half[3], half[4]
        line([(ax - .03, az + .055), (bx - .03, bz + .055)], 3, DK, True)
    if pat == "dress":
        line([(-.17, -.40), (.17, -.40)], 3, DK)
        for k in range(17):
            t = -.15 + k * .3 / 16
            line([(t, -.40), (t * 1.25, -.40 - r.uniform(.05, .16))], 2.5, MD)
        if not back:
            line([(0, -.13), (0, -.40)], 2, MD)
            for k in range(4):
                q = P(0, -.17 - k * .06)
                d.ellipse((q[0] - 6 * mm, q[1] - 6 * mm, q[0] + 6 * mm, q[1] + 6 * mm), fill=(240, 236, 226, 255))
    if pat in ("trousers", "shorts", "skirt"):
        jn = name == "jeans" or name == "shorts"
        th = (214, 148, 66, 240) if jn else (0, 0, 0, 90)
        W = half[0][0]
        poly([(-W - .01, 0), (W + .01, 0), (W + .012, -.04), (-W - .012, -.04)], (0, 0, 0, 34))
        line([(-W - .02, -.041), (W + .02, -.041)], 3, DK)
        for z in (-.005, -.036):
            line([(-W, z), (W, z)], 1.4, th, dash=5 if jn else 0)
        for a in (-.15, -.06, .06, .15):                 # belt loops
            poly([(a - .006, .0), (a + .006, .0), (a + .006, -.048), (a - .006, -.048)], (0, 0, 0, 80))
        if pat != "skirt" and not back:
            line([(0, -.04), (0, -.29)], 3, DK)
            line([(.032, -.04), (.03, -.17), (.004, -.215)], 1.5, th, dash=5 if jn else 0)
            q = P(.0, -.02)
            d.ellipse((q[0] - 9 * mm, q[1] - 9 * mm, q[0] + 9 * mm, q[1] + 9 * mm), fill=(186, 138, 80, 255) if jn else (50, 44, 40, 255))
            line([(.085, -.04), (.115, -.10), (.215, -.13)], 3, DK, True)
            for o in (.006, .012):
                line([(.085, -.046 - o), (.112, -.105 - o), (.215, -.135 - o)], 1.3, th, True, 5 if jn else 0)
        elif pat != "skirt":
            line([(0, -.04), (0, -.29)], 3, DK)
            line([(-.21, -.075), (0, -.105), (.21, -.075)], 3, DK)
            pk = [(.045, -.12), (.17, -.115), (.172, -.22), (.108, -.255), (.043, -.225)]
            poly(pk, (0, 0, 0, 24), True)
            line(pk + pk[:1], 2.6, DK, True)
            line([(a + (.108 - a) * .07, b + (-.18 - b) * .07) for a, b in pk + pk[:1]], 1.4, th, True, 5 if jn else 0)
            line([(.05, -.165), (.108, -.185), (.168, -.16)], 1.4, th, True, 5 if jn else 0)
            if name == "jeans":
                poly([(.10, -.004), (.16, -.004), (.16, -.04), (.10, -.04)], (146, 92, 48, 255))
        if pat == "trousers":                           # worn thighs and knees
            wear = Image.new("L", (n, n), 0)
            wd = ImageDraw.Draw(wear)
            for s in (-1, 1):
                wd.ellipse((*P(s * .13 - .055, -.20), *P(s * .13 + .055, -.70)), fill=95 if jn else 25)
            wear = wear.filter(ImageFilter.GaussianBlur(30 * mm))
            lay = Image.new("RGBA", (n, n), (225, 232, 240, 0))
            lay.putalpha(wear)
            im = Image.alpha_composite(lay, im)
            d = ImageDraw.Draw(im)
            for k in range(14):                          # whiskers at the hip, stacked creases at the hem
                z = -.20 - r.random() * .10
                line([(.05, z - .02), (.13, z), (.20, z + .02)], 3, (235, 240, 246, 36), True)
    cream, ink = (240, 234, 218, 235), (30, 32, 44, 235)
    if name == "tee_sun" and not back:
        q = P(0, -.27)
        R = .085 * n / size
        d.ellipse((q[0] - R, q[1] - R, q[0] + R, q[1] + R), fill=(232, 152, 60, 235))
        for k in range(5):
            line([(-.10, -.285 - k * .016), (.10, -.285 - k * .016)], 5, (0, 0, 0, 90))
        poly([(-.11, -.35), (-.05, -.29), (-.02, -.32), (.04, -.26), (.11, -.35)], (40, 60, 70, 235))
        line([(-.09, -.385), (-.03, -.38), (.02, -.388), (.09, -.38)], 9, cream)
    seg = {"0": "abcdef", "1": "bc", "7": "abc", "8": "abcdefg", "9": "abcdfg", "5": "acdfg", "2": "abged"}

    def number(txt, x0, z0, w, h, col, th):
        for ch in txt:
            S = {"a": ((0, 0), (1, 0)), "b": ((1, 0), (1, .5)), "c": ((1, .5), (1, 1)), "d": ((0, 1), (1, 1)),
                 "e": ((0, .5), (0, 1)), "f": ((0, 0), (0, .5)), "g": ((0, .5), (1, .5))}
            for k in seg[ch]:
                line([(x0 + a * w, z0 - b * h) for a, b in S[k]], th, col)
                for a, b in S[k]:
                    q = P(x0 + a * w, z0 - b * h)
                    d.ellipse((q[0] - th * mm / 2, q[1] - th * mm / 2, q[0] + th * mm / 2, q[1] + th * mm / 2), fill=col)
            x0 += w * 1.55
    if name == "tee_88" and not back:
        poly([(-.15, -.17), (.15, -.17), (.15, -.36), (-.15, -.36)], cream)
        number("88", -.10, -.20, .075, .125, (176, 44, 40, 255), 24)
    if name in ("jersey_a", "jersey_b"):
        pale = (238, 236, 228, 255)
        if name == "jersey_a":                          # vertical stripes on the body only
            mask = Image.new("L", (n, n), 0)
            body = [half[0], half[1], half[4], half[5], half[6], half[7]]
            ImageDraw.Draw(mask).polygon([P(a, b) for a, b in body] + [P(-a, b) for a, b in body[::-1]], fill=255)
            st = Image.new("RGBA", (n, n), (0, 0, 0, 0))
            sd = ImageDraw.Draw(st)
            for k in range(-3, 4):
                sd.rectangle((*P(k * .08 - .02, .02), *P(k * .08 + .02, -.75)), fill=pale)
            st.putalpha(Image.fromarray(np.minimum(np.asarray(st)[..., 3], np.asarray(mask))))
            im = Image.alpha_composite(st, im)
            d = ImageDraw.Draw(im)
            if back:
                poly([(-.12, -.16), (.12, -.16), (.12, -.44), (-.12, -.44)], (26, 30, 52, 255))
        else:                                           # chest band and sleeve bars
            poly([(-.27, -.24), (.27, -.24), (.27, -.33), (-.27, -.33)], pale)
            line([(-.27, -.345), (.27, -.345)], 10, (24, 26, 34, 255))
            for o in (0, .035, .07):
                line([(.375 - o, -.15 + o * .75), (.315 - o, -.245 + o * .6)], 9, pale, True)
        line([(.085 * math.cos(t), -.105 * math.sin(t) ** .7) for t in (math.pi * k / 20 for k in range(21))], 20, pale if name == "jersey_b" else (26, 30, 52, 255))
        if back:
            number("10" if name == "jersey_a" else "7", -.13 if name == "jersey_a" else -.05, -.205, .085, .19, pale if name == "jersey_a" else (24, 26, 34, 255), 26)
        else:
            number("9" if name == "jersey_a" else "7", .10, -.15, .03, .05, (24, 26, 34, 255), 9)
    return im.resize((C, C), Image.LANCZOS)


atlas = Image.new("RGBA", (C * ATLAS[0], C * ATLAS[1]), (0, 0, 0, 0))
for name, (pat, i) in CELLS.items():
    for b in (0, 1):
        k = i + b
        atlas.paste(cell(name, b), (k % ATLAS[0] * C, k // ATLAS[0] * C))
save(atlas, "garments")

# ------------------------------------------------------------------ price cards: marker strokes on torn cardboard
G = {  # strokes in a unit box, y down
    "0": [[(.5, 0), (.12, .2), (.08, .65), (.42, 1), (.82, .75), (.86, .25), (.45, .0)]],
    "1": [[(.3, .2), (.55, 0), (.52, .5), (.55, 1)]],
    "2": [[(.1, .22), (.45, 0), (.85, .2), (.6, .55), (.08, 1), (.9, .95)]],
    "3": [[(.12, .12), (.55, 0), (.82, .22), (.4, .47), (.88, .7), (.5, 1), (.08, .88)]],
    "5": [[(.85, .02), (.22, .05), (.18, .45), (.6, .4), (.9, .7), (.5, 1), (.08, .9)]],
    "/": [[(.85, -.08), (.15, 1.08)]], "=": [[(.05, .38), (.95, .33)], [(.08, .68), (.92, .64)]],
    "A": [[(.05, 1), (.3, .4), (.48, 0)], [(.48, 0), (.72, .5), (.95, 1)], [(.2, .66), (.85, .62)]],
    "B": [[(.14, 0), (.16, .5), (.12, 1)], [(.12, .02), (.7, .06), (.72, .38), (.18, .48)], [(.18, .48), (.86, .56), (.82, .94), (.1, 1)]],
    "E": [[(.85, .02), (.15, .04), (.15, .5), (.12, .98), (.9, .95)], [(.16, .5), (.7, .46)]],
    "I": [[(.5, 0), (.48, .5), (.52, 1)]],
    "J": [[(.7, 0), (.72, .6), (.55, .98), (.15, .9), (.08, .7)], [(.4, .0), (.95, .02)]],
    "K": [[(.14, 0), (.16, .5), (.12, 1)], [(.85, .02), (.18, .55)], [(.32, .45), (.6, .7), (.92, 1)]],
    "L": [[(.15, 0), (.17, .6), (.14, .97), (.88, .94)]],
    "M": [[(.05, 1), (.12, .5), (.16, .02)], [(.16, .02), (.5, .62)], [(.5, .62), (.84, 0)], [(.84, 0), (.9, .5), (.95, 1)]],
    "N": [[(.1, 1), (.12, .5), (.12, .02)], [(.12, .02), (.86, .98)], [(.86, .98), (.88, .0)]],
    "O": [[(.5, 0), (.1, .25), (.1, .72), (.5, 1), (.9, .7), (.88, .22), (.42, .02)]],
    "P": [[(.14, 0), (.17, .5), (.13, 1)], [(.13, .03), (.75, .05), (.85, .3), (.6, .52), (.16, .55)]],
    "W": [[(.04, 0), (.24, .98)], [(.24, .98), (.5, .35)], [(.5, .35), (.74, 1)], [(.74, 1), (.97, 0)]],
    "Y": [[(.08, 0), (.5, .5)], [(.94, 0), (.5, .5), (.4, 1)]],
}


def spline(p, k=14):
    p = [p[0], *p, p[-1]]
    out = []
    for a, b, c, e in zip(p, p[1:], p[2:], p[3:]):
        for i in range(k):
            t = i / k
            out.append(tuple(.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - e[j]) * t * t
                                   + (3 * b[j] - a[j] - 3 * c[j] + e[j]) * t ** 3) for j in (0, 1)))
    return out + [p[-2]]


CW, CH = 640, 448
sheet = Image.new("RGB", (CW * 4, CH * 2))
for i, txt in enumerate(CARDS):
    r = random.Random(i + 40)
    nz = noise(CW, 5, 60 + i)[:CH]
    corr = .97 + .03 * np.sin(np.arange(CW) / CW * 2 * np.pi * 46)
    base = hexc(["#b58a58", "#c49a66", "#a87e50", "#d8d2c2"][i % 4])
    c = img(((.78 + .3 * nz) * corr)[..., None] * base).resize((CW * 2, CH * 2))
    d = ImageDraw.Draw(c, "RGBA")
    ink = ["#15161c", "#a5201f", "#18306e", "#15161c"][i % 4]
    rows = txt.split("\n")
    rh = CH * 2 / (len(rows) + .35)
    for k, row in enumerate(rows):
        slots = [0.5 if ch == " " else (.62 if ch in "I1/" else 1) for ch in row]
        cw = min(CW * 1.78 / sum(slots), rh * .74)
        px = CW - cw * sum(slots) / 2 + r.uniform(-20, 20)
        slope = r.uniform(-.05, .05)
        for ch, sl in zip(row, slots):
            if ch != " ":
                h = rh * .74 * r.uniform(.88, 1.1)
                ox, oy, sk = px + r.uniform(-6, 6), rh * (k + .28) + r.uniform(-10, 10) + slope * (px - CW), r.uniform(-.06, .1)
                for s in G[ch]:
                    pts = spline([(a + r.uniform(-.045, .045), b + r.uniform(-.04, .04)) for a, b in s])
                    w0 = r.uniform(26, 34) * (1 if len(rows) == 1 else .85)
                    ph = r.uniform(0, 6)
                    for pas in range(1 + (r.random() < .3)):   # some strokes gone over twice
                        jx = pas * r.uniform(-7, 7)
                        for q, (a, b) in enumerate(pts):
                            w = w0 * (.8 + .22 * math.sin(q * .13 + ph)) * (1.12 if q < 4 else 1) / 2
                            X, Y = ox + (a * .82 + sk * (1 - b)) * cw * sl + jx, oy + b * h
                            d.ellipse((X - w, Y - w * .8, X + w, Y + w * .8), fill=ink)
                            if q:
                                d.line((*last, X, Y), fill=ink, width=int(w * 1.8))
                            last = (X, Y)
            px += cw * sl
    c = c.resize((CW, CH), Image.LANCZOS)
    if i % 3 == 1:                                      # rain spots have run
        c = Image.blend(c, c.filter(ImageFilter.GaussianBlur(5)), .45)
    sheet.paste(c, (i % 4 * CW, i // 4 * CH))
save(sheet, "cards")
