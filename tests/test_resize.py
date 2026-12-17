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

        # --- new feature: --quality (done line + lossless note) --------
        # NOTE: the --quality flag itself already existed (default 85,
        # applied to JPEG/WebP); this run wires up the two missing
        # behaviours: the done line shows it when set explicitly, and
        # a lossless format notes that it was ignored instead of
        # failing.
        out = tmp / "q1"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--quality", 50,
                "--out", out)
        check("quality: accepted, shown in done line",
              r.returncode == 0
              and size_of(out / "landscape.jpg") == (800, 600)
              and ", quality 50" in r.stdout, r.stderr.strip())

        r = run(INPUT / "landscape.jpg", "--width", 800, "--quality", 0,
                "--out", tmp / "q-bad0")
        check("quality: 0 rejected", r.returncode == 2)
        r = run(INPUT / "landscape.jpg", "--width", 800, "--quality", 101,
                "--out", tmp / "q-bad101")
        check("quality: 101 rejected", r.returncode == 2)

        out = tmp / "q-edge1"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--quality", 1,
                "--out", out)
        check("quality: 1 accepted", r.returncode == 0
              and ", quality 1" in r.stdout, r.stderr.strip())
        out = tmp / "q-edge100"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--quality", 100,
                "--out", out)
        check("quality: 100 accepted", r.returncode == 0
              and ", quality 100" in r.stdout, r.stderr.strip())

        # Low quality really does compress more: the same noisy photo
        # at q10 is much smaller than at q95.
        qlo = tmp / "q-lo"
        run(INPUT / "landscape.jpg", "--width", 800, "--quality", 10,
            "--out", qlo)
        qhi = tmp / "q-hi"
        run(INPUT / "landscape.jpg", "--width", 800, "--quality", 95,
            "--out", qhi)
        lo_size = (qlo / "landscape.jpg").stat().st_size
        hi_size = (qhi / "landscape.jpg").stat().st_size
        check("quality: low quality JPEG smaller than high quality",
              lo_size < hi_size, f"q10={lo_size} q95={hi_size}")

        # PNG ignores quality: the done line says so, and the bytes
        # are identical with and without it.
        out = tmp / "q-png"
        r = run(INPUT / "portrait.png", "--width", 400, "--quality", 10,
                "--out", out)
        check("quality: PNG run notes it was ignored, not an error",
              r.returncode == 0
              and "--quality ignored for PNG (lossless)" in r.stdout,
              r.stdout.strip() + " " + r.stderr.strip())
        png_lo = tmp / "q-png-lo"
        run(INPUT / "landscape.jpg", "--width", 800, "--format", "png",
            "--quality", 10, "--out", png_lo)
        png_hi = tmp / "q-png-hi"
        run(INPUT / "landscape.jpg", "--width", 800, "--format", "png",
            "--quality", 95, "--out", png_hi)
        check("quality: PNG bytes identical at q10 and q95",
              (png_lo / "landscape.png").read_bytes()
              == (png_hi / "landscape.png").read_bytes())

        # Unset quality stays silent in the done line.
        out = tmp / "q-def"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--out", out)
        check("quality: unset stays silent in done line",
              r.returncode == 0 and "quality" not in r.stdout,
              r.stdout.strip())

        # Composes with --format webp (and batch): quality applies and
        # shows on every done line, and low quality is smaller.
        out = tmp / "q-webp-lo"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--format", "webp",
                "--quality", 20, "--out", out)
        check("quality: composes with --format webp",
              r.returncode == 0
              and (out / "landscape.webp").exists()
              and format_of(out / "landscape.webp") == "WEBP"
              and ", quality 20" in r.stdout, r.stderr.strip())
        out = tmp / "q-webp-hi"
        run(INPUT / "landscape.jpg", "--width", 800, "--format", "webp",
            "--quality", 95, "--out", out)
        check("quality: low quality WebP smaller than high quality",
              (tmp / "q-webp-lo" / "landscape.webp").stat().st_size
              < (out / "landscape.webp").stat().st_size)

        out = tmp / "q-batch"
        r = run(BATCH, "--width", 200, "--format", "webp", "--quality", 30,
                "--out", out)
        check("quality: batch webp run shows quality on every done line",
              r.returncode == 0
              and "3 image(s) processed" in r.stdout
              and r.stdout.count(", quality 30") == 3, r.stdout.strip())

        # --- fix: --grayscale on a LAB TIFF ------------------------------
        # to_grayscale() converted straight to L, and Pillow raises
        # "conversion from LAB to RGB not supported" for that — a LAB
        # TIFF with --grayscale failed outright for every output
        # format, even though the same file without --grayscale worked
        # (the save branches already normalise LAB to RGB). LAB now
        # goes through RGB first, like the save branches do.
        lab_gray = tmp / "lab-gray.tiff"
        Image.new("LAB", (200, 150), (50, 128, 128)).save(lab_gray)
        out = tmp / "f-lab-gray-png"
        r = run(lab_gray, "--width", 100, "--grayscale", "--format", "png",
                "--out", out)
        with Image.open(out / "lab-gray.png") as gim:
            lg_px = gim.convert("RGB").getpixel((50, 37))
        check("fix: LAB tiff --grayscale -> png is mode L, grey pixels",
              r.returncode == 0
              and mode_of(out / "lab-gray.png") == "L"
              and lg_px[0] == lg_px[1] == lg_px[2],
              f"px={lg_px} {r.stderr.strip()}")
        out = tmp / "f-lab-gray-tiff"
        r = run(lab_gray, "--width", 100, "--grayscale", "--out", out)
        check("fix: LAB tiff --grayscale kept as tiff",
              r.returncode == 0
              and size_of(out / "lab-gray.tiff") == (100, 75), r.stderr.strip())
        out = tmp / "f-lab-gray-jpg"
        r = run(lab_gray, "--width", 100, "--grayscale", "--format", "jpg",
                "--out", out)
        check("fix: LAB tiff --grayscale -> jpg",
              r.returncode == 0
              and size_of(out / "lab-gray.jpg") == (100, 75), r.stderr.strip())
        out = tmp / "f-lab-gray-wm"
        r = run(lab_gray, "--width", 100, "--grayscale", "--watermark", "© T",
                "--format", "png", "--out", out)
        check("fix: LAB tiff --grayscale + watermark stays mode L",
              r.returncode == 0
              and mode_of(out / "lab-gray.png") == "L", r.stderr.strip())
        out = tmp / "f-lab-gray-rot"
        r = run(lab_gray, "--max-dimension", 100, "--grayscale", "--rotate", 90,
                "--out", out)
        check("fix: LAB tiff --grayscale + rotate 90",
              r.returncode == 0
              and size_of(out / "lab-gray.tiff") == (75, 100), r.stderr.strip())

        # --- new feature: --strip-metadata ------------------------------
        # An ICC profile survives in PNG output by default (Pillow
        # carries im.info["icc_profile"] over on save); --strip-metadata
        # removes it, along with EXIF and DPI. EXIF orientation is
        # still honoured first: exif.jpg comes out the right way up.
        from PIL import ImageCms
        from PIL.Image import Exif as PilExif

        srgb = ImageCms.createProfile("sRGB")
        icc_bytes = ImageCms.getOpenProfile(srgb).tobytes()
        icc_png = tmp / "icc.png"
        Image.new("RGB", (800, 600), (10, 200, 90)).save(
            icc_png, icc_profile=icc_bytes)

        out = tmp / "sm-kept"
        r = run(icc_png, "--width", 400, "--out", out)
        with Image.open(out / "icc.png") as im:
            icc_kept = "icc_profile" in im.info
        check("strip-metadata: ICC profile kept by default in PNG",
              r.returncode == 0 and icc_kept, r.stderr.strip())

        out = tmp / "sm-strip"
        r = run(icc_png, "--width", 400, "--strip-metadata", "--out", out)
        with Image.open(out / "icc.png") as im:
            icc_gone = "icc_profile" not in im.info
        check("strip-metadata: ICC profile removed from PNG",
              r.returncode == 0 and icc_gone
              and ", metadata stripped" in r.stdout, r.stderr.strip())

        ex = PilExif()
        ex[271] = "Canon"          # Make
        ex[272] = "EOS R5"         # Model
        ex[306] = "2026:12:01 10:00:00"  # DateTime
        meta_jpg = tmp / "meta.jpg"
        Image.new("RGB", (800, 600), (10, 200, 90)).save(
            meta_jpg, quality=95, exif=ex)
        out = tmp / "sm-jpg"
        r = run(meta_jpg, "--width", 400, "--strip-metadata", "--out", out)
        with Image.open(out / "meta.jpg") as im:
            exif_gone = len(im.getexif()) == 0
        check("strip-metadata: EXIF removed from JPEG",
              r.returncode == 0 and exif_gone, r.stderr.strip())

        dpi_png = tmp / "dpi.png"
        Image.new("RGB", (800, 600), (10, 200, 90)).save(dpi_png, dpi=(300, 300))
        out = tmp / "sm-dpi"
        r = run(dpi_png, "--width", 400, "--strip-metadata", "--out", out)
        with Image.open(out / "dpi.png") as im:
            dpi_gone = "dpi" not in im.info
        check("strip-metadata: DPI removed from PNG",
              r.returncode == 0 and dpi_gone, r.stderr.strip())

        out = tmp / "sm-exif"
        r = run(INPUT / "exif.jpg", "--width", 600, "--strip-metadata",
                "--out", out)
        check("strip-metadata: EXIF orientation still honoured",
              r.returncode == 0
              and size_of(out / "exif.jpg") == (600, 900), r.stderr.strip())

        # Composes with format conversion, rotation, and batch mode:
        # every done line notes the strip.
        batch_sm = tmp / "sm-batch-in"
        batch_sm.mkdir()
        Image.new("RGB", (400, 300), "red").save(
            batch_sm / "a.png", icc_profile=icc_bytes)
        Image.new("RGB", (400, 300), "blue").save(
            batch_sm / "b.png", icc_profile=icc_bytes)
        out = tmp / "sm-batch"
        r = run(batch_sm, "--width", 200, "--strip-metadata",
                "--format", "webp", "--rotate", 90, "--out", out)
        with Image.open(out / "a.webp") as im:
            a_stripped = "icc_profile" not in im.info
        with Image.open(out / "b.webp") as im:
            b_stripped = "icc_profile" not in im.info
        check("strip-metadata: batch + webp + rotate 90, both stripped",
              r.returncode == 0
              and "2 image(s) processed" in r.stdout
              and r.stdout.count(", metadata stripped") == 2
              and a_stripped and b_stripped, r.stderr.strip())

        out = tmp / "sm-silent"
        r = run(INPUT / "landscape.jpg", "--width", 800, "--out", out)
        check("strip-metadata: unset stays silent in done line",
              r.returncode == 0 and "metadata stripped" not in r.stdout,
              r.stdout.strip())

        r = run("--version")
        check("--version reports 1.14.0",
              r.returncode == 0 and "1.14.0" in r.stdout, r.stdout.strip())

        # --- fix: colour-space modes (LAB/HSV/YCbCr/RGBX/RGBa) --------
        # A LAB TIFF failed outright for PNG/GIF/BMP output ("cannot
        # write mode LAB as PNG" / "image has wrong mode"): those
        # formats cannot store the mode, and only some branches
        # converted it. Now every branch normalises to RGB/RGBA first.
        lab = tmp / "lab.tiff"
        Image.new("LAB", (200, 150), (50, 128, 128)).save(lab)
        for fmt in ("png", "gif", "bmp"):
            out = tmp / f"f-lab-{fmt}"
            r = run(lab, "--width", 100, "--format", fmt, "--out", out)
            check(f"fix: LAB tiff -> {fmt}",
                  r.returncode == 0
                  and size_of(out / f"lab.{fmt}") == (100, 75),
                  r.stderr.strip())
        out = tmp / "f-lab-png-px"
        run(lab, "--width", 100, "--format", "png", "--out", out)
        with Image.open(out / "lab.png") as lim:
            lab_px = lim.convert("RGB").getpixel((50, 37))
        check("fix: LAB tiff -> png pixels are neutral grey",
              lab_px[0] == lab_px[1] == lab_px[2]
              and 30 <= lab_px[0] <= 70, f"px={lab_px}")
        out = tmp / "f-lab-tiff"
        r = run(lab, "--width", 100, "--out", out)
        check("fix: LAB tiff kept as tiff still works",
              r.returncode == 0
              and size_of(out / "lab.tiff") == (100, 75), r.stderr.strip())
        out = tmp / "f-lab-jpg"
        r = run(lab, "--width", 100, "--format", "jpg", "--out", out)
        check("fix: LAB tiff -> jpg still works",
              r.returncode == 0
              and size_of(out / "lab.jpg") == (100, 75), r.stderr.strip())

        # --- --border WIDTHxCOLOR (2026-12-12) -------------------------
        src = tmp / "border-src.png"
        Image.new("RGB", (100, 50), (0, 0, 255)).save(src)
        out = tmp / "border-out"
        r = run(src, "--width", 50, "--border", "10xred", "--out", out)
        check("border: output grows by 2*width each dimension",
              r.returncode == 0 and size_of(out / "border-src.png") == (70, 45)
              and "border 10px" in r.stdout, r.stdout + r.stderr)
        with Image.open(out / "border-src.png") as bim:
            check("border: corners are the border colour, centre is image",
                  bim.getpixel((0, 0)) == (255, 0, 0)
                  and bim.getpixel((69, 44)) == (255, 0, 0)
                  and bim.getpixel((35, 22)) == (0, 0, 255))
        for spec, name in (("5x#00ff00", "hex"), ("5x00ff00", "bare hex"),
                           ("5x#0f0", "short hex")):
            out = tmp / f"border-{name.replace(' ', '-')}"
            r = run(src, "--width", 50, "--border", spec, "--out", out)
            with Image.open(out / "border-src.png") as bim:
                px = bim.getpixel((0, 0))
            check(f"border: {name} colour", r.returncode == 0
                  and px == (0, 255, 0), f"{px} {r.stderr}")
        out = tmp / "border-gray"
        r = run(src, "--width", 50, "--grayscale", "--border", "4xred",
                "--out", out)
        with Image.open(out / "border-src.png") as bim:
            check("border: grayscale stays grayscale (luminance border)",
                  r.returncode == 0 and bim.mode == "L"
                  and bim.size == (58, 33) and bim.getpixel((0, 0)) == 76,
                  f"{bim.mode} {bim.size}")
        alpha_src = tmp / "border-alpha.png"
        Image.new("RGBA", (40, 40), (0, 0, 255, 128)).save(alpha_src)
        out = tmp / "border-alpha-out"
        r = run(alpha_src, "--width", 20, "--border", "2x#ff000080",
                "--out", out)
        with Image.open(out / "border-alpha.png") as bim:
            check("border: RGBA keeps alpha, translucent border colour",
                  r.returncode == 0 and bim.mode == "RGBA"
                  and bim.getpixel((0, 0)) == (255, 0, 0, 128),
                  f"{bim.mode}")
        for bad in ("10", "0xred", "-5xred", "10xnotacolour", "xred",
                    "10x", "1001xred", "1.5xred"):
            r = run(src, "--width", 50, "--border", bad,
                    "--out", tmp / "border-bad")
            check(f"border: invalid {bad!r} refused",
                  r.returncode == 2 and "--border" in r.stderr,
                  f"rc={r.returncode} {r.stderr.strip()}")
        # --- fix: empty watermark silently ignored ---------------------
        for wm in ("", "   "):
            r = run(src, "--width", 50, "--watermark", wm,
                    "--watermark-position", "top-left",
                    "--out", tmp / "wm-empty")
            check(f"fix: empty watermark {wm!r} refused",
                  r.returncode == 2 and "--watermark must not be empty" in r.stderr,
                  f"rc={r.returncode} {r.stderr.strip()}")

        # --- --blur / --sharpen filters (2026-12-13) -------------------
        # Hard vertical edge: grey 100 left of x=50, grey 160 right.
        edge = tmp / "edge.png"
        edge_im = Image.new("RGB", (100, 50))
        epx = edge_im.load()
        for y in range(50):
            for x in range(100):
                epx[x, y] = (100, 100, 100) if x < 50 else (160, 160, 160)
        edge_im.save(edge)

        out = tmp / "blur-out"
        r = run(edge, "--width", 100, "--blur", 5, "--out", out)
        with Image.open(out / "edge.png") as bim:
            blur_far = bim.getpixel((0, 25))[0]
            blur_edge = bim.getpixel((49, 25))[0]
        check("blur: edge softens to intermediate grey, far side unchanged",
              r.returncode == 0 and size_of(out / "edge.png") == (100, 50)
              and blur_far == 100 and 100 < blur_edge < 160
              and ", blur 5" in r.stdout,
              f"far={blur_far} edge={blur_edge} {r.stdout} {r.stderr}")
        out = tmp / "blur-frac"
        r = run(edge, "--width", 50, "--blur", "2.5", "--out", out)
        check("blur: fractional radius + resize downscale",
              r.returncode == 0 and size_of(out / "edge.png") == (50, 25)
              and ", blur 2.5" in r.stdout, r.stdout + r.stderr)

        out = tmp / "sharpen-out"
        r = run(edge, "--width", 100, "--sharpen", 200, "--out", out)
        with Image.open(out / "edge.png") as sim:
            sharp_left = sim.getpixel((49, 25))[0]
            sharp_right = sim.getpixel((50, 25))[0]
            sharp_far = sim.getpixel((0, 25))[0]
        check("sharpen: unsharp overshoot at the edge, flat area unchanged",
              r.returncode == 0 and sharp_left < 100 and sharp_right > 160
              and sharp_far == 100 and ", sharpen 200" in r.stdout,
              f"left={sharp_left} right={sharp_right} far={sharp_far} "
              f"{r.stdout} {r.stderr}")

        out = tmp / "blur-sharpen"
        r = run(edge, "--width", 100, "--blur", 2, "--sharpen", 150,
                "--out", out)
        check("blur + sharpen combine (blur first, then sharpen)",
              r.returncode == 0 and size_of(out / "edge.png") == (100, 50)
              and ", blur 2, sharpen 150" in r.stdout,
              r.stdout + r.stderr)

        out = tmp / "blur-batch"
        r = run(BATCH, "--width", 200, "--blur", 3, "--out", out)
        check("blur: batch mode, note on every done line",
              r.returncode == 0 and "3 image(s) processed" in r.stdout
              and r.stdout.count(", blur 3") == 3, r.stdout + r.stderr)

        out = tmp / "blur-gray"
        r = run(edge, "--width", 100, "--grayscale", "--blur", 5,
                "--out", out)
        check("blur + grayscale stays mode L",
              r.returncode == 0 and mode_of(out / "edge.png") == "L",
              r.stderr.strip())

        # Alpha is preserved untouched: only the colour channels blur.
        alpha_edge = tmp / "alpha-edge.png"
        ae = Image.new("RGBA", (100, 50))
        apx = ae.load()
        for y in range(50):
            for x in range(100):
                apx[x, y] = ((0, 0, 0, 0) if x < 50 else (255, 255, 255, 255))
        ae.save(alpha_edge)
        out = tmp / "blur-alpha"
        r = run(alpha_edge, "--width", 100, "--blur", 5, "--out", out)
        with Image.open(out / "alpha-edge.png") as aim:
            a_left = aim.getpixel((49, 25))
            a_right = aim.getpixel((50, 25))
        check("blur: RGBA alpha edge preserved, colours blurred",
              r.returncode == 0 and aim.mode == "RGBA"
              and a_left[3] == 0 and a_right[3] == 255
              and 0 < a_left[0] < 255,
              f"left={a_left} right={a_right} {r.stderr}")

        # Modes Pillow cannot filter are normalised, not failed:
        # palette PNG and LAB TIFF both blur fine.
        out = tmp / "blur-palette"
        r = run(INPUT / "palette.gif", "--width", 200, "--blur", 3,
                "--format", "png", "--out", out)
        check("blur: palette gif normalised and blurred",
              r.returncode == 0 and (out / "palette.png").exists()
              and mode_of(out / "palette.png") in ("RGB", "RGBA"),
              r.stderr.strip())
        out = tmp / "blur-lab"
        r = run(lab, "--width", 100, "--sharpen", 150, "--format", "png",
                "--out", out)
        check("sharpen: LAB tiff normalised and sharpened",
              r.returncode == 0 and size_of(out / "lab.png") == (100, 75),
              r.stderr.strip())

        for flag, bad in (("--blur", "0"), ("--blur", "-1"),
                          ("--blur", "101"), ("--blur", "nan"),
                          ("--blur", "inf"), ("--blur", "abc"),
                          ("--sharpen", "0"), ("--sharpen", "-5"),
                          ("--sharpen", "501"), ("--sharpen", "1.5")):
            r = run(edge, "--width", 50, flag, bad,
                    "--out", tmp / "filter-bad")
            check(f"filter: invalid {flag} {bad} refused",
                  r.returncode == 2 and flag in r.stderr,
                  f"rc={r.returncode} {r.stderr.strip()}")

        # --- fix: --strip-metadata left embedded comments behind -------
        # Pillow carries img.info["comment"] over on save, so a JPEG
        # or GIF comment survived --strip-metadata untouched even
        # though EXIF/ICC/DPI were removed. Same for WebP XMP when
        # the image is not resized.
        comment_jpg = tmp / "comment.jpg"
        Image.new("RGB", (100, 80), (10, 20, 30)).save(
            comment_jpg, comment=b"secret comment")
        out = tmp / "comment-keep"
        r = run(comment_jpg, "--width", 50, "--out", out)
        with Image.open(out / "comment.jpg") as cim:
            kept = cim.info.get("comment")
        check("fix: JPEG comment kept by default",
              r.returncode == 0 and kept == b"secret comment",
              f"comment={kept!r} {r.stderr}")
        out = tmp / "comment-strip"
        r = run(comment_jpg, "--width", 50, "--strip-metadata",
                "--out", out)
        with Image.open(out / "comment.jpg") as cim:
            stripped = cim.info.get("comment")
        check("fix: --strip-metadata removes the JPEG comment",
              r.returncode == 0 and stripped is None
              and b"secret comment" not in (out / "comment.jpg").read_bytes(),
              f"comment={stripped!r} {r.stderr}")

        comment_gif = tmp / "comment.gif"
        Image.new("P", (60, 40), 1).save(comment_gif,
                                         comment=b"secret gif")
        out = tmp / "comment-gif-strip"
        r = run(comment_gif, "--width", 30, "--strip-metadata",
                "--out", out)
        with Image.open(out / "comment.gif") as cim:
            gif_stripped = cim.info.get("comment")
        check("fix: --strip-metadata removes the GIF comment",
              r.returncode == 0 and gif_stripped is None
              and b"secret gif" not in (out / "comment.gif").read_bytes(),
              f"comment={gif_stripped!r} {r.stderr}")

        xmp_webp = tmp / "xmp.webp"
        Image.new("RGB", (60, 40), (1, 2, 3)).save(
            xmp_webp, xmp=b"<x:xmpmeta>secret</x:xmpmeta>")
        out = tmp / "xmp-strip"
        r = run(xmp_webp, "--width", 60, "--strip-metadata", "--out", out)
        with Image.open(out / "xmp.webp") as xim:
            xmp_stripped = xim.info.get("xmp")
        check("fix: --strip-metadata removes WebP XMP (no resize)",
              r.returncode == 0 and xmp_stripped is None,
              f"xmp={xmp_stripped!r} {r.stderr}")

        # --- --flip / --mirror (2026-12-14) ---------------------------
        # Four quadrants: TL red, TR green, BL blue, BR yellow.
        quad = tmp / "quad.png"
        qim = Image.new("RGB", (100, 100))
        qpx = qim.load()
        for y in range(100):
            for x in range(100):
                qpx[x, y] = ((255, 0, 0) if x < 50 else (0, 255, 0)) if y < 50 \
                    else ((0, 0, 255) if x < 50 else (255, 255, 0))
        qim.save(quad)
        corners = [(25, 25), (75, 25), (25, 75), (75, 75)]  # TL TR BL BR
        R, G, B, Y = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)

        def quad_pixels(path):
            with Image.open(path) as im:
                w, h = im.size
                pts = [(w // 4, h // 4), (3 * w // 4, h // 4),
                       (w // 4, 3 * h // 4), (3 * w // 4, 3 * h // 4)]
                return [im.convert("RGB").getpixel(c) for c in pts]

        out = tmp / "flip-out"
        r = run(quad, "--width", 100, "--flip", "--out", out)
        check("flip: top and bottom swap, note in done line",
              r.returncode == 0
              and quad_pixels(out / "quad.png") == [B, Y, R, G]
              and ", flipped" in r.stdout,
              f"{quad_pixels(out / 'quad.png')} {r.stdout} {r.stderr}")

        out = tmp / "mirror-out"
        r = run(quad, "--width", 100, "--mirror", "--out", out)
        check("mirror: left and right swap, note in done line",
              r.returncode == 0
              and quad_pixels(out / "quad.png") == [G, R, Y, B]
              and ", mirrored" in r.stdout,
              f"{quad_pixels(out / 'quad.png')} {r.stdout} {r.stderr}")

        out = tmp / "flip-mirror-out"
        r = run(quad, "--width", 50, "--flip", "--mirror", "--out", out)
        check("flip + mirror = 180 rotation (and composes with resize)",
              r.returncode == 0 and size_of(out / "quad.png") == (50, 50)
              and quad_pixels(out / "quad.png") == [Y, B, G, R],
              f"{quad_pixels(out / 'quad.png')} {r.stderr}")

        # Alpha moves with its pixel: opaque red top, transparent bottom.
        alpha_flip = tmp / "alpha-flip.png"
        aim = Image.new("RGBA", (40, 40), (255, 0, 0, 255))
        for y in range(20, 40):
            for x in range(40):
                aim.putpixel((x, y), (0, 0, 255, 0))
        aim.save(alpha_flip)
        out = tmp / "flip-alpha-out"
        r = run(alpha_flip, "--width", 40, "--flip", "--out", out)
        with Image.open(out / "alpha-flip.png") as fim:
            top_px, bottom_px = fim.getpixel((20, 5)), fim.getpixel((20, 35))
        check("flip: alpha preserved and moves with the pixel",
              r.returncode == 0 and mode_of(out / "alpha-flip.png") == "RGBA"
              and top_px == (0, 0, 255, 0) and bottom_px == (255, 0, 0, 255),
              f"top={top_px} bottom={bottom_px} {r.stderr}")

        # Batch + recursive: subfolder mirrored, structure kept.
        flip_batch = tmp / "flip-batch"
        (flip_batch / "sub").mkdir(parents=True)
        shutil.copy(quad, flip_batch / "a.png")
        shutil.copy(quad, flip_batch / "sub" / "b.png")
        out = tmp / "flip-batch-out"
        r = run(flip_batch, "--width", 100, "--mirror", "--recursive",
                "--out", out)
        check("mirror: batch recursive flips every image, keeps structure",
              r.returncode == 0 and "2 image(s) processed" in r.stdout
              and quad_pixels(out / "a.png") == [G, R, Y, B]
              and quad_pixels(out / "sub" / "b.png") == [G, R, Y, B],
              f"{r.stdout} {r.stderr}")

        # Pipeline order: flip runs before crop, so --crop-position top
        # keeps the flipped top (originally the blue bottom half).
        halves = tmp / "halves.png"
        him = Image.new("RGB", (100, 200), (255, 0, 0))
        for y in range(100, 200):
            for x in range(100):
                him.putpixel((x, y), (0, 0, 255))
        him.save(halves)
        out = tmp / "flip-crop-out"
        r = run(halves, "--width", 100, "--height", 100, "--crop",
                "--crop-position", "top", "--flip", "--out", out)
        with Image.open(out / "halves.png") as him2:
            centre = him2.convert("RGB").getpixel((50, 50))
        check("flip before crop: crop-position top keeps flipped top",
              r.returncode == 0 and size_of(out / "halves.png") == (100, 100)
              and centre == (0, 0, 255),
              f"centre={centre} {r.stderr}")

        # --- fix: bilevel (mode "1") --blur/--sharpen failed outright --
        # apply_filters normalised palette/LAB/HSV/I/F but not bilevel,
        # so Pillow raised "image has wrong mode" and a 1-bit PNG/BMP
        # could not be blurred or sharpened at all.
        bilevel = tmp / "bilevel.png"
        bim_in = Image.new("1", (100, 50), 0)
        for y in range(50):
            for x in range(50, 100):
                bim_in.putpixel((x, y), 255)
        bim_in.save(bilevel)
        out = tmp / "bilevel-blur-out"
        r = run(bilevel, "--width", 100, "--blur", 5, "--out", out)
        with Image.open(out / "bilevel.png") as bim:
            b_far, b_edge = bim.getpixel((0, 25)), bim.getpixel((49, 25))
        check("fix: bilevel image blurs (mode L, softened edge)",
              r.returncode == 0 and mode_of(out / "bilevel.png") == "L"
              and b_far == 0 and 0 < b_edge < 255,
              f"far={b_far} edge={b_edge} {r.stdout} {r.stderr}")
        out = tmp / "bilevel-sharpen-out"
        r = run(bilevel, "--width", 50, "--sharpen", 150, "--out", out)
        check("fix: bilevel image sharpens (mode L, resized)",
              r.returncode == 0 and mode_of(out / "bilevel.png") == "L"
              and size_of(out / "bilevel.png") == (50, 25),
              f"{r.stdout} {r.stderr}")

        # --- --brightness / --contrast (2026-12-17) -------------------
        # Multiplier factors: 1.0 unchanged, 0.5 half, 2.0 double,
        # 0.0-3.0 accepted. Grey 100 left, grey 160 right (mean 130).
        tone = tmp / "tone.png"
        tone_im = Image.new("RGB", (100, 50))
        tpx = tone_im.load()
        for y in range(50):
            for x in range(100):
                tpx[x, y] = (100, 100, 100) if x < 50 else (160, 160, 160)
        tone_im.save(tone)

        def tone_pixels(path):
            with Image.open(path) as im:
                rgb = im.convert("RGB")
                return rgb.getpixel((25, 25)), rgb.getpixel((75, 25))

        out = tmp / "bright2"
        r = run(tone, "--width", 100, "--brightness", "2", "--out", out)
        check("brightness 2 doubles (clamped at 255), note in done line",
              r.returncode == 0
              and tone_pixels(out / "tone.png") == ((200, 200, 200),
                                                    (255, 255, 255))
              and ", brightness 2" in r.stdout, r.stdout + r.stderr)
        out = tmp / "bright-half"
        r = run(tone, "--width", 50, "--brightness", "0.5", "--out", out)
        check("brightness 0.5 halves and composes with resize",
              r.returncode == 0 and size_of(out / "tone.png") == (50, 25)
              and ", brightness 0.5" in r.stdout, r.stdout + r.stderr)
        out = tmp / "bright0"
        r = run(tone, "--width", 100, "--brightness", "0", "--out", out)
        check("brightness 0 is black",
              r.returncode == 0
              and tone_pixels(out / "tone.png") == ((0, 0, 0), (0, 0, 0)),
              r.stderr.strip())
        out = tmp / "bright1"
        r = run(tone, "--width", 100, "--brightness", "1.0",
                "--contrast", "1.0", "--out", out)
        check("brightness/contrast 1.0 leave pixels unchanged",
              r.returncode == 0
              and tone_pixels(out / "tone.png") == ((100, 100, 100),
                                                    (160, 160, 160)),
              r.stderr.strip())
        out = tmp / "contrast2"
        r = run(tone, "--width", 100, "--contrast", "2", "--out", out)
        check("contrast 2 spreads around the mean (130)",
              r.returncode == 0
              and tone_pixels(out / "tone.png") == ((70, 70, 70),
                                                    (190, 190, 190))
              and ", contrast 2" in r.stdout, r.stdout + r.stderr)
        out = tmp / "contrast0"
        r = run(tone, "--width", 100, "--contrast", "0", "--out", out)
        check("contrast 0 is flat mean grey",
              r.returncode == 0
              and tone_pixels(out / "tone.png") == ((130, 130, 130),
                                                    (130, 130, 130)),
              r.stderr.strip())
        # Brightness first, then contrast: 100/160 -> 200/255 (mean
        # 227.5) -> contrast 0.5 gives 214/241. The reverse order
        # would give different pixels.
        out = tmp / "bright-contrast"
        r = run(tone, "--width", 100, "--brightness", "2",
                "--contrast", "0.5", "--out", out)
        check("brightness + contrast combine (brightness first)",
              r.returncode == 0
              and tone_pixels(out / "tone.png") == ((214, 214, 214),
                                                    (241, 241, 241))
              and ", brightness 2, contrast 0.5" in r.stdout,
              r.stdout + r.stderr)

        # Alpha is never enhanced.
        alpha_tone = tmp / "alpha-tone.png"
        Image.new("RGBA", (100, 50), (100, 50, 200, 128)).save(alpha_tone)
        out = tmp / "bright-alpha"
        r = run(alpha_tone, "--width", 100, "--brightness", "2",
                "--contrast", "1.5", "--out", out)
        with Image.open(out / "alpha-tone.png") as aim:
            a_px = aim.getpixel((50, 25))
        check("brightness/contrast: RGBA alpha preserved untouched",
              r.returncode == 0 and mode_of(out / "alpha-tone.png") == "RGBA"
              and a_px[3] == 128 and a_px[:3] != (100, 50, 200),
              f"px={a_px} {r.stderr}")

        # Grayscale stays grayscale; border (applied after) keeps its
        # exact colour even when the image is brightened.
        out = tmp / "bright-gray-border"
        r = run(tone, "--width", 100, "--grayscale", "--brightness", "1.5",
                "--border", "5xred", "--out", out)
        with Image.open(out / "tone.png") as gim:
            check("brightness + grayscale + border: L, luminance border",
                  r.returncode == 0 and gim.mode == "L"
                  and gim.size == (110, 60) and gim.getpixel((0, 0)) == 76
                  and gim.getpixel((30, 30)) == 150,
                  f"{gim.mode} {gim.size} {r.stderr}")
        out = tmp / "bright-border"
        r = run(tone, "--width", 100, "--brightness", "0.5",
                "--border", "5xred", "--out", out)
        with Image.open(out / "tone.png") as bim:
            check("brightness: border colour not enhanced (applied after)",
                  r.returncode == 0 and bim.getpixel((0, 0)) == (255, 0, 0),
                  r.stderr.strip())

        # Modes ImageEnhance cannot handle are normalised, not failed;
        # a 1.0 factor is a no-op that preserves palette mode.
        pal_tone = tmp / "pal-tone.png"
        pal_im = Image.new("P", (100, 50), 1)
        pal_im.putpalette([255, 0, 0, 100, 100, 100] + [0, 0, 0] * 254)
        pal_im.save(pal_tone)
        out = tmp / "bright-palette"
        r = run(pal_tone, "--width", 100, "--brightness", "2", "--out", out)
        check("brightness: palette normalised to RGB and brightened",
              r.returncode == 0 and mode_of(out / "pal-tone.png") == "RGB"
              and tone_pixels(out / "pal-tone.png")[0] == (200, 200, 200),
              r.stderr.strip())
        out = tmp / "bright-palette1"
        r = run(pal_tone, "--width", 100, "--brightness", "1", "--out", out)
        check("brightness 1.0 preserves palette mode",
              r.returncode == 0 and mode_of(out / "pal-tone.png") == "P",
              r.stderr.strip())
        out = tmp / "bright-lab"
        r = run(lab, "--width", 100, "--brightness", "2", "--format", "png",
                "--out", out)
        check("brightness: LAB tiff normalised and brightened",
              r.returncode == 0 and size_of(out / "lab.png") == (100, 75),
              r.stderr.strip())
        # CMYK goes through RGB: 0.5 must darken, not add ink.
        out = tmp / "bright-cmyk"
        r = run(cmyk, "--width", 200, "--brightness", "0.5",
                "--format", "png", "--out", out)
        with Image.open(out / "cmyk.png") as cim:
            cmyk_px = cim.convert("RGB").getpixel((10, 10))
        check("brightness: CMYK darkens via RGB (no ink added)",
              r.returncode == 0 and cmyk_px[0] < 200,
              f"px={cmyk_px} {r.stderr}")

        # Batch + recursive, composing with flip/blur/watermark.
        tone_batch = tmp / "tone-batch"
        (tone_batch / "sub").mkdir(parents=True)
        shutil.copy(tone, tone_batch / "a.png")
        shutil.copy(tone, tone_batch / "sub" / "b.png")
        out = tmp / "tone-batch-out"
        r = run(tone_batch, "--width", 100, "--brightness", "2",
                "--flip", "--blur", "1", "--watermark", "x",
                "--recursive", "--out", out)
        check("brightness: batch recursive, composes flip/blur/watermark",
              r.returncode == 0 and "2 image(s) processed" in r.stdout
              and r.stdout.count(", brightness 2") == 2
              and (out / "sub" / "b.png").exists(), r.stdout + r.stderr)

        for flag, bad in (("--brightness", "-0.1"), ("--brightness", "3.1"),
                          ("--brightness", "nan"), ("--brightness", "inf"),
                          ("--brightness", "abc"), ("--contrast", "-1"),
                          ("--contrast", "3.01"), ("--contrast", "nan")):
            r = run(tone, "--width", 50, flag, bad,
                    "--out", tmp / "tone-bad")
            check(f"tone: invalid {flag} {bad} refused",
                  r.returncode == 2 and flag in r.stderr,
                  f"rc={r.returncode} {r.stderr.strip()}")
        out = tmp / "bright3"
        r = run(tone, "--width", 100, "--brightness", "3",
                "--contrast", "3", "--out", out)
        check("brightness/contrast 3.0 (range edge) accepted",
              r.returncode == 0, r.stderr.strip())

        # --- fix: arbitrary-angle rotate corners were not black ------
        # rotate() fills with 0 in every channel: black for RGB, but
        # CMYK (0,0,0,0) is white and a palette image got whatever
        # colour index 0 was (red here) — contradicting the
        # documented black corners.
        out = tmp / "rot45-cmyk"
        r = run(cmyk, "--width", 100, "--rotate", 45, "--out", out)
        with Image.open(out / "cmyk.jpg") as rim:
            cmyk_corner = rim.convert("RGB").getpixel((2, 2))
        check("fix: CMYK rotate 45 corners are black, not white",
              r.returncode == 0 and all(c < 30 for c in cmyk_corner),
              f"corner={cmyk_corner} {r.stderr}")
        pal_rot = tmp / "pal-rot.png"
        pal_rot_im = Image.new("P", (100, 100), 1)
        pal_rot_im.putpalette([255, 0, 0, 0, 0, 255] + [0, 0, 0] * 254)
        pal_rot_im.save(pal_rot)
        out = tmp / "rot45-palette"
        r = run(pal_rot, "--width", 100, "--rotate", 45, "--out", out)
        with Image.open(out / "pal-rot.png") as rim:
            pal_corner = rim.convert("RGB").getpixel((2, 2))
            pal_centre = rim.convert("RGB").getpixel((50, 50))
        check("fix: palette rotate 45 corners black, centre kept",
              r.returncode == 0 and pal_corner == (0, 0, 0)
              and pal_centre[2] > 200 and pal_centre[0] < 50,
              f"corner={pal_corner} centre={pal_centre} {r.stderr}")
        out = tmp / "rot45-lab"
        r = run(lab, "--width", 100, "--rotate", 45, "--format", "png",
                "--out", out)
        with Image.open(out / "lab.png") as rim:
            lab_corner = rim.convert("RGB").getpixel((2, 2))
        check("fix: LAB rotate 45 corners are (near-)black",
              r.returncode == 0 and all(c < 30 for c in lab_corner),
              f"corner={lab_corner} {r.stderr}")

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
