"""Step 2 of the nganya art: paints the livery atlases used by nganya.py. Plain Python with PIL, numpy, pycairo.

    python3 textures/make_liveries.py [name ...]

Atlas: 10 m x 10 m of paint, panels placed as in nganya.UV_ATLAS. All drawing is in metres. On the sides, s is the
distance from the FRONT of the vehicle and z the height; the right side is the mirrored design with unmirrored text.
Layers stay separate: fleet colours (sacco), art (mural), names (nganya name, sacco name).
"""
import cairo, math, os, random, sys
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")
ATLAS = {"L": (.2, 6.8), "R": (.2, 3.5), "F": (.2, .1), "B": (3.0, .1), "T": (5.8, .1), "V": (.2, 6.30), "W": (3.0, 6.30)}
HEAVY, SCRIPT, SLAB, WIDE = "Roboto Black", "Z003", "URW Bookman", "URW Gothic"
rgb = lambda c: tuple(v / 255 for v in c)
INK, WHITE, CREAM = (14, 14, 22), (246, 244, 238), (255, 226, 168)


class Art:
    def __init__(self, size, L, W):
        self.size, self.L, self.W = size, L, W
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
        self.c = cairo.Context(self.surf)
        self.c.set_antialias(cairo.ANTIALIAS_BEST)

    def panel(self, tag):
        """Origin at the panel's lower left as seen from outside, y up, metres (sides: x = s, mirrored on R)."""
        c, k = self.c, self.size / 10
        c.reset_clip()
        c.identity_matrix()
        u, v = ATLAS[tag]
        w, h = {"L": (self.L, 3), "R": (self.L, 2.76), "F": (self.W, 3), "B": (self.W, 3), "T": (self.W, self.L * .34),
                "V": (2.4, .62), "W": (2.4, .32)}[tag]
        c.translate(u * k, self.size - v * k)
        c.scale(k, -k)
        c.rectangle(-.1, 0, w + .2, h)
        c.clip()
        self.flip = tag == "R"
        self.base = c.get_matrix()
        if self.flip:
            c.translate(self.L, 0)
            c.scale(-1, 1)
        if tag in "FBVW":
            c.translate(w / 2, 0)      # x = 0 on the centre line
            self.base = c.get_matrix()
        return self

    # --- primitives
    def fill(self, col, a=1.0):
        self.c.set_source_rgba(*rgb(col), a)
        self.c.fill()

    def rect(self, x, z, w, h, col, a=1.0):
        self.c.rectangle(x, z, w, h)
        self.fill(col, a)

    def poly(self, pts, col, a=1.0, line=None, lw=.03):
        c = self.c
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        c.close_path()
        c.set_source_rgba(*rgb(col), a)
        if line:
            c.fill_preserve()
            c.set_line_join(cairo.LINE_JOIN_MITER)
            c.set_source_rgb(*rgb(line))
            c.set_line_width(lw)
            c.stroke()
        else:
            c.fill()

    def curve(self, p0, segs):
        self.c.move_to(*p0)
        for s in segs:
            (self.c.curve_to if len(s) == 6 else self.c.line_to)(*s)

    def stroke(self, col, lw, a=1.0):
        self.c.set_line_cap(cairo.LINE_CAP_ROUND)
        self.c.set_line_join(cairo.LINE_JOIN_ROUND)
        self.c.set_source_rgba(*rgb(col), a)
        self.c.set_line_width(lw)
        self.c.stroke()

    def circle(self, x, z, r, col, a=1.0):
        self.c.new_sub_path()
        self.c.arc(x, z, r, 0, 2 * math.pi)
        self.fill(col, a)

    def splash(self, x, z, r, col, seed, spikes=15, drops=26):
        rnd, c = random.Random(seed), self.c
        pts = []
        for i in range(spikes * 2):
            t = math.pi * i / spikes
            q = r * (rnd.uniform(.85, 1.45) if i % 2 else rnd.uniform(.5, .66))
            pts.append((x + q * math.cos(t), z + q * math.sin(t) * .85))
        n = len(pts)
        mid = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        c.move_to(*mid(pts[-1], pts[0]))
        for i in range(n):
            p, m = pts[i], mid(pts[i], pts[(i + 1) % n])
            q = c.get_current_point()
            c.curve_to(q[0] + (p[0] - q[0]) * .8, q[1] + (p[1] - q[1]) * .8, m[0] + (p[0] - m[0]) * .8, m[1] + (p[1] - m[1]) * .8, *m)
        self.fill(col)
        for _ in range(drops):
            t, q = rnd.uniform(0, 6.283), r * rnd.uniform(1.0, 1.9)
            self.circle(x + q * math.cos(t), z + q * math.sin(t) * .8, r * rnd.uniform(.015, .075), col)

    def drips(self, x0, x1, z, col, seed, long=.5, wide=.05):
        """Paint running down from the line z."""
        rnd, x = random.Random(seed), x0
        while x < x1:
            w = wide * rnd.uniform(.6, 1.5)
            h = long * rnd.uniform(.15, 1) ** 1.4
            self.rect(x, z - h, w, h + .02, col)
            self.circle(x + w / 2, z - h, w * .62, col)
            x += w + wide * rnd.uniform(.2, 1.6)

    def rays(self, x, z, r, n, col, a=1.0, r0=0.0, turn=0.0):
        for i in range(n):
            t, d = 2 * math.pi * i / n + turn, math.pi / n / 2
            self.poly([(x + q * math.cos(t + e), z + q * math.sin(t + e)) for q, e in ((r0, -d), (r, -d), (r, d), (r0, d))], col, a)

    def halftone(self, x0, z0, x1, z1, col, step=.055, down=True, a=1.0):
        nz = int((z1 - z0) / step)
        for j in range(nz):
            k = j / max(1, nz - 1)
            r = step * .62 * ((1 - k) if down else k)
            for i in range(int((x1 - x0) / step) + 1):
                if r > .003:
                    self.circle(x0 + (i + .5 * (j % 2)) * step, z0 + j * step, r, col, a)

    def brush(self, p, q, w, col, seed):
        """Dry brush slash from p to q."""
        rnd = random.Random(seed)
        d = math.dist(p, q)
        nx, nz = -(q[1] - p[1]) / d, (q[0] - p[0]) / d
        n = 16
        for i in range(n):
            o = (i / (n - 1) - .5) * w
            a, b = rnd.uniform(-.05, .05), rnd.uniform(-.14, .10)
            self.c.move_to(p[0] + nx * o + (q[0] - p[0]) * a, p[1] + nz * o + (q[1] - p[1]) * a)
            self.c.line_to(p[0] + nx * o * .8 + (q[0] - p[0]) * (1 + b), p[1] + nz * o * .8 + (q[1] - p[1]) * (1 + b))
            self.stroke(col, w / n * rnd.uniform(1.0, 1.7))

    def bolt(self, x, z, h, col, line=INK):
        self.poly([(x + a * h, z + b * h) for a, b in ((.10, .5), (-.22, -.06), (-.02, -.02), (-.14, -.5), (.24, .10), (.04, .08), (.26, .5))], col, 1, line, h * .05)

    def star(self, x, z, r, col, n=5, k=.42, line=None):
        self.poly([(x + (r if i % 2 == 0 else r * k) * math.sin(math.pi * i / n), z + (r if i % 2 == 0 else r * k) * math.cos(math.pi * i / n))
                   for i in range(2 * n)], col, 1, line, r * .12)

    def crown(self, x, z, w, col, line=INK):
        h = w * .55
        self.poly([(x - w / 2, z), (x + w / 2, z), (x + w * .60, z + h), (x + w * .26, z + h * .45), (x, z + h * 1.2), (x - w * .26, z + h * .45), (x - w * .6, z + h)],
                  col, 1, line, w * .05)
        for a, b in ((-.6, 1), (0, 1.2), (.6, 1)):
            self.circle(x + a * w, z + b * h, w * .06, line)

    def speaker(self, x, z, r, a, b):
        for k, col in ((1.0, INK), (.93, a), (.84, INK), (.76, b), (.68, INK), (.62, (40, 42, 60)), (.34, INK), (.29, a), (.15, WHITE)):
            self.circle(x, z, r * k, col)

    def hazard(self, x0, z0, x1, z1, lean=1):
        c = self.c
        c.save()
        c.rectangle(x0, z0, x1 - x0, z1 - z0)
        c.clip()
        self.rect(x0, z0, x1 - x0, z1 - z0, (236, 196, 20))
        h, w = z1 - z0, .075
        x = x0 - h - w
        while x < x1 + h:
            self.poly([(x, z0), (x + w, z0), (x + w + lean * h, z1), (x + lean * h, z1)], (206, 24, 26))
            x += 2 * w
        c.restore()

    def skyline(self, x0, x1, z, h, col, seed, lit=None):
        rnd, x = random.Random(seed), x0
        while x < x1:
            w, k = rnd.uniform(.10, .26), rnd.uniform(.3, 1) * h
            self.rect(x, z, w, k, col)
            if rnd.random() < .3:
                self.rect(x + w * .45, z + k, w * .1, h * .22, col)
            elif rnd.random() < .4:
                self.poly([(x, z + k), (x + w, z + k), (x + w, z + k + w * .5)], col)
            if lit:
                for i in range(int(w / .04)):
                    for j in range(int(k / .05)):
                        if rnd.random() < .4:
                            self.rect(x + .012 + i * .04, z + .015 + j * .05, .018, .022, lit)
            x += w * rnd.uniform(.8, 1.05)

    # --- lettering (always readable, also on the mirrored side)
    def _glyphs(self, text, font, slant, bold):
        c = self.c
        c.save()
        c.identity_matrix()
        c.select_font_face(font, slant, bold)
        c.set_font_size(200)
        out, x = [], 0
        for ch in text:
            c.new_path()
            c.text_path(ch)
            c.set_tolerance(.4)
            out.append((x, c.text_extents(ch).x_advance, [(t, [p for p in pts]) for t, pts in c.copy_path_flat()]))
            x += c.text_extents(ch).x_advance
        c.new_path()
        cap = c.text_extents("H").height
        c.restore()
        return out, x, cap

    def _place(self, x):
        self.c.save()
        self.c.set_matrix(self.base)
        return self.L - x if self.flip else x

    def text(self, word, x, z, w, h, col, font=HEAVY, italic=False, outline=None, ow=.02, track=0.0, bold=True, drop=None):
        """Plain sign-writing: word fitted into a w x h box (caps height) centred at x, z. w=None keeps proportions."""
        g, tw, cap = self._glyphs(word, font, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                                  cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
        tw += track * cap * (len(word) - 1)
        sz = h / cap
        sx = w / tw if w else sz
        x = self._place(x)
        def path(dx=0, dz=0):
            for i, (gx, adv, segs) in enumerate(g):
                for t, p in segs:
                    if t == cairo.PATH_CLOSE_PATH:
                        self.c.close_path()
                    else:
                        q = (x + dx + (p[0] + gx + i * track * cap - tw / 2) * sx, z + dz - h / 2 - p[1] * sz)
                        (self.c.move_to if t == cairo.PATH_MOVE_TO else self.c.line_to)(*q)
        if drop:
            path(ow * 1.2, -ow * 1.2)
            self.c.set_source_rgb(*rgb(drop))
            self.c.fill_preserve()
            self.stroke(drop, ow * 2)
        if outline:
            path()
            self.stroke(outline, ow * 2)
        path()
        self.fill(col)
        self.c.restore()

    def graffiti(self, word, x, z, w, h, top, bottom, line=INK, halo=WHITE, block=(120, 10, 20), seed=1, arch=.18, depth=.07):
        """Own bubble-block style: fat jostling letters, extruded block, halo, two-tone fill and shine."""
        rnd = random.Random(seed)
        g, _, cap = self._glyphs(word, HEAVY, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        x = self._place(x)
        c, letters, cur = self.c, [], 0
        for gx, adv, segs in g:
            letters.append((cur, adv, segs, rnd.uniform(-.09, .09), rnd.uniform(.95, 1.16), rnd.uniform(-.05, .05)))
            cur += adv * .93
        tot = cur + g[-1][1] * .07
        sx, sz = w / tot, h / cap

        def path(i, dx=0, dz=0):
            gx, adv, segs, rot, sc, up = letters[i]
            for t, p in segs:
                if t == cairo.PATH_CLOSE_PATH:
                    c.close_path()
                    continue
                a, b = (p[0] - adv / 2) * 1.06, (-p[1] - cap / 2) * sc
                a, b = a * math.cos(rot) - b * math.sin(rot) + b * .10, a * math.sin(rot) + b * math.cos(rot)
                u = (gx + adv / 2 + a) / tot
                k = 1 + arch * (2 * abs(u - .5)) ** 2 * 1.6 - arch * .4      # taller at both ends
                q = (x + dx + (u - .5) * w, z + dz + (b * k + up * cap) * sz)
                (c.move_to if t == cairo.PATH_MOVE_TO else c.line_to)(*q)
        n, o = range(len(letters)), h * .055
        for i in n:
            path(i, 0, 0), path(i, depth * h, -depth * h * 1.3)
        self.stroke(halo, o * 4.6)
        for k in range(9):
            for i in n:
                path(i, depth * h * (1 - k / 8), -depth * h * 1.3 * (1 - k / 8))
            c.set_source_rgb(*rgb(line if k < 1 else block))
            c.fill_preserve()
            self.stroke(line if k < 1 else block, o * (2.8 if k < 1 else 2.0))
        for i in n:
            path(i)
            self.stroke(line, o * 2.2)
            path(i)
            gr = cairo.LinearGradient(0, z - h * .55, 0, z + h * .55)
            for s, col in ((0, bottom), (.46, bottom), (.54, top), (1, top)):
                gr.add_color_stop_rgb(s, *rgb(col))
            c.set_source(gr)
            c.fill()
            c.save()                                 # shine
            path(i)
            c.clip()
            path(i, h * .035, -h * .045)
            c.set_source_rgba(1, 1, 1, .75)
            c.set_line_width(o * .55)
            c.stroke()
            c.restore()
        c.restore()

    def portrait(self, who, view, x, z, h, pal, line=INK, mirror=False):
        """Posterised character, h metres tall, bottom edge at z."""
        im = portrait(who, view, pal, line)
        if mirror:
            im = im[:, ::-1]
        ih, iw = im.shape[:2]
        pre = im.astype(float)
        pre[..., :3] *= pre[..., 3:] / 255
        buf = np.ascontiguousarray(pre[..., [2, 1, 0, 3]].astype(np.uint8))
        s = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, iw, ih)
        c = self.c
        c.save()
        c.translate(x - h * iw / ih / 2, z + h)
        c.scale(h / ih, -h / ih)
        c.set_source_surface(s, 0, 0)
        c.get_source().set_filter(cairo.FILTER_BEST)
        c.paint()
        c.restore()

    def save(self, name, seed, grime=1.0):
        self.surf.flush()
        n = self.size
        a = np.ndarray((n, n, 4), np.uint8, self.surf.get_data(), strides=(self.surf.get_stride(), ) + (4, 1))[..., [2, 1, 0]].astype(np.float32)
        rs = np.random.RandomState(seed)

        def noise(cells, sx=1, sy=1):
            g = Image.fromarray((rs.rand(max(2, int(cells * sy)), max(2, int(cells * sx))) * 255).astype(np.uint8))
            return np.asarray(g.resize((n, n), Image.BICUBIC), np.float32) / 255
        z = np.zeros((n, 1), np.float32)              # height above ground of each row
        for tag in "LRFB":
            v = ATLAS[tag][1]
            r0, r1 = int(n - (v + 3.0) * n / 10), int(n - v * n / 10)
            z[max(0, r0):r1, 0] = np.linspace(3.0, 0, r1 - r0)[max(0, -r0):]
        z[z == 0] = 2
        blot, fine, streak = noise(40), noise(260), noise(420, 1, .03)
        dirt = np.clip((1.0 - z) / .75, 0, 1) ** 1.5 * (.25 + .6 * blot) + np.clip(streak - .66, 0, 1) * .5 * np.clip((2.4 - z) / 1.8, 0, 1)
        dirt = np.clip(dirt * .75 * grime, 0, .75)[..., None]
        a = a * (.93 + .10 * blot[..., None]) * (1 - dirt) + np.array([58, 48, 40], np.float32) * dirt
        chips = (fine > .93) & (blot > .62) & (z < 1.3)
        a[chips] = a[chips] * .6 + 70
        out = os.path.join(HERE, f"livery_{name}.png")
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(out, optimize=True)
        print(name, n, f"{os.path.getsize(out) / 1e6:.1f} MB")


# ---------------------------------------------------------------- portraits
_P = {}


def portrait(who, view, pal, line):
    key = (who, view, id(pal))
    if key in _P:
        return _P[key]
    lit = Image.open(os.path.join(SRC, f"{who}_{view}_lit.png")).convert("RGBA")
    ids = np.rint(np.asarray(Image.open(os.path.join(SRC, f"{who}_{view}_id.png")).convert("RGBA"))[..., 1] / 20).astype(int)
    al = np.asarray(lit)[..., 3] > 127
    tone = np.asarray(lit.convert("L").filter(ImageFilter.GaussianBlur(2.2)), np.float32)
    ids = np.where(al, np.clip(ids, 0, 12), 0)
    h, w = ids.shape
    out = np.zeros((h, w, 4), np.uint8)
    names = ["", "skin", "lips", "white", "iris", "brow", "hair", "cloth", "metal", "wrap", "bead", "lens", "pupil"]
    yy, xx = np.mgrid[0:h, 0:w]
    dots = (np.hypot((xx + (yy // 9 % 2) * 4.5) % 9 - 4.5, yy % 9 - 4.5) < 2.7)
    for i in range(1, 13):
        m = ids == i
        if not m.any():
            continue
        cols = pal[names[i]]
        cols = np.array(cols if isinstance(cols[0], tuple) else [cols], np.uint8)
        q = np.zeros((h, w), int)
        if len(cols) > 1:
            th = np.percentile(tone[m], np.linspace(0, 100, len(cols) + 1)[1:-1] * np.array([1.0, 1.0, 1.08][:len(cols) - 1]))
            for t in th:
                q += tone + np.where(dots, 7, -7) > t       # dotted edge between tones, like a spray stencil
        out[m, :3] = cols[np.clip(q, 0, len(cols) - 1)][m]
        out[m, 3] = 255
    k = ids * al
    e = np.zeros((h, w), bool)
    e[1:] |= k[1:] != k[:-1]
    e[:, 1:] |= k[:, 1:] != k[:, :-1]
    # thin separation inside, fat keyline outside
    big = Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(17))
    e = np.asarray(Image.fromarray((e * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 0
    small = np.isin(ids, (3, 4, 12))
    out[e & al & ~small] = (*line, 255)
    ring = (np.asarray(big) > 0) & ~al
    out[ring] = (*pal.get("ring", line), 255)
    _P[key] = out
    return out


SKIN = [(46, 18, 24), (120, 54, 34), (190, 102, 54), (250, 186, 112)]
PAL = {
    "shujaa": dict(skin=SKIN, lips=[(80, 24, 30), (150, 60, 50)], white=(250, 244, 230), iris=(150, 80, 20), pupil=INK, brow=INK,
                   hair=[(10, 12, 34), (28, 34, 84), (88, 100, 168)], cloth=[(90, 8, 20), (196, 22, 32), (240, 70, 50)], metal=[(150, 90, 10), (244, 186, 40), (255, 236, 150)],
                   wrap=[(120, 10, 20), (220, 28, 36)], bead=[(20, 120, 160), (240, 240, 232)], lens=[(14, 10, 18), (34, 20, 26), (84, 50, 46)], ring=WHITE),
    "vuma": dict(skin=SKIN, lips=[(150, 10, 60), (236, 40, 110)], white=(255, 252, 245), iris=(120, 60, 16), pupil=INK, brow=INK,
                 hair=[(30, 8, 62), (98, 22, 130), (226, 60, 160)], cloth=[(200, 130, 0), (250, 200, 30), (255, 240, 140)], metal=[(180, 110, 0), (255, 206, 40), (255, 245, 170)],
                 wrap=[(0, 90, 130), (0, 200, 220), (190, 250, 250)], bead=WHITE, lens=INK, ring=WHITE),
    "manze": dict(skin=SKIN, lips=[(90, 34, 34), (168, 82, 62)], white=(250, 246, 235), iris=(110, 60, 20), pupil=INK, brow=INK,
                  hair=[(16, 16, 22), (50, 50, 60)], cloth=[(20, 28, 70), (44, 64, 140), (100, 130, 210)], metal=[(170, 96, 0), (252, 190, 30), (255, 240, 160)],
                  wrap=[(150, 40, 6), (240, 96, 20), (255, 164, 60)], bead=WHITE, lens=[(10, 30, 50), (30, 120, 160), (170, 240, 250)], ring=WHITE),
}

# ---------------------------------------------------------------- the four saccos
GREY, ORANGE, NAVY = (92, 97, 110), (238, 84, 26), (24, 30, 74)
BLUE, PALE, YEL = (22, 104, 214), (214, 230, 246), (246, 200, 40)
PINK, DEEP = (228, 28, 84), (34, 38, 150)
LNAVY, RED = (26, 30, 84), (214, 24, 36)


def fleet(sacco, body, size=1400):
    """Clean company colours. body: "coach" (33-seat, 7.5 m) or "bus" (9 m)."""
    L, W, belt, top = (7.5, 2.4, 1.34, 2.26) if body == "coach" else (9.0, 2.5, 1.42, 2.38)
    A = Art(size, L, W)
    fas = (top + 2.70) / 2                    # middle of the fascia over the windows
    q = L / 7.5
    mid = (4.05 if body == "coach" else 4.55)  # clear side between the wheels
    for side in "LR":
        A.panel(side)
        if sacco == "super_metro":
            A.rect(-1, 0, 12, 3, GREY)
            A.curve((4.7 * q, .74), [(6.0 * q, .80, 6.45 * q, 1.1, 6.6 * q, 3), (12, 3), (12, 0), (4.7 * q, 0)])
            A.fill(NAVY)
            A.curve((4.3 * q, .74), [(6.0 * q, .76, 6.6 * q, 1.0, 6.75 * q, 3)])
            A.stroke(WHITE, .045)
            A.curve((5.6 * q, .74), [(6.9 * q, .8, 7.05 * q, 1.4, 7.1 * q, 3), (12, 3), (12, 0), (5.6 * q, 0)])
            A.fill(ORANGE)
            A.rect(-1, 0, 12, .74, ORANGE)
            A.rect(-1, .74, 12, .045, WHITE)
            A.text("Super Metro", mid, 1.05, None, .27, YEL, SCRIPT, outline=INK, ow=.018)
            A.text("SUPER METRO", mid + .3, fas, None, .15, WHITE, WIDE, track=.12)
        if sacco == "zuri":
            A.rect(-1, 0, 12, 3, BLUE)
            A.curve((.62 * L, .56), [(.90 * L, .56), (.965 * L, .56, .965 * L, .75, .965 * L, 1.0), (.965 * L, belt - .05), (.10 * L, belt - .05),
                                     (.24 * L, belt - .08, .25 * L, .60, .36 * L, .56)])
            A.c.close_path()
            A.c.set_source_rgb(*rgb(PALE))
            A.c.fill_preserve()
            A.stroke(INK, .05)
            A.text("ZURI", mid, .95, None, .40, BLUE, SLAB, outline=WHITE, ow=.03, track=.10, drop=(10, 40, 110))
            A.rect(-1, belt - .035, 12, .03, YEL)
            A.rect(-1, top + .02, 12, .03, YEL)
            A.text("ZURI", mid + .2, fas + .03, None, .19, WHITE, SLAB, track=.2)
        if sacco == "nicco":
            A.rect(-1, 0, 12, 3, PINK)
            A.rect(-1, 0, 12, .60, DEEP)
            A.rect(-1, .60, 12, .03, (150, 160, 240))
            A.text("NICCO", mid, 1.0, None, .27, WHITE, HEAVY, track=.12)
            A.text("MOVERS LTD", mid + .3, fas, None, .16, WHITE, HEAVY, track=.1)
        if sacco == "lopha":
            A.rect(-1, 0, 12, 3, LNAVY)
            z0 = belt - .06
            band = [(.12 * L, z0), (.23 * L, z0), (.265 * L, .92), (.55 * L, .92), (.60 * L, z0 - .02), (.99 * L, z0 - .02), (.99 * L, z0 - .26), (.66 * L, z0 - .26),
                    (.61 * L, .62), (.24 * L, .62), (.20 * L, z0 - .26)]
            A.poly(band, WHITE, 1, RED, .06)
            for k in range(3):
                x = .70 * L + k * .24
                A.poly([(x, .42), (x + .13, .42), (x + .40, z0 - .32), (x + .27, z0 - .32)], RED)
            A.drips(.02 * L, .16 * L, belt + .02, RED, 5, .55, .055)
            A.text("LOPHA", mid - .05, .77, None, .20, LNAVY, HEAVY, italic=True, track=.1)
            A.text("LOPHA", mid + .2, fas, None, .19, WHITE, HEAVY, italic=True, track=.14)
            A.rect(-1, 0, 12, .42, RED)
    base, skirt, name = {"super_metro": (GREY, ORANGE, "Super Metro"), "zuri": (BLUE, BLUE, "ZURI"), "nicco": (PINK, DEEP, "NICCO"),
                         "lopha": (LNAVY, RED, "LOPHA")}[sacco]
    font, it = {"super_metro": (SCRIPT, False), "zuri": (SLAB, False), "nicco": (HEAVY, False), "lopha": (HEAVY, True)}[sacco]
    sub = {"super_metro": None, "zuri": None, "nicco": "MOVERS LTD", "lopha": "TRAVELS"}[sacco]
    low = {"super_metro": .70, "zuri": .52, "nicco": .66, "lopha": .46}[sacco]
    for end in "FB":
        A.panel(end)
        A.rect(-2, 0, 4, 3, base)
        A.rect(-2, 0, 4, low, skirt)
        if sacco == "super_metro":
            A.rect(-2, low, 4, .04, WHITE)
        if sacco == "lopha" and end == "F":
            A.drips(-1.2, 1.2, 1.34, RED, 9, .4, .06)
        if end == "F":
            z = fas + .02 if body == "coach" else 1.20
            A.text(name, 0, z, None, .22 if body == "coach" else .16, WHITE, font, italic=it, track=0 if font == SCRIPT else .12, outline=INK if sacco != "nicco" else None, ow=.012)
            if sub and body == "coach":
                A.text(sub, 0, 1.17, None, .11, WHITE, HEAVY, track=.1)
        else:
            if sacco == "zuri":
                A.rect(-.62, .72, 1.24, .52, PALE)
            A.text(name, 0, 1.09, None, .25 if font != SCRIPT else .20, WHITE if sacco != "zuri" else BLUE, font, italic=it, track=0 if font == SCRIPT else .1, outline=INK if sacco in ("super_metro", "lopha") else None, ow=.014)
            if sub:
                A.text(sub, 0, .86, None, .10, WHITE, HEAVY, track=.1)
            if body == "coach":
                A.text(name, 0, fas, None, .15, WHITE, font, italic=it, track=0 if font == SCRIPT else .15)
            else:
                A.text("TWENDE KAZI", 0, fas, 1.25, .13, WHITE, HEAVY, italic=it, track=.1)
            for s in (-1, 1):
                A.hazard(min(s * .62, s * 1.10), .50, max(s * .62, s * 1.10), .70, s)
    A.panel("T").rect(-1, 0, 5, 4, base)
    A.save(f"{sacco}_{body}", 3)


def chips_stickers(A, spots, seed):
    """Small patches such as every nganya collects."""
    rnd = random.Random(seed)
    for i, (x, z, r) in enumerate(spots):
        k = i % 5
        if k == 0:
            A.circle(x, z, r, WHITE), A.circle(x, z, r * .86, INK), A.star(x, z, r * .7, YEL)
        elif k == 1:
            A.rect(x - r * 1.3, z - r * .6, r * 2.6, r * 1.2, YEL)
            A.text("254", x, z, None, r * .8, INK)
        elif k == 2:
            A.circle(x, z, r, (20, 160, 90)), A.circle(x, z, r * .8, WHITE)
            A.text("NBO", x, z, None, r * .55, (20, 120, 70))
        elif k == 3:
            A.rect(x - r * 1.5, z - r * .5, r * 3, r, RED)
            A.text("HEWA SAFI", x, z, r * 2.6, r * .5, WHITE)
        else:
            A.bolt(x, z, r * 2, YEL)


def hero(who, size=2800):
    """Full-art nganya: sacco colours, then the mural, then the names."""
    A = Art(size, 7.5, 2.4)
    pal = PAL[who]
    cfg = {
        "shujaa": dict(sacco="LOPHA", font=HEAVY, base=LNAVY, skirt=RED, hot=RED, hot2=(255, 120, 60), top=WHITE, bot=(255, 96, 60), block=(120, 8, 22), line="ROHO YA SIMBA", sun="MTAANI NDIO HOME"),
        "vuma": dict(sacco="ZURI", font=SLAB, base=BLUE, skirt=(10, 40, 120), hot=(0, 196, 224), hot2=(236, 36, 130), top=(255, 236, 90), bot=(255, 60, 140), block=(70, 10, 110), line="NGOMA ITAMBE", sun="SAUTI YA MTAA"),
        "manze": dict(sacco="Super Metro", font=SCRIPT, base=(70, 74, 88), skirt=ORANGE, hot=ORANGE, hot2=YEL, top=(255, 240, 130), bot=(255, 128, 20), block=(130, 34, 0), line="CITY BOY", sun="SLOW SLOW NAIROBI"),
    }[who]
    name = who.upper()
    base, hot, hot2 = cfg["base"], cfg["hot"], cfg["hot2"]

    def ground(a, z0, x0, x1, seed):
        """Shared busy background."""
        A.rect(x0, 0, x1 - x0, 3, base)
        rnd = random.Random(seed)
        if who == "shujaa":
            for k in range(int((x1 - x0) / .42) + 3):
                x = x0 - 1 + k * .42
                A.poly([(x, 0), (x + (.20 if k % 3 else .09), 0), (x + 1.55 + (.20 if k % 3 else .09), 3), (x + 1.55, 3)], (44, 52, 130) if k % 3 else RED)
        if who == "vuma":
            for k in range(26, 0, -1):
                r = .16 * k
                A.circle(a, z0, r, (18, 88, 200) if k % 2 else (40, 130, 236))
            A.halftone(x0, .3, x1, 1.3, (0, 190, 224), .075)
        if who == "manze":
            A.halftone(x0, .75, x1, 1.9, (98, 104, 122), .08)
            A.brush((x0 + .1, 1.0), (x1 - .1, 1.55), .5, (255, 150, 30), seed)
            A.brush((x0 + .4, .85), (x1 - .4, 1.20), .22, YEL, seed + 1)

    for side in "LR":
        A.panel(side)
        ground(6.45, 1.75, -.2, 7.7, 4)
        # middle: splashes and stripes behind the lettering
        A.splash(2.95, .95, .42, hot, 11)
        A.splash(4.75, 1.0, .40, hot2, 12)
        if who == "shujaa":
            A.poly([(2.0, .62), (5.2, .62), (5.35, .86), (2.15, .86)], WHITE, 1, RED, .05)
            A.poly([(0, 1.02), (.75, 1.02), (.95, 1.34), (0, 1.34)], RED)
            A.drips(-.1, 1.0, 1.06, RED, 3, .5)
            A.drips(1.8, 5.2, 1.36, RED, 8, .30, .045)
        elif who == "vuma":
            A.speaker(2.42, .80, .36, hot2, hot)
            for k, x in enumerate((.18, .46, .62)):
                A.bolt(x, 1.0 + .08 * k, .42, YEL)
            A.drips(2.7, 5.2, 1.36, hot2, 8, .28, .045)
        else:
            A.skyline(-.1, 5.4, .74, .62, (26, 30, 58), 6, (255, 206, 90))
            A.drips(2.7, 5.2, 1.36, ORANGE, 8, .26, .045)
        # rear quarter: portrait mural, full height
        c = A.c
        c.save()
        c.move_to(5.42, 0), c.line_to(7.7, 0), c.line_to(7.7, 3), c.line_to(5.42, 3), c.close_path()
        c.clip()
        A.rect(5.42, 0, 3, 3, {"shujaa": (150, 14, 30), "vuma": (90, 16, 130), "manze": (232, 80, 20)}[who])
        A.rays(6.45, 1.80, 2.4, 14, {"shujaa": (236, 52, 40), "vuma": (232, 40, 130), "manze": (255, 168, 40)}[who], 1, 0, .1)
        A.circle(6.45, 1.86, .82, {"shujaa": CREAM, "vuma": (60, 214, 236), "manze": (255, 226, 120)}[who])
        A.halftone(5.42, .5, 7.6, 1.5, INK, .07, True, .55)
        A.portrait(who, "side", 6.45, .66, 1.98, pal, mirror=True)
        c.restore()
        A.rect(5.40, 0, .05, 3, WHITE)
        # skirt
        A.rect(-1, 0, 12, .50 if who != "manze" else .60, cfg["skirt"])
        A.rect(-1, .50 if who != "manze" else .60, 12, .035, WHITE)
        # names
        lo = 2.02 if side == "R" else 2.86
        A.graffiti(name, (lo + 5.08) / 2, .92, 5.08 - lo, .56, cfg["top"], cfg["bot"], block=cfg["block"], seed=5, halo=WHITE if who != "shujaa" else RED)
        if who == "manze":
            A.crown(3.02 if side == "L" else 2.5, 1.18, .22, YEL)
        A.rect(-.2, 2.285, 5.6, .40, INK)
        A.rect(-.2, 2.27, 5.6, .025, hot)
        A.text(name, 3.55, 2.47, None, .25, cfg["top"], HEAVY, italic=True, track=.28, outline=hot, ow=.016)
        A.text(cfg["line"], 1.98, 2.47, None, .11, WHITE, HEAVY, track=.1)
        A.star(5.12, 2.47, .10, hot), A.star(4.88, 2.47, .07, WHITE)
        # sacco name: its own plate, always in the same place
        A.rect(6.30, .53, .80, .22, WHITE if who != "manze" else INK)
        A.text(cfg["sacco"], 6.70, .64, .66, .12, {"shujaa": LNAVY, "vuma": BLUE, "manze": YEL}[who], cfg["font"], italic=who == "shujaa")
        chips_stickers(A, [(.30, .74, .07), (5.0, .62, .06), (.50, 1.52, .06), (.32, 1.86, .065), (.45, 2.12, .08)] if side == "L" else
                       [(.32, .74, .07), (5.05, .62, .06), (.45, 1.60, .06), (.35, 1.95, .065), (1.92, .62, .06)], 2)

    # rear: poster
    A.panel("B")
    ground(0, 1.75, -1.4, 1.4, 9)
    A.rect(-1.3, .72, 2.6, 2.3, {"shujaa": (120, 10, 26), "vuma": (70, 12, 116), "manze": (224, 72, 16)}[who])
    A.rays(0, 1.72, 2.4, 18, {"shujaa": (232, 48, 38), "vuma": (0, 170, 216), "manze": (255, 170, 40)}[who], 1, 0, .1)
    A.circle(0, 1.74, .86, {"shujaa": CREAM, "vuma": (255, 214, 60), "manze": (255, 230, 130)}[who])
    if who == "manze":
        A.skyline(-1.2, 1.2, .72, .95, (24, 28, 58), 8, (255, 206, 90))
    if who == "vuma":
        for s in (-1, 1):
            A.speaker(s * .84, 1.62, .27, hot2, hot)
    if who == "shujaa":
        for s in (-1, 1):                    # crossed spears
            A.c.move_to(-s * .95, .8)
            A.c.line_to(s * .86, 2.22)
            A.stroke(INK, .07)
            A.c.move_to(-s * .95, .8)
            A.c.line_to(s * .86, 2.22)
            A.stroke((236, 180, 60), .035)
            A.poly([(s * .80, 2.24), (s * 1.04, 2.40), (s * .92, 2.12)], WHITE, 1, INK, .025)
    A.halftone(-1.2, .7, 1.2, 1.4, INK, .06, True, .6)
    A.portrait(who, "front", 0, .74, 1.62, pal)
    A.splash(-.55, .92, .20, hot, 21)
    A.splash(.55, .95, .20, hot2, 22)
    A.graffiti(name, 0, 2.36, 1.50, .30, cfg["top"], cfg["bot"], block=cfg["block"], seed=5)
    A.graffiti(cfg["line"], 0, .92, 1.16, .17, WHITE, WHITE, block=cfg["block"], seed=3, halo=hot, arch=.05)
    A.rect(-1.4, 0, 2.8, .72, cfg["skirt"])
    A.rect(-1.4, .72, 2.8, .03, WHITE)
    for s in (-1, 1):
        A.hazard(min(s * .60, s * 1.12), .48, max(s * .60, s * 1.12), .70, s)
    # (the number plate sits at z .58-.70; sacco name on the bumper line below it)
    A.text(cfg["sacco"], 0, .50, None, .10, WHITE, cfg["font"], italic=who == "shujaa")

    # nose
    A.panel("F")
    ground(0, 1.0, -1.4, 1.4, 9)
    A.splash(-.95, 1.05, .30, hot, 31)
    A.splash(.95, 1.05, .30, hot2, 32)
    A.rect(-1.4, 0, 2.8, .68, cfg["skirt"])
    A.drips(-1.2, 1.2, 1.36, hot, 13, .28, .05)
    A.text(cfg["sacco"], 0, 1.20, None, .13, WHITE, cfg["font"], italic=who == "shujaa", outline=INK, ow=.014)
    A.rect(-1.4, 2.26, 2.8, .7, base)

    A.panel("V")                              # visor: the nganya's own name
    A.rect(-1.3, 0, 2.6, .7, INK)
    A.splash(-.8, .3, .26, hot, 41)
    A.splash(.8, .3, .26, hot2, 42)
    A.graffiti(name, 0, .30, 1.55, .30, cfg["top"], cfg["bot"], block=cfg["block"], seed=5, arch=.10)
    A.panel("W")                              # sun strip on the glass
    A.rect(-1.3, 0, 2.6, .4, {"shujaa": RED, "vuma": (10, 40, 120), "manze": INK}[who])
    A.text(cfg["sun"], 0, .125, None, .115, WHITE, HEAVY, italic=True, track=.12)

    A.panel("T").rect(-1, 0, 5, 4, base)
    for k in range(3):
        A.rect(.70 + k * .42, 0, .16, 4, (hot, WHITE, hot2)[k])
    A.save(f"hero_{who}", 5, .8)


if __name__ == "__main__":
    want = sys.argv[1:]
    for s in ("super_metro", "zuri", "nicco", "lopha"):
        for b in ("coach", "bus"):
            if not want or s in want:
                fleet(s, b)
    for w in ("shujaa", "vuma", "manze"):
        if not want or w in want:
            hero(w)
