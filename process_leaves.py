# -*- coding: utf-8 -*-
"""
Crop the 2x5 leaf grid, remove black background, save as individual PNGs,
then generate a JS snippet with base64 data-URLs ready for canvas animation.
"""
import os, base64, json
from PIL import Image, ImageFilter

SRC_DIR  = r"C:\Users\user\клод код\таблицы экзель\floracare-pro\static"
OUT_DIR  = os.path.join(SRC_DIR, "leaves")
os.makedirs(OUT_DIR, exist_ok=True)

# Find the white-bg jpeg (the (1) version has white background)
src_file = None
jpegs = [f for f in os.listdir(SRC_DIR)
         if f.lower().endswith(('.jpg', '.jpeg')) and os.path.isfile(os.path.join(SRC_DIR, f))]
# Prefer the file with "(1)" — that's the white-background version
for f in jpegs:
    if '(1)' in f:
        src_file = os.path.join(SRC_DIR, f)
        break
if not src_file and jpegs:
    src_file = os.path.join(SRC_DIR, jpegs[0])

assert src_file, "No source image found in static/"
print(f"Source: {src_file}")

img = Image.open(src_file).convert("RGB")
W, H = img.size
print(f"Image size: {W}x{H}")

# Grid is 2 columns x 5 rows — find dividers automatically
# Use equal division as first pass
COLS, ROWS = 2, 5
cell_w = W // COLS
cell_h = H // ROWS

LEAF_NAMES = [
    "maple",    # 0,0
    "oak",      # 0,1
    "birch",    # 1,0
    "monstera", # 1,1
    "ginkgo",   # 2,0
    "linden",   # 2,1
    "tropical", # 3,0
    "rose",     # 3,1
    "fern",     # 4,0
    "holly",    # 4,1
]

def remove_white_bg(crop_rgb, threshold=240, edge_soften=1.5):
    """
    BFS flood-fill from all 4 border edges to find the WHITE background,
    then make it transparent. Works perfectly for white-background photos.
    """
    import numpy as np
    from collections import deque

    arr  = np.array(crop_rgb, dtype=np.uint8)
    H, W = arr.shape[:2]

    # A pixel is "white-ish background" if all channels >= threshold
    is_white = (arr[:,:,0] >= threshold) & \
               (arr[:,:,1] >= threshold) & \
               (arr[:,:,2] >= threshold)

    # BFS from border pixels that are white
    visited = np.zeros((H, W), dtype=bool)
    queue   = deque()

    for x in range(W):
        for y_edge in [0, H-1]:
            if is_white[y_edge, x] and not visited[y_edge, x]:
                visited[y_edge, x] = True
                queue.append((y_edge, x))
    for y in range(H):
        for x_edge in [0, W-1]:
            if is_white[y, x_edge] and not visited[y, x_edge]:
                visited[y, x_edge] = True
                queue.append((y, x_edge))

    dirs = [(-1,0),(1,0),(0,-1),(0,1)]
    while queue:
        cy, cx = queue.popleft()
        for dy, dx in dirs:
            ny, nx = cy+dy, cx+dx
            if 0 <= ny < H and 0 <= nx < W and not visited[ny, nx] and is_white[ny, nx]:
                visited[ny, nx] = True
                queue.append((ny, nx))

    # Alpha: 0 where background (visited), 255 where leaf
    alpha = np.where(visited, 0, 255).astype(np.uint8)

    # Smooth edges slightly to anti-alias the leaf boundary
    from PIL import Image as _Im, ImageFilter as _IF
    a_img    = _Im.fromarray(alpha, 'L')
    a_smooth = a_img.filter(_IF.GaussianBlur(edge_soften))
    alpha    = np.array(a_smooth, dtype=np.uint8)

    rgba_arr = np.zeros((H, W, 4), dtype=np.uint8)
    rgba_arr[:,:,:3] = arr
    rgba_arr[:,:,3]  = alpha
    return _Im.fromarray(rgba_arr, 'RGBA')

pngs = {}
for row in range(ROWS):
    for col in range(COLS):
        idx  = row * COLS + col
        name = LEAF_NAMES[idx]
        x0   = col * cell_w
        y0   = row * cell_h
        x1   = x0 + cell_w
        y1   = y0 + cell_h
        crop = img.crop((x0, y0, x1, y1))

        # Add small padding trim to remove grid lines
        pad = 4
        crop = crop.crop((pad, pad, crop.width - pad, crop.height - pad))

        # Remove black background
        leaf_rgba = remove_white_bg(crop)

        # Resize to 300px tall, keep aspect
        nh = 300
        nw = int(leaf_rgba.width * nh / leaf_rgba.height)
        leaf_rgba = leaf_rgba.resize((nw, nh), Image.LANCZOS)

        out_path = os.path.join(OUT_DIR, f"{name}.png")
        leaf_rgba.save(out_path, "PNG")
        print(f"  Saved: {out_path}  ({nw}x{nh})")

        # Base64
        with open(out_path, "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode("ascii")
        pngs[name] = f"data:image/png;base64,{b64}"

# Write JS file with all leaves as base64 data-URLs
js_path = os.path.join(
    r"C:\Users\user\клод код\таблицы экзель\floracare-pro\static\js",
    "leaf_images.js"
)
os.makedirs(os.path.dirname(js_path), exist_ok=True)

with open(js_path, "w", encoding="utf-8") as fh:
    fh.write("// Auto-generated — real leaf photos as base64 PNG sprites\n")
    fh.write("const LEAF_DATA_URLS = {\n")
    for name, url in pngs.items():
        fh.write(f'  {name}: "{url}",\n')
    fh.write("};\n")

print(f"\nJS written: {js_path}")
print("Done!")
