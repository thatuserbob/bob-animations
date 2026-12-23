"""Pictures for set_office.py, drawn from scratch: python3 blender/textures/office_make.py"""
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SANS, MONO = (os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts", n) for n in ("DejaVuSans-Bold.ttf", "DejaVuSansMono.ttf"))
font = lambda p, s: ImageFont.truetype(p, s)
save = lambda im, n: im.convert("RGB").save(os.path.join(HERE, f"office_{n}.png"))
INK = [(196, 134, 192), (86, 156, 214), (78, 201, 176), (220, 220, 170), (156, 220, 254), (206, 145, 120), (106, 153, 85)]


def editor(seed, dim=1.0, rows=30):
    """A dark code editor; the words are blocks, so nothing reads as real source."""
    r = random.Random(seed)
    im = Image.new("RGB", (1024, 640), (17, 21, 32))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1024, 26), fill=(30, 35, 50))
    d.rectangle((0, 26, 150, 640), fill=(23, 28, 42))
    d.rectangle((160, 4, 290, 26), fill=(17, 21, 32))
    for i in range(16):
        d.rounded_rectangle((16 + 12 * r.randint(0, 2), 44 + i * 26, 60 + r.randint(10, 70), 52 + i * 26), 3, fill=(90, 100, 125))
    indent = 0
    for i in range(rows):
        y = 40 + i * 19
        d.rounded_rectangle((164, y + 2, 176, y + 9), 2, fill=(60, 68, 90))
        if r.random() < 0.12:
            indent = 0
            continue
        indent = max(0, min(5, indent + r.choice((-1, 0, 0, 1, 1))))
        x = 196 + indent * 26
        for _ in range(r.randint(1, 6)):
            w = r.randint(18, 92)
            if x + w > 900:
                break
            d.rounded_rectangle((x, y, x + w, y + 10), 3, fill=tuple(int(c * dim) for c in r.choice(INK)))
            x += w + 9
    for i in range(60):  # small map of the file at the right edge
        d.rectangle((950, 36 + i * 9, 955 + r.randint(5, 55), 39 + i * 9), fill=(70, 82, 110))
    d.rectangle((0, 622, 1024, 640), fill=(38, 92, 160))
    return im


for i in range(4):
    save(editor(i + 3), f"code_{i}")
im = Image.blend(editor(50, 0.35), Image.new("RGB", (1024, 640), (70, 4, 6)), 0.55)
d = ImageDraw.Draw(im)
d.rectangle((0, 622, 1024, 640), fill=(200, 20, 20))
d.rounded_rectangle((120, 70, 904, 570), 26, fill=(196, 16, 20), outline=(255, 120, 110), width=8)
d.ellipse((412, 110, 612, 310), fill=(255, 238, 232))
for a, b in (((465, 163), (559, 257)), ((559, 163), (465, 257))):
    d.line((*a, *b), fill=(196, 16, 20), width=30)
d.text((512, 400), "ERROR", font=font(SANS, 136), fill=(255, 240, 236), anchor="mm")
for i, w in enumerate((520, 430)):
    d.rounded_rectangle((512 - w // 2, 492 + i * 28, 512 + w // 2, 504 + i * 28), 6, fill=(255, 150, 140))
save(im, "error")

for i, (lines, bg, fg) in enumerate(((("ONE STEP", "THEN", "ANOTHER"), (24, 25, 28), (235, 232, 222)), (("MAKE", "IT", "WORK"), (222, 214, 196), (30, 30, 32)), (("BIG IDEAS", "SMALL", "STARTS"), (150, 74, 34), (248, 236, 214)))):
    im = Image.new("RGB", (512, 720), bg)
    d = ImageDraw.Draw(im)
    d.rectangle((34, 34, 478, 686), outline=fg, width=4)
    for j, t in enumerate(lines):
        d.text((256, 240 + j * 104), t, font=font(SANS, 54 if len(t) > 7 else 72), fill=fg, anchor="mm")
    d.rectangle((206, 560, 306, 570), fill=fg)
    save(im, f"poster_{i}")

r = random.Random(4)
im = Image.new("RGB", (1024, 560), (236, 238, 238))
d = ImageDraw.Draw(im)
for _ in range(5):  # wiped-off smears
    x, y = r.randint(50, 800), r.randint(60, 440)
    d.ellipse((x, y, x + 260, y + 70), fill=(226, 229, 231))
im = im.filter(ImageFilter.GaussianBlur(14))
d = ImageDraw.Draw(im)
for (x, y), c in (((90, 90), (40, 70, 150)), ((390, 90), (40, 70, 150)), ((390, 270), (180, 50, 40)), ((690, 180), (40, 120, 70))):
    d.rounded_rectangle((x, y, x + 200, y + 100), 10, outline=c, width=5)
    for k in range(3):
        d.line((x + 22, y + 28 + k * 22, x + r.randint(90, 175), y + 27 + k * 22), fill=c, width=4)
for a, b in (((290, 140), (390, 140)), ((490, 190), (490, 270)), ((590, 320), (690, 240))):
    d.line((*a, *b), fill=(50, 50, 55), width=5)
d.line([(80 + i * 26, 500 - 90 * (i / 11) ** 1.6 - r.randint(0, 18)) for i in range(12)], fill=(180, 50, 40), width=6)
save(im, "whiteboard")

im = Image.new("RGB", (1024, 576), (14, 26, 58))  # wall screen: everyone's numbers go up
d = ImageDraw.Draw(im)
for i in range(9):
    h = 50 + 34 * i + r.randint(-14, 14)
    d.rounded_rectangle((90 + i * 96, 500 - h, 150 + i * 96, 500), 6, fill=(40, 120 + 10 * i, 210))
d.line([(120 + i * 96, 420 - 34 * i - r.randint(0, 20)) for i in range(9)], fill=(90, 225, 160), width=9)
save(im, "wallscreen")

W, H = 2048, 768  # dusk city through the windows
im = Image.new("RGB", (W, H))
d = ImageDraw.Draw(im)
for y in range(H):
    t = y / H
    a, b, c = (38, 52, 98), (112, 96, 130), (232, 142, 88)
    k = t / 0.6 if t < 0.6 else (t - 0.6) / 0.4
    p, q = (a, b) if t < 0.6 else (b, c)
    d.line((0, y, W, y), fill=tuple(int(u + (v - u) * min(1, k)) for u, v in zip(p, q)))
for layer, (shade, lo, hi) in enumerate((((70, 66, 96), 240, 430), ((40, 42, 66), 130, 330))):
    x = -20
    while x < W:
        w, h = r.randint(70, 170), r.randint(lo, hi)
        d.rectangle((x, H - h, x + w, H), fill=shade)
        for wy in range(H - h + 14, H - 8, 20):
            for wx in range(x + 10, x + w - 12, 18):
                if r.random() < 0.28:
                    d.rectangle((wx, wy, wx + 8, wy + 10), fill=r.choice(((255, 206, 120), (255, 226, 170), (180, 205, 235))))
        x += w + r.randint(0, 26)
save(im.filter(ImageFilter.GaussianBlur(2.2)), "dusk")
print("DONE")
