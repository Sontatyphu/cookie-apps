"""Vẽ biểu tượng 🍪 trên nền bo góc → AppIcon.iconset."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
pad = 90
d.rounded_rectangle([pad, pad, S - pad, S - pad], radius=190, fill=(251, 234, 214, 255))
emoji = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
f = ImageFont.truetype("/System/Library/Fonts/Apple Color Emoji.ttc", 160)
ImageDraw.Draw(emoji).text((0, 0), "🍪", font=f, embedded_color=True)
emoji = emoji.resize((640, 640), Image.LANCZOS)
img.alpha_composite(emoji, ((S - 640) // 2, (S - 640) // 2))
for size in (16, 32, 128, 256, 512):
    img.resize((size, size), Image.LANCZOS).save(out / f"icon_{size}x{size}.png")
    img.resize((size * 2, size * 2), Image.LANCZOS).save(out / f"icon_{size}x{size}@2x.png")
