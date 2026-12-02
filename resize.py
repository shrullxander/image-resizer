#!/usr/bin/env python3
"""image-resizer — resize and compress images from the command line.

Usage:
    python resize.py photo.jpg --width 800
    python resize.py photos/ --max-dimension 1024 --quality 80 --out resized/
    python resize.py photo.png --height 600 --in-place

Behaviour:
- Aspect ratio is always preserved. --width and --height together mean
  "fit inside this box", never stretch.
- Images are never upscaled unless --upscale is passed.
- Inputs are never overwritten unless --in-place is passed.
- Non-image files in a batch folder are skipped with a warning.
- Output format follows the input file extension.
- JPEG/WebP use --quality (1-100, default 85). PNG output is saved with
  optimize=True (quality is ignored for PNG).

Requires Python 3.10+ and Pillow (see requirements.txt).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from PIL import Image, ImageOps

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tiff", ".tif"}

# Formats where the quality setting applies.
QUALITY_FORMATS = {"JPEG", "WEBP"}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="resize.py",
        description="Resize and compress images, preserving aspect ratio.",
    )
    parser.add_argument(
        "input",
        help="image file or folder of images to process",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=None,
        help="target width in pixels (height scales to preserve aspect ratio)",
    )
    parser.add_argument(
        "--height",
        type=int,
        default=None,
        help="target height in pixels (width scales to preserve aspect ratio)",
    )
    parser.add_argument(
        "--max-dimension",
        type=int,
        default=None,
        help="cap the longest side at this many pixels",
    )
    parser.add_argument(
        "--quality",
        type=int,
        default=85,
        help="JPEG/WebP quality, 1-100 (default: 85)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="output directory (default: <input>/resized for a file, "
        "<folder>_resized for a folder)",
    )
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="overwrite the input files instead of writing to --out",
    )
    parser.add_argument(
        "--upscale",
        action="store_true",
        help="allow enlarging images smaller than the target size",
    )
    args = parser.parse_args(argv)

    if args.width is not None and args.width <= 0:
        parser.error("--width must be a positive integer")
    if args.height is not None and args.height <= 0:
        parser.error("--height must be a positive integer")
    if args.max_dimension is not None and args.max_dimension <= 0:
        parser.error("--max-dimension must be a positive integer")
    if not 1 <= args.quality <= 100:
        parser.error("--quality must be between 1 and 100")
    if args.max_dimension is not None and (args.width is not None or args.height is not None):
        parser.error("--max-dimension cannot be combined with --width/--height")
    if args.width is None and args.height is None and args.max_dimension is None:
        parser.error("give a target size: --width, --height, or --max-dimension")
    if args.in_place and args.out is not None:
        parser.error("--in-place cannot be combined with --out")
    return args


def target_size(
    orig_w: int, orig_h: int, args: argparse.Namespace
) -> tuple[int, int]:
    """Compute the new (width, height), always preserving aspect ratio."""
    if args.max_dimension is not None:
        longest = max(orig_w, orig_h)
        scale = args.max_dimension / longest
        if scale >= 1 and not args.upscale:
            return orig_w, orig_h
        return max(1, round(orig_w * scale)), max(1, round(orig_h * scale))

    # Fit inside the --width x --height box (either side may be absent).
    box_w = args.width if args.width is not None else orig_w
    box_h = args.height if args.height is not None else orig_h
    scale = min(box_w / orig_w, box_h / orig_h)
    if scale >= 1 and not args.upscale:
        return orig_w, orig_h
    return max(1, round(orig_w * scale)), max(1, round(orig_h * scale))


def process_image(src: Path, dst: Path, args: argparse.Namespace) -> tuple[int, int, int, int]:
    """Resize/compress one image. Returns (orig_w, orig_h, new_w, new_h)."""
    with Image.open(src) as img:
        img = ImageOps.exif_transpose(img)  # honour phone/camera rotation
        orig_w, orig_h = img.size
        new_w, new_h = target_size(orig_w, orig_h, args)

        if (new_w, new_h) != (orig_w, orig_h):
            img = img.resize((new_w, new_h), Image.LANCZOS)

        fmt = Image.registered_extensions().get(src.suffix.lower())
        if fmt is None:
            fmt = img.format or "PNG"

        save_kwargs: dict = {}
        if fmt in QUALITY_FORMATS:
            save_kwargs["quality"] = args.quality
            # JPEG has no alpha channel; composite transparency onto white.
            # WebP supports alpha, so it is left untouched.
            if fmt == "JPEG":
                if img.mode in ("RGBA", "LA", "PA"):
                    background = Image.new("RGB", img.size, (255, 255, 255))
                    alpha = img.convert("RGBA").split()[3]
                    background.paste(img.convert("RGBA"), mask=alpha)
                    img = background
                elif img.mode != "RGB":
                    img = img.convert("RGB")
        elif fmt == "PNG":
            save_kwargs["optimize"] = True

        dst.parent.mkdir(parents=True, exist_ok=True)
        img.save(dst, format=fmt, **save_kwargs)
        return orig_w, orig_h, new_w, new_h


def collect_images(path: Path) -> list[Path]:
    """All supported image files under path (single file, or folder, non-recursive)."""
    if path.is_file():
        return [path]
    return sorted(
        p for p in path.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    src = Path(args.input)

    if not src.exists():
        print(f"error: no such file or directory: {src}", file=sys.stderr)
        return 2

    if src.is_file() and src.suffix.lower() not in SUPPORTED_EXTENSIONS:
        print(f"error: not a supported image file: {src}", file=sys.stderr)
        print(f"supported extensions: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
              file=sys.stderr)
        return 2

    # Resolve the output directory. Never write over inputs by accident.
    if args.in_place:
        out_dir = src.parent if src.is_file() else src
    elif args.out is not None:
        out_dir = args.out
        if src.is_file() and out_dir.resolve() == src.parent.resolve():
            print("error: --out is the input file's own folder; "
                  "that would overwrite the original. Use --in-place if "
                  "that is really what you want.", file=sys.stderr)
            return 2
        if src.is_dir() and out_dir.resolve() == src.resolve():
            print("error: --out is the input folder itself; that would "
                  "overwrite the originals. Use --in-place if that is "
                  "really what you want.", file=sys.stderr)
            return 2
    else:
        out_dir = src.parent / "resized" if src.is_file() else src.parent / f"{src.name}_resized"

    images = collect_images(src)

    if src.is_dir():
        skipped = sorted(
            p.name for p in src.iterdir()
            if p.is_file() and p.suffix.lower() not in SUPPORTED_EXTENSIONS
        )
        for name in skipped:
            print(f"skipped (not an image): {name}")
    else:
        skipped = []

    if not images:
        print("error: no supported images found to process", file=sys.stderr)
        return 1

    processed = 0
    for img_path in images:
        dst = out_dir / img_path.name if not args.in_place else img_path
        try:
            orig_w, orig_h, new_w, new_h = process_image(img_path, dst, args)
        except Exception as exc:  # corrupt file, unreadable, etc. — keep going
            print(f"failed: {img_path.name}: {exc}", file=sys.stderr)
            continue
        before = img_path.stat().st_size if not args.in_place else None
        after = dst.stat().st_size
        size_note = ""
        if before is not None:
            size_note = f", {before:,} -> {after:,} bytes"
        changed = " (dimensions unchanged — not upscaled)" if (new_w, new_h) == (orig_w, orig_h) else ""
        print(f"done: {img_path.name}: {orig_w}x{orig_h} -> {new_w}x{new_h}"
              f"{size_note}{changed}")
        processed += 1

    print(f"\n{processed} image(s) processed"
          + (f", {len(skipped)} file(s) skipped" if skipped else "")
          + f" -> {out_dir if not args.in_place else 'in place'}")
    if processed == 0:
        print("error: all images failed to process", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
