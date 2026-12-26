"""Prepares the 2D textures used in the room.

Run:  python blender/make_textures.py

dog_photo.jpg: cropped from textures/dog.jpg (3:2 landscape, tight on the dog so the
background people are left out; saved without metadata). If dog.jpg is missing, a cartoon
placeholder is drawn instead.
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "textures")


DOG_CROP = (231, 445, 1678, 1409)   # left, top, right, bottom in dog.jpg pixels


def dog_photo():
    src = os.path.join(OUT, "dog.jpg")
    if not os.path.exists(src):
        return False
    img = Image.open(src).convert("RGB").crop(DOG_CROP).resize((768, 512), Image.LANCZOS)
    img.save(os.path.join(OUT, "dog_photo.jpg"), quality=90)
    return True


def dog_placeholder():
    """A soft cartoon dog portrait, used until a real photo is dropped in."""
    W, H = 640, 800
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):                                     # warm backdrop
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(246 - 30 * t), int(214 - 40 * t), int(170 - 50 * t)))
    d.rectangle([0, 560, W, H], fill=(146, 186, 120))      # grass
    fur, dark, cream = (214, 164, 108), (128, 84, 52), (244, 230, 206)
    cx, cy = W / 2, 430
    d.ellipse([cx - 170, cy + 60, cx + 170, cy + 380], fill=fur)               # body
    d.ellipse([cx - 175, cy - 190, cx - 75, cy + 40], fill=dark)               # ears
    d.ellipse([cx + 75, cy - 190, cx + 175, cy + 40], fill=dark)
    d.ellipse([cx - 150, cy - 180, cx + 150, cy + 120], fill=fur)              # head
    d.ellipse([cx - 80, cy - 10, cx + 80, cy + 115], fill=cream)               # muzzle
    d.ellipse([cx - 28, cy + 5, cx + 28, cy + 45], fill=(40, 30, 28))          # nose
    for ex in (-62, 62):
        d.ellipse([cx + ex - 20, cy - 70, cx + ex + 20, cy - 25], fill=(40, 30, 28))
        d.ellipse([cx + ex - 8, cy - 62, cx + ex + 2, cy - 50], fill=(255, 255, 255))
    d.arc([cx - 40, cy + 40, cx, cy + 85], 20, 160, fill=(60, 40, 34), width=5)
    d.arc([cx, cy + 40, cx + 40, cy + 85], 20, 160, fill=(60, 40, 34), width=5)
    d.ellipse([cx - 16, cy + 75, cx + 16, cy + 110], fill=(232, 120, 132))      # tongue
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    img.save(os.path.join(OUT, "dog_photo_placeholder.png"))


def kobo_screen():
    """An e-ink page for the Kobo: chapter heading and grey lines of text."""
    W, H = 600, 800
    img = Image.new("RGB", (W, H), (233, 231, 225))
    d = ImageDraw.Draw(img)
    d.rectangle([200, 90, 400, 104], fill=(70, 70, 70))
    rnd = __import__("random").Random(4)
    y = 170
    while y < 720:
        indent = 40 if rnd.random() < 0.15 else 0
        end = 540 if rnd.random() > 0.12 else rnd.randint(200, 480)
        d.rectangle([60 + indent, y, end, y + 9], fill=(120, 120, 118))
        y += 30
    d.rectangle([285, 750, 315, 756], fill=(150, 150, 148))
    img.save(os.path.join(OUT, "kobo_screen.png"))


def tissue_wrap():
    """Printed film of the tissue packet: white and gold leafy sprigs on pink, and a label."""
    W, H = 1320, 820
    k = 2  # drawn large, then shrunk for smooth edges
    img = Image.new("RGB", (W * k, H * k), (240, 160, 184))
    d = ImageDraw.Draw(img)

    def leaf(x, y, ang, ln, color):
        pts = []
        for i in range(25):
            t = i / 24 * math.tau
            a, b = math.cos(t) * ln / 2 + ln / 2, math.sin(t) * ln * 0.24 * math.sin(t / 2) ** 0.5
            pts.append(((x + a * math.cos(ang) - b * math.sin(ang)) * k,
                        (y + a * math.sin(ang) + b * math.cos(ang)) * k))
        d.polygon(pts, fill=color)

    slope = math.radians(-38)
    for row, start in enumerate(range(-900, 1500, 120)):
        color = (204, 158, 84) if row % 3 == 1 else (255, 250, 250)
        pts = []
        for i in range(60):
            along = i * 32
            wob = 12 * math.sin(along / 85 + row)
            pts.append((start + along * math.cos(slope) - wob * math.sin(slope),
                        H + 40 + along * math.sin(slope) + wob * math.cos(slope)))
        d.line([(x * k, y * k) for x, y in pts], fill=color, width=5 * k)
        for i, (x, y) in enumerate(pts[::2]):
            leaf(x, y, slope + (0.85 if i % 2 else -0.85), 52, color)

    # the label sits in front of the slit
    cx = W // 2
    d.rounded_rectangle([(cx - 235) * k, 385 * k, (cx + 235) * k, 640 * k], 26 * k,
                        fill=(255, 250, 246))
    d.rounded_rectangle([(cx - 220) * k, 400 * k, (cx + 220) * k, 535 * k], 18 * k,
                        fill=(92, 134, 186))
    for text, y, size, color in (("tissue", 462, 118, (255, 255, 255)),
                                 ("soft  \u00b7  2 ply", 586, 58, (190, 84, 116))):
        d.text((cx * k, y * k), text, fill=color, anchor="mm",
               font=ImageFont.load_default(size * k))
    d.rounded_rectangle([(cx - 215) * k, 305 * k, (cx + 215) * k, 330 * k], 12 * k,
                        fill=(214, 122, 150))                                     # the slit
    img.resize((W, H), Image.LANCZOS).save(os.path.join(OUT, "tissue_wrap.png"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    kobo_screen()
    tissue_wrap()
    if not dog_photo():
        dog_placeholder()
    print("wrote", OUT)
