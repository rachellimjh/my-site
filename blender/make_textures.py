"""Prepares the 2D textures used in the room.

Run:  python blender/make_textures.py

dog_photo.jpg: cropped from textures/dog.jpg (3:2 landscape, tight on the dog so the
background people are left out; saved without metadata). If dog.jpg is missing, a cartoon
placeholder is drawn instead.
"""
import os

from PIL import Image, ImageDraw, ImageFilter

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


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    kobo_screen()
    if not dog_photo():
        dog_placeholder()
    print("wrote", OUT)
