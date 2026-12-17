# image-resizer

A small command-line tool that resizes and compresses images. Batch-processes a whole folder, always preserves the aspect ratio, and never overwrites your originals unless you explicitly ask it to.

Built with [Pillow](https://pillow.readthedocs.io/).

## Requirements

- Python 3.10+
- Pillow (see `requirements.txt`)

```bash
pip install -r requirements.txt
```

(On Debian/Ubuntu, if pip refuses with `externally-managed-environment`,
install inside a virtualenv: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.)

## Usage

Resize one image to a width of 800 px (height scales automatically):

```bash
python resize.py photo.jpg --width 800
```

Resize to a height of 600 px:

```bash
python resize.py photo.png --height 600
```

Fit inside an 800×600 box (no stretching — the image is scaled to fit within the box):

```bash
python resize.py photo.jpg --width 800 --height 600
```

Cap the longest side at 1024 px, lower quality, write to a chosen folder:

```bash
python resize.py photos/ --max-dimension 1024 --quality 80 --out resized/
```

Resize a whole folder, including subfolders (output mirrors the folder
structure):

```bash
python resize.py photos/ --max-dimension 1024 --recursive --out resized/
```

Overwrite the originals in place (dangerous — use only if you mean it):

```bash
python resize.py photo.jpg --width 800 --in-place
```

Never enlarge a small image, even if the target is bigger (explicit form of the default — the image is kept at its original size, but format conversion and watermarking still apply):

```bash
python resize.py photo.jpg --width 800 --no-upscale
```

Convert the output to WebP (same resize, smaller file):

```bash
python resize.py photo.jpg --width 800 --format webp
python resize.py photo.png --width 800 --webp   # shorthand for --format webp
```

Convert a whole folder to WebP:

```bash
python resize.py photos/ --max-dimension 1024 --format webp --out resized/
```

Stamp a semi-transparent text watermark on every image (bottom-right by default):

```bash
python resize.py photo.jpg --width 800 --watermark "© Simple"
python resize.py photos/ --max-dimension 1024 --watermark "© Simple" --watermark-position top-left --watermark-opacity 70 --out resized/
```

Rotate a sideways photo 90° clockwise before resizing (rotation happens
first, so `--width`/`--height` apply to the rotated dimensions):

```bash
python resize.py photo.jpg --width 800 --rotate 90
```

Flip a photo vertically (top-to-bottom) or mirror it horizontally
(left-to-right) — e.g. to fix a mirrored selfie. Both together equal
a 180° rotation. They run after `--rotate` and before
`--crop`/resizing, so `--crop-position` anchors to the flipped image
and the watermark/border are never flipped:

```bash
python resize.py photo.jpg --width 800 --flip
python resize.py photo.jpg --width 800 --mirror
python resize.py photos/ --max-dimension 1024 --recursive --mirror --out resized/
```

Convert the output to grayscale (transparency is preserved for images
that have it):

```bash
python resize.py photo.jpg --width 800 --grayscale
```

Center-crop a landscape photo to an exact square (the sides are
trimmed equally, so the middle of the photo survives):

```bash
python resize.py photo.jpg --width 800 --height 800 --crop
```

Keep the top of the photo instead of the middle when cropping
(useful for portraits where the face is near the top, or horizons
near the top of a landscape):

```bash
python resize.py photo.jpg --width 800 --height 800 --crop --crop-position top
```

Strip all metadata from the output (EXIF, ICC profile, PNG text
chunks, DPI, embedded JPEG/GIF comments, XMP) — useful before sharing a photo, since a camera's
EXIF can carry location and device details. EXIF orientation is
still honoured first, so the image comes out the right way up:

```bash
python resize.py photo.jpg --width 800 --strip-metadata
```

Blur or sharpen after resizing (Gaussian blur radius in pixels;
sharpen strength is the unsharp-mask percent). They compose with
resize, batch folders, grayscale, watermark, and border — the
watermark and border are applied after the filter, so they stay
sharp:

```bash
python resize.py photo.jpg --width 800 --blur 2.5
python resize.py photos/ --max-dimension 1024 --sharpen 150 --out resized/
```

Brighten or add contrast with a multiplier factor (`1.0` = unchanged,
`0.5` = half, `2.0` = double; range `0.0`–`3.0`):

```bash
python resize.py photo.jpg --width 800 --brightness 1.2
python resize.py photos/ --max-dimension 1024 --brightness 1.2 --contrast 1.1 --out resized/
```

Add a solid border around the resized image (`WIDTHxCOLOR` — width in
pixels per side, colour as a name or hex; the output grows by twice the
width in each dimension):

```bash
python resize.py photo.jpg --width 800 --border 10xred
python resize.py photo.jpg --width 800 --border 20x#000000
```

### Options

| Option | Description |
|---|---|
| `--width N` | Target width in pixels |
| `--height N` | Target height in pixels |
| `--max-dimension N` | Cap the longest side at N pixels (cannot combine with `--width`/`--height`) |
| `--quality N` | JPEG/WebP quality, 1–100 (default: 85). When set explicitly the `done:` line shows it (`, quality 80`); for a lossless output format (PNG, GIF, BMP, TIFF) it is ignored and the `done:` line says so (`, --quality ignored for PNG (lossless)`) instead of erroring |
| `--format FMT` | Convert output to `jpg`, `png`, `webp`, `gif`, `bmp`, or `tiff` (default: keep the input format) |
| `--webp` | Shorthand for `--format webp` (cannot combine with `--format` or `--in-place`) |
| `--out DIR` | Output directory (default: `resized/` next to a single file, `<folder>_resized/` for a folder) |
| `--in-place` | Overwrite the input files (cannot combine with `--out`) |
| `--recursive` | With a folder input, also process images in subfolders — the output directory mirrors the folder structure (needs a folder, not a single file) |
| `--upscale` | Allow enlarging images smaller than the target (off by default) |
| `--no-upscale` | Never enlarge images smaller than the target — keep them at their original size, still applying format conversion / watermark (explicit form of the default; cannot combine with `--upscale`) |
| `--watermark TEXT` | Overlay TEXT on each image, e.g. `--watermark "© Simple"` |
| `--watermark-position POS` | Where to place the watermark: `bottom-right` (default), `bottom-left`, `top-right`, `top-left`, `center` (needs `--watermark`) |
| `--watermark-opacity N` | Watermark text opacity, 0–100 (default: 50; needs `--watermark`) |
| `--rotate N` | Rotate clockwise by N degrees before resizing (any integer; negative = counter-clockwise; 90/180/270 are exact, other angles resample bicubic with the canvas expanded) |
| `--flip` | Flip vertically (top-to-bottom mirror) after `--rotate`, before `--crop`/resizing; exact, alpha preserved; `--flip --mirror` together equal a 180° rotation |
| `--mirror` | Mirror horizontally (left-to-right flip) after `--rotate`, before `--crop`/resizing; exact, alpha preserved |
| `--grayscale` | Convert the output to grayscale (luminance only; transparency is preserved) |
| `--crop` | Center-crop to the `--width` × `--height` aspect ratio before resizing, so the output is exactly `--width` × `--height` (needs both `--width` and `--height`) |
| `--crop-position POS` | Which part of the image the crop keeps: `center` (default), an edge (`top`, `bottom`, `left`, `right`), or a corner (`top-left`, `top-right`, `bottom-left`, `bottom-right`) — needs `--crop` |
| `--strip-metadata` | Strip all metadata from the output: EXIF, ICC profile, PNG text chunks, DPI, embedded comments (JPEG/GIF), and XMP. EXIF orientation is still honoured first, so the image comes out the right way up. Without it, whatever Pillow carries over on save is kept (an ICC profile survives in PNG output, for example) |
| `--blur RADIUS` | Gaussian blur after resizing; RADIUS in pixels, >0 to 100 (fractions allowed, e.g. `2.5`). The alpha channel is preserved untouched; palette/LAB/HSV images are normalised to RGB/RGBA first, bilevel/integer/float to `L` |
| `--sharpen STRENGTH` | Unsharp-mask sharpening after resizing; STRENGTH is the unsharp percent, 1–500 (radius 2 px, threshold 3). Can combine with `--blur` (blur first, then sharpen) |
| `--brightness FACTOR` | Multiply brightness after resizing; FACTOR `0.0`–`3.0` (`1.0` = unchanged, `0.5` = half as bright, `2.0` = twice as bright, `0` = black). Alpha is never enhanced; palette/LAB/HSV/bilevel/integer/float images are normalised first and CMYK goes through RGB |
| `--contrast FACTOR` | Multiply contrast after resizing; FACTOR `0.0`–`3.0` (`1.0` = unchanged, `0` = flat mean grey, `2.0` = twice the contrast). Applied after `--brightness` |
| `--border WIDTHxCOLOR` | Add a solid border of WIDTH pixels (1–1000) on every side after resizing; COLOR is a colour name (`red`), `#RGB`/`#RRGGBB`/`#RRGGBBAA` hex, or bare `RRGGBB`. Output dimensions grow by `2×WIDTH`; on grayscale output the border uses the colour's luminance |

### Defaults worth knowing

- **Aspect ratio is always preserved.** There is no stretch mode.
- **No upscaling by default.** An image smaller than the target is copied at its original size (re-compressed at the given quality for JPEG/WebP). `--no-upscale` states this explicitly; it works with `--width`, `--height`, `--width` + `--height` (fit inside the box), and `--max-dimension`, and in batch mode. Note the box case: if one side of the box is larger than the image but the other side forces a downscale, the image is still shrunk to fit — only a resize that would enlarge is blocked. `--no-upscale` cannot be combined with `--upscale`.
- **Inputs are never overwritten** unless `--in-place` is passed. Pointing `--out` at the input folder is refused.
- **Non-image files in a folder are skipped** with a warning, and processing continues.
- **Output format follows the input extension** — a `.jpg` stays a `.jpg`, a `.png` stays a `.png` — unless `--format`/`--webp` is passed, in which case the output file is renamed to the new extension (e.g. `photo.jpg` → `photo.webp`). `--quality` applies to WebP output the same way it does to JPEG, and transparency is preserved in WebP.
- **Output name collisions are renamed, not overwritten.** If two inputs
  would land on the same output file in one run (e.g. `a.jpg` and `a.png`
  both converting to `a.webp`), the later one becomes `a-1.webp`. A
  pre-existing file in the output folder is still overwritten on a
  re-run, so repeat runs stay idempotent.
- **EXIF orientation is honoured**, so phone photos come out the right way up.
- **Rotation happens before resizing.** `--rotate 90` turns a 1600×1200 photo into 1200×1600 first, so `--width 800` then gives 800×1067. Multiples of 90° are exact; other angles are resampled bicubic with the canvas expanded to fit (corners come out black, or transparent black when the image has alpha; palette images are normalised to RGB/RGBA for such rotations).
- **Flip/mirror run before cropping.** Pipeline order: EXIF orientation → `--rotate` → `--flip`/`--mirror` → `--crop` → resize → `--grayscale` → `--brightness`/`--contrast` → `--blur`/`--sharpen` → `--watermark` → `--border`. So `--crop-position top --flip` keeps what was originally the bottom of the photo, and watermark text is never mirrored. Both flips are exact (transpose, no resampling), preserve alpha and palette transparency, work in batch/`--recursive` mode, and are noted on the `done:` line (`, flipped`, `, mirrored`).
- **Grayscale is luminance-only.** `--grayscale` converts to mode `L`, or `LA` when the image has transparency, so a transparent PNG stays transparent. It composes with `--rotate`, `--watermark`, and `--format` — with a watermark the output stays grayscale (`L`/`LA`), it does not come back as RGBA. It works on every input mode, including LAB TIFFs.
- **Center-crop gives exact dimensions.** `--crop` trims the longer side to match the `--width` × `--height` aspect ratio, then resizes to exactly that size — a 1600×1200 photo with `--width 800 --height 800 --crop` comes out 800×800 instead of fitting inside the box at 800×600. Cropping happens after rotation, so `--rotate` + `--crop` crops the rotated image. It needs both `--width` and `--height` (it cannot combine with `--max-dimension`). Without `--upscale`, a target larger than the cropped image keeps the cropped size — the crop still applies, the image is just not enlarged. It composes with `--grayscale`, `--watermark`, and `--format`. `--crop-position` chooses which part survives the crop: `center` (the default) trims both sides equally, `top`/`bottom`/`left`/`right` keep that edge, and the four corners anchor both axes — only the axis being trimmed is affected, so `top` on a landscape photo still centers horizontally. The `done:` line reports the input file's true original size even when the crop (or rotation) changed the dimensions first.
- **An output folder inside the input folder is never re-processed.** With `--recursive` and `--out photos/resized`, repeat runs only process the originals — the previous run's outputs (and any stray files inside the output folder) are excluded, so outputs are never re-compressed and no nested `resized/resized/` appears.
- **PNG output is saved with `optimize=True`**; `--quality` only affects JPEG and WebP. If `--quality` is set explicitly on a PNG (or GIF/BMP/TIFF) run, the `done:` line notes that it was ignored for that lossless format instead of failing; without `--quality` the line stays silent.
- **Brightness/contrast are multipliers, applied after resizing.**
  `--brightness 1.2` makes every pixel 20% brighter, `--contrast 0.8`
  pulls tones 20% toward the mean grey; `1.0` is an exact no-op (it
  does not even change the stored mode of a palette image). They run
  after `--grayscale` and before `--blur`/`--sharpen`,
  `--watermark`, and `--border`, so the watermark and border keep
  their exact colours, and brightness is applied before contrast.
  The alpha channel is never enhanced. Modes `ImageEnhance` cannot
  handle (palette, LAB/HSV, bilevel, integer/float) are normalised
  first, and CMYK goes through RGB — enhancing CMYK channels
  directly would add ink and darken instead of brighten. The
  `done:` line notes them (`, brightness 1.2`, `, contrast 1.1`).
- **Filters run after resizing.** `--blur`/`--sharpen` apply to the resized image (after `--grayscale`, before `--watermark`/`--border`), so a downscaled photo is blurred at its output size and the watermark/border stay sharp. The `done:` line notes them (`, blur 2.5`, `, sharpen 150`). Alpha is never blurred or sharpened — a transparent PNG keeps its exact transparency edge. Modes Pillow cannot filter (palette, LAB, HSV, bilevel, 16-bit/integer, float) are normalised first instead of failing, which can change the stored mode (a palette GIF blurred to PNG comes out RGB/RGBA; a 16-bit TIFF blurred comes out 8-bit `L`).
- **Watermark is text-only** (no image/logo watermark, no custom font file). The text is white with a thin dark outline at 50% opacity by default, the font size scales with the image width and shrinks to fit, and the image is composited as RGBA before saving — so a palette PNG watermarked and saved as PNG comes out as RGBA PNG. `--watermark-position` and `--watermark-opacity` do nothing without `--watermark`.

## Honest limits

- **Cropping keeps one rectangle.** `--crop` always cuts a single rectangle to the target aspect ratio — there is no custom crop box, freeform selection, or face detection; `--crop-position` only chooses which edge or corner that rectangle anchors to. The other image effects are `--grayscale`, `--brightness`, `--contrast`, `--blur`, `--sharpen`, `--flip`, and `--mirror` (plus rotation and the text watermark).
- **Folders are processed recursively only with `--recursive`.** Without
  it, a folder is processed one level deep and subfolders are ignored.
  With it, the output directory mirrors the input's folder structure.
- **No animated GIF/WebP handling.** Animated images are processed as a single frame — the animation is lost. Don't run this on GIFs you want to keep animated.
- **Lossy re-compression.** JPEG/WebP output is re-encoded, so quality degrades slightly on every run. Keep your originals (the default behaviour does exactly that).
- **PNG compression is modest.** PNG is lossless, so `--quality` does nothing for PNG and the size reduction is small compared with JPEG.
- **Very large images load fully into memory.** A gigapixel-class image can use a lot of RAM; there is no streaming or tiling.
- **Metadata is mostly dropped.** EXIF orientation is applied, but other EXIF/IPTC/XMP metadata is not copied to the output. One exception: an ICC profile survives in PNG output (Pillow carries it over on save). `--strip-metadata` guarantees a clean output — it removes EXIF, the ICC profile, PNG text chunks, DPI, embedded JPEG/GIF comments, and XMP — while still honouring EXIF orientation first.
- **Resizing is single-threaded.** Large batches are processed one image at a time.

## License

MIT — see `LICENSE`.
