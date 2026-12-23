"""Bob's anxious thoughts as cloud bubbles: his peers move ahead, he is behind. Pictures only, no words.

  python3 bubbles.py                     draw blender/textures/bubble_*.png (needs PIL, not Blender)
  from bubbles import add_bubbles        inside Blender, after the cameras and the phone are keyed:
  add_bubbles(scene, {"squeeze": cam, "pov": cam, "phone": cam, "jolt": cam}, track, pov=True)

Each cloud is a small plane parented to its shot's camera, 16 cm in front of the lens. So it always faces
the camera, nothing in the street can cut through it, and it is laid out directly in frame coordinates.
Object colour carries the animation into one shared material per drawing:
  R = picture in the loop / 8, G = how much static (0..1), B = opacity, A = seed of the static.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ep1_shots import HORN, PHONE_POV, SPAN, TAPS  # noqa: E402  the burst is on HORN

TEX = os.path.join(HERE, "textures")
KINDS = ("peers", "clock", "star", "laptop", "wallet", "leaf")

# ---------- timing: edit here (frames are 1-based, last frame included) ----------
SQUEEZE = SPAN["2a Squeeze"]  # 121-255
SQUEEZE_BORN = dict(peers=122, clock=164, star=190, laptop=208, wallet=223, leaf=236)
POV = SPAN["2b POV"]          # 274-408
POV_THOUGHTS = [  # drawing, side, in, out, height in frame (0 top), width (part of frame width)
    ("peers", "L", 276, 318, 0.27, 0.31), ("clock", "R", 306, 342, 0.21, 0.16), ("star", "L", 322, 362, 0.33, 0.31),
    ("wallet", "L", 358, 392, 0.24, 0.31), ("laptop", "R", 350, 384, 0.30, 0.16), ("leaf", "R", 386, 408, 0.24, 0.155)]
PHONE = (TAPS[0] + 12, PHONE_POV[1])  # 640-675: thoughts return shortly after KES 0.00 shows, until the cut to flash 4
PHONE_STAGGER = 2          # frames between one thought returning and the next
PHONE_HIDDEN, PHONE_BACK = TAPS[1:]  # 660, 666: he hides the balance: they hold their breath. Still 0.00: they surge
PHONE_STATIC = (PHONE[1] - 18, PHONE[1] + 1)  # static eats the drawings from .. to
JOLT = (HORN - 2, HORN + 18)  # 748-768: first frame back on the street .. everything gone
BURST = 7                  # frames for a cloud to blow out; its crumbs live until JOLT[1]

# ---------- layout ----------
TOP, RIGHT, BOTTOM = 0.10, 0.88, 0.80  # drawings stay below, left of and above these parts of the frame
DEPTH = 0.16            # metres from the lens (the phone camera has depth of field: there they hang just in front of the phone, a little soft)
GLOW, GAMMA, COLOUR = 2.6, 1.35, 1.15  # brightness, contrast, saturation: undo what the AgX view transform washes out
ASPECT = 9 / 16
SQUASH = 200 / 256      # cloud height / width
GLYPH = (0.62, 0.64)    # part of the cloud's half width / half height the drawing uses
# squeeze: where each cloud wants to sit (x, y in frame), its width when it appears and at the peak
SQUEEZE_SLOTS = dict(peers=(0.36, 0.21, 0.36, 0.46), clock=(0.72, 0.19, 0.30, 0.40), star=(0.17, 0.33, 0.30, 0.42),
                     laptop=(0.76, 0.34, 0.30, 0.38), wallet=(0.52, 0.17, 0.28, 0.38), leaf=(0.50, 0.28, 0.20, 0.25))
# phone: the middle of the frame stays free. The drawings stack up on the left; on the right, where the app's
# buttons sit, only clouds of pure static push in
PHONE_FREE = (0.20, 0.80)
PHONE_NEAR = 0.90       # clouds hang at this part of the phone's distance: 1 as sharp as the screen, lower is softer
PHONE_LEFT = dict(star=0.165, clock=0.283, laptop=0.40, peers=0.525, wallet=0.645, leaf=0.752)  # heights in frame
PHONE_WIDTH = dict(star=0.245, clock=0.21, laptop=0.235, peers=0.245, wallet=0.24, leaf=0.19)
PHONE_RIGHT = [(0.10, 0.36), (0.25, 0.31), (0.41, 0.34), (0.59, 0.30)]  # height in frame, width
CELLS, COLS, ROWS, CW, CH = 32, 8, 4, 512, 400  # 32 pictures a loop: the drawings flow instead of ticking


def boil(i, k):
    """How far puff i of the cloud's outline breathes out, k = 0..8 round the loop."""
    return 1.6 * math.sin(k / 8 * math.tau * (1 + i % 2) + i * 2.4)


# ====================================================================== drawings
def make_images(out=TEX):
    """Eight-picture loop per thought in one sheet (4 x 2 cells of 512 x 400), a matching sheet of the
    cloud's inside (where static may show) and one dot."""
    from PIL import Image, ImageDraw
    S = 6  # pixels per drawing unit (256 x 200 units), shrunk 3x at the end
    INK, CREAM, RED, AMBER, GREEN = "#17121c", "#f6f0e4", "#e02a22", "#ffb01f", "#2f8a45"
    THEM, SKY, STEEL, BROWN = "#1f8fa8", "#cfd8e6", "#a9b2c0", "#9a5a2c"

    class Pen:
        """Draws in cloud units; fit = scale, shift x, shift y about the middle keeps a drawing inside its cloud."""

        def __init__(self, im, fit=(1, 0, 0)):
            self.d, (self.k, self.ox, self.oy) = ImageDraw.Draw(im), fit

        def at(self, x, y):
            return ((x - 128) * self.k + 128 + self.ox) * S, ((y - 100) * self.k + 100 + self.oy) * S

        def dot(self, x, y, r, c, ry=None):
            ry = ry or r
            self.d.ellipse([*self.at(x - r, y - ry), *self.at(x + r, y + ry)], fill=c)

        def line(self, pts, w, c):
            self.d.line([self.at(x, y) for x, y in pts], fill=c, width=max(1, round(w * S * self.k)), joint="curve")
            for x, y in pts:
                self.dot(x, y, w / 2, c)

        def poly(self, pts, c, edge=5):
            if edge:
                self.line([*pts, pts[0]], edge * 2, INK)
            self.d.polygon([self.at(x, y) for x, y in pts], fill=c)

        def box(self, x0, y0, x1, y1, r, c, edge=5):
            if edge:
                self.d.rounded_rectangle([*self.at(x0 - edge, y0 - edge), *self.at(x1 + edge, y1 + edge)], (r + edge) * S * self.k, fill=INK)
            self.d.rounded_rectangle([*self.at(x0, y0), *self.at(x1, y1)], r * S * self.k, fill=c)

        def man(self, x, y, h, c, legs=0.0, arms=None, edge=3.5):
            """Feet at x, y; h tall. legs -1..1 swings them; arms: hand offsets as parts of h."""
            r, w = h * 0.17, h * 0.17
            hip, neck, sw = y - h * 0.40, y - h * 0.66, legs * h * 0.17
            arms = arms or [(-0.24 - 0.1 * legs, 0.30), (0.24 - 0.1 * legs, 0.30)]
            limbs = [([(x - w * .5, hip), (x - w * .7 - sw, y - w / 2 - max(0, legs) * h * .13)], w), ([(x + w * .5, hip), (x + w * .7 + sw, y - w / 2 - max(0, -legs) * h * .13)], w)]
            limbs += [([(x + s * h * .12, neck + 1), (x + ax * h, neck + ay * h)], w * .8) for s, (ax, ay) in zip((-1, 1), arms)]
            limbs += [([(x, neck + 1), (x, hip)], h * 0.30)]
            for grow, col in ((edge * 2, INK), (0, c)):
                for pts, lw in limbs:
                    self.line(pts, lw + grow, col)
            for grow, col in ((edge, INK), (0, c)):  # head in front of the arms
                self.dot(x, y - h * 0.86, r + grow, col)

        def bob(self, x, y, h, look=1, sag=0):
            """Always the small one in black: beanie, hood, two white strings, head down."""
            self.man(x, y, h, "#2a2530", 0, [(-0.17, 0.33), (0.17, 0.33)], 1.5)
            hy = y - h * 0.84 + sag
            self.dot(x + look * h * .03, hy + h * .02, h * .15, "#8a5535")
            self.d.pieslice([*self.at(x - h * .2, hy - h * .22), *self.at(x + h * .2, hy + h * .18)], 180, 360, fill=INK)
            for s in (-1, 1):
                self.line([(x + s * h * .055, y - h * .62), (x + s * h * .055, y - h * .47)], h * .035, "#ffffff")

    def cloud(d, grow, k):
        for i in range(11):
            a = i / 11 * math.tau
            d.dot(128 + math.cos(a) * 90, 100 + math.sin(a) * 60, 28 + boil(i, k) + grow, 255)
        d.dot(128, 100, 100 + grow, 255, 70 + grow)

    def star_shape(x, y, r, turn=0.0):
        pts = []
        for i in range(10):
            a, q = i / 10 * math.tau - math.pi / 2 + turn, r if i % 2 == 0 else r * .46
            pts.append((x + math.cos(a) * q, y + math.sin(a) * q))
        return pts

    def peers(p, k):
        a = math.sin(k / 8 * math.tau)
        steps = [(82, 160)]
        for i in range(4):
            steps += [(82 + i * 34, 160 - (i + 1) * 17), (82 + (i + 1) * 34, 160 - (i + 1) * 17)]
        p.poly([*steps, (218, 160)], SKY, 4)
        for i in range(3):
            s = a if i % 2 else -a
            p.man(132 + i * 34, 160 - (i + 2) * 17 - 4 - abs(s) * 5, 58, THEM, s)
        p.bob(50, 160, 52, 1, 0.5 - 0.5 * math.cos(k / 8 * math.tau))

    def clock(p, k):
        p.dot(128, 100, 66, INK)
        p.dot(128, 100, 55, "#ffffff")
        for i in range(12):
            a = i / 12 * math.tau
            r = 43 if i % 3 else 40
            p.line([(128 + math.cos(a) * r, 100 + math.sin(a) * r), (128 + math.cos(a) * 48, 100 + math.sin(a) * 48)], 4 if i % 3 else 7, INK)
        m = k / 8 * math.tau
        h = m + 2.2
        for g in range(4, 0, -1):  # smear behind the racing hand
            a = m - g * 0.17
            p.line([(128, 100), (128 + math.sin(a) * 40, 100 - math.cos(a) * 40)], 8, ["#f0675f", "#f59690", "#fabfbb", "#fde0de"][g - 1])
        p.line([(128, 100), (128 + math.sin(h) * 25, 100 - math.cos(h) * 25)], 10, INK)
        p.line([(128, 100), (128 + math.sin(m) * 42, 100 - math.cos(m) * 42)], 8, RED)
        p.dot(128, 100, 8, INK)

    def lifted(p, k):
        up = 5 * math.sin(k / 8 * math.tau)
        for x in (120, 180):
            p.man(x, 168, 50, THEM, 0, [(-0.36, -0.5 - up * .012), (0.36, -0.5 - up * .012)])
        p.man(150, 118 - up, 58, THEM, 0.5, [(-0.46, -0.34), (0.46, -0.34)])
        pulse = 1 + 0.1 * math.sin(k / 8 * math.tau + 1)
        p.poly(star_shape(150, 28 - up, 27 * pulse, 0.12 * math.sin(k / 8 * math.tau)), AMBER, 4)
        p.bob(66, 168, 54, 1, 0.5 - 0.5 * math.cos(k / 8 * math.tau))

    def laptop(p, k):
        on = k % 4 < 2
        p.box(74, 38, 182, 118, 6, STEEL, 5)
        p.box(81, 45, 175, 111, 3, RED if on else "#241c2b", 0)
        p.poly([(68, 128), (188, 128), (210, 154), (46, 154)], STEEL, 5)
        p.poly([(80, 134), (176, 134), (184, 143), (72, 143)], "#5a6270", 0)
        for s in (-1, 1):
            p.line([(128 - 21, 78 - 21 * s), (128 + 21, 78 + 21 * s)], 13, "#ffffff" if on else RED)

    def wallet(p, k):
        gape = 2 * math.sin(k / 8 * math.tau)
        p.poly([(66, 92), (190, 92), (196, 160), (60, 160)], BROWN, 6)       # back
        p.dot(128, 92, 68, INK, 22 + gape)
        p.dot(128, 92, 60, "#4a2712", 15 + gape)                              # nothing inside
        p.poly([(62, 100), (92, 110), (128, 113), (164, 110), (194, 100), (198, 162), (58, 162)], BROWN, 0)
        p.line([(62, 100), (92, 110), (128, 113), (164, 110), (194, 100)], 6, INK)
        p.line([(72, 150), (184, 150)], 2.5, "#e0b48a")
        p.box(166, 122, 200, 142, 6, "#7c431d", 4)
        p.dot(180, 132, 4.5, AMBER)
        a = k / 8 * math.tau                                                  # the moth that lives there
        mx, my, f = 128 + 12 * math.cos(a), 50 + 5 * math.sin(2 * a), 0.75 - 0.25 * math.cos(k * math.pi)
        for s in (-1, 1):
            p.poly([(mx, my + 5), (mx + s * 25 * f, my - 15), (mx + s * 27 * f, my + 3), (mx + s * 12 * f, my + 14)], "#c9b8a0", 3.5)
        p.line([(mx, my - 6), (mx, my + 12)], 6, INK)

    def leaf(p, k):
        sway = 0.07 * math.sin(k / 8 * math.tau)
        bx, by = 128, 122
        p.line([(bx, by), (bx - math.sin(sway) * 40, by + 38)], 8, INK)
        shapes = []
        for a, n in [(-1.95, 40), (1.95, 40), (-1.25, 66), (1.25, 66), (-0.62, 82), (0.62, 82), (0, 92)]:
            a += sway * (1 + abs(a))
            pts = []
            for side in (1, -1):
                row = []
                for j in range(11):  # saw-toothed blade
                    t = j / 10
                    row.append((t, side * n * 0.135 * math.sin(math.pi * t ** 0.8) * (1.0 if j % 2 else 0.72)))
                pts += row if side == 1 else row[::-1]
            shapes.append(([(bx + math.sin(a) * n * t + math.cos(a) * w, by - math.cos(a) * n * t + math.sin(a) * w) for t, w in pts], a, n))
        for pts, _, _ in shapes:
            p.line([*pts, pts[0]], 9, INK)
        for pts, a, n in shapes:
            p.poly(pts, GREEN, 0)
            p.line([(bx, by), (bx + math.sin(a) * n * .75, by - math.cos(a) * n * .75)], 2, "#8fd08a")

    def heart(p, k):
        """Beats twice, cracks, comes apart."""
        def at(*v):  # smooth between the eight poses
            i, t = int(k), k - int(k)
            t = t * t * (3 - 2 * t)
            return v[i] * (1 - t) + v[(i + 1) % 8] * t
        grow = at(1.0, 1.10, 1.02, 1.0, 1.0, 1.0, 1.0, 1.0) * 3.9
        gap, lean = at(0, 0, 0, 2, 9, 14, 13, 6), at(0, 0, 0, .02, .09, .15, .14, .06)
        outline = [(16 * math.sin(t) ** 3, 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) for t in (math.pi * i / 24 for i in range(25))]
        crack = [(0, 5), (3.2, 1.5), (-2.6, -2.5), (3.0, -6.5), (-1.8, -10.5), (0, -17)]
        for side in (-1, 1):
            half = [(side * abs(x), y) for x, y in outline] + crack[::-1][1:-1]
            pts = []
            for x, y in half:
                x, y = x * grow, -(y + 17) * grow
                a = side * lean
                pts.append((128 + side * gap * 0.6 + x * math.cos(a) - y * math.sin(a), 160 + x * math.sin(a) + y * math.cos(a)))
            p.poly(pts, RED, 5 if k > 2 else 4)
        if gap < 0.3:  # still whole: cover the seam, then a first thin crack
            whole = [(x * grow, y) for x, y in outline] + [(-x * grow, y) for x, y in outline[::-1]]
            p.poly([(128 + x, 160 - (y + 17) * grow) for x, y in whole], RED, 0)
            if k >= 1.75:
                p.line([(128 + x * grow, 160 - (y + 17) * grow) for x, y in crack[:4]], 4, INK)
        p.dot(100 - gap * 0.7, 82, 7, "#ff8f86", 10)

    fits = dict(heart=(0.92, 0, -4), peers=(0.84, -6, 1), clock=(0.95, 0, 0), star=(0.76, -2, 4), laptop=(0.90, 0, 3), wallet=(0.90, 0, 2), leaf=(0.92, 0, 4))
    draw = dict(heart=heart, peers=peers, clock=clock, star=lifted, laptop=laptop, wallet=wallet, leaf=leaf)
    os.makedirs(out, exist_ok=True)
    full, small = (256 * S, 200 * S), (CW, CH)
    cell = lambda k: (k % COLS * CW, k // COLS * CH)

    def cloud_mask(grow, k):
        m = Image.new("L", full, 0)
        cloud(Pen(m), grow, k)
        return m

    inside, inner, outer = Image.new("L", (CW * COLS, CH * ROWS), 0), [], []
    for k in range(CELLS):
        inner.append(cloud_mask(-1.5, k * 8 / CELLS))
        outer.append(cloud_mask(5, k * 8 / CELLS).resize(small, Image.LANCZOS))
        inside.paste(inner[k].resize(small, Image.LANCZOS), cell(k))
    inside.save(os.path.join(out, "bubble_inside.png"), optimize=True)
    for kind, fn in draw.items():
        sheet = Image.new("RGBA", (CW * COLS, CH * ROWS), (23, 18, 28, 0))
        for k in range(CELLS):
            im = Image.new("RGB", full, INK)  # ink everywhere under the alpha: no pale fringe
            im.paste(Image.new("RGB", full, CREAM), mask=inner[k])
            fn(Pen(im, fits[kind]), k * 8 / CELLS)
            im = im.resize(small, Image.LANCZOS)
            im.putalpha(outer[k])
            sheet.paste(im, cell(k))
        sheet.save(os.path.join(out, f"bubble_{kind}.png"), optimize=True)
    dot, a = Image.new("RGB", (768, 768), INK), Image.new("L", (768, 768), 0)
    ImageDraw.Draw(dot).ellipse([84, 84, 684, 684], fill=CREAM)
    ImageDraw.Draw(a).ellipse([12, 12, 756, 756], fill=255)
    dot.putalpha(a)
    dot.resize((128, 128), Image.LANCZOS).save(os.path.join(out, "bubble_dot.png"))


# ====================================================================== motion helpers (no bpy)
def sm(v):
    v = min(1.0, max(0.0, v))
    return v * v * (3 - 2 * v)


def pop_in(t, frames=9):
    """0 to 1 with one soft overshoot."""
    t = min(1.0, max(0.0, t / frames))
    return 0.0 if t <= 0 else 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2


def _push(p, w, blocks):
    """Move one cloud out of round obstacles (x, y, radius) and into the safe area.
    Units: frame heights, y measured downwards."""
    r = w * ASPECT / 2
    for bx, by, pad in blocks:
        dx, dy = p[0] - bx, (p[1] - by) / SQUASH
        d, need = math.hypot(dx, dy), r + pad
        if d < need:
            if d < 1e-6:
                dx, dy, d = 0, -1, 1
            p[0] += dx / d * (need - math.hypot(p[0] - bx, (p[1] - by) / SQUASH))
            p[1] += dy / d * (need - d) * SQUASH
    gx, gy = r * GLYPH[0], r * SQUASH * GLYPH[1]
    p[0] = min(max(p[0], gx + 0.004), RIGHT * ASPECT - gx)
    p[1] = min(max(p[1], TOP + gy), BOTTOM - gy)


def _relax(pos, width, blocks, slot, pull=0.0, rounds=24, touch=0.86):
    """Clouds are pulled to their slots, shove each other apart, and give way to the obstacles last."""
    names = [n for n in pos if width[n] > 0]
    for n in names:
        for c in (0, 1):
            pos[n][c] += (slot[n][c] - pos[n][c]) * pull
    for _ in range(rounds):
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                dx, dy = pos[b][0] - pos[a][0], (pos[b][1] - pos[a][1]) / SQUASH
                d = math.hypot(dx, dy) or 1e-6
                over = touch * (width[a] + width[b]) * ASPECT / 2 - d
                if over > 0:
                    ka = width[b] ** 2 / (width[a] ** 2 + width[b] ** 2)  # the small one gives way
                    for n, k in ((a, -ka), (b, 1 - ka)):
                        pos[n][0] += dx / d * over * k * 0.5
                        pos[n][1] += dy / d * over * k * 0.5 * SQUASH
        for n in names:
            _push(pos[n], width[n], blocks)
    for _ in range(12):
        for n in names:
            _push(pos[n], width[n], blocks)
    return pos


def _blocked(pos, width, blocks):
    """Worst depth of any cloud inside an obstacle, in frame heights (negative or 0: clear)."""
    return max([width[n] * ASPECT / 2 + pad - math.hypot(p[0] - x, (p[1] - y) / SQUASH) for n, p in pos.items() if width[n] for x, y, pad in blocks] or [0])


# ====================================================================== Blender
def _curves(owner):
    a = owner.animation_data
    if not a or not a.action:
        return []
    return [fc for layer in a.action.layers for strip in layer.strips for bag in strip.channelbags if bag.slot == a.action_slot for fc in bag.fcurves]


class _Lens:
    """Where a camera is and what it sees, read from its keys, without stepping the whole scene."""

    def __init__(self, cam):
        self.cam = cam
        self.pose = {(fc.data_path, fc.array_index): fc for fc in _curves(cam)}
        self.lens = next((fc for fc in _curves(cam.data) if fc.data_path == "lens"), None)

    def height(self, f):
        """Frame height at one metre."""
        d = self.cam.data
        sensor = d.sensor_height if d.sensor_fit == "VERTICAL" else d.sensor_width
        return sensor / (self.lens.evaluate(f) if self.lens else d.lens)

    def matrix(self, f):
        from mathutils import Euler, Matrix, Quaternion
        o = self.cam
        get = lambda path, now: [self.pose[path, i].evaluate(f) if (path, i) in self.pose else v for i, v in enumerate(now)]
        if o.rotation_mode == "QUATERNION":
            q = Quaternion(get("rotation_quaternion", o.rotation_quaternion)).normalized()
        else:
            q = Euler(get("rotation_euler", o.rotation_euler), o.rotation_mode).to_quaternion()
        return Matrix.LocRotScale(get("location", o.location), q, None)

    def see(self, point, f):
        """World point -> x, y (frame heights from the top left corner), depth in metres."""
        from mathutils import Vector
        v = self.matrix(f).inverted() @ Vector(point)
        depth = max(-v.z, 1e-3)
        h = self.height(f) * depth
        return v.x / h + ASPECT / 2, 0.5 - v.y / h, depth


def _material(kind, solid=False):
    """solid: writes depth, so a camera with depth of field treats the cloud by its own distance."""
    import bpy
    name = f"Bubble_{kind}" + ("_solid" if solid else "")
    old = bpy.data.materials.get(name)
    if old:
        return old
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.surface_render_method = "DITHERED" if solid else "BLENDED"
    t = m.node_tree
    t.nodes.clear()

    def node(kind_, **kw):
        n = t.nodes.new(kind_)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def calc(op, a, b=None):
        n = node("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            elif v is not None:
                t.links.new(v, n.inputs[i])
        return n.outputs[0]

    def picture(file, colour, uv):
        n = node("ShaderNodeTexImage", extension="CLIP")
        n.image = bpy.data.images.load(os.path.join(TEX, file), check_existing=True)
        n.image.colorspace_settings.name = colour
        n.image.alpha_mode = "CHANNEL_PACKED"
        t.links.new(uv, n.inputs[0])
        return n

    def punch(colour):
        g, h = node("ShaderNodeGamma"), node("ShaderNodeHueSaturation")
        g.inputs[1].default_value = GAMMA
        h.inputs["Saturation"].default_value = COLOUR
        t.links.new(colour, g.inputs[0])
        t.links.new(g.outputs[0], h.inputs["Color"])
        return h.outputs[0]

    info = node("ShaderNodeObjectInfo")
    split = node("ShaderNodeSeparateColor")
    t.links.new(info.outputs["Color"], split.inputs[0])
    index, amount, opacity = split.outputs
    uv = node("ShaderNodeUVMap").outputs[0]
    if kind == "dot":
        pic = picture("bubble_dot.png", "sRGB", uv)
        colour, alpha = punch(pic.outputs[0]), pic.outputs[1]
    else:
        xy = node("ShaderNodeSeparateXYZ")
        t.links.new(uv, xy.inputs[0])
        index = calc("ROUND", calc("MULTIPLY", index, CELLS))
        col, row = calc("MODULO", index, COLS), calc("FLOOR", calc("DIVIDE", index, COLS))
        where = node("ShaderNodeCombineXYZ")
        t.links.new(calc("DIVIDE", calc("ADD", xy.outputs[0], col), COLS), where.inputs[0])
        t.links.new(calc("DIVIDE", calc("ADD", xy.outputs[1], calc("SUBTRACT", ROWS - 1, row)), ROWS), where.inputs[1])
        pic = picture(f"bubble_{kind}.png", "sRGB", where.outputs[0])
        inside = picture("bubble_inside.png", "Non-Color", where.outputs[0])
        grain = node("ShaderNodeCombineXYZ")  # static: square grains, new ones whenever the seed changes
        t.links.new(calc("FLOOR", calc("MULTIPLY", xy.outputs[0], 37)), grain.inputs[0])
        t.links.new(calc("FLOOR", calc("MULTIPLY", xy.outputs[1], 29)), grain.inputs[1])
        t.links.new(calc("ROUND", calc("MULTIPLY", info.outputs["Alpha"], 997)), grain.inputs[2])
        noise = node("ShaderNodeTexWhiteNoise", noise_dimensions="3D")
        t.links.new(grain.outputs[0], noise.inputs["Vector"])
        parts = node("ShaderNodeSeparateColor")
        t.links.new(noise.outputs["Color"], parts.inputs[0])
        eaten = calc("MULTIPLY", calc("LESS_THAN", parts.outputs[0], amount), inside.outputs[0])
        grey = node("ShaderNodeCombineColor")
        shade = calc("POWER", parts.outputs[1], 1.8)
        for i in range(3):
            t.links.new(shade, grey.inputs[i])
        mix = node("ShaderNodeMix", data_type="RGBA")
        t.links.new(eaten, mix.inputs[0])
        t.links.new(punch(pic.outputs[0]), mix.inputs[6])
        t.links.new(grey.outputs[0], mix.inputs[7])
        colour, alpha = mix.outputs[2], pic.outputs[1]
    glow, clear, blend, out = node("ShaderNodeEmission"), node("ShaderNodeBsdfTransparent"), node("ShaderNodeMixShader"), node("ShaderNodeOutputMaterial")
    glow.inputs[1].default_value = GLOW
    t.links.new(colour, glow.inputs[0])
    t.links.new(calc("MULTIPLY", alpha, opacity), blend.inputs[0])
    t.links.new(clear.outputs[0], blend.inputs[1])
    t.links.new(glow.outputs[0], blend.inputs[2])
    t.links.new(blend.outputs[0], out.inputs[0])
    return m


class _Sprite:
    """One plane on a camera. put() lays it in the frame; finish() writes the keys."""

    def __init__(self, col, name, kind, lens, order, depth=None):
        import bpy
        plane = f"Bubble_plane_{kind}" + ("_solid" if depth else "")
        me = bpy.data.meshes.get(plane)
        if not me:
            me = bpy.data.meshes.new(plane)
            h = 0.5 * (1 if kind == "dot" else SQUASH)
            me.from_pydata([(-.5, -h, 0), (.5, -h, 0), (.5, h, 0), (-.5, h, 0)], [], [(0, 1, 2, 3)])
            uv = me.uv_layers.new(name="UVMap")
            for loop, c in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
                loop.uv = c
            me.materials.append(_material(kind, bool(depth)))
        o = bpy.data.objects.new(name, me)
        col.objects.link(o)
        o.parent = lens.cam
        for flag in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"):
            setattr(o, flag, False)
        o.hide_select = True
        self.o, self.lens, self.depth, self.keys = o, lens, (depth or DEPTH) - 0.0015 * order, {}

    def put(self, f, x, y, w, cell=0, static=0.0, alpha=1.0, seed=0.0, roll=0.0):
        """x, y in frame heights from the top left, w in frame heights."""
        h = self.lens.height(f) * self.depth
        self.keys[f] = ((x - ASPECT / 2) * h, (0.5 - y) * h, -self.depth, roll, max(w, 1e-5) * h, cell / CELLS, static, alpha, seed)

    def finish(self):
        import bpy
        o, frames = self.o, sorted(self.keys)
        if not frames:
            bpy.data.objects.remove(o)
            return None
        for f in frames:
            x, y, z, roll, s, cell, static, alpha, seed = self.keys[f]
            o.location, o.rotation_euler, o.scale, o.color = (x, y, z), (0, 0, roll), (s, s, s), (cell, static, alpha, seed)
            for path in ("location", "rotation_euler", "scale", "color"):
                o.keyframe_insert(path, frame=f)
        shown = [(1, True)] if frames[0] > 1 else []
        for i, f in enumerate(frames):  # visible only on frames that have a pose
            if i == 0 or frames[i - 1] != f - 1:
                shown.append((f, False))
            if i == len(frames) - 1 or frames[i + 1] != f + 1:
                shown.append((f + 1, True))
        for f, hidden in shown:
            o.hide_render = o.hide_viewport = hidden
            o.keyframe_insert("hide_render", frame=f)
            o.keyframe_insert("hide_viewport", frame=f)
        for fc in _curves(o):
            step = fc.data_path.startswith("hide") or (fc.data_path == "color" and fc.array_index in (0, 3))
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT" if step else "LINEAR"
        return o


def _face(lens, eyes, f, radius=0.125):
    x, y, d = lens.see(eyes, f)
    return x, y, radius / (lens.height(f) * d)


class _Phone:
    """Outline of the phone in the frame, so clouds can stop beside it at any height."""

    def __init__(self, scene, lens, frames, name):
        import bpy
        from mathutils import Vector
        ob, now, self.at, self.near = bpy.data.objects.get(name) or bpy.data.objects.get("Phone_screen"), scene.frame_current, {}, None
        if not ob:
            return
        for f in sorted({*frames[::5], frames[-1]}):
            scene.frame_set(f)
            ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
            self.at[f] = [lens.see(ev.matrix_world @ Vector(c), f) for c in ev.bound_box]
        scene.frame_set(now)
        self.near = min(p[2] for pts in self.at.values() for p in pts)

    def sides(self, f, y, half):
        """Leftmost and rightmost x of the phone (frame heights) between y - half and y + half, or None."""
        if not self.at:
            return None
        a, b = max(k for k in self.at if k <= f), min(k for k in self.at if k >= f)
        t = (f - a) / (b - a) if b > a else 0
        pts = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for p, q in zip(self.at[a], self.at[b])]
        xs = [p[0] for p in pts if abs(p[1] - y) <= half]
        for h in (y - half, y + half):
            xs += [p[0] + (q[0] - p[0]) * (h - p[1]) / (q[1] - p[1]) for p in pts for q in pts if p[1] < h <= q[1]]
        return (min(xs), max(xs)) if xs else None


def add_bubbles(scene, cameras, track, pov=True, phone="Phone"):
    """Build collection "Bubbles" for the street. Call after the cameras (and the phone) are animated.

    cameras: "squeeze", "pov", "phone", "jolt" -> camera objects; other names are ignored, a missing one skips that shot.
    track: bob_street_track.json, loaded. pov=False leaves the walking POV shot clean.
    phone: object that must stay uncovered in the phone shot (falls back to "Phone_screen").
    """
    import bpy
    missing = [k for k in (*KINDS, "inside", "dot") if not os.path.exists(os.path.join(TEX, f"bubble_{k}.png"))]
    if missing:
        raise FileNotFoundError(f"no pictures for {missing}: run  python3 blender/bubbles.py  first")
    old = bpy.data.collections.get("Bubbles")
    if old:  # calling again replaces the previous ones
        for o in list(old.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(old)
    col = bpy.data.collections.new("Bubbles")
    scene.collection.children.link(col)
    eyes = track["eyes"]
    lens = {k: _Lens(c) for k, c in cameras.items() if c}
    sprites, report = [], {"skipped": [k for k in ("squeeze", "pov", "phone", "jolt") if k not in lens]}

    def sprite(*a):
        sprites.append(_Sprite(col, *a))
        return sprites[-1]

    loop = lambda f, i, rate=2: ((f + i * 5) // rate) % CELLS
    seed = lambda f, i: ((f // 2 * 31 + i * 97) % 997) / 997

    # ---------- squeeze: over his head, calm, then faster and tighter ----------
    if "squeeze" in lens:
        L, (f0, f1) = lens["squeeze"], SQUEEZE
        ob = {n: sprite(f"Bubble_squeeze_{n}", n, L, i) for i, n in enumerate(KINDS)}
        dots = [sprite(f"Bubble_squeeze_dot{i}", "dot", L, -1 - i) for i in range(3)]
        slot = {n: (SQUEEZE_SLOTS[n][0] * ASPECT, SQUEEZE_SLOTS[n][1]) for n in KINDS}
        pos = {n: list(p) for n, p in slot.items()}
        worst = -1
        for f in range(f0, f1 + 1):
            panic = sm((f - SQUEEZE_BORN["clock"]) / (f1 - 6 - SQUEEZE_BORN["clock"]))
            width = {}
            for i, n in enumerate(KINDS):
                born, (_, _, small, big) = SQUEEZE_BORN[n], SQUEEZE_SLOTS[n]
                swell = sm((f - born) / max(1, f1 - born)) if n != "peers" else panic
                throb = 1 + (0.012 + 0.055 * panic) * math.sin(f / 30 * (3 + 5.5 * panic) * 2 + i * 1.9)
                width[n] = (small + (big - small) * swell) * pop_in(f - born + 1) * throb if f >= born else 0
            face = _face(L, eyes[f - 1], f)
            _relax(pos, width, [face], slot, pull=0.10)
            worst = max(worst, _blocked(pos, width, [face]))
            for i, n in enumerate(KINDS):
                if width[n]:
                    age = f - SQUEEZE_BORN[n]
                    static = 0.13 * sm((age - 30) / 60) * sm((f - 205) / 45)  # still readable: only the older ones fray
                    shake = 0.0035 * panic ** 2
                    r = random.Random(f * 13 + i)
                    ob[n].put(f, pos[n][0] + r.uniform(-shake, shake), pos[n][1] + r.uniform(-shake, shake), width[n] * ASPECT, loop(f, i, 3 if f < 185 else 2), static, 1, seed(f, i), 0.05 * math.sin(f / 13 + i * 2))
            hx, hy, r = face  # dots from the beanie to the first thought
            ax, ay = hx - 0.35 * r, hy - 1.45 * r
            bx, by = pos["peers"][0] - 0.008, pos["peers"][1] + width["peers"] * ASPECT * SQUASH * 0.47
            gap = math.hypot(bx - ax, by - ay)
            for i, d in enumerate(dots):
                t, size = (0.12, 0.44, 0.80)[i], (0.014, 0.021, 0.030)[i]
                grow = pop_in(f - f0 + 1 - i * 1.5, 6) * min(1, gap / 0.075 + 0.35)
                if grow > 0.01:
                    d.put(f, ax + (bx - ax) * t - 0.012 * math.sin(t * math.pi), ay + (by - ay) * t, size * grow)
        report["squeeze face overlap"] = round(worst, 4)

    # ---------- POV: inside his head, only at the edges ----------
    if pov and "pov" in lens:
        L = lens["pov"]
        for i, (n, side, a, b, y, w) in enumerate(POV_THOUGHTS):
            s = sprite(f"Bubble_pov_{n}", n, L, i)
            r = w * ASPECT / 2
            for f in range(max(a, POV[0]), min(b, POV[1]) + 1):
                k = sm((f - a + 1) / 12) * sm((b + 1 - f) / 10)
                size = (0.8 + 0.2 * k if side == "L" else k) * (1 + 0.025 * math.sin(f / 4.5 + i))
                # the cloud always ends where the middle half begins. The right one swells up in place: that edge is under the app's buttons
                x = 0.247 * ASPECT - r * size - (1 - k) * 2.1 * r if side == "L" else 0.753 * ASPECT + r * size
                s.put(f, x, y + 0.03 * math.sin((f - a) / (b - a) * math.pi) - 0.015, 2 * r * size, loop(f, i), 0.45 * (1 - k), k if side == "R" else 1, seed(f, i), 0.04 * math.sin(f / 15 + i))

    # ---------- phone, through his eyes: they close in from both edges, eaten by static ----------
    if "phone" in lens:
        L, (f0, f1) = lens["phone"], PHONE
        body = _Phone(scene, L, list(range(f0, f1 + 1)), phone)
        blurry = L.cam.data.dof.use_dof
        depth = (body.near * PHONE_NEAR if body.near else L.cam.data.dof.focus_distance) if blurry else None

        def edge(f, y, w, side):
            """How far in a cloud may reach: the free middle of the frame, or the phone where it is wider."""
            limit, found = PHONE_FREE[side] * ASPECT, body.sides(f, y, w * SQUASH / 2)
            if found:
                limit = min(limit, found[0] - 0.006) if side == 0 else max(limit, found[1] + 0.006)
            return limit

        def closing(f, born, i):
            """0 outside the frame .. 1 as far in as they may go."""
            t = f - born
            if t < 0:
                return 0
            k = 0.86 * pop_in(t + 1, 8) + 0.05 * sm(t / 16)
            k -= 0.10 * sm((f - PHONE_HIDDEN) / 3) * (1 - sm((f - PHONE_BACK) / 4))
            k += 0.09 * sm((f - PHONE_BACK) / 5)
            return min(1, k * (1 + 0.025 * math.sin(f * 0.75 + i * 1.9)))

        for i, n in enumerate(PHONE_LEFT):
            s = sprite(f"Bubble_phone_{n}", n, L, i, depth)
            for f in range(f0 + i * PHONE_STAGGER, f1 + 1):
                k = closing(f, f0 + i * PHONE_STAGGER, i)
                w = PHONE_WIDTH[n] * ASPECT * (0.55 + 0.45 * k)
                static = 0.92 * sm((f - PHONE_STATIC[0] - i) / (PHONE_STATIC[1] - PHONE_STATIC[0]))
                s.put(f, edge(f, PHONE_LEFT[n], w, 0) - w / 2 - (1 - k) * 0.35 * w, PHONE_LEFT[n], w, loop(f, i), static, 1, seed(f, i), 0.05 * math.sin(f / 9 + i * 2))
        for i, (y, w0) in enumerate(PHONE_RIGHT):
            s = sprite(f"Bubble_phone_static{i}", KINDS[i], L, i, depth)
            for f in range(f0 + 1 + i * PHONE_STAGGER, f1 + 1):
                k = closing(f, f0 + 1 + i * PHONE_STAGGER, i + 3)
                w = w0 * ASPECT * (0.55 + 0.45 * k)
                s.put(f, edge(f, y, w, 1) + w / 2 + (1 - k) * 0.6 * w, y, w, loop(f, i), 1, 1, seed(f, i + 9), 0.05 * math.sin(f / 9 + i * 2))

    # ---------- jolt: pure static, then the horn ----------
    if "jolt" in lens:
        L, (f0, f1) = lens["jolt"], JOLT
        fx, fy, fr = face = _face(L, eyes[HORN - 1], HORN, 0.14)
        slot = {n: (SQUEEZE_SLOTS[n][0] * ASPECT, SQUEEZE_SLOTS[n][1]) for n in KINDS}
        width = {n: SQUEEZE_SLOTS[n][3] * 0.95 for n in KINDS}
        pos = _relax({n: list(p) for n, p in slot.items()}, width, [face], slot, rounds=60)
        report["jolt face overlap"] = round(_blocked(pos, width, [face]), 4)
        rnd = random.Random(750)
        for i, n in enumerate(KINDS):
            s = sprite(f"Bubble_jolt_{n}", n, L, i)
            for f in range(f0, min(HORN + BURST, f1 + 1)):
                t = (f - HORN + 1) / BURST
                if t <= 0:
                    s.put(f, *pos[n], width[n] * ASPECT * (0.97 - 0.05 * (f - f0)), loop(f, i), 0.95, 1, f * 37 % 997 / 997)
                else:  # blown up and away from his head
                    k = 1 - (1 - t) ** 2
                    dx, dy = pos[n][0] - fx, pos[n][1] - fy
                    s.put(f, pos[n][0] + dx * 0.45 * k, pos[n][1] + dy * 0.45 * k, width[n] * ASPECT * (1 + 0.35 * k), loop(f, i), 1, (1 - t) ** 1.3, f * 37 % 997 / 997)
            for j in range(6):
                d = sprite(f"Bubble_jolt_{n}_crumb{j}", "dot", L, 7 + (i * 6 + j) * 0.2)
                a, speed, size = (j + rnd.random()) / 6 * math.tau, rnd.uniform(0.07, 0.17), rnd.uniform(0.010, 0.030)
                rx, life = width[n] * ASPECT * 0.42, rnd.randint(9, 14)
                away = 0.12 if pos[n][0] > fx else -0.12
                for f in range(HORN, min(HORN + life, f1 + 1)):
                    t = (f - HORN) / life
                    k = 1 - (1 - t) ** 2.2
                    x, y = pos[n][0] + math.cos(a) * (rx + speed * k) + away * k, pos[n][1] + math.sin(a) * (rx * SQUASH + speed * k) + 0.05 * t * t
                    if math.hypot(x - fx, (y - fy) / SQUASH) > fr:
                        d.put(f, x, y, size * (1 - t) ** 0.7)

    made = [s.finish() for s in sprites]
    print("BUBBLES", sum(o is not None for o in made), "planes", report)
    return col


if __name__ == "__main__":
    make_images()
    names = sorted(x for x in os.listdir(TEX) if x.startswith("bubble_"))
    print(names, round(sum(os.path.getsize(os.path.join(TEX, x)) for x in names) / 1e6, 2), "MB")
