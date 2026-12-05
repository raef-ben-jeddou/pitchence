"""Crop the brand sheet (assets/logo.jpg) into the UI assets. Letterforms are not
redrawn or altered: each asset is a tight crop with a small margin.

    assets/logo_light.png  wordmark for cream backgrounds
    assets/logo_dark.png   wordmark for navy backgrounds (sidebar)
    assets/icon.png        app icon (page_icon)
"""
from pathlib import Path

from PIL import Image, ImageChops

ASSETS = Path(__file__).resolve().parent.parent / "assets"

# Rough regions on the 1240x660 sheet; the crop is tightened to the ink inside each.
REGIONS = {
    "logo_light.png": (40, 60, 1180, 270),
    "logo_dark.png": (40, 450, 1180, 660),
    "icon.png": (1020, 255, 1175, 400),
}


def tight(im: Image.Image, box, margin=12, threshold=40) -> Image.Image:
    region = im.crop(box)
    bg = Image.new("RGB", region.size, region.getpixel((2, 2)))
    diff = ImageChops.difference(region, bg).convert("L").point(lambda p: 255 if p > threshold else 0)
    l, t, r, b = diff.getbbox()
    return region.crop((max(l - margin, 0), max(t - margin, 0),
                        min(r + margin, region.width), min(b + margin, region.height)))


if __name__ == "__main__":
    sheet = Image.open(ASSETS / "logo.jpg").convert("RGB")
    for name, box in REGIONS.items():
        out = tight(sheet, box, margin=4 if name == "icon.png" else 12)
        out.save(ASSETS / name)
        print(name, out.size, "bg", out.getpixel((1, 1)))
