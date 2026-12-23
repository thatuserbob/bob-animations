"""The app Bob opens: a money app like the one everybody here has, redrawn, no company logo.
Writes textures/phone_{hidden,shown}.png. Run: python3 make_phone_ui.py"""
import os

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "Roboto-%s.ttf")
W, H = 720, 1540
GREEN, INK, GREY, RED = (57, 160, 62), (28, 32, 34), (130, 137, 140), (214, 48, 44)
font = lambda size, w="Bold": ImageFont.truetype(F % w, size)


def eye(d, x, y, shut, c):
    d.arc([x - 30, y - 24, x + 30, y + 30], 200, 340, fill=c, width=6)
    d.arc([x - 30, y - 30, x + 30, y + 24], 20, 160, fill=c, width=6)
    d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=c)
    if shut:
        d.line([x - 28, y + 26, x + 28, y - 26], fill=c, width=7)


def icon(d, k, x, y):
    g = dict(fill=GREEN, width=6)
    if k == 0:
        d.polygon([(x - 26, y), (x + 26, y - 24), (x + 6, y + 26), (x - 2, y + 6)], outline=GREEN, width=6)
    elif k == 1:
        d.rectangle([x - 22, y - 10, x + 22, y + 24], outline=GREEN, width=6); d.arc([x - 14, y - 28, x + 14, y + 6], 180, 360, **g)
    elif k == 2:
        d.rounded_rectangle([x - 28, y - 18, x + 28, y + 18], 6, outline=GREEN, width=6); d.ellipse([x - 8, y - 8, x + 8, y + 8], outline=RED, width=5)
    elif k == 3:
        d.line([x - 12, y + 22, x - 12, y - 20], **g); d.line([x + 12, y - 22, x + 12, y + 20], fill=RED, width=6)
        d.polygon([(x - 24, y - 12), (x - 12, y - 28), (x, y - 12)], fill=GREEN); d.polygon([(x, y + 12), (x + 12, y + 28), (x + 24, y + 12)], fill=RED)
    elif k == 4:
        d.ellipse([x - 25, y - 25, x + 25, y + 25], outline=GREEN, width=6); d.arc([x - 10, y - 25, x + 10, y + 25], 0, 360, **g); d.line([x - 25, y, x + 25, y], **g)
    elif k == 5:
        d.rounded_rectangle([x - 16, y - 28, x + 16, y + 28], 6, outline=GREEN, width=6); d.line([x - 5, y + 18, x + 5, y + 18], **g)
    elif k == 6:
        d.rectangle([x - 24, y - 18, x + 24, y + 24], outline=GREEN, width=6); d.line([x - 24, y - 4, x + 24, y - 4], **g)
    else:
        d.polygon([(x - 28, y), (x, y - 26), (x + 28, y)], outline=GREEN, width=6); d.rectangle([x - 18, y, x + 18, y + 24], outline=GREEN, width=6)


def screen(shown):
    im = Image.new("RGB", (W, H), (244, 247, 246))
    d = ImageDraw.Draw(im)
    d.text((50, 26), "18:47", font=font(34), fill=INK)
    d.rounded_rectangle([616, 32, 668, 58], 6, outline=INK, width=4); d.rectangle([621, 37, 632, 53], fill=RED)
    d.ellipse([46, 104, 136, 194], fill=(214, 236, 215)); d.text((91, 150), "B", font=font(50), fill=GREEN, anchor="mm")
    d.text((160, 108), "Good evening,", font=font(34, "Regular"), fill=GREY); d.text((160, 148), "Bob", font=font(46), fill=INK)
    d.arc([574, 122, 618, 176], 180, 360, fill=GREEN, width=6); d.line([568, 166, 624, 166], fill=GREEN, width=6)
    # balance card, much bigger than in the real thing: this is the shot
    d.rounded_rectangle([34, 232, 686, 690], 34, fill=(255, 255, 255), outline=GREEN, width=5)
    d.rounded_rectangle([34, 232, 62, 690], 14, fill=GREEN)
    d.text((100, 268), "Balance", font=font(46), fill=GREEN)
    eye(d, 608, 298, not shown, GREEN)
    if shown:
        d.text((98, 344), "KES", font=font(84), fill=RED)
        d.text((92, 412), "0.00", font=font(208), fill=RED)
    else:
        d.text((98, 344), "KES", font=font(84), fill=INK)
        for i in range(4):
            d.ellipse([104 + i * 88, 500, 152 + i * 88, 548], fill=INK)
    d.rounded_rectangle([34, 730, 686, 1230], 34, fill=(255, 255, 255))
    d.text((70, 756), "Quick actions", font=font(38), fill=INK)
    for i, name in enumerate(("Send", "Pay", "Withdraw", "Bundles", "Abroad", "Airtime", "Offers", "Home")):
        x, y = 124 + (i % 4) * 158, 876 + (i // 4) * 188
        d.ellipse([x - 52, y - 52, x + 52, y + 52], fill=(233, 245, 234)); icon(d, i, x, y)
        d.text((x, y + 78), name, font=font(28, "Medium"), fill=INK, anchor="mm")
    d.rounded_rectangle([34, 1268, 686, 1380], 28, fill=(255, 255, 255)); d.text((70, 1300), "Statements", font=font(38), fill=INK)
    d.line([632, 1306, 648, 1324, 632, 1342], fill=GREEN, width=6)
    d.rounded_rectangle([260, 1500, 460, 1510], 5, fill=INK)
    return im


for n in ("hidden", "shown"):
    screen(n == "shown").save(os.path.join(OUT, f"phone_{n}.png"))
