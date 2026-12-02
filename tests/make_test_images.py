#!/usr/bin/env python3
"""Regenerate the test fixtures for image-resizer (fast, no bulky files in git).

Creates:
  tests/input/landscape.jpg   1600x1200 RGB JPEG
  tests/input/portrait.png     800x1200 RGBA PNG
  tests/input/small.jpg        400x400 RGB JPEG
  tests/input/alpha.webp       900x600 RGBA WebP
  tests/input/palette.gif      700x500 palette GIF
  tests/input/exif.jpg         1200x800 JPEG with EXIF orientation=6
  tests/batch/a.jpg, b.jpg, c.png + notes.txt (a non-image file)
  tests/batch2/a.jpg + broken.jpg (a corrupt file)

Run from the repo root:  python3 tests/make_test_images.py
Then run the checks in tests/README.md (or just try the commands in the
main README against these fixtures).
"""

from pathlib import Path

from PIL import Image
from PIL.Image import Exif

HERE = Path(__file__).resolve().parent


def noise_rgb(w, h):
    """Photo-like noisy RGB image (effect_noise is C-speed, not a Python loop)."""
    return Image.effect_noise((w, h), 64).convert("RGB")


def main() -> None:
    inp = HERE / "input"
    batch = HERE / "batch"
    batch2 = HERE / "batch2"
    for d in (inp, batch, batch2):
        d.mkdir(parents=True, exist_ok=True)

    noise_rgb(1600, 1200).save(inp / "landscape.jpg", quality=95)

    rgba = noise_rgb(800, 1200).convert("RGBA")
    rgba.putalpha(Image.effect_noise((800, 1200), 96))
    rgba.save(inp / "portrait.png")

    noise_rgb(400, 400).save(inp / "small.jpg", quality=95)

    webp = Image.new("RGBA", (900, 600), (200, 30, 90, 128))
    webp.save(inp / "alpha.webp", quality=95)

    gif = Image.new("P", (700, 500))
    gif.putpalette([i % 256 for i in range(768)])
    gif.save(inp / "palette.gif")

    exif_img = Image.new("RGB", (1200, 800), (40, 120, 200))
    ex = Exif()
    ex[274] = 6  # rotate 90 deg clockwise when displayed
    exif_img.save(inp / "exif.jpg", quality=95, exif=ex)

    noise_rgb(1600, 1200).save(batch / "a.jpg", quality=95)
    noise_rgb(1200, 900).save(batch / "b.jpg", quality=95)
    rgba2 = noise_rgb(600, 900).convert("RGBA")
    rgba2.putalpha(Image.effect_noise((600, 900), 96))
    rgba2.save(batch / "c.png")
    (batch / "notes.txt").write_text("not an image\n")

    noise_rgb(1600, 1200).save(batch2 / "a.jpg", quality=95)
    (batch2 / "broken.jpg").write_bytes(b"this is not a jpeg at all")

    print("test fixtures generated under tests/")


if __name__ == "__main__":
    main()
