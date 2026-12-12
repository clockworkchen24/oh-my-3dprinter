from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from tea_smile import mouth_frame, read_glb, read_mesh


def panel(draw, text, position, font, color="#2a2630"):
    draw.text(position, text, font=font, fill=color)


def proof(folder, output):
    font_root = Path("C:/Windows/Fonts")
    title = ImageFont.truetype(str(font_root / "msyhbd.ttc"), 38)
    label = ImageFont.truetype(str(font_root / "msyh.ttc"), 24)
    layout = [
        ("\u539f\u7248", "baseline-face.png", (128, 245, 806, 853), (520, 466)),
        ("\u5fae\u7b11\u7248", "refined-face.png", (128, 245, 806, 853), (520, 466)),
        ("\u5168\u8eab", "refined-full.png", None, (373, 466)),
    ]
    margin, gap = 24, 15
    width = sum(size[0] for _, _, _, size in layout) + 2 * (margin + gap)
    canvas = Image.new("RGB", (width, 596), "#f7f5f1")
    draw = ImageDraw.Draw(canvas)
    panel(draw, "\u4eba\u5076\u8868\u60c5\u5bf9\u6bd4", (margin, 18), title)
    left = margin
    for text, name, crop, size in layout:
        panel(draw, text, (left, 70), label)
        with Image.open(folder / name) as image:
            sample = image.crop(crop) if crop else image
            canvas.paste(sample.convert("RGB").resize(size, Image.Resampling.LANCZOS), (left, 105))
        left += size[0] + gap
    with output.open("xb") as stream:
        canvas.save(stream, format="PNG", optimize=True)


def wire(original, final, output):
    origin, basis = mouth_frame()
    canvas = Image.new("RGB", (1012, 300), "#202029")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 19)
    for index, (caption, path) in enumerate((("\u539f\u7248", original), ("\u5fae\u7b11\u7248", final))):
        doc, _, data = read_glb(path)
        points, _, faces = read_mesh(doc, data)
        coords = (points - origin) @ basis.T
        across, above, depth = coords.T
        selection = (abs(across) < 0.039) & (abs(above) < 0.023) & (depth > -0.075) & (depth < -0.031)
        selected = faces[selection[faces].all(axis=1)]
        corners = coords[:, :2] * [5900, -5200] + [253 + index * 506, 162]
        for triangle in selected:
            loop = tuple(map(tuple, corners[triangle]))
            draw.line(loop + (loop[0],), fill="#a4aab7")
        panel(draw, caption, (18 + index * 506, 10), font, "#faf7f8")
    canvas.save(output)


if __name__ == "__main__":
    original, final, folder, output = map(Path, sys.argv[1:])
    proof(folder, output)
    wire(original, final, folder / "mouth-wire.png")
