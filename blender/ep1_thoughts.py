"""His anxious thoughts, drawn over the finished frames: bouncy clouds that crowd him, open into the office and close again.

  python3 ep1_thoughts.py <street frames> <office frames> <out.mp4> [size, 1 = 1080x1920] [first-last]
  python3 ep1_thoughts.py plan        -> how the film runs, frame by frame counts

Street frames keep their old numbers (1-795 without the flash slots), office frames theirs (1001 ...).
The film is longer than the street: see sequence().
"""
import math
import os
import random
import subprocess
import sys
from multiprocessing import get_context

import numpy as np
from PIL import Image, ImageDraw

from bubbles import CELLS, CH, COLS, CW, TEX, boil
from ep1_shots import HORN, OFFICE, OFFICE_IN, OFFICE_OUT, SPAN, STREET, TAPS

KINDS = ("peers", "clock", "star", "laptop", "wallet", "leaf", "heart")
INK, CREAM = (23, 18, 28), (240, 234, 222)
RATIO = 16 / 9  # frame height in frame widths; all positions and sizes are in frame widths

# ---------- the plan: edit here ----------
# (thought, first frame, last frame, [(frame, x, y, width), ...]) x and y are parts of the frame, width too
SHOTS = {
    "squeeze": (SPAN["2a Squeeze"], [
        ("peers", 124, 255, [(124, .34, .22, .36), (200, .27, .20, .42), (240, .25, .24, .48), (255, .30, .30, .52)]),
        ("clock", 156, 255, [(156, .74, .20, .32), (220, .78, .19, .40), (255, .76, .24, .48)]),
        ("star", 180, 255, [(180, .17, .37, .34), (240, .15, .40, .44), (255, .20, .42, .48)]),
        ("laptop", 198, 255, [(198, .83, .37, .34), (240, .80, .39, .42), (255, .70, .38, .46)]),
        ("heart", 212, 255, [(212, .52, .16, .30), (240, .50, .17, .42), (255, .50, .23, .48)]),
        ("wallet", 224, 255, [(224, .14, .55, .28), (255, .20, .56, .42)]),
        ("leaf", 234, 255, [(234, .86, .54, .22), (255, .76, .55, .32)])]),
    "pov": (SPAN["2b POV"], [
        ("laptop", 274, 304, [(274, .50, .42, .44), (288, .28, .32, .38), (304, .10, .26, .34)]),
        ("peers", 286, 326, [(286, .84, .26, .32), (326, .72, .34, .40)]),
        ("clock", 306, 352, [(306, .14, .44, .32), (352, .24, .36, .38)]),
        ("wallet", 332, 384, [(332, .82, .22, .32), (384, .74, .30, .42)]),
        ("star", 344, 408, [(344, .16, .26, .32), (385, .30, .30, .46), (408, .46, .40, .52)]),
        ("heart", 360, 408, [(360, .52, .16, .30), (408, .62, .20, .44)]),
        ("leaf", 374, 408, [(374, .88, .50, .22), (408, .80, .52, .30)]),
        ("clock", 384, 408, [(384, .12, .55, .30), (408, .18, .58, .40)])]),
    "above": (SPAN["3 Giants"], [  # he looks up and they hang over him, bigger than the buildings
        ("star", 433, 462, [(433, .50, .42, .46), (448, .20, .40, .40), (462, -.10, .40, .36)]),
        ("peers", 446, 522, [(446, .30, -.02, .46), (480, .26, .15, .62), (522, .28, .26, .74)]),
        ("clock", 455, 522, [(455, .80, -.02, .42), (490, .80, .15, .56), (522, .78, .24, .64)]),
        ("heart", 465, 522, [(465, .52, .02, .46), (500, .52, .34, .66), (522, .55, .44, .78)]),
        ("wallet", 474, 522, [(474, .14, .30, .36), (522, .16, .52, .56)]),
        ("laptop", 482, 522, [(482, .88, .34, .36), (522, .86, .50, .56)]),
        ("leaf", 492, 522, [(492, .50, .60, .24), (508, .50, .62, .34), (522, .50, .56, .40)])]),
    "calm": ((547, 575), [
        ("leaf", 547, 566, [(547, .50, .40, .36), (556, .70, .24, .26), (566, .80, .16, .16)])]),
    "phone": ((640, 675), [
        ("heart", 640, 675, [(640, .16, .22, .34), (675, .22, .26, .48)]),
        ("clock", 643, 675, [(643, .86, .16, .30), (675, .80, .20, .44)]),
        ("wallet", 646, 675, [(646, .10, .46, .28), (675, .12, .52, .40)]),
        ("star", 649, 675, [(649, .52, .10, .28), (675, .52, .13, .42)]),
        ("laptop", 652, 675, [(652, .92, .36, .24), (675, .92, .40, .32)]),
        ("leaf", 655, 675, [(655, .12, .70, .20), (675, .14, .74, .30)]),
        ("peers", 652, 675, [(652, .84, .80, .32), (664, .76, .76, .42), (675, .60, .60, .50)])]),
    "jolt": ((748, 795), [(k, 748, HORN + i % 3, [(748, x, y, w)]) for i, (k, x, y, w) in enumerate((
        ("peers", .24, .24, .50), ("clock", .78, .22, .46), ("star", .16, .44, .44), ("laptop", .84, .43, .42), ("heart", .51, .17, .46), ("wallet", .20, .62, .38), ("leaf", .82, .62, .30)))]),
}
OPENS = {"Flash 1": ("squeeze", "laptop"), "Flash 2": ("pov", "star"), "Flash 3": ("above", "leaf"), "Flash 4": ("phone", "peers")}  # the bubble each flashback lives in
CLOSES = {"Flash 1": ("pov", "laptop"), "Flash 2": ("above", "star"), "Flash 3": ("calm", "leaf")}
SHUTTER = (3, 4, 5)  # of six steps in a frame
FEAR = [(121, .25), (200, .6), (255, 1), (274, .45), (408, 1), (433, .5), (522, 1), (547, .3), (566, .2), (640, .7), (675, 1.1), (748, 1)]  # how wild they bounce
STATIC = [(121, 0), (225, 0), (255, .30), (274, 0), (370, 0), (408, .25), (433, 0), (490, 0), (522, .30), (547, 0), (640, 0), (656, .05), (675, .75), (747, .75), (748, .95)]
line = lambda rows, f: float(np.interp(f, [r_[0] for r_ in rows], [r_[1] for r_ in rows]))


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- motion
class Bubble:
    def __init__(self, kind, a, b, path, seed):
        self.kind, self.a, self.b, self.path = kind, a, b, path
        self.r = random.Random(seed)
        x, y, w = self.want(a)
        self.p, self.v = np.array([x, y * RATIO]), np.zeros(2)
        self.size, self.dsize = 0.0, 0.0   # pops up from nothing and overshoots
        self.sq, self.dsq = 0.0, 0.0       # + wide and flat, - tall and thin
        self.turn, self.dturn = 0.0, 0.0
        self.jump, self.djump, self.wait = 0.0, 0.0, self.r.uniform(2, 9)
        self.loop = self.r.uniform(0, 8)

    def want(self, f):
        t = [q[0] for q in self.path]
        return [float(np.interp(f, t, [q[i] for q in self.path])) for i in (1, 2, 3)]


def simulate(first, last, plan, seed):
    """One shot. Returns {frame: [bubble dict, ...]}: soft balls on springs that hop, bump into each other and wobble."""
    todo = [Bubble(k, a, b, path, seed * 31 + i) for i, (k, a, b, path) in enumerate(plan)]
    for o in todo:
        if o.a == first and seed != 1:  # already there when the shot opens
            o.size = 1.0
    out, sub, dt = {}, 6, 1 / 30 / 6
    seeds = random.Random(seed)
    beat = 0.0
    for f in range(first, last + 1):
        fear = line(FEAR, f)
        beat += (1.35 + 1.1 * fear) / 30       # heartbeats a second
        thump = beat >= 1
        beat -= thump
        on = [o for o in todo if o.a <= f]
        out[f] = []
        speck = [seeds.randrange(1 << 30) for _ in todo] if (f - first) % 2 == 0 else speck  # static holds for two frames
        for step in range(sub):
            for i, o in enumerate(on):
                x, y, w = o.want(f)
                o.w = w
                o.dsize += (190 * (1 - o.size) - 11 * o.dsize) * dt
                o.size += o.dsize * dt
                force = 75 * (np.array([x, y * RATIO]) - o.p) - 6.5 * o.v
                # its own hop: squash, leap, land, squash
                o.djump -= 5.2 * dt
                o.jump += o.djump * dt
                if o.jump <= 0:
                    if o.djump < -0.05:
                        o.dsq += min(9.0, 6.5 * -o.djump)
                        o.dturn += o.r.uniform(-1, 1) * 1.2
                    o.jump, o.djump = 0.0, 0.0
                    o.wait -= dt * 30
                    if o.wait <= 0:
                        o.djump = (0.42 + 0.34 * fear) * o.r.uniform(0.8, 1.15)
                        o.dsq -= 5.0
                        o.wait = o.r.uniform(0.5, 5.0 - 3.5 * min(1, fear))
                for q in on[:i]:
                    if not hasattr(q, "w"):
                        continue
                    d = (o.p - [0, o.jump]) - (q.p - [0, q.jump])
                    d[1] /= 0.80
                    far = float(np.linalg.norm(d)) + 1e-6
                    room = 0.40 * (o.w * o.size + q.w * q.size)
                    if far < room:                       # bump: both fly apart and flatten
                        n, deep = d / far, (room - far) / room
                        push = 30 * deep * n
                        force += push
                        q.v -= push * dt
                        flat = 26 * deep * (abs(n[1]) - abs(n[0]))
                        o.dsq += flat * dt * 6
                        q.dsq += flat * dt * 6
                o.v += force * dt
                o.p = o.p + o.v * dt
                o.dsq += (-260 * o.sq - 9 * o.dsq) * dt
                o.sq += o.dsq * dt
                o.dturn += (-90 * o.turn - 6 * o.dturn + 5 * o.v[0]) * dt
                o.turn += o.dturn * dt
            if step in SHUTTER:  # a few moments while the shutter is open
                late = (step + 1) / sub - 1
                out[f].append([dict(kind=o.kind, x=float(o.p[0]), y=float(o.p[1] - o.jump), w=float(max(0, o.w * o.size)), sx=1 + s_, sy=1 / (1 + s_), turn=14 * math.tanh(math.degrees(o.turn) / 14),
                                    cell=int(o.loop * CELLS / 8) % CELLS, noise=line(STATIC, f + late), burst=min(1, max(0, f + late - o.b) / 6), seed=speck[todo.index(o)])
                               for o in on if f - o.b <= 6 for s_ in [0.25 * math.tanh(o.sq / 0.25)]])
        for o in on:
            o.loop += 0.26 + 0.12 * fear
        if thump:
            for o in on:
                o.dsize += 1.6 + 1.6 * fear
                o.dsq += 2.0
    return out


def all_motion():
    m = {}
    for i, (name, ((a, b), plan)) in enumerate(SHOTS.items()):
        m[name] = simulate(a, b, plan, i + 1)
    return m


# ---------------------------------------------------------------- order of the film
def sequence():
    """[(street frame or None, office frame or None, flash name, 'in' / 'full' / 'out', step)]"""
    out = []
    for name, _, slot in STREET:
        a, b = SPAN[name]
        if slot is None:
            out += [[f, None, None, None, 0] for f in range(a, b + 1)]
            continue
        g0, g1 = OFFICE[name]
        for i in range(OFFICE_IN):
            out[i - OFFICE_IN][1:] = [g0 + i, name, "in", i]
        out += [[None, g, name, "full", 0] for g in range(g0 + OFFICE_IN, g1 - OFFICE_OUT[name] + 1)]
        out += [["next", g1 - OFFICE_OUT[name] + 1 + i, name, "out", i] for i in range(OFFICE_OUT[name])]
    film, i = [], 0
    while i < len(out):  # the closing frames lie over the street that follows
        if out[i][0] == "next":
            n = 1
            while out[i + n][0] == "next":
                n += 1
            for k in range(n):
                street, over = out[i + n + k], out[i + k]
                film.append([street[0], *over[1:]])
            i += 2 * n
        else:
            film.append(out[i])
            i += 1
    return film


# ---------------------------------------------------------------- drawing
def cloud(size, cx, cy, w, sx=1.0, sy=1.0, k=0):
    """Outer and inner mask of a cloud at any size, sharp however big it gets."""
    masks = []
    r0 = [boil(i, k * 8 / CELLS) for i in range(11)]
    u = w / 256
    for grow in (5, -1.5):
        m = Image.new("L", size, 0)
        d = ImageDraw.Draw(m)

        def dot(x, y, r, ry=None):
            ry = ry or r
            x, y = cx + (x - 128) * u * sx, cy + (y - 100) * u * sy
            d.ellipse([x - r * u * sx, y - ry * u * sy, x + r * u * sx, y + ry * u * sy], fill=255)
        for i in range(11):
            a = i / 11 * math.tau
            dot(128 + math.cos(a) * 90, 100 + math.sin(a) * 60, 28 + r0[i] + grow)
        dot(128, 100, 100 + grow, 70 + grow)
        masks.append(m)
    return masks


SHEET = {}


def sheets(W):
    """All drawings, once, before the workers start, at the size that suits the film."""
    small = 2 if W < 700 else 1
    for kind in (*KINDS, "inside"):
        im = Image.open(os.path.join(TEX, f"bubble_{kind}.png"))
        SHEET[kind] = [im.crop((c % COLS * CW, c // COLS * CH, c % COLS * CW + CW, c // COLS * CH + CH)).resize((CW // small, CH // small), Image.LANCZOS) for c in range(CELLS)]


def ready(W):
    """A worker that did not inherit the drawings loads them itself."""
    if not SHEET:
        sheets(W)


def draw(im, b, W):
    """One bubble onto the frame, placed to a fraction of a pixel so slow drifts do not tick."""
    w = b["w"] * W
    if b["burst"] > 0:
        w *= 1 + 0.55 * b["burst"]
    if w < 3:
        return
    s = SHEET[b["kind"]][b["cell"]]
    n = min(1.0, b["noise"] + b["burst"])
    sw, sh = s.size
    if n > 0.01:
        a = np.asarray(s).copy()
        rng = np.random.default_rng(b["seed"])
        block = 16 * sw // CW
        gy, gx = sh // block + 1, sw // block + 1
        big = lambda m: m.repeat(block, 0).repeat(block, 1)[:sh, :sw]
        on = big(rng.random((gy, gx)) < n * 0.92) & (np.asarray(SHEET["inside"][b["cell"]]) > 128)
        a[on, :3] = big(rng.choice(np.array([18, 60, 130, 205, 245], np.uint8), (gy, gx)))[on][:, None]
        if b["burst"] > 0:  # blown to bits
            a[big(rng.random((gy, gx)) < b["burst"] ** 0.7), 3] = 0
        s = Image.fromarray(a)
    kx, ky = w * b["sx"] / sw, w * CH / CW * b["sy"] / sh
    while kx < 0.5 and s.width > 32:  # clean when small
        s = s.reduce(2)
        kx, ky = kx * 2, ky * 2
    sw, sh = s.size
    c, d = math.cos(math.radians(b["turn"])), math.sin(math.radians(b["turn"]))
    hw, hh = (abs(c) * sw * kx + abs(d) * sh * ky) / 2 + 1, (abs(d) * sw * kx + abs(c) * sh * ky) / 2 + 1
    cx, cy = b["x"] * W, b["y"] * W
    x0, y0, x1, y1 = max(0, int(cx - hw)), max(0, int(cy - hh)), min(im.width, int(cx + hw) + 1), min(im.height, int(cy + hh) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    ox, oy = x0 - cx, y0 - cy
    m = (c / kx, -d / kx, sw / 2 + (c * ox - d * oy) / kx, d / ky, c / ky, sh / 2 + (d * ox + c * oy) / ky)
    p = s.transform((x1 - x0, y1 - y0), Image.AFFINE, m, Image.BICUBIC)
    im.paste(p, (x0, y0), p)


FULL = 2.9     # cloud width, in frame widths, at which it covers the whole frame
PUSH = 0.55    # flying into a bubble the street comes along by this much
ROOM = 1.08    # size the office settles at, in frames: a little over, so it can glide into place


def room_size(w):
    """Size of the office inside a cloud w wide. Grows with the cloud and eases into ROOM; it never stops dead or turns back."""
    return ((1.3 * w) ** -6 + ROOM ** -6) ** (-1 / 6)


def closer(im, k, cx=0.5, cy=0.5):
    """The picture enlarged k times round a point given in parts of the frame."""
    if k < 1.0005:
        return im
    W, H = im.size
    w, h = W / k, H / k
    x, y = min(max(cx * W * (1 - 1 / k), 0), W - w), min(max(cy * H * (1 - 1 / k), 0), H - h)
    return im.resize((W, H), Image.BICUBIC, box=(x, y, x + w, y + h))


def moment(street, room, bubbles, window, late, W, H):
    """The film at one instant; late runs from -1 to 0 inside the frame."""
    if window is None:
        im = street.copy()
        for b in bubbles:
            draw(im, b, W)
        return im
    kind, mode, i, n = window
    hero = next((b for b in bubbles if b["kind"] == kind), None) or dict(kind=kind, x=.5, y=.45 * RATIO, w=.4, sx=1, sy=1, turn=0, cell=0, noise=0, burst=0, seed=1)
    if mode == "in":  # speeds up all the way through
        t = (i + 1 + late) / n
        g = t ** 1.25
    else:             # already moving on its first frame, lands softly in the bubble's own bounce
        t = (i + 1 + late) / n
        g = (1 - t) ** 1.25
    push, calm_ = 1 + PUSH * g, 1 - g
    x0, y0 = hero["x"], hero["y"]
    im = closer(street, push, x0, y0 / RATIO)
    fx, fy = min(max(x0, 0), 1), min(max(y0, 0), RATIO)
    for b in bubbles:
        if b is not hero:
            draw(im, {**b, "x": fx + (b["x"] - fx) * push, "y": fy + (b["y"] - fy) * push, "w": b["w"] * push, "noise": b["noise"] * calm_}, W)
    w = hero["w"] * (FULL / hero["w"]) ** g
    go = ease(g ** 0.6 / 0.8)
    cx, cy = x0 + (0.5 - x0) * go, y0 + (RATIO / 2 - y0) * go
    show = ease((t if mode == "in" else 1 - t) / 0.28)  # the drawing gives way to the real room
    calm = 1 - g
    shape = dict(sx=1 + (hero["sx"] - 1) * calm, sy=1 + (hero["sy"] - 1) * calm)
    if show < 1:
        draw(im, {**hero, **shape, "x": cx, "y": cy, "w": w, "turn": hero["turn"] * calm}, W)
    if show > 0:
        outer, inner = cloud((W, H), cx * W, cy * W, w * W, shape["sx"], shape["sy"], hero["cell"])
        part = room_size(w)
        ox, oy = cx, cy
        if part >= 1:  # wider than the frame: keep every edge covered
            ox = min(max(cx, 1 - part / 2), part / 2)
            oy = min(max(cy, RATIO * (1 - part / 2)), RATIO * part / 2)
        k = 1 / part
        r = room.transform((W, H), Image.AFFINE, (k, 0, W / 2 - ox * W * k, 0, k, H / 2 - oy * W * k), Image.BICUBIC, fillcolor=CREAM)
        top = im.copy()
        top.paste(INK, mask=outer)
        top.paste(r, mask=inner)
        im = Image.blend(im, top, show) if show < 1 else top
    return im


def frame(job):
    """Compose one film frame. job: (street path, office path, bubbles at each moment, window or None, how far the office still moves in, size)"""
    street, office, moments, window, near, (W, H) = job

    def load(p):
        im = Image.open(p).convert("RGB")
        return im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS)
    room = load(office) if office else None
    if not street:
        return closer(room, near).tobytes()
    street = load(street)
    if not moments and window is None:
        return street.tobytes()
    moments = moments or [[]] * len(SHUTTER)
    if not any(moments) and window is None:
        return street.tobytes()
    add = np.zeros((H, W, 3), np.uint16)
    if window:  # everything flies: many moments, or the edges show up as separate lines
        n = 11
        for k in range(n):
            late = -0.5 + 0.5 * k / (n - 1)
            add += np.asarray(moment(street, room, moments[min(len(moments) - 1, k * len(moments) // n)], window, late, W, H))
    else:
        n = len(SHUTTER)
        for step, bubbles in zip(SHUTTER, moments):
            add += np.asarray(moment(street, room, bubbles, window, (step + 1) / 6 - 1, W, H))
    return ((add + n // 2) // n).astype(np.uint8).tobytes()


def jobs(street, office, size):
    motion = all_motion()
    where = {f: motion[name][f] for name in motion for f in motion[name]}
    out = []
    for f, g, name, mode, i in sequence():
        window, near = None, 1.0
        if g:
            near = ROOM
        if mode == "in":
            window = OPENS[name][1], "in", i, OFFICE_IN
        elif mode == "out":
            window = CLOSES[name][1], "out", i, OFFICE_OUT[name]
        out.append((f and f"{street}/{f:04d}.png", g and f"{office}/{g:04d}.png", where.get(f, []), window, near, size))
    return out


def main():
    film = sequence()
    if sys.argv[1] == "plan":
        print("FILM", len(film), "frames, %.1f s" % (len(film) / 30))
        for name in OFFICE:
            at = [k + 1 for k, r in enumerate(film) if r[2] == name]
            print(name, "film frames", at[0], "-", at[-1], "= %.1f s" % (len(at) / 30))
        return
    street, office, out = sys.argv[1:4]
    k = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
    size = int(1080 * k) // 2 * 2, int(1920 * k) // 2 * 2
    todo = jobs(street, office, size)
    if len(sys.argv) > 5:
        a, b = map(int, sys.argv[5].split("-"))
        todo = todo[a - 1:b]
    missing = sorted({p for j in todo for p in j[:2] if p and not os.path.exists(p)})
    assert not missing, f"{len(missing)} frames missing, first {missing[:3]}"
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % size, "-r", "30", "-i", "-", "-threads", "3", "-c:v", "libx264", "-crf", "17", "-preset", "medium" if k == 1 else "veryfast",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    sheets(size[0])
    way = os.environ.get("POOL") or ("fork" if sys.platform.startswith("linux") else "spawn")  # Windows and Mac start workers from nothing
    with get_context(way).Pool(3, initializer=ready, initargs=(size[0],)) as pool:
        for raw in pool.imap(frame, todo, chunksize=2):
            ff.stdin.write(raw)
    ff.stdin.close()
    assert ff.wait() == 0
    print("WROTE", out, len(todo), "frames")


if __name__ == "__main__":
    main()
