"""Copies the window-view layers to the site as WebP.

Run:  python blender/export_view_layers.py
Reads blender/textures/sg/{sky,clouds,city,train}.png, writes public/textures/sg/*.webp.
"""
import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "textures", "sg")
DST = os.path.join(os.path.dirname(HERE), "public", "textures", "sg")
WIDTH = 1600

os.makedirs(DST, exist_ok=True)
for name in ("sky", "clouds", "city", "train"):
    img = Image.open(os.path.join(SRC, f"{name}.png"))
    h = round(img.height * WIDTH / img.width)
    img = img.resize((WIDTH, h), Image.LANCZOS)
    out = os.path.join(DST, f"{name}.webp")
    img.save(out, "WEBP", quality=85, method=6)
    print(out, round(os.path.getsize(out) / 1024), "KB")
