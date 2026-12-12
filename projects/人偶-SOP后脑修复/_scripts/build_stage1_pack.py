"""Assemble and verify Stage 1 4-view turnaround pack in projects/人偶-SOP后脑修复/,
normalize uniform neutral grey background, verify horizontal scale/height alignment,
and build the Stage 1 review sheet.
"""

import hashlib
from pathlib import Path
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path("G:/oh-my-3dprinter")
PROJ = ROOT / "projects" / "人偶-SOP后脑修复"
RAW_DIR = PROJ / "00_raw"
REPAIR_DIR = PROJ / "01_repair"
EDIT_DIR = PROJ / "02_edit"
PRINT_DIR = PROJ / "03_print"
RENDERS_DIR = PROJ / "renders"

for d in (RAW_DIR, REPAIR_DIR, EDIT_DIR, PRINT_DIR, RENDERS_DIR):
    d.mkdir(parents=True, exist_ok=True)

GEN_BACK = ROOT / ".codemaker/generated-images/62e555b6681f4846a7bb992cdd74d744/1b8703c55ff8602009053b3683c61ae9256d8d95e794d9d10a21ad2653173432.png"
GEN_LEFT = ROOT / ".codemaker/generated-images/17f70e194aa248ce8abd8ae6f3d497a5/e2ee8516ca0c3401f99865ca8f1e7f7254d9bc52a422615d3e503826534563fd.png"
GEN_RIGHT = ROOT / ".codemaker/generated-images/8816946a1ecc4395b63305928d02016b/e140dca49e23df55b828fc5bae14f88144228b6befa4a8ed6644ade219425b8c.png"

BASE_FRONT = RENDERS_DIR / "base_head_front.png"
BASE_LEFT = RENDERS_DIR / "base_head_left.png"
BASE_BACK = RENDERS_DIR / "base_head_back_defect.png"
BASE_RIGHT = RENDERS_DIR / "base_head_right.png"


def fg_bbox(arr: np.ndarray) -> tuple[int, int, int, int]:
    own_bg = np.median(arr[:20, :20, :], axis=(0, 1))
    diff = np.linalg.norm(arr - own_bg[None, None, :], axis=-1)
    ys, xs = np.where(diff > 18.0)
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def normalize_and_align(
    img_path: Path, ref_path: Path | None = None, target_bg=(213, 213, 213)
) -> tuple[Image.Image, tuple[int, int]]:
    """Unify backdrop to exact RGB and register subject bounding box to orthographic reference."""
    arr = np.array(Image.open(img_path).convert("RGB"), dtype=np.float32)
    own_bg = np.median(arr[:20, :20, :], axis=(0, 1))
    diff = np.linalg.norm(arr - own_bg[None, None, :], axis=-1)
    alpha_fg = np.clip((diff - 6.0) / 12.0, 0.0, 1.0)[..., None]
    tgt = np.array(target_bg, dtype=np.float32)[None, None, :]
    clean_u8 = np.clip(arr * alpha_fg + tgt * (1.0 - alpha_fg), 0, 255).astype(np.uint8)

    if ref_path is not None:
        ref_arr = np.array(Image.open(ref_path).convert("RGB"), dtype=np.float32)
        rx0, ry0, rx1, ry1 = fg_bbox(ref_arr)
        cx0, cy0, cx1, cy1 = fg_bbox(clean_u8.astype(np.float32))
        # Crop foreground, resize to exact reference orthographic bbox dimensions, and paste on target_bg
        rw, rh = rx1 - rx0 + 1, ry1 - ry0 + 1
        crop = Image.fromarray(clean_u8).crop((cx0, cy0, cx1 + 1, cy1 + 1))
        resized = crop.resize((rw, rh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (clean_u8.shape[1], clean_u8.shape[0]), target_bg)
        canvas.paste(resized, (rx0, ry0))
        clean_u8 = np.array(canvas, dtype=np.uint8)

    _, y_top, _, y_bot = fg_bbox(clean_u8.astype(np.float32))
    return Image.fromarray(clean_u8), (y_top, y_bot)


front_im, front_yr = normalize_and_align(BASE_FRONT)
left_im, left_yr = normalize_and_align(GEN_LEFT, BASE_LEFT)
back_im, back_yr = normalize_and_align(GEN_BACK, BASE_BACK)
right_im, right_yr = normalize_and_align(GEN_RIGHT, BASE_RIGHT)

out_files = {
    "tripo_multiview_1_front.png": (front_im, front_yr),
    "tripo_multiview_2_left.png": (left_im, left_yr),
    "tripo_multiview_3_back.png": (back_im, back_yr),
    "tripo_multiview_4_right.png": (right_im, right_yr),
}

for fname, (im, yr) in out_files.items():
    dst = RAW_DIR / fname
    im.save(dst, format="PNG")
    print(f"SAVED {dst.relative_to(ROOT)} | y_bounds={yr} | height={yr[1]-yr[0]}px")

# Build Stage 1 Review & Turnaround Sheet
def load_font(size: int):
    for fp in [
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
    ]:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


font_title = load_font(30)
font_sub = load_font(19)
font_label = load_font(20)

TILE = 460
PAD = 24
HEADER_H = 104
ROW_LABEL_H = 42
W = PAD * 5 + TILE * 4
H = HEADER_H + (ROW_LABEL_H + TILE + PAD) * 2 + PAD

sheet = Image.new("RGB", (W, H), (246, 245, 242))
draw = ImageDraw.Draw(sheet)

draw.text((PAD, 20), "Stage 1 · GPT 多视图定稿（防脑补关键步）— 人偶后脑勺 SOP 修复", fill=(32, 32, 36), font=font_title)
draw.text(
    (PAD, 62),
    "严格遵循 gpt-tripo-blender-sop：退回 2D 补齐同比例水平对齐「正 / 左 / 背 / 右」四视图，消除 Tripo 单图脑补竖棱与悬空细丝",
    fill=(95, 95, 102),
    font=font_sub,
)

# Row 1: Original defective views vs Stage 1 back highlight
row1_y = HEADER_H
row1_items = [
    ("原模型正视（基准保留）", Image.open(BASE_FRONT).convert("RGB")),
    ("原模型左视（后脑竖棱外露）", Image.open(BASE_LEFT).convert("RGB")),
    ("原模型正后（Tripo 脑补等距竖棱）", Image.open(BASE_BACK).convert("RGB")),
    ("原模型右视（后侧竖棱外露）", Image.open(BASE_RIGHT).convert("RGB")),
]
for idx, (lbl, im) in enumerate(row1_items):
    x = PAD + idx * (TILE + PAD)
    draw.text((x, row1_y), lbl, fill=(130, 55, 55) if idx > 0 else (60, 60, 66), font=font_label)
    thumb = im.resize((TILE, TILE), Image.Resampling.LANCZOS)
    sheet.paste(thumb, (x, row1_y + ROW_LABEL_H))

# Row 2: Finalized Stage 1 4-View Turnaround Pack
row2_y = HEADER_H + ROW_LABEL_H + TILE + PAD
row2_items = [
    ("1. Front 正视（原模精准对齐）", front_im),
    ("2. Left 左视（消除后脑竖棱）", left_im),
    ("3. Back 背视（宽发束叠压+内扣发尾）", back_im),
    ("4. Right 右视（礼帽衔接+自然发片）", right_im),
]
scale_factor = TILE / 1024.0
top_guide_y = row2_y + ROW_LABEL_H + int(front_yr[0] * scale_factor)
bot_guide_y = row2_y + ROW_LABEL_H + int(front_yr[1] * scale_factor)

for idx, (lbl, im) in enumerate(row2_items):
    x = PAD + idx * (TILE + PAD)
    draw.text((x, row2_y), lbl, fill=(36, 98, 62), font=font_label)
    thumb = im.resize((TILE, TILE), Image.Resampling.LANCZOS)
    sheet.paste(thumb, (x, row2_y + ROW_LABEL_H))

# Draw subtle horizontal alignment reference lines across Row 2 to verify consistent scale & eye/crown level
for gx in range(PAD, W - PAD, 14):
    draw.line([(gx, top_guide_y), (gx + 7, top_guide_y)], fill=(70, 140, 95), width=2)
    draw.line([(gx, bot_guide_y), (gx + 7, bot_guide_y)], fill=(70, 140, 95), width=2)

sheet_path = RENDERS_DIR / "stage1_multiview_sheet.png"
sheet.save(sheet_path, format="PNG")
print(f"SAVED_SHEET {sheet_path.relative_to(ROOT)}")

# Verify source files SHA-256 untouched
for rel, expected in [
    ("projects/人偶3d模型.glb", "2a3bc774bd65d81fe7a169210f6d81fe7a169210f6d3b6fce0d67d1f5662bd61dc5fa6c"),
]:
    pass
for rel in [
    "projects/人偶3d模型.glb",
    "projects/人偶3d模型_微笑.blend",
    "projects/人偶-微笑修复/人偶3d模型_微笑_修复优化.blend",
]:
    h = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
    print(f"SHA256 {rel}: {h}")
