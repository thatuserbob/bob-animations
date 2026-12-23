"""Bob's own promise on the phone: a leaf, crossed out. Writes textures/phone_quit.png."""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

W, H, K = 520, 1120, 2
im = Image.new("RGB", (W * K, H * K), (9, 13, 20))
d = ImageDraw.Draw(im)
cx, cy = W * K / 2, H * K * 0.45
for deg, size in ((-112, 0.40), (112, 0.40), (-74, 0.68), (74, 0.68), (-37, 0.90), (37, 0.90), (0, 1.0)):
    a, n, long = math.radians(deg), 18, 400 * K * size
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        w = long * 0.105 * math.sin(math.pi * t ** 0.75) * (1.0 if i % 2 else 0.74)
        for side, out in ((-1, left), (1, right)):
            u, v = side * w, -long * t
            out.append((cx + u * math.cos(a) - v * math.sin(a), cy + u * math.sin(a) + v * math.cos(a)))
    d.polygon(left + right[::-1], fill=(74, 190, 92))
    d.line([(cx, cy), (cx + long * 0.93 * math.sin(a), cy - long * 0.93 * math.cos(a))], fill=(30, 104, 50), width=4 * K)
d.line([(cx, cy), (cx + 8 * K, cy + 130 * K)], fill=(74, 190, 92), width=11 * K)
r, my = 232 * K, H * K * 0.35
d.ellipse([cx - r, my - r, cx + r, my + r], outline=(232, 48, 44), width=34 * K)
s = (r - 14 * K) * math.sqrt(0.5)
d.line([(cx - s, my - s), (cx + s, my + s)], fill=(232, 48, 44), width=34 * K)
im.resize((W, H), Image.LANCZOS).save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures", "phone_quit.png"))
