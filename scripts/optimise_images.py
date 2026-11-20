"""Resize the bundled photos once, so recipe pages stay light.

    python scripts/optimise_images.py

Keeps the aspect ratio, caps the long edge at 1200 px and re-encodes as a
progressive JPEG. Safe to run more than once.
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
IMAGE_DIR = ROOT / "static" / "img"
MAX_EDGE = 1200
QUALITY = 82

for path in sorted(IMAGE_DIR.rglob("*.jpg")):
    with Image.open(path) as image:
        image = image.convert("RGB")
        width, height = image.size
        scale = min(1.0, MAX_EDGE / max(width, height))
        if scale < 1.0:
            image = image.resize((round(width * scale), round(height * scale)), Image.LANCZOS)
        before = path.stat().st_size
        image.save(path, "JPEG", quality=QUALITY, optimize=True, progressive=True)
        after = path.stat().st_size
        print(f"{path.relative_to(ROOT)} {width}x{height} -> {image.size[0]}x{image.size[1]}, "
              f"{before // 1024} KB -> {after // 1024} KB")
