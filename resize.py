#!/usr/bin/env python3
"""image-resizer — resize and compress images from the command line.

Usage:
    python resize.py photo.jpg --width 800
    python resize.py photos/ --max-dimension 1024 --quality 80 --out resized/
    python resize.py photo.png --height 600 --in-place
    python resize.py photo.jpg --width 800 --format webp
    python resize.py photo.png --width 800 --webp
    python resize.py photo.jpg --width 800 --watermark "© Simple"
    python resize.py photo.jpg --width 800 --rotate 90
    python resize.py photo.jpg --width 800 --grayscale
    python resize.py photo.jpg --width 800 --height 800 --crop
    python resize.py photo.jpg --width 800 --height 800 --crop --crop-position top
    python resize.py photo.jpg --width 800 --strip-metadata
    python resize.py photo.jpg --width 800 --border 10xred
    python resize.py photo.jpg --width 800 --blur 2.5
    python resize.py photo.jpg --width 800 --sharpen 150
    python resize.py photo.jpg --width 800 --flip
    python resize.py photo.jpg --width 800 --mirror
    python resize.py photo.jpg --width 800 --brightness 1.2 --contrast 1.1

Behaviour:
- Aspect ratio is always preserved. --width and --height together mean
  "fit inside this box", never stretch — unless --crop is passed, which
  center-crops to the --width x --height aspect ratio first, so the
  output is exactly that size.
- Images are never upscaled unless --upscale is passed. --no-upscale
  states that explicitly: the image is kept at its original size
  whenever the requested size would enlarge it (format conversion
  and watermarking still apply).
- Inputs are never overwritten unless --in-place is passed.
- Non-image files in a batch folder are skipped with a warning.
- A folder is processed one level deep by default; --recursive also
  processes subfolders, mirroring the folder structure in the output
  directory.
- Output format follows the input file extension, unless --format/--webp
  is passed to convert (e.g. JPEG input saved as WebP). When two inputs
  would land on the same output name in one run (e.g. a.jpg and a.png
  both converting to a.webp), the later one is renamed with a numeric
  suffix (a-1.webp) instead of silently overwriting the first — a
  pre-existing file in the output folder is still overwritten on a
  re-run, so repeat runs stay idempotent.
- JPEG/WebP use --quality (1-100, default 85). When --quality is given
  explicitly, the "done:" line shows it (", quality 80"); for a lossless
  output format such as PNG the line notes that it was ignored instead
  (", --quality ignored for PNG (lossless)") — never an error. PNG
  output is saved with optimize=True.
- --rotate turns the image clockwise by the given degrees before
  resizing, so --width/--height apply to the rotated dimensions.
  Multiples of 90° are exact (no resampling); other angles are
  resampled bicubic with the canvas expanded to fit, corners black
  (transparent black when the image has alpha; palette images are
  normalised to RGB/RGBA for such rotations).
- --grayscale converts the output to grayscale (luminance only);
  transparency is preserved for images that have an alpha channel.
  It stays grayscale when combined with --watermark: the watermark
  is composited first and the result is converted back to L (or LA
  when the image has transparency). It works on every input mode,
  including LAB TIFFs: Pillow cannot convert LAB straight to L, so
  the image goes through RGB first.
- --strip-metadata removes all metadata from the output: EXIF, the
  ICC profile, PNG text chunks, DPI, embedded comments (JPEG/GIF),
  and XMP. EXIF orientation is still
  honoured first (the image comes out the right way up), and the
  strip happens after that, just before saving. Without the flag the
  output keeps whatever Pillow carries over on save — an ICC
  profile survives in PNG output, for example.
- --crop center-crops the image to the --width x --height aspect
  ratio (after rotation, before resizing), so the output is exactly
  --width x --height. Without --upscale, a target larger than the
  cropped image keeps the cropped size instead of enlarging it.
  --crop-position picks which part of the image survives the crop
  (center by default, or an edge/corner such as top or bottom-right);
  it needs --crop.
- The "done:" line reports the input file's true original size, even
  when --crop or --rotate changed the dimensions first: a 1600x1200
  photo cropped to a square reports "1600x1200 -> 800x800", not the
  cropped 1200x1200 as its original size.
- --blur RADIUS applies a Gaussian blur (radius in pixels, >0 to 100)
  and --sharpen STRENGTH applies an unsharp mask (strength is the
  unsharp percent, 1-500, at a fixed radius of 2 px and threshold 3).
  Both run after resizing (and after --grayscale), before the
  watermark and border, so those stay sharp; they can be combined
  (blur first, then sharpen) and work in batch mode. The alpha
  channel is preserved untouched. Modes Pillow cannot filter
  (palette, LAB, HSV, bilevel, integer/float) are normalised first
  (palette/LAB/HSV to RGB/RGBA, bilevel/integer/float to L).
- --flip mirrors the image top-to-bottom (vertical flip) and
  --mirror mirrors it left-to-right (horizontal flip). Pipeline
  order: EXIF orientation, then --rotate, then --flip/--mirror,
  then --crop, then resizing, grayscale,
  --brightness/--contrast, --blur/--sharpen, watermark, and border — so --crop-position anchors to the
  flipped/mirrored image, and the watermark/border are never
  flipped. Both together equal a 180° rotation. The flips are exact
  (no resampling) and preserve alpha and palette transparency.
- --brightness FACTOR and --contrast FACTOR adjust tone by a
  multiplier: 1.0 is unchanged, 0.5 halves it, 2.0 doubles it
  (brightness 0 is black, contrast 0 is flat mean grey); both
  accept 0.0-3.0. They run after resizing, --grayscale, and before
  --blur/--sharpen, the watermark, and the border, so the watermark
  and border keep their exact colours. Brightness is applied first,
  then contrast. The alpha channel is never enhanced. Modes
  ImageEnhance cannot handle (palette, LAB/HSV, bilevel,
  integer/float) are normalised first, and CMYK goes through RGB
  (enhancing CMYK channels directly would darken, not brighten).
  A factor of exactly 1.0 is a no-op and preserves the mode.
- --border WIDTHxCOLOR adds a solid border of WIDTH pixels on every
  side after resizing (so the output is the resized size plus twice
  the border width in each dimension). COLOR is a colour name
  (red, white, ...), #RGB / #RRGGBB / #RRGGBBAA hex, or bare RRGGBB.
  On a grayscale image the border is drawn in the colour's luminance,
  so --grayscale output stays grayscale.
- With a folder input, an --out directory inside the input folder is
  excluded from the inputs, so repeat --recursive runs never
  re-process their own outputs.

Requires Python 3.10+ and Pillow (see requirements.txt).
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

from PIL import (Image, ImageColor, ImageDraw, ImageEnhance, ImageFilter,
                 ImageFont, ImageOps)

__version__ = "1.14.0"

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tiff", ".tif"}

# Formats where the quality setting applies.
QUALITY_FORMATS = {"JPEG", "WEBP"}

# User-facing names for --format, mapped to Pillow format names.
FORMAT_NAMES = {
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "png": "PNG",
    "webp": "WEBP",
    "gif": "GIF",
    "bmp": "BMP",
    "tiff": "TIFF",
    "tif": "TIFF",
}

# Canonical extension written for each output format.
FORMAT_EXTENSIONS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
    "GIF": ".gif",
    "BMP": ".bmp",
    "TIFF": ".tiff",
}

# Valid --watermark-position values.
WATERMARK_POSITIONS = ("bottom-right", "bottom-left", "top-right", "top-left", "center")

# Valid --crop-position values.
CROP_POSITIONS = (
    "center",
    "top", "bottom", "left", "right",
    "top-left", "top-right", "bottom-left", "bottom-right",
)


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
        default=None,
        help="JPEG/WebP quality, 1-100 (default: 85; ignored for lossless "
        "formats such as PNG — the done line says so when it is set)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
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
        "--recursive",
        action="store_true",
        help="with a folder input, also process images in subfolders "
        "(the output directory mirrors the folder structure); "
        "without it, only the top level is processed",
    )
    parser.add_argument(
        "--format",
        type=str,
        default=None,
        choices=sorted(FORMAT_NAMES),
        help="convert output to this format (jpg, png, webp, gif, bmp, tiff); "
        "default: keep the input format",
    )
    parser.add_argument(
        "--webp",
        action="store_true",
        help="shorthand for --format webp",
    )
    parser.add_argument(
        "--upscale",
        action="store_true",
        help="allow enlarging images smaller than the target size",
    )
    parser.add_argument(
        "--no-upscale",
        action="store_true",
        help="never enlarge images smaller than the target size: keep "
        "them at their original size (format conversion and watermark "
        "still apply). This is the default behaviour, stated explicitly; "
        "cannot be combined with --upscale",
    )
    parser.add_argument(
        "--watermark",
        type=str,
        default=None,
        help='overlay TEXT on each image, e.g. --watermark "© Simple"',
    )
    parser.add_argument(
        "--rotate",
        type=int,
        default=0,
        help="rotate clockwise by this many degrees before resizing "
        "(e.g. 90, 180, 270; any integer, negative = counter-clockwise; "
        "multiples of 90 are exact, other angles resample bicubic)",
    )
    parser.add_argument(
        "--grayscale",
        action="store_true",
        help="convert the output to grayscale (luminance only; "
        "transparency is preserved for images that have it)",
    )
    parser.add_argument(
        "--flip",
        action="store_true",
        help="flip vertically (top-to-bottom mirror) after --rotate "
        "and before --crop/resizing; combining --flip --mirror "
        "equals a 180-degree rotation",
    )
    parser.add_argument(
        "--mirror",
        action="store_true",
        help="mirror horizontally (left-to-right flip) after --rotate "
        "and before --crop/resizing; combining --flip --mirror "
        "equals a 180-degree rotation",
    )
    parser.add_argument(
        "--strip-metadata",
        action="store_true",
        help="strip all metadata from the output: EXIF, ICC profile, "
        "PNG text chunks, and DPI. EXIF orientation is still "
        "honoured first, so the image comes out the right way up; "
        "without this flag, whatever Pillow carries over on save "
        "(e.g. an ICC profile in PNG output) is kept",
    )
    parser.add_argument(
        "--crop",
        action="store_true",
        help="center-crop to the --width x --height aspect ratio before "
        "resizing, so the output is exactly --width x --height "
        "(needs both --width and --height)",
    )
    parser.add_argument(
        "--crop-position",
        type=str,
        default=None,
        choices=CROP_POSITIONS,
        help="which part of the image the crop keeps: center (default), "
        "an edge (top, bottom, left, right), or a corner (top-left, "
        "top-right, bottom-left, bottom-right); needs --crop",
    )
    parser.add_argument(
        "--border",
        type=str,
        default=None,
        metavar="WIDTHxCOLOR",
        help="add a solid border around the resized image, e.g. "
        "--border 10xred or --border 20x#000000 (WIDTH pixels on every "
        "side; COLOR is a colour name or #RGB/#RRGGBB/#RRGGBBAA hex; "
        "the output grows by twice WIDTH in each dimension)",
    )
    parser.add_argument(
        "--blur",
        type=float,
        default=None,
        metavar="RADIUS",
        help="apply a Gaussian blur of this radius in pixels after "
        "resizing (>0 to 100, e.g. --blur 2.5)",
    )
    parser.add_argument(
        "--sharpen",
        type=int,
        default=None,
        metavar="STRENGTH",
        help="sharpen after resizing with an unsharp mask; STRENGTH "
        "is the unsharp percent, 1-500 (e.g. --sharpen 150; radius "
        "2 px, threshold 3)",
    )
    parser.add_argument(
        "--brightness",
        type=float,
        default=None,
        metavar="FACTOR",
        help="multiply brightness by FACTOR after resizing "
        "(0.0-3.0; 1.0 = unchanged, 0.5 = half as bright, "
        "2.0 = twice as bright, 0 = black)",
    )
    parser.add_argument(
        "--contrast",
        type=float,
        default=None,
        metavar="FACTOR",
        help="multiply contrast by FACTOR after resizing "
        "(0.0-3.0; 1.0 = unchanged, 0 = flat mean grey, "
        "2.0 = twice the contrast; applied after --brightness)",
    )
    parser.add_argument(
        "--watermark-position",
        type=str,
        default=None,
        choices=WATERMARK_POSITIONS,
        help="where to place the watermark text "
        "(bottom-right, bottom-left, top-right, top-left, center; "
        "default: bottom-right)",
    )
    parser.add_argument(
        "--watermark-opacity",
        type=int,
        default=None,
        help="watermark text opacity, 0-100 (default: 50)",
    )
    args = parser.parse_args(argv)

    if args.webp and args.format is not None:
        parser.error("--webp cannot be combined with --format (it means --format webp)")
    if args.upscale and args.no_upscale:
        parser.error("--upscale cannot be combined with --no-upscale")
    if args.webp:
        args.format = "webp"
    # Normalise to the Pillow format name (e.g. "jpg" -> "JPEG") for later use.
    args.output_format = FORMAT_NAMES[args.format] if args.format else None

    if args.width is not None and args.width <= 0:
        parser.error("--width must be a positive integer")
    if args.height is not None and args.height <= 0:
        parser.error("--height must be a positive integer")
    if args.max_dimension is not None and args.max_dimension <= 0:
        parser.error("--max-dimension must be a positive integer")
    if args.quality is not None and not 1 <= args.quality <= 100:
        parser.error("--quality must be between 1 and 100")
    if args.blur is not None and not (math.isfinite(args.blur) and 0 < args.blur <= 100):
        parser.error("--blur must be a radius greater than 0 and at most 100")
    if args.sharpen is not None and not 1 <= args.sharpen <= 500:
        parser.error("--sharpen must be between 1 and 500")
    for flag in ("brightness", "contrast"):
        value = getattr(args, flag)
        if value is not None and not (math.isfinite(value) and 0.0 <= value <= 3.0):
            parser.error(f"--{flag} must be a factor between 0.0 and 3.0 "
                         "(1.0 = unchanged)")
    # Remember whether --quality was given explicitly: the done line
    # shows it then (", quality 80"), and notes when a lossless
    # format ignored it. Unset keeps the old default, 85.
    args.quality_explicit = args.quality is not None
    if args.quality is None:
        args.quality = 85
    if args.max_dimension is not None and (args.width is not None or args.height is not None):
        parser.error("--max-dimension cannot be combined with --width/--height")
    if args.crop and (args.width is None or args.height is None):
        parser.error("--crop needs both --width and --height "
                     "(it crops to their aspect ratio)")
    if args.crop_position is not None and not args.crop:
        parser.error("--crop-position needs --crop")
    if args.crop_position is None:
        args.crop_position = "center"
    if args.width is None and args.height is None and args.max_dimension is None:
        parser.error("give a target size: --width, --height, or --max-dimension")
    if args.in_place and args.out is not None:
        parser.error("--in-place cannot be combined with --out")
    if args.in_place and args.output_format is not None:
        parser.error("--in-place cannot be combined with --format/--webp: "
                     "converting renames the file, so the original would be "
                     "left behind. Use --out instead.")
    if args.watermark is None and (
        args.watermark_position is not None or args.watermark_opacity is not None
    ):
        parser.error("--watermark-position/--watermark-opacity need --watermark")
    if args.watermark_position is None:
        args.watermark_position = "bottom-right"
    if args.watermark_opacity is None:
        args.watermark_opacity = 50
    if not 0 <= args.watermark_opacity <= 100:
        parser.error("--watermark-opacity must be between 0 and 100")
    # An empty/whitespace watermark used to pass validation and then
    # silently do nothing (process_image checks `if args.watermark:`),
    # even with --watermark-position given. Refuse it up front.
    if args.watermark is not None and not args.watermark.strip():
        parser.error("--watermark must not be empty")
    args.border_width = 0
    args.border_color = None
    if args.border is not None:
        try:
            args.border_width, args.border_color = parse_border(args.border)
        except ValueError as exc:
            parser.error(str(exc))
    return args


def _allow_upscale(args: argparse.Namespace) -> bool:
    """True only when upscaling was requested and not explicitly refused.

    --no-upscale wins over the default behaviour and is rejected in
    combination with --upscale by parse_args, so this is a belt-and-
    braces check for namespaces built outside parse_args too.
    """
    return bool(getattr(args, "upscale", False)) and not bool(
        getattr(args, "no_upscale", False)
    )


def target_size(
    orig_w: int, orig_h: int, args: argparse.Namespace
) -> tuple[int, int]:
    """Compute the new (width, height), always preserving aspect ratio."""
    if args.max_dimension is not None:
        longest = max(orig_w, orig_h)
        scale = args.max_dimension / longest
        if scale >= 1 and not _allow_upscale(args):
            return orig_w, orig_h
        return max(1, round(orig_w * scale)), max(1, round(orig_h * scale))

    # Fit inside the --width x --height box (either side may be absent).
    # An absent side is unbounded (infinity), not the original size:
    # defaulting it to orig_w/orig_h capped the scale at 1.0, which made
    # --upscale a no-op whenever only one of --width/--height was given.
    box_w = args.width if args.width is not None else float("inf")
    box_h = args.height if args.height is not None else float("inf")
    scale = min(box_w / orig_w, box_h / orig_h)
    if scale >= 1 and not _allow_upscale(args):
        return orig_w, orig_h
    return max(1, round(orig_w * scale)), max(1, round(orig_h * scale))


def parse_border(value: str) -> tuple[int, tuple[int, int, int, int]]:
    """Parse --border WIDTHxCOLOR into (width, RGBA colour).

    WIDTH is a positive integer (1-1000 px per side). COLOR is a
    colour name Pillow knows (red, white, ...), #RGB / #RRGGBB /
    #RRGGBBAA hex, or bare RRGGBB hex. Raises ValueError with a
    user-facing message on anything else.
    """
    width_text, sep, color_text = value.partition("x")
    if not sep or not width_text.strip() or not color_text.strip():
        raise ValueError(
            f"invalid --border {value!r}: expected WIDTHxCOLOR, "
            "e.g. 10xred or 20x#000000"
        )
    try:
        width = int(width_text.strip())
    except ValueError:
        raise ValueError(
            f"invalid --border {value!r}: width must be a whole number "
            "of pixels, e.g. 10xred"
        ) from None
    if not 1 <= width <= 1000:
        raise ValueError(
            f"invalid --border {value!r}: width must be between 1 and "
            "1000 pixels"
        )
    color_text = color_text.strip()
    candidate = color_text
    if len(candidate) == 6 and all(
        c in "0123456789abcdefABCDEF" for c in candidate
    ):
        candidate = "#" + candidate  # bare RRGGBB
    try:
        rgba = ImageColor.getcolor(candidate, "RGBA")
    except (ValueError, SyntaxError):
        raise ValueError(
            f"invalid --border {value!r}: unknown colour "
            f"{color_text!r} (use a name like red, or #RRGGBB hex)"
        ) from None
    return width, rgba


def apply_border(
    img: Image.Image, width: int, color: tuple[int, int, int, int]
) -> Image.Image:
    """Add a solid `width`-px border of `color` (RGBA) on every side.

    The fill is converted to the image's mode: grayscale (L/LA) gets
    the colour's luminance so --grayscale output stays grayscale,
    palette/exotic modes go through RGB/RGBA first (a palette index
    cannot name an arbitrary border colour), CMYK gets the CMYK
    conversion of the colour.
    """
    if img.mode in ("L", "LA"):
        lum = Image.new("RGB", (1, 1), color[:3]).convert("L").getpixel((0, 0))
        fill = lum if img.mode == "L" else (lum, color[3])
        return ImageOps.expand(img, border=width, fill=fill)
    if img.mode == "CMYK":
        fill = Image.new("RGB", (1, 1), color[:3]).convert("CMYK").getpixel((0, 0))
        return ImageOps.expand(img, border=width, fill=fill)
    if img.mode == "RGBA":
        return ImageOps.expand(img, border=width, fill=color)
    if img.mode == "RGB":
        return ImageOps.expand(img, border=width, fill=color[:3])
    # P / PA / I / F / LAB / HSV / ...: normalise, keeping alpha when
    # the image has any (or the border colour itself is translucent).
    has_alpha = img.mode in ("PA", "RGBa") or (
        img.mode == "P" and "transparency" in img.info
    ) or color[3] < 255
    img = img.convert("RGBA" if has_alpha else "RGB")
    return ImageOps.expand(
        img, border=width, fill=color if has_alpha else color[:3]
    )


def apply_filters(
    img: Image.Image, blur: float | None, sharpen: int | None
) -> Image.Image:
    """Apply --blur (Gaussian) then --sharpen (unsharp mask) to img.

    Pillow cannot filter palette (P/PA), colour-space (LAB/HSV/YCbCr),
    bilevel ("1"), or integer/float (I/F) images ("image has wrong
    mode"), so those are normalised first: palette/colour-space to
    RGB (RGBA when the image carries transparency), bilevel and
    integer/float to L. Bilevel was missing from this list, so
    --blur/--sharpen on a 1-bit PNG/BMP failed outright. The alpha
    channel of RGBA/LA images is split off and re-attached untouched,
    so blurring does not soften the transparency edge or bleed the
    colours of fully transparent pixels into the visible image, and
    sharpening does not put a fringe on the alpha edge. Grayscale
    (L/LA) stays grayscale; CMYK is filtered channel-wise as-is.
    """
    if img.mode == "P":
        img = img.convert("RGBA" if "transparency" in img.info else "RGB")
    elif img.mode == "PA":
        img = img.convert("RGBA")
    elif img.mode in ("LAB", "HSV", "YCbCr"):
        img = img.convert("RGB")
    elif img.mode in ("1", "I", "F"):
        img = img.convert("L")
    elif img.mode == "RGBa":
        img = img.convert("RGBA")

    alpha = None
    if img.mode in ("RGBA", "LA"):
        alpha = img.split()[-1]
        img = img.convert("RGB" if img.mode == "RGBA" else "L")

    if blur is not None:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    if sharpen is not None:
        img = img.filter(
            ImageFilter.UnsharpMask(radius=2, percent=sharpen, threshold=3)
        )

    if alpha is not None:
        img = img.convert("RGBA" if img.mode == "RGB" else "LA")
        img.putalpha(alpha)
    return img


def apply_enhance(
    img: Image.Image, brightness: float | None, contrast: float | None
) -> Image.Image:
    """Apply --brightness then --contrast (multiplier factors).

    1.0 (or None) leaves that adjustment out; if both are no-ops the
    image is returned untouched, mode and palette included. The
    alpha channel of RGBA/LA images is split off and re-attached
    untouched, so transparency never gets brighter or more
    contrasty. Modes ImageEnhance cannot handle are normalised
    first, like apply_filters does: palette/colour-space to RGB
    (RGBA with transparency), bilevel/integer/float to L. CMYK also
    goes through RGB: enhancing its channels directly would add
    ink, so --brightness 2 would darken instead of brighten.
    Grayscale (L/LA) stays grayscale.
    """
    if brightness in (None, 1.0) and contrast in (None, 1.0):
        return img
    if img.mode == "P":
        img = img.convert("RGBA" if "transparency" in img.info else "RGB")
    elif img.mode == "PA":
        img = img.convert("RGBA")
    elif img.mode in ("LAB", "HSV", "YCbCr", "CMYK"):
        img = img.convert("RGB")
    elif img.mode in ("1", "I", "F"):
        img = img.convert("L")
    elif img.mode == "RGBa":
        img = img.convert("RGBA")

    alpha = None
    if img.mode in ("RGBA", "LA"):
        alpha = img.split()[-1]
        img = img.convert("RGB" if img.mode == "RGBA" else "L")

    if brightness not in (None, 1.0):
        img = ImageEnhance.Brightness(img).enhance(brightness)
    if contrast not in (None, 1.0):
        img = ImageEnhance.Contrast(img).enhance(contrast)

    if alpha is not None:
        img = img.convert("RGBA" if img.mode == "RGB" else "LA")
        img.putalpha(alpha)
    return img


def apply_watermark(
    img: Image.Image, text: str, position: str = "bottom-right", opacity: int = 50
) -> Image.Image:
    """Overlay semi-transparent text on img. Returns an RGBA image.

    Font size scales with the image width and shrinks until the text fits.
    White text with a thin dark outline, so it stays readable on light
    and dark backgrounds alike.
    """
    base = img.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    alpha = max(0, min(255, round(255 * opacity / 100)))

    size = max(12, base.width // 25)
    font = None
    text_w = text_h = 0
    left = top = 0
    while size >= 8:
        try:
            font = ImageFont.load_default(size=size)
        except TypeError:  # older Pillow: load_default() takes no size
            font = ImageFont.load_default()
            size = 8  # cannot shrink further; stop after this pass
        left, top, right, bottom = draw.textbbox(
            (0, 0), text, font=font, stroke_width=1
        )
        text_w, text_h = right - left, bottom - top
        if text_w <= base.width - 20:
            break
        size -= 2

    margin = 10
    if position == "bottom-right":
        x, y = base.width - text_w - margin, base.height - text_h - margin
    elif position == "bottom-left":
        x, y = margin, base.height - text_h - margin
    elif position == "top-right":
        x, y = base.width - text_w - margin, margin
    elif position == "top-left":
        x, y = margin, margin
    else:  # center
        x, y = (base.width - text_w) // 2, (base.height - text_h) // 2

    draw.text(
        (x - left, y - top),
        text,
        font=font,
        fill=(255, 255, 255, alpha),
        stroke_width=1,
        stroke_fill=(0, 0, 0, alpha),
    )
    return Image.alpha_composite(base, overlay)


def rotate_image(img: Image.Image, degrees: int) -> Image.Image:
    """Rotate img clockwise by degrees.

    Multiples of 90° use transpose (exact, no resampling); any other
    angle uses rotate() with the canvas expanded to fit, resampled
    bicubic — corners come out black (transparent black when the
    image has alpha). 0 (or a multiple of 360) is a no-op. Negative
    degrees rotate counter-clockwise.
    """
    deg = degrees % 360
    if deg == 0:
        return img
    if deg == 90:
        return img.transpose(Image.ROTATE_270)  # Pillow ROTATE_90 is CCW
    if deg == 180:
        return img.transpose(Image.ROTATE_180)
    if deg == 270:
        return img.transpose(Image.ROTATE_90)
    # rotate()'s default fill is 0 in every channel, which is only
    # black for RGB/L: CMYK (0,0,0,0) is white, a palette image gets
    # whatever colour index 0 happens to be, and LAB (0,0,0) is a
    # saturated colour — so the documented black corners came out
    # white/red/etc. Normalise palette images (index interpolation
    # is meaningless anyway) and pass each mode's actual black.
    if img.mode == "P":
        img = img.convert("RGBA" if "transparency" in img.info else "RGB")
    elif img.mode == "PA":
        img = img.convert("RGBA")
    fill = {
        "CMYK": (0, 0, 0, 255),
        "LAB": (0, 128, 128),
        "YCbCr": (0, 128, 128),
        "RGBX": (0, 0, 0, 255),
        "RGBa": (0, 0, 0, 0),
        "RGBA": (0, 0, 0, 0),
        "LA": (0, 0),
    }.get(img.mode, 0)
    return img.rotate(-deg, expand=True, resample=Image.BICUBIC,
                      fillcolor=fill)


def flip_mirror(img: Image.Image, flip: bool, mirror: bool) -> Image.Image:
    """Apply --flip (top-to-bottom) and/or --mirror (left-to-right).

    Transpose-based, so exact for every mode (palette indices and
    alpha move with their pixels, nothing is resampled). Both
    together equal a 180° rotation.
    """
    if flip:
        img = img.transpose(Image.FLIP_TOP_BOTTOM)
    if mirror:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    return img


def center_crop(
    img: Image.Image, target_w: int, target_h: int, position: str = "center"
) -> Image.Image:
    """Crop img to the target_w x target_h aspect ratio, keeping the
    part of the image `position` names.

    `position` is center (the default), an edge (top, bottom, left,
    right), or a corner (top-left, top-right, bottom-left,
    bottom-right). The longer side is trimmed; the shorter side is
    untouched. Only the axis being trimmed is affected — "top" on a
    landscape image still centers horizontally, and "left" on a
    portrait image still centers vertically. If the image already has
    the target aspect ratio this is a no-op. Cropping to the aspect
    (not to exact pixels) leaves the resize step in charge of the
    final size, so the no-upscale rule still applies: a cropped image
    smaller than the target is kept at its cropped size unless
    --upscale is passed.
    """
    w, h = img.size
    target_aspect = target_w / target_h
    aspect = w / h
    # Anchor fractions along each axis: 0 = start edge, 0.5 = centre,
    # 1 = end edge. "center" is 0.5 on both axes; an edge names one
    # axis and leaves the other centred; a corner names both.
    x_anchor = 0.5
    y_anchor = 0.5
    if "left" in position:
        x_anchor = 0.0
    elif "right" in position:
        x_anchor = 1.0
    if "top" in position:
        y_anchor = 0.0
    elif "bottom" in position:
        y_anchor = 1.0
    if aspect > target_aspect:
        new_w = max(1, round(h * target_aspect))
        left = min(max(0, round((w - new_w) * x_anchor)), w - new_w)
        return img.crop((left, 0, left + new_w, h))
    if aspect < target_aspect:
        new_h = max(1, round(w / target_aspect))
        top = min(max(0, round((h - new_h) * y_anchor)), h - new_h)
        return img.crop((0, top, w, top + new_h))
    return img


def to_grayscale(img: Image.Image) -> Image.Image:
    """Convert img to grayscale, preserving transparency if present.

    Images with an alpha channel become "LA" (luminance + alpha) so a
    transparent PNG stays transparent; everything else becomes "L".
    LAB images cannot convert straight to L (Pillow raises
    "conversion from LAB to RGB not supported"), so they go through
    RGB first — the same normalisation the per-format save branches
    already do for LAB output.
    """
    if img.mode == "LAB":
        img = img.convert("RGB")
    if img.mode in ("RGBA", "LA", "PA") or (
        img.mode == "P" and "transparency" in img.info
    ):
        return img.convert("LA")
    if img.mode == "L":
        return img
    return img.convert("L")


def strip_metadata(img: Image.Image) -> Image.Image:
    """Remove all metadata from img, in place, before saving.

    Drops EXIF, the ICC profile, DPI, any PNG text chunks
    (im.text), embedded comments, and XMP. The comment/XMP entries
    matter: Pillow carries img.info["comment"] over on save, so a
    JPEG or GIF comment (which can hold anything) used to survive
    --strip-metadata untouched. Pixel data and the "transparency"
    entry a palette image needs are untouched. Call this after exif_transpose has
    already applied the orientation, and just before save(), so no
    later step can re-attach anything — resize/rotate/crop/convert
    all copy img.info forward.
    """
    for key in ("exif", "icc_profile", "dpi", "comment", "xmp"):
        img.info.pop(key, None)
    text = getattr(img, "text", None)
    if isinstance(text, dict):
        text.clear()
    return img


def process_image(src: Path, dst: Path, args: argparse.Namespace) -> tuple[int, int, int, int, str]:
    """Resize/compress one image.

    Returns (orig_w, orig_h, new_w, new_h, fmt) — the input's true
    size, the output size, and the Pillow format name the file was
    actually saved as (needed for the done line's quality note).
    """
    with Image.open(src) as img:
        img = ImageOps.exif_transpose(img)  # honour phone/camera rotation
        # Pillow cannot resize 16-bit grayscale ("I;16") images: resize()
        # raises "image has wrong mode", so a 16-bit TIFF failed outright
        # even when just keeping its own format. Normalise to 32-bit
        # integer ("I") first — pixel values are preserved (unlike "L",
        # which saturates them) and the per-format save branches below
        # already handle "I".
        if img.mode == "I;16":
            img = img.convert("I")
        # The "done:" line reports the input's true size: capture it
        # before rotation/cropping change the dimensions, so a
        # 1600x1200 photo cropped to a square reports "1600x1200 ->
        # 800x800" instead of the cropped 1200x1200 as its original
        # size. The resize itself still works on the rotated/cropped
        # image (pre_w/pre_h below).
        orig_w, orig_h = img.size
        # Rotate before measuring: --width/--height apply to the rotated
        # dimensions (a 1600x1200 photo rotated 90° is 1200x1600).
        if getattr(args, "rotate", 0):
            img = rotate_image(img, args.rotate)
        # Flip/mirror are orientation transforms like rotation, so
        # they run right after it and before cropping: --crop-position
        # anchors to the flipped image, and the watermark/border
        # added later are never flipped.
        if getattr(args, "flip", False) or getattr(args, "mirror", False):
            img = flip_mirror(
                img, getattr(args, "flip", False), getattr(args, "mirror", False)
            )
        # Crop after rotation, before resizing: --width/--height describe
        # the cropped image, so the output ends up exactly that size.
        if getattr(args, "crop", False):
            img = center_crop(
                img, args.width, args.height,
                getattr(args, "crop_position", "center"),
            )
        pre_w, pre_h = img.size
        new_w, new_h = target_size(pre_w, pre_h, args)

        if (new_w, new_h) != (pre_w, pre_h):
            img = img.resize((new_w, new_h), Image.LANCZOS)

        grayscale_alpha = False
        if getattr(args, "grayscale", False):
            img = to_grayscale(img)
            grayscale_alpha = img.mode == "LA"

        brightness = getattr(args, "brightness", None)
        contrast = getattr(args, "contrast", None)
        if brightness is not None or contrast is not None:
            # After resizing/grayscale, before blur/sharpen,
            # watermark, and border: filters work on the final
            # tones, and the watermark/border keep exact colours.
            img = apply_enhance(img, brightness, contrast)

        blur = getattr(args, "blur", None)
        sharpen = getattr(args, "sharpen", None)
        if blur is not None or sharpen is not None:
            # After resizing/grayscale, before watermark/border, so
            # the watermark text and border stay sharp.
            img = apply_filters(img, blur, sharpen)

        if args.watermark:
            img = apply_watermark(
                img, args.watermark, args.watermark_position, args.watermark_opacity
            )
            if getattr(args, "grayscale", False):
                # apply_watermark() returns RGBA, which undid the
                # grayscale conversion above — a grayscale image came
                # out as an RGBA PNG. Convert back, keeping LA when
                # the greyscale image had transparency.
                img = img.convert("LA" if grayscale_alpha else "L")

        border_width = getattr(args, "border_width", 0) or 0
        if border_width:
            img = apply_border(img, border_width, args.border_color)
            new_w, new_h = img.size

        fmt = args.output_format
        if fmt is None:
            fmt = Image.registered_extensions().get(src.suffix.lower())
        if fmt is None:
            fmt = img.format or "PNG"

        save_kwargs: dict = {}
        if fmt in QUALITY_FORMATS:
            # A namespace built outside parse_args may carry no quality
            # (None); fall back to the default 85 rather than passing
            # None to Pillow.
            save_kwargs["quality"] = getattr(args, "quality", None) or 85
            # JPEG has no alpha channel; composite transparency onto white.
            # WebP supports alpha, so it is left untouched.
            if fmt == "JPEG":
                # A palette image carrying transparency ("P" with a
                # transparency entry) used to be converted straight to
                # RGB, which turned its transparent pixels black —
                # unlike RGBA/LA/PA inputs, which composite onto white
                # below. Go through RGBA first so it composites too.
                if img.mode == "P" and "transparency" in img.info:
                    img = img.convert("RGBA")
                if img.mode in ("RGBA", "LA", "PA"):
                    background = Image.new("RGB", img.size, (255, 255, 255))
                    alpha = img.convert("RGBA").split()[3]
                    background.paste(img.convert("RGBA"), mask=alpha)
                    img = background
                elif img.mode != "RGB":
                    img = img.convert("RGB")
            elif fmt == "WEBP":
                # WebP only accepts RGB, RGBA and L; palette/grey-alpha and
                # exotic modes must be converted first or save() fails.
                if img.mode == "P":
                    img = img.convert("RGBA" if "transparency" in img.info else "RGB")
                elif img.mode in ("LA", "PA"):
                    img = img.convert("RGBA")
                elif img.mode not in ("RGB", "RGBA", "L"):
                    img = img.convert("RGB")
        elif fmt == "PNG":
            save_kwargs["optimize"] = True
            # PNG cannot store CMYK, palette-with-alpha, float pixels,
            # or colour-space modes: a LAB TIFF failed outright
            # ("cannot write mode LAB as PNG") instead of converting
            # the way CMYK already did. RGBa keeps its alpha (RGBA);
            # the rest become plain RGB.
            if img.mode == "CMYK":
                img = img.convert("RGB")
            elif img.mode == "PA":
                img = img.convert("RGBA")
            elif img.mode == "F":
                img = img.convert("RGB")
            elif img.mode == "RGBa":
                img = img.convert("RGBA")
            elif img.mode in ("LAB", "HSV", "YCbCr", "RGBX"):
                img = img.convert("RGB")
        elif fmt == "GIF":
            # GIF cannot store CMYK, palette-with-alpha, or
            # colour-space modes (same LAB-TIFF failure as PNG).
            if img.mode == "CMYK":
                img = img.convert("RGB")
            elif img.mode == "PA":
                img = img.convert("RGBA")
            elif img.mode in ("LAB", "HSV", "YCbCr", "RGBX", "RGBa"):
                img = img.convert("RGB")
        elif fmt == "BMP":
            # BMP cannot store CMYK, grey-alpha, palette-with-alpha,
            # integer/float pixels (RGBA itself is fine), or
            # colour-space modes (same LAB-TIFF failure as PNG).
            if img.mode == "CMYK":
                img = img.convert("RGB")
            elif img.mode in ("LA", "PA"):
                img = img.convert("RGBA")
            elif img.mode in ("I", "I;16", "F"):
                img = img.convert("RGB")
            elif img.mode in ("LAB", "HSV", "YCbCr", "RGBX", "RGBa"):
                img = img.convert("RGB")
        elif fmt == "TIFF":
            # TIFF stores most modes, but not HSV or premultiplied
            # alpha (RGBa) — same class of failure as the LAB case.
            if img.mode in ("HSV", "RGBa"):
                img = img.convert("RGB")

        if getattr(args, "strip_metadata", False):
            img = strip_metadata(img)

        dst.parent.mkdir(parents=True, exist_ok=True)
        img.save(dst, format=fmt, **save_kwargs)
        return orig_w, orig_h, new_w, new_h, fmt


def output_name(src: Path, args: argparse.Namespace) -> str:
    """Output file name: same name, but with the converted format's
    extension when --format/--webp is used."""
    if args.output_format is None:
        return src.name
    ext = FORMAT_EXTENSIONS[args.output_format]
    if src.suffix.lower() == ext:
        return src.name
    return src.stem + ext


def collect_images(path: Path, recursive: bool = False) -> list[Path]:
    """All supported image files under path.

    A single file returns just itself; a folder returns its images —
    top level only by default, or at every depth with --recursive
    (sorted, so batch order is deterministic).
    """
    if path.is_file():
        return [path]
    if recursive:
        return sorted(
            p for p in path.rglob("*")
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
        )
    return sorted(
        p for p in path.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def output_path(src: Path, img_path: Path, out_dir: Path,
                args: argparse.Namespace) -> Path:
    """Output path for one image: same name (or the converted format's
    extension), preserving the input's subfolder structure — a folder
    input's sub/foo.jpg lands in <out>/sub/foo.jpg, so same-named files
    in different subfolders never collide. A single-file input or a
    flat batch just lands directly in the output directory."""
    name = output_name(img_path, args)
    if src.is_dir():
        rel = img_path.relative_to(src)
        return out_dir / rel.parent / name
    return out_dir / name


def unique_output_path(dst: Path, claimed: set[Path]) -> Path:
    """Return dst, or a suffixed variant if dst is already claimed by an
    earlier file in this run.

    Two inputs can map to one output name when converting formats
    (a.jpg and a.png both become a.webp); the second used to silently
    overwrite the first, so the run reported "2 image(s) processed"
    while only one output survived. Now it becomes a-1.webp instead.
    Only this run's claims count: a pre-existing file in the output
    folder is still overwritten, so re-running the same command stays
    idempotent instead of spawning a-1.webp, a-2.webp, ...
    """
    if dst not in claimed:
        return dst
    stem, suffix = dst.stem, dst.suffix
    n = 1
    while True:
        candidate = dst.with_name(f"{stem}-{n}{suffix}")
        if candidate not in claimed:
            return candidate
        n += 1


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

    if args.recursive and src.is_file():
        print("error: --recursive needs a folder input, not a single file",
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

    images = collect_images(src, recursive=args.recursive)

    # Fix: when --out sits inside the input folder (e.g. --out
    # photos/resized with --recursive), the previous run's outputs were
    # collected as inputs again — re-compressed on every run, counted
    # twice, and nested into resized/resized/. Exclude the output tree
    # from the inputs (never for --in-place, where the output directory
    # is the input folder itself).
    out_resolved = None
    if src.is_dir() and not args.in_place:
        out_resolved = out_dir.resolve()
        images = [p for p in images if out_resolved not in p.resolve().parents]

    if src.is_dir():
        def _inside_out(p: Path) -> bool:
            return out_resolved is not None and out_resolved in p.resolve().parents

        if args.recursive:
            skipped = sorted(
                str(p.relative_to(src)) for p in src.rglob("*")
                if p.is_file()
                and p.suffix.lower() not in SUPPORTED_EXTENSIONS
                and not _inside_out(p)
            )
        else:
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
    # Output paths claimed by earlier files in this run, so two inputs
    # mapping to one output name (a.jpg + a.png -> a.webp) cannot
    # silently overwrite each other.
    claimed: set[Path] = set()
    for img_path in images:
        if args.in_place:
            dst = img_path
        else:
            dst = output_path(src, img_path, out_dir, args)
            dst = unique_output_path(dst, claimed)
            claimed.add(dst)
        try:
            orig_w, orig_h, new_w, new_h, fmt = process_image(img_path, dst, args)
        except Exception as exc:  # corrupt file, unreadable, etc. — keep going
            print(f"failed: {img_path.name}: {exc}", file=sys.stderr)
            continue
        before = img_path.stat().st_size if not args.in_place else None
        after = dst.stat().st_size
        size_note = ""
        if before is not None:
            size_note = f", {before:,} -> {after:,} bytes"
        changed = " (dimensions unchanged — not upscaled)" if (new_w, new_h) == (orig_w, orig_h) else ""
        renamed = f" -> {dst.name}" if dst.name != img_path.name else ""
        # When --quality was given explicitly, say what happened to
        # it: applied for JPEG/WebP, ignored (with a note, not an
        # error) for a lossless output format. Unset stays silent.
        quality_note = ""
        if getattr(args, "quality_explicit", False):
            if fmt in QUALITY_FORMATS:
                quality_note = f", quality {args.quality}"
            else:
                quality_note = f", --quality ignored for {fmt} (lossless)"
        metadata_note = (
            ", metadata stripped" if getattr(args, "strip_metadata", False) else ""
        )
        border_note = (
            f", border {args.border_width}px"
            if getattr(args, "border_width", 0) else ""
        )
        flip_note = ""
        if getattr(args, "flip", False):
            flip_note += ", flipped"
        if getattr(args, "mirror", False):
            flip_note += ", mirrored"
        filter_note = ""
        if getattr(args, "brightness", None) is not None:
            filter_note += f", brightness {args.brightness:g}"
        if getattr(args, "contrast", None) is not None:
            filter_note += f", contrast {args.contrast:g}"
        if getattr(args, "blur", None) is not None:
            filter_note += f", blur {args.blur:g}"
        if getattr(args, "sharpen", None) is not None:
            filter_note += f", sharpen {args.sharpen}"
        print(f"done: {img_path.name}{renamed}: {orig_w}x{orig_h} -> {new_w}x{new_h}"
              f"{size_note}{changed}{quality_note}{metadata_note}{border_note}{filter_note}{flip_note}")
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
