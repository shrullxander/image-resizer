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

Overwrite the originals in place (dangerous — use only if you mean it):

```bash
python resize.py photo.jpg --width 800 --in-place
```

### Options

| Option | Description |
|---|---|
| `--width N` | Target width in pixels |
| `--height N` | Target height in pixels |
| `--max-dimension N` | Cap the longest side at N pixels (cannot combine with `--width`/`--height`) |
| `--quality N` | JPEG/WebP quality, 1–100 (default: 85) |
| `--out DIR` | Output directory (default: `resized/` next to a single file, `<folder>_resized/` for a folder) |
| `--in-place` | Overwrite the input files (cannot combine with `--out`) |
| `--upscale` | Allow enlarging images smaller than the target (off by default) |

### Defaults worth knowing

- **Aspect ratio is always preserved.** There is no stretch mode.
- **No upscaling by default.** An image smaller than the target is copied at its original size (re-compressed at the given quality for JPEG/WebP).
- **Inputs are never overwritten** unless `--in-place` is passed. Pointing `--out` at the input folder is refused.
- **Non-image files in a folder are skipped** with a warning, and processing continues.
- **Output format follows the input extension** — a `.jpg` stays a `.jpg`, a `.png` stays a `.png`.
- **EXIF orientation is honoured**, so phone photos come out the right way up.
- **PNG output is saved with `optimize=True`**; `--quality` only affects JPEG and WebP.

## Honest limits

- **No format conversion.** There is no `--format` flag; output format always matches the input. Convert with another tool first if you need that.
- **No cropping, watermarking, or filters.** This tool only resizes and re-compresses.
- **No recursive folder processing.** A folder is processed one level deep; subfolders are ignored.
- **No animated GIF/WebP handling.** Animated images are processed as a single frame — the animation is lost. Don't run this on GIFs you want to keep animated.
- **Lossy re-compression.** JPEG/WebP output is re-encoded, so quality degrades slightly on every run. Keep your originals (the default behaviour does exactly that).
- **PNG compression is modest.** PNG is lossless, so `--quality` does nothing for PNG and the size reduction is small compared with JPEG.
- **Very large images load fully into memory.** A gigapixel-class image can use a lot of RAM; there is no streaming or tiling.
- **Metadata is mostly dropped.** EXIF orientation is applied, but other EXIF/IPTC/XMP metadata is not copied to the output.
- **Resizing is single-threaded.** Large batches are processed one image at a time.

## License

MIT — see `LICENSE`.
