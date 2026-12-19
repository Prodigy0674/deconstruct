from pathlib import Path
from PIL import Image, ImageDraw

OUT_ICO = Path(__file__).resolve().parent / "static" / "deconstruct.ico"

# Render at 4x (1024x1024) and downsample with LANCZOS for crisp anti-aliasing
SIZE = 1024
img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

# Obsidian rounded-square app badge
pad = 32
draw.rounded_rectangle(
    [pad, pad, SIZE - pad, SIZE - pad],
    radius=210,
    fill=(10, 10, 15, 255),
    outline=(38, 46, 68, 255),
    width=12,
)

# Circular mask for the split stem disc
disc_mask = Image.new("L", (SIZE, SIZE), 0)
mask_draw = ImageDraw.Draw(disc_mask)
cx, cy = SIZE // 2, SIZE // 2
r = 350
mask_draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)

layers_img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
ldraw = ImageDraw.Draw(layers_img)

# 4 parallel horizontal stem layers (Cyan, Violet, Emerald, Crisp White)
stems = [
    (160, 128, (6, 182, 212, 255)),     # Cyan (Vocals)
    (342, 128, (139, 92, 246, 255)),    # Violet (Drums)
    (524, 128, (16, 185, 129, 255)),    # Emerald (Bass)
    (706, 128, (248, 250, 252, 255)),   # White (Other)
]

for y, h, color in stems:
    ldraw.rounded_rectangle([120, y, SIZE - 120, y + h], radius=28, fill=color)

# Composite disc layers onto badge
disc_masked = Image.composite(layers_img, Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0)), disc_mask)
img = Image.alpha_composite(img, disc_masked)

# Center spindle cutout
draw = ImageDraw.Draw(img)
sr = 68
draw.ellipse(
    [cx - sr, cy - sr, cx + sr, cy + sr],
    fill=(10, 10, 15, 255),
    outline=(51, 65, 85, 255),
    width=14,
)

sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
img.save(OUT_ICO, format="ICO", sizes=sizes)
print(f"Saved icon: {OUT_ICO}")
