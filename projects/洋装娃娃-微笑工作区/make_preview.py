from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from face_smile import accessor_view, mouth_frame, read_glb


original, smile, work, output = map(Path, sys.argv[1:])
font_dir = Path("C:/Windows/Fonts")
title = ImageFont.truetype(str(font_dir / "msyhbd.ttc"), 36)
label = ImageFont.truetype(str(font_dir / "msyh.ttc"), 23)
image_height = 550
panels = [
    ("原版", "original-face.png"),
    ("微笑版", "smooth-face.png"),
    ("微笑版 · 全身", "smooth-full.png"),
]
images = []
for caption, name in panels:
    with Image.open(work / name) as rendered:
        width = round(rendered.width * image_height / rendered.height)
        images.append((caption, rendered.convert("RGB").resize((width, image_height), Image.Resampling.LANCZOS)))

margin, gap = 26, 14
preview = Image.new("RGB", (sum(img.width for _, img in images) + 2 * (gap + margin), 676), "#f6f3ef")
draw = ImageDraw.Draw(preview)
draw.text((margin, 16), "洋装娃娃 · 表情对比", font=title, fill="#302923")
left = margin
for caption, img in images:
    draw.text((left, 60), caption, font=label, fill="#4e4036")
    preview.paste(img, (left, 100))
    left += img.width + gap
with output.open("xb") as stream:
    preview.save(stream, format="PNG", optimize=True)

origin, basis = mouth_frame()
wire = Image.new("RGB", (1140, 368), "#161820")
draw = ImageDraw.Draw(wire)
for index, (caption, path) in enumerate((("原版网格", original), ("微笑版网格", smile))):
    doc, _, data = read_glb(path)
    primitive = doc["meshes"][0]["primitives"][0]
    points = accessor_view(doc, data, primitive["attributes"]["POSITION"], 5126, "VEC3", "<f4", 3)
    faces = accessor_view(doc, data, primitive["indices"], 5125, "SCALAR", "<u4", 3)
    coords = (points - origin) @ basis.T
    area = (abs(coords[:, 0]) < 0.043) & (abs(coords[:, 1]) < 0.025) & (coords[:, 2] > -0.025)
    sample = faces[area[faces].all(axis=1)]
    panel_left = 570 * index
    vertices = coords[:, :2] * [6200, -6200] + [panel_left + 285, 196]
    for face in sample:
        loop = tuple(map(tuple, vertices[face]))
        draw.line(loop + (loop[0],), fill="#a0aab3")
    draw.text((panel_left + 20, 10), caption, font=label, fill="#e6e9eb")
wire.save(work / "mouth-wire-qa.png")
