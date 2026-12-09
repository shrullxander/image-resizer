#!/usr/bin/env python3
"""Checks for image-resizer — run from the repo root:

    python3 tests/test_resize.py

Uses the fixtures in tests/input, tests/batch, tests/batch2 (regenerate
with tests/make_test_images.py if they are missing) and builds the CMYK /
grey-alpha fixtures it needs in a temp dir. Prints one line per check and
a PASS/FAIL summary; exits non-zero if any check fails.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESIZE = ROOT / "resize.py"
INPUT = HERE / "input"
BATCH = HERE / "batch"
BATCH2 = HERE / "batch2"

passed = 0
failed = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global passed, failed
    if ok:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


def run(*argv: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(RESIZE), *[str(a) for a in argv]],
        capture_output=True, text=True, cwd=cwd,
    )


def size_of(path: Path) -> tuple[int, int]:
    with Image.open(path) as im:
        return im.size


def mode_of(path: Path) -> str:
    with Image.open(path) as im:
        return im.mode


def format_of(path: Path) -> str | None:
    with Image.open(path) as im:
        return im.format


def pixels_differ(a: Path, b: Path) -> bool:
    with Image.open(a) as ia, Image.open(b) as ib:
        return ImageChops.difference(
            ia.convert("RGB"), ib.convert("RGB")
        ).getbbox() is not None


def pixels_equal(a: Path, b: Path) -> bool:
    return not pixels_differ(a, b)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="image-resizer-checks-"))
    try:
        # --- regression: basic resize behaviour -------------------------
        out = tmp / "r1"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--out", out)
        check("resize width 800", r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 600), r.stderr.strip())

        out = tmp / "r2"
        r = run(INPUT / "portrait.png", "--height", 600, "--out", out)
        check("resize height 600", r.returncode == 0
              and size_of(out / "portrait.png") == (400, 600), r.stderr.strip())

        out = tmp / "r3"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--height", 600,
                "--out", out)
        check("fit inside 800x600 box", r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 600), r.stderr.strip())

        out = tmp / "r4"
        r = run(INPUT / "landscape.jpg", "--max-dimension", 1024, "--out", out)
        check("max-dimension 1024", r.returncode == 0
              and size_of(out / "landscape.jpg") == (1024, 768), r.stderr.strip())

        out = tmp / "r5"
        r = run(INPUT / "small.jpg", "--width", 800, "--out", out)
        check("no upscale by default", r.returncode == 0
              and size_of(out / "small.jpg") == (400, 400), r.stderr.strip())

        out = tmp / "r6"
        r = run(INPUT / "small.jpg", "--width", 800, "--upscale", "--out", out)
        check("upscale with --upscale", r.returncode == 0
              and size_of(out / "small.jpg") == (800, 800), r.stderr.strip())

        # --- new feature: --no-upscale ----------------------------------
        out = tmp / "n1"
        r = run(INPUT / "small.jpg", "--width", 800, "--no-upscale",
                "--out", out)
        check("no-upscale: width on small image keeps original size",
              r.returncode == 0
              and size_of(out / "small.jpg") == (400, 400), r.stderr.strip())

        out = tmp / "n2"
        r = run(INPUT / "small.jpg", "--height", 800, "--no-upscale",
                "--out", out)
        check("no-upscale: height on small image keeps original size",
              r.returncode == 0
              and size_of(out / "small.jpg") == (400, 400), r.stderr.strip())

        out = tmp / "n3"
        r = run(INPUT / "small.jpg", "--max-dimension", 1024,
                "--no-upscale", "--out", out)
        check("no-upscale: max-dimension on small image keeps original size",
              r.returncode == 0
              and size_of(out / "small.jpg") == (400, 400), r.stderr.strip())

        out = tmp / "n4"
        r = run(INPUT / "landscape.jpg", "--width", 2000, "--height", 600,
                "--no-upscale", "--out", out)
        check("no-upscale: box fit still shrinks when one side forces downscale",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 600), r.stderr.strip())

        out = tmp / "n5"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--no-upscale",
                "--out", out)
        check("no-upscale: downscale still works", r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 600), r.stderr.strip())

        out = tmp / "n6"
        r = run(INPUT / "small.jpg", "--width", 800, "--no-upscale",
                "--format", "webp", "--out", out)
        check("no-upscale: format conversion still applies",
              r.returncode == 0
              and (out / "small.webp").exists()
              and format_of(out / "small.webp") == "WEBP"
              and size_of(out / "small.webp") == (400, 400), r.stderr.strip())

        plain_n = tmp / "n-plain"
        run(INPUT / "small.jpg", "--width", 800, "--no-upscale",
            "--format", "png", "--out", plain_n)
        marked_n = tmp / "n-marked"
        r = run(INPUT / "small.jpg", "--width", 800, "--no-upscale",
                "--format", "png", "--watermark", "© Simple",
                "--out", marked_n)
        check("no-upscale: watermark still applies at original size",
              r.returncode == 0
              and size_of(marked_n / "small.png") == (400, 400)
              and pixels_differ(plain_n / "small.png",
                                marked_n / "small.png"), r.stderr.strip())

        out = tmp / "n-batch"
        r = run(BATCH, "--width", 2000, "--no-upscale", "--out", out)
        check("no-upscale: batch keeps original sizes",
              r.returncode == 0
              and "3 image(s) processed" in r.stdout
              and size_of(out / "a.jpg") == (1600, 1200)
              and size_of(out / "b.jpg") == (1200, 900)
              and size_of(out / "c.png") == (600, 900), r.stderr.strip())

        r = run(INPUT / "small.jpg", "--width", 800, "--upscale",
                "--no-upscale", "--out", tmp / "n-conflict")
        check("upscale + no-upscale rejected", r.returncode == 2)

        out = tmp / "r7"
        r = run(INPUT / "exif.jpg", "--width", 600, "--out", out)
        check("EXIF orientation honoured", r.returncode == 0
              and size_of(out / "exif.jpg") == (600, 900), r.stderr.strip())

        # --- regression: format conversion ------------------------------
        out = tmp / "r8"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--format", "webp",
                "--out", out)
        check("convert to webp", r.returncode == 0
              and (out / "landscape.webp").exists()
              and format_of(out / "landscape.webp") == "WEBP", r.stderr.strip())

        out = tmp / "r9"
        r = run(INPUT / "portrait.png", "--width", 400, "--format", "jpg",
                "--out", out)
        check("RGBA png -> jpg composites alpha", r.returncode == 0
              and mode_of(out / "portrait.jpg") == "RGB"
              and size_of(out / "portrait.jpg") == (400, 600), r.stderr.strip())

        out = tmp / "r10"
        r = run(INPUT / "palette.gif", "--width", 350, "--format", "webp",
                "--out", out)
        check("palette gif -> webp", r.returncode == 0
              and (out / "palette.webp").exists(), r.stderr.strip())

        # --- regression: batch, broken file, error paths ----------------
        out = tmp / "r11"
        r = run(BATCH, "--max-dimension", 1024, "--out", out)
        check("batch: 3 processed, non-image skipped", r.returncode == 0
              and "3 image(s) processed" in r.stdout
              and "skipped (not an image): notes.txt" in r.stdout, r.stderr.strip())

        out = tmp / "r12"
        r = run(BATCH2, "--max-dimension", 800, "--out", out)
        check("batch with corrupt file continues", r.returncode == 0
              and "1 image(s) processed" in r.stdout
              and "failed: broken.jpg" in r.stderr, r.stderr.strip())

        r = run(INPUT / "landscape.jpg", "--width", 800, "--max-dimension", 500)
        check("width + max-dimension rejected", r.returncode == 2)

        r = run(INPUT / "landscape.jpg", "--width", 800, "--out", INPUT)
        check("--out = input folder refused", r.returncode == 2)

        r = run(tmp / "does-not-exist.jpg", "--width", 800)
        check("missing input rejected", r.returncode == 2)

        # --- watermark ----------------------------------------------------
        plain = tmp / "w-plain"
        run(INPUT / "landscape.jpg", "--width", 800, "--format", "png",
            "--out", plain)
        marked = tmp / "w-marked"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--format", "png",
                "--watermark", "© Simple", "--out", marked)
        check("watermark: output written at right size",
              r.returncode == 0
              and size_of(marked / "landscape.png") == (800, 600),
              r.stderr.strip())
        check("watermark: pixels actually change",
              pixels_differ(plain / "landscape.png", marked / "landscape.png"))

        positions = {}
        for pos in ("bottom-right", "bottom-left", "top-right",
                    "top-left", "center"):
            out = tmp / f"w-{pos}"
            r = run(INPUT / "landscape.jpg", "--width", 800, "--format", "png",
                    "--watermark", "© Simple", "--watermark-position", pos,
                    "--out", out)
            positions[pos] = out / "landscape.png"
            check(f"watermark position {pos}", r.returncode == 0
                  and positions[pos].exists(), r.stderr.strip())
        check("watermark: center differs from bottom-right",
              pixels_differ(positions["center"], positions["bottom-right"]))
        check("watermark: top-left differs from bottom-right",
              pixels_differ(positions["top-left"], positions["bottom-right"]))

        out = tmp / "w-op0"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--format", "png",
                "--watermark", "© Simple", "--watermark-opacity", 0,
                "--out", out)
        check("watermark opacity 0 = no visible change",
              r.returncode == 0
              and pixels_equal(plain / "landscape.png", out / "landscape.png"),
              r.stderr.strip())

        out = tmp / "w-op100"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--format", "png",
                "--watermark", "© Simple", "--watermark-opacity", 100,
                "--out", out)
        check("watermark opacity 100 differs from opacity 50",
              r.returncode == 0
              and pixels_differ(marked / "landscape.png",
                                out / "landscape.png"), r.stderr.strip())

        out = tmp / "w-webp"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--format", "webp",
                "--watermark", "© Simple", "--out", out)
        check("watermark + webp conversion", r.returncode == 0
              and (out / "landscape.webp").exists(), r.stderr.strip())

        out = tmp / "w-long"
        r = run(INPUT / "small.jpg", "--width", 400, "--format", "png",
                "--watermark",
                "a very long watermark that cannot fit at full size",
                "--out", out)
        check("watermark long text shrinks to fit small image",
              r.returncode == 0 and (out / "small.png").exists(),
              r.stderr.strip())

        copy = tmp / "w-inplace.jpg"
        shutil.copy(INPUT / "small.jpg", copy)
        r = run(copy, "--width", 200, "--watermark", "© Simple", "--in-place")
        check("watermark + --in-place", r.returncode == 0
              and size_of(copy) == (200, 200), r.stderr.strip())

        r = run(INPUT / "landscape.jpg", "--width", 800,
                "--watermark-position", "center")
        check("position without --watermark rejected", r.returncode == 2)

        r = run(INPUT / "landscape.jpg", "--width", 800,
                "--watermark", "x", "--watermark-opacity", 101)
        check("opacity 101 rejected", r.returncode == 2)

        # --- fix: mode conversion for png/gif/bmp -----------------------
        cmyk = tmp / "cmyk.jpg"
        Image.new("CMYK", (400, 300), (0, 128, 255, 0)).save(cmyk, quality=95)
        la = tmp / "la.png"
        Image.new("LA", (400, 300), (200, 128)).save(la)

        for fmt in ("png", "gif", "bmp"):
            out = tmp / f"f-cmyk-{fmt}"
            r = run(cmyk, "--width", 200, "--format", fmt, "--out", out)
            check(f"fix: CMYK jpeg -> {fmt}", r.returncode == 0
                  and len(list(out.iterdir())) == 1, r.stderr.strip())
        out = tmp / "f-cmyk-png-mode"
        run(cmyk, "--width", 200, "--format", "png", "--out", out)
        check("fix: CMYK jpeg -> png is RGB",
              mode_of(out / "cmyk.png") == "RGB")

        out = tmp / "f-la-bmp"
        r = run(la, "--width", 200, "--format", "bmp", "--out", out)
        check("fix: grey-alpha png -> bmp", r.returncode == 0
              and (out / "la.bmp").exists(), r.stderr.strip())

        # --- fix: 16-bit grayscale TIFF ("I;16") -------------------------
        # Pillow cannot resize "I;16" at all (resize() raises "image has
        # wrong mode"), so such a TIFF failed outright, even with no
        # format conversion. Fixture built in tmp like the CMYK one above.
        i16 = tmp / "i16.tiff"
        Image.new("I;16", (400, 300), 1000).save(i16)

        out = tmp / "f-i16"
        r = run(i16, "--width", 200, "--out", out)
        check("fix: 16-bit grayscale TIFF resizes", r.returncode == 0
              and size_of(out / "i16.tiff") == (200, 150), r.stderr.strip())

        out = tmp / "f-i16-png"
        r = run(i16, "--width", 200, "--format", "png", "--out", out)
        check("fix: 16-bit grayscale TIFF -> png", r.returncode == 0
              and (out / "i16.png").exists()
              and size_of(out / "i16.png") == (200, 150), r.stderr.strip())

        # --- new feature: --recursive -----------------------------------
        # Nested folder: same-named files in different subfolders must
        # both survive (output mirrors the folder structure), and
        # non-images at any depth are skipped.
        nested_in = tmp / "nested-in"
        (nested_in / "sub1").mkdir(parents=True)
        (nested_in / "sub2").mkdir(parents=True)
        Image.new("RGB", (200, 100), "red").save(nested_in / "sub1" / "same.jpg")
        Image.new("RGB", (200, 100), "blue").save(nested_in / "sub2" / "same.jpg")
        Image.new("RGB", (200, 100), "green").save(nested_in / "top.jpg")
        (nested_in / "sub1" / "notes.txt").write_text("not an image")

        out = tmp / "rec-out"
        r = run(nested_in, "--width", 100, "--recursive", "--out", out)
        check("recursive: nested files processed, structure mirrored",
              r.returncode == 0
              and "3 image(s) processed" in r.stdout
              and size_of(out / "sub1" / "same.jpg") == (100, 50)
              and size_of(out / "sub2" / "same.jpg") == (100, 50)
              and size_of(out / "top.jpg") == (100, 50)
              and "skipped (not an image): sub1/notes.txt" in r.stdout,
              r.stderr.strip())
        check("recursive: same-named files in different folders differ",
              pixels_differ(out / "sub1" / "same.jpg",
                            out / "sub2" / "same.jpg"))

        out = tmp / "flat-out"
        r = run(nested_in, "--width", 100, "--out", out)
        check("non-recursive: subfolders ignored",
              r.returncode == 0
              and "1 image(s) processed" in r.stdout
              and size_of(out / "top.jpg") == (100, 50)
              and not (out / "sub1").exists(), r.stderr.strip())

        r = run(INPUT / "landscape.jpg", "--width", 800, "--recursive")
        check("recursive with a single file rejected", r.returncode == 2)

        # --- new feature: --rotate --------------------------------------
        # landscape.jpg is 1600x1200; rotated 90° it is 1200x1600, so
        # --width 800 after rotation gives (800, 1067), not (800, 600).
        out = tmp / "rot90"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--rotate", 90,
                "--out", out)
        check("rotate 90: dimensions swap, width applies after rotation",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 1067),
              r.stderr.strip())

        out = tmp / "rot270"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--rotate", 270,
                "--out", out)
        check("rotate 270: dimensions swap too",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 1067),
              r.stderr.strip())

        out = tmp / "rot-90"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--rotate", -90,
                "--out", out)
        check("rotate -90 equals rotate 270",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 1067),
              r.stderr.strip())

        check("rotate 90 vs 270 are different images",
              pixels_differ(tmp / "rot90" / "landscape.jpg",
                            tmp / "rot270" / "landscape.jpg"))

        out = tmp / "rot180"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--rotate", 180,
                "--out", out)
        check("rotate 180: dimensions unchanged",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 600),
              r.stderr.strip())

        out = tmp / "rot360"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--rotate", 360,
                "--out", out)
        check("rotate 360: no-op",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 600),
              r.stderr.strip())

        out = tmp / "rot45"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--rotate", 45,
                "--out", out)
        check("rotate 45: arbitrary angle resamples with expanded canvas",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 800),
              r.stderr.strip())

        out = tmp / "rot-max"
        r = run(INPUT / "landscape.jpg", "--max-dimension", 1024,
                "--rotate", 90, "--out", out)
        check("rotate 90 + max-dimension applies to rotated size",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (768, 1024),
              r.stderr.strip())

        # --- fix: palette PNG with transparency -> JPEG -----------------
        # Transparent palette pixels used to come out black in JPEG
        # (P was converted straight to RGB); RGBA/LA/PA inputs already
        # composite onto white. Fixture built in tmp like the CMYK one.
        pal = tmp / "pal.png"
        pal_im = Image.new("P", (200, 100))
        pal_im.putpalette([0, 0, 0, 255, 0, 0] + [0, 0, 0] * 254)
        pal_px = pal_im.load()
        for y in range(100):
            for x in range(200):
                pal_px[x, y] = 0 if x < 100 else 1
        pal_im.info["transparency"] = 0
        pal_im.save(pal)

        out = tmp / "f-pal-jpg"
        r = run(pal, "--width", 100, "--format", "jpg", "--out", out)
        with Image.open(out / "pal.jpg") as jim:
            corner = jim.convert("RGB").getpixel((5, 5))
            red_area = jim.convert("RGB").getpixel((95, 5))
        check("fix: palette transparency -> jpg composites onto white",
              r.returncode == 0 and all(c > 200 for c in corner),
              f"corner={corner}")
        check("fix: palette transparency -> jpg keeps opaque pixels red",
              red_area[0] > 200 and red_area[1] < 50 and red_area[2] < 50,
              f"red_area={red_area}")

        # --- fix: same output name in one batch run ---------------------
        # a.jpg (red) and a.png (blue) both convert to a.webp: before
        # the fix the second silently overwrote the first, and the run
        # still reported "2 image(s) processed" with only one file.
        collide_in = tmp / "collide-in"
        collide_in.mkdir()
        Image.new("RGB", (100, 100), "red").save(collide_in / "a.jpg")
        Image.new("RGB", (100, 100), "blue").save(collide_in / "a.png")
        out = tmp / "collide-out"
        r = run(collide_in, "--width", 50, "--format", "webp", "--out", out)
        check("fix: format-conversion name collision renames, keeps both",
              r.returncode == 0
              and "2 image(s) processed" in r.stdout
              and (out / "a.webp").exists()
              and (out / "a-1.webp").exists(), r.stderr.strip())
        with Image.open(out / "a.webp") as im:
            first_is_red = im.convert("RGB").getpixel((0, 0))[0] > 200
        with Image.open(out / "a-1.webp") as im:
            second_is_blue = im.convert("RGB").getpixel((0, 0))[2] > 200
        check("fix: collision outputs keep their own pixels",
              first_is_red and second_is_blue)

        # --- new feature: --grayscale -----------------------------------
        out = tmp / "g1"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--format", "png",
                "--grayscale", "--out", out)
        with Image.open(out / "landscape.png") as gim:
            grey_px = gim.convert("RGB").getpixel((400, 300))
        check("grayscale: png output is mode L with grey pixels",
              r.returncode == 0
              and mode_of(out / "landscape.png") == "L"
              and grey_px[0] == grey_px[1] == grey_px[2],
              f"px={grey_px} {r.stderr.strip()}")

        out = tmp / "g2"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--grayscale",
                "--out", out)
        with Image.open(out / "landscape.jpg") as jim:
            jpg_px = jim.convert("RGB").getpixel((400, 300))
        check("grayscale: jpeg pixels are (near-)grey",
              r.returncode == 0 and max(jpg_px) - min(jpg_px) <= 2,
              f"px={jpg_px} {r.stderr.strip()}")

        out = tmp / "g3"
        r = run(INPUT / "portrait.png", "--width", 400, "--format", "webp",
                "--grayscale", "--out", out)
        check("grayscale + webp conversion",
              r.returncode == 0 and (out / "portrait.webp").exists()
              and size_of(out / "portrait.webp") == (400, 600),
              r.stderr.strip())

        # RGBA input keeps its alpha channel as LA.
        rgba_in = tmp / "g-rgba.png"
        Image.new("RGBA", (400, 300), (255, 0, 0, 128)).save(rgba_in)
        out = tmp / "g4"
        r = run(rgba_in, "--width", 200, "--format", "png",
                "--grayscale", "--out", out)
        with Image.open(out / "g-rgba.png") as gim:
            gmode, galpha = gim.mode, gim.convert("RGBA").getpixel((10, 10))[3]
        check("grayscale: RGBA keeps alpha (LA)",
              r.returncode == 0 and gmode == "LA" and galpha == 128,
              f"mode={gmode} alpha={galpha} {r.stderr.strip()}")

        out = tmp / "g5"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--format", "png",
                "--grayscale", "--watermark", "© Simple", "--out", out)
        check("grayscale + watermark",
              r.returncode == 0 and (out / "landscape.png").exists()
              and pixels_differ(plain / "landscape.png",
                                out / "landscape.png"), r.stderr.strip())

        out = tmp / "g6"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--rotate", 90,
                "--grayscale", "--out", out)
        check("grayscale + rotate 90",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 1067)
              and mode_of(out / "landscape.jpg") == "RGB", r.stderr.strip())

        # --- new feature: --crop --------------------------------------
        # landscape.jpg is 1600x1200: fitting inside an 800x800 box
        # gives (800, 600), but cropping to the square aspect first
        # gives exactly (800, 800).
        out = tmp / "c0"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--height", 800,
                "--out", out)
        check("crop: without --crop, 800x800 box fits inside at 800x600",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 600),
              r.stderr.strip())

        out = tmp / "c1"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--height", 800,
                "--crop", "--out", out)
        check("crop: landscape to exact square 800x800",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 800),
              r.stderr.strip())

        out = tmp / "c2"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--height", 400,
                "--crop", "--out", out)
        check("crop: landscape to exact wide 800x400",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 400),
              r.stderr.strip())

        out = tmp / "c3"
        r = run(INPUT / "portrait.png", "--width", 400, "--height", 400,
                "--crop", "--out", out)
        check("crop: portrait to exact square 400x400",
              r.returncode == 0
              and size_of(out / "portrait.png") == (400, 400),
              r.stderr.strip())

        # The crop takes the middle, not the left or right edge: a
        # 300x200 image striped red|green|blue, cropped square, keeps
        # red on the left edge, green in the middle, blue on the right
        # edge. A left-edge crop would be green on the right; a
        # right-edge crop would be green on the left.
        stripes = tmp / "stripes.png"
        striped = Image.new("RGB", (300, 200))
        spx = striped.load()
        for y in range(200):
            for x in range(300):
                spx[x, y] = (255, 0, 0) if x < 100 else (
                    (0, 255, 0) if x < 200 else (0, 0, 255))
        striped.save(stripes)
        out = tmp / "c4"
        r = run(stripes, "--width", 100, "--height", 100, "--crop",
                "--out", out)
        with Image.open(out / "stripes.png") as sim:
            srgb = sim.convert("RGB")
            left_px = srgb.getpixel((5, 50))
            mid_px = srgb.getpixel((50, 50))
            right_px = srgb.getpixel((95, 50))
        check("crop: center crop keeps the middle third, not an edge",
              r.returncode == 0
              and size_of(out / "stripes.png") == (100, 100)
              and left_px[0] > 200 and left_px[1] < 50
              and mid_px[1] > 200 and mid_px[0] < 50
              and right_px[2] > 200 and right_px[0] < 50,
              f"left={left_px} mid={mid_px} right={right_px} "
              f"{r.stderr.strip()}")

        # --- --crop-position: which part of the image survives -------
        # Same red|green|blue stripes, cropped square: --crop-position
        # left keeps red|green, right keeps green|blue (center, tested
        # above, keeps all three). The left edge pixel of a left crop
        # is red and the right edge pixel is green; mirrored for right.
        out = tmp / "cp1"
        r = run(stripes, "--width", 100, "--height", 100, "--crop",
                "--crop-position", "left", "--out", out)
        with Image.open(out / "stripes.png") as sim:
            srgb = sim.convert("RGB")
            lp = srgb.getpixel((5, 50))
            rp = srgb.getpixel((95, 50))
        check("crop-position left keeps the left two thirds",
              r.returncode == 0
              and size_of(out / "stripes.png") == (100, 100)
              and lp[0] > 200 and lp[1] < 50
              and rp[1] > 200 and rp[0] < 50,
              f"left={lp} right={rp} {r.stderr.strip()}")

        out = tmp / "cp2"
        r = run(stripes, "--width", 100, "--height", 100, "--crop",
                "--crop-position", "right", "--out", out)
        with Image.open(out / "stripes.png") as sim:
            srgb = sim.convert("RGB")
            lp = srgb.getpixel((5, 50))
            rp = srgb.getpixel((95, 50))
        check("crop-position right keeps the right two thirds",
              r.returncode == 0
              and size_of(out / "stripes.png") == (100, 100)
              and lp[1] > 200 and lp[0] < 50
              and rp[2] > 200 and rp[0] < 50,
              f"left={lp} right={rp} {r.stderr.strip()}")

        # Vertical stripes: red on top, green in the middle, blue at
        # the bottom. Cropping to a square keeps the top two thirds
        # with --crop-position top and the bottom two thirds with
        # bottom (the crop removes one 100-row third).
        hstripes = tmp / "hstripes.png"
        hstriped = Image.new("RGB", (200, 300))
        hpx = hstriped.load()
        for y in range(300):
            for x in range(200):
                hpx[x, y] = (255, 0, 0) if y < 100 else (
                    (0, 255, 0) if y < 200 else (0, 0, 255))
        hstriped.save(hstripes)
        out = tmp / "cp3"
        r = run(hstripes, "--width", 100, "--height", 100, "--crop",
                "--crop-position", "top", "--out", out)
        with Image.open(out / "hstripes.png") as sim:
            srgb = sim.convert("RGB")
            tp = srgb.getpixel((50, 5))
            bp = srgb.getpixel((50, 95))
        check("crop-position top keeps the top two thirds",
              r.returncode == 0
              and size_of(out / "hstripes.png") == (100, 100)
              and tp[0] > 200 and tp[1] < 50
              and bp[1] > 200 and bp[0] < 50,
              f"top={tp} bottom={bp} {r.stderr.strip()}")

        out = tmp / "cp4"
        r = run(hstripes, "--width", 100, "--height", 100, "--crop",
                "--crop-position", "bottom", "--out", out)
        with Image.open(out / "hstripes.png") as sim:
            srgb = sim.convert("RGB")
            tp = srgb.getpixel((50, 5))
            bp = srgb.getpixel((50, 95))
        check("crop-position bottom keeps the bottom two thirds",
              r.returncode == 0
              and size_of(out / "hstripes.png") == (100, 100)
              and tp[1] > 200 and tp[0] < 50
              and bp[2] > 200 and bp[0] < 50,
              f"top={tp} bottom={bp} {r.stderr.strip()}")

        # A corner position anchors both axes: bottom-right on the
        # vertical stripes keeps green on top and blue at the bottom
        # (same as bottom here — the image is already the target
        # width), and an invalid position is rejected.
        out = tmp / "cp5"
        r = run(hstripes, "--width", 100, "--height", 100, "--crop",
                "--crop-position", "bottom-right", "--out", out)
        check("crop-position bottom-right accepted, exact size",
              r.returncode == 0
              and size_of(out / "hstripes.png") == (100, 100),
              r.stderr.strip())

        r = run(INPUT / "landscape.jpg", "--width", 800, "--height", 800,
                "--crop-position", "top", "--out", tmp / "cp-nocrop")
        check("crop-position without --crop rejected", r.returncode == 2)

        r = run(INPUT / "landscape.jpg", "--width", 800, "--height", 800,
                "--crop-position", "middle", "--out", tmp / "cp-bad")
        check("crop-position with unknown value rejected",
              r.returncode == 2)

        # --- fix: "done:" line reports the true original size --------
        # Before the fix the line reported the post-crop size as the
        # original: a 1600x1200 photo cropped to a square printed
        # "1200x1200 -> 800x800" instead of "1600x1200 -> 800x800".
        out = tmp / "c9"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--height", 800,
                "--crop", "--out", out)
        check("fix: crop run reports the true original size",
              r.returncode == 0
              and "1600x1200 -> 800x800" in r.stdout,
              r.stdout.strip() + " " + r.stderr.strip())

        out = tmp / "c5"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--height", 800,
                "--rotate", 90, "--crop", "--out", out)
        check("crop: rotate 90 first, then crop to exact square",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 800),
              r.stderr.strip())

        out = tmp / "c6"
        r = run(INPUT / "small.jpg", "--width", 800, "--height", 800,
                "--crop", "--out", out)
        check("crop: no upscale by default keeps small image at 400x400",
              r.returncode == 0
              and size_of(out / "small.jpg") == (400, 400),
              r.stderr.strip())

        out = tmp / "c7"
        r = run(INPUT / "small.jpg", "--width", 800, "--height", 800,
                "--crop", "--upscale", "--out", out)
        check("crop: --upscale enlarges small image to exact 800x800",
              r.returncode == 0
              and size_of(out / "small.jpg") == (800, 800),
              r.stderr.strip())

        out = tmp / "c8"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--height", 800,
                "--crop", "--format", "png", "--grayscale", "--out", out)
        check("crop + grayscale + png: exact size, mode L",
              r.returncode == 0
              and size_of(out / "landscape.png") == (800, 800)
              and mode_of(out / "landscape.png") == "L", r.stderr.strip())

        r = run(INPUT / "landscape.jpg", "--width", 800, "--crop",
                "--out", tmp / "c-noheight")
        check("crop: width without height rejected", r.returncode == 2)

        r = run(INPUT / "landscape.jpg", "--height", 800, "--crop",
                "--out", tmp / "c-nowidth")
        check("crop: height without width rejected", r.returncode == 2)

        r = run(INPUT / "landscape.jpg", "--max-dimension", 800, "--crop",
                "--out", tmp / "c-maxdim")
        check("crop: --max-dimension rejected", r.returncode == 2)

        # --- fix: --grayscale + --watermark stayed RGBA ---------------
        # apply_watermark() returns RGBA, which undid the grayscale
        # conversion — a grayscale PNG came out mode RGBA instead of
        # L/LA, contradicting the README's "converts to mode L" claim.
        out = tmp / "gw1"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--format", "png",
                "--grayscale", "--watermark", "© Simple", "--out", out)
        gw1_mode = mode_of(out / "landscape.png") if r.returncode == 0 else "?"
        with Image.open(out / "landscape.png") as gim:
            gw_px = gim.convert("RGB").getpixel((400, 300))
        check("fix: grayscale + watermark png stays mode L",
              r.returncode == 0
              and gw1_mode == "L"
              and gw_px[0] == gw_px[1] == gw_px[2],
              f"mode={gw1_mode} px={gw_px} {r.stderr.strip()}")

        rgba_gw = tmp / "gw-rgba.png"
        Image.new("RGBA", (400, 300), (255, 0, 0, 128)).save(rgba_gw)
        out = tmp / "gw2"
        r = run(rgba_gw, "--width", 200, "--format", "png",
                "--grayscale", "--watermark", "© Simple", "--out", out)
        with Image.open(out / "gw-rgba.png") as gim:
            gw_mode = gim.mode
            gw_rgba = gim.convert("RGBA").getpixel((10, 10))
        check("fix: grayscale + watermark RGBA stays LA, alpha kept",
              r.returncode == 0 and gw_mode == "LA" and gw_rgba[3] == 128
              and gw_rgba[0] == gw_rgba[1] == gw_rgba[2],
              f"mode={gw_mode} px={gw_rgba} {r.stderr.strip()}")

        out = tmp / "gw3"
        r = run(INPUT / "landscape.jpg", "--width", 800,
                "--grayscale", "--watermark", "© Simple", "--out", out)
        with Image.open(out / "landscape.jpg") as jim:
            gw_jpg = jim.convert("RGB").getpixel((400, 300))
        check("fix: grayscale + watermark jpeg still grey",
              r.returncode == 0 and max(gw_jpg) - min(gw_jpg) <= 2,
              f"px={gw_jpg} {r.stderr.strip()}")

        # --- fix: --out inside the input folder with --recursive --------
        # Before the fix the second run re-ingested its own outputs:
        # 4 images "processed", outputs re-compressed, and a nested
        # resized/resized/ folder created.
        fix_in = tmp / "fix-in"
        fix_in.mkdir()
        Image.new("RGB", (800, 600), "red").save(fix_in / "a.jpg")
        Image.new("RGB", (800, 600), "blue").save(fix_in / "b.jpg")
        fix_out = fix_in / "resized"
        r = run(fix_in, "--width", 400, "--recursive", "--out", fix_out)
        check("fix: first recursive run with --out inside input",
              r.returncode == 0 and "2 image(s) processed" in r.stdout,
              r.stderr.strip())
        # A stray non-image inside the output folder must not be
        # reported as skipped either.
        (fix_out / "notes.txt").write_text("not an image")
        r = run(fix_in, "--width", 400, "--recursive", "--out", fix_out)
        check("fix: repeat run does not re-ingest its own outputs",
              r.returncode == 0
              and "2 image(s) processed" in r.stdout
              and "resized/notes.txt" not in r.stdout
              and not (fix_out / "resized").exists(), r.stderr.strip())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
