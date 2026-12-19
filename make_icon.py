from pathlib import Path
from PIL import Image, ImageDraw

OUT_ICO = Path(__file__).resolve().parent / "static" / "deconstruct.ico"
OUT_ICO_V2 = Path(__file__).resolve().parent / "static" / "deconstruct_v2.ico"

# Render at 4x (1024x1024) and downsample for crisp anti-aliased edges
SIZE = 1024
img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

# Obsidian rounded-square app badge matching Option 1 background
pad = 24
draw.rounded_rectangle(
    [pad, pad, SIZE - pad, SIZE - pad],
    radius=210,
    fill=(10, 10, 15, 255),
    outline=(38, 46, 68, 255),
    width=10,
)

# Left half-disc concentric white rings
cx, cy = 500, 512
left_img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
ldraw = ImageDraw.Draw(left_img)

radii = [340, 298, 256, 214, 172, 130, 88]
for r in radii:
    ldraw.ellipse(
        [cx - r, cy - r, cx + r, cy + r],
        outline=(255, 255, 255, 255),
        width=18,
    )

# Clip strictly to left half (x <= cx)
clip_mask = Image.new("L", (SIZE, SIZE), 0)
ImageDraw.Draw(clip_mask).rectangle([0, 0, cx, SIZE], fill=255)
left_clipped = Image.composite(left_img, Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0)), clip_mask)
img = Image.alpha_composite(img, left_clipped)

draw = ImageDraw.Draw(img)
# Center vertical spine
draw.line([(cx, cy - 340), (cx, cy + 340)], fill=(255, 255, 255, 255), width=20)

# Right-side 4 horizontal stem bars (Cyan, Violet, Emerald Green, White)
bars = [
    (cy - 252, (6, 240, 255, 255)),     # Cyan
    (cy - 108, (139, 61, 255, 255)),    # Violet
    (cy + 36, (0, 230, 100, 255)),      # Emerald Green
    (cy + 180, (255, 255, 255, 255)),   # White
]
bar_h = 74
bar_w = 340
for y, color in bars:
    draw.rounded_rectangle([cx, y, cx + bar_w, y + bar_h], radius=22, fill=color)

sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
img.save(OUT_ICO, format="ICO", sizes=sizes)
img.save(OUT_ICO_V2, format="ICO", sizes=sizes)
print(f"Saved icon: {OUT_ICO_V2}")
