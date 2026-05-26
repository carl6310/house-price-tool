from __future__ import annotations

import sys
import zipfile
from collections import deque
from io import BytesIO
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "app_icon.png"
CANVAS_SIZE = 1024
ARTWORK_SIZE = 900


def _with_transparent_edge_background(data: bytes) -> Image.Image:
    image = Image.open(BytesIO(data)).convert("RGBA")
    pixels = image.load()
    width, height = image.size
    queue: deque[tuple[int, int]] = deque()
    seen: set[tuple[int, int]] = set()

    def is_background(x: int, y: int) -> bool:
        r, g, b, _a = pixels[x, y]
        return r >= 238 and g >= 238 and b >= 238

    for x in range(width):
        for y in (0, height - 1):
            if is_background(x, y):
                queue.append((x, y))
                seen.add((x, y))
    for y in range(height):
        for x in (0, width - 1):
            if (x, y) not in seen and is_background(x, y):
                queue.append((x, y))
                seen.add((x, y))

    while queue:
        x, y = queue.popleft()
        r, g, b, _a = pixels[x, y]
        alpha = max(0, min(255, int((255 - min(r, g, b)) * 8)))
        pixels[x, y] = (r, g, b, alpha)
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in seen and is_background(nx, ny):
                seen.add((nx, ny))
                queue.append((nx, ny))

    return image


def _fit_artwork_to_canvas(image: Image.Image) -> Image.Image:
    image = image.convert("RGBA")
    bbox = image.getbbox()
    if bbox is None:
        return Image.new("RGBA", (CANVAS_SIZE, CANVAS_SIZE), (0, 0, 0, 0))

    artwork = image.crop(bbox)
    width, height = artwork.size
    scale = min(ARTWORK_SIZE / width, ARTWORK_SIZE / height)
    resized = artwork.resize((round(width * scale), round(height * scale)), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (CANVAS_SIZE, CANVAS_SIZE), (0, 0, 0, 0))
    x = (CANVAS_SIZE - resized.width) // 2
    y = (CANVAS_SIZE - resized.height) // 2
    canvas.alpha_composite(resized, (x, y))
    return canvas


def main(source_zip: str | None = None) -> None:
    if source_zip is None:
        if len(sys.argv) > 1:
            source_zip = sys.argv[1]
        else:
            print("Usage: python render_app_icon.py <path/to/MOS_Icon_Kit.zip>")
            sys.exit(1)
    zip_path = Path(source_zip)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        data = archive.read("MOS_Icon_Kit/source/MOS_icon_master_1024_preview_rounded.png")
    _fit_artwork_to_canvas(_with_transparent_edge_background(data)).save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
