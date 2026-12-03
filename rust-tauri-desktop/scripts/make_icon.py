#!/usr/bin/env python3
"""Create or validate a Windows `src-tauri/icons/icon.ico` without Rust/Cargo.

- If Pillow (PIL) is installed, generates a crisp multi-resolution ICO
  (16, 24, 32, 48, 64, 128, 256 px) from any square PNG/JPG/WebP image.
- If Pillow is NOT installed, falls back cleanly to pure Python stdlib
  PNG-in-ICO packing (valid on Windows Vista/7/10/11, WiX MSI, NSIS, and Tauri v2).
- With `--check`, validates an existing `.ico` file's binary header and entries.

Usage:
  python make_icon.py path/to/logo.png path/to/project/src-tauri/icons/icon.ico
  python make_icon.py --check path/to/project/src-tauri/icons/icon.ico
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

PNG_SIG = b"\x89PNG\r\n\x1a\n"
MULTI_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def check_ico(ico_path: Path) -> int:
    if not ico_path.is_file():
        print(f"[FAIL] Icon file not found: {ico_path}", file=sys.stderr)
        return 1
    data = ico_path.read_bytes()
    if len(data) < 22:
        print(f"[FAIL] File too small to be a valid ICO ({len(data)} bytes): {ico_path}", file=sys.stderr)
        return 1
    reserved, img_type, count = struct.unpack("<HHH", data[:6])
    if reserved != 0 or img_type != 1 or count < 1:
        print(
            f"[FAIL] Invalid ICO header (reserved={reserved}, type={img_type}, count={count}): {ico_path}",
            file=sys.stderr,
        )
        return 1
    if len(data) < 6 + count * 16:
        print(f"[FAIL] Truncated ICO directory entries: {ico_path}", file=sys.stderr)
        return 1

    dims: list[str] = []
    for i in range(count):
        offset = 6 + i * 16
        w, h, _colors, _res, _planes, _bpp, size, img_off = struct.unpack(
            "<BBBBHHII", data[offset : offset + 16]
        )
        rw = 256 if w == 0 else w
        rh = 256 if h == 0 else h
        if img_off + size > len(data) or size == 0:
            print(f"[FAIL] Entry {i} has out-of-bounds payload (offset={img_off}, size={size})", file=sys.stderr)
            return 1
        dims.append(f"{rw}x{rh}")

    print(f"[PASS] Valid Windows ICO: {ico_path} ({count} image(s): {', '.join(dims)})")
    return 0


def pack_png_as_ico_stdlib(png_bytes: bytes, out_path: Path) -> None:
    if not png_bytes.startswith(PNG_SIG) or len(png_bytes) < 24:
        raise ValueError("Source must be a valid PNG file when Pillow is not installed.")
    if png_bytes[12:16] != b"IHDR":
        raise ValueError("PNG missing IHDR chunk.")
    width, height = struct.unpack(">II", png_bytes[16:24])
    if width == 0 or height == 0:
        raise ValueError("PNG has invalid zero dimensions.")

    ico_w = 0 if width >= 256 else width
    ico_h = 0 if height >= 256 else height
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", ico_w, ico_h, 0, 0, 1, 32, len(png_bytes), 22)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(header + entry + png_bytes)


def build_ico(src_path: Path, out_path: Path) -> int:
    if not src_path.is_file():
        print(f"[FAIL] Source image not found: {src_path}", file=sys.stderr)
        return 1

    try:
        from PIL import Image  # type: ignore[import-not-found]

        out_path.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src_path) as im:
            rgba = im.convert("RGBA")
            # Pad non-square images onto a transparent square canvas so icons never stretch
            side = max(rgba.width, rgba.height)
            if rgba.width != rgba.height:
                canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
                canvas.paste(rgba, ((side - rgba.width) // 2, (side - rgba.height) // 2))
                rgba = canvas
            rgba.save(out_path, format="ICO", sizes=MULTI_SIZES)
        print(f"[OK] Generated multi-size Windows ICO via Pillow -> {out_path}")
    except ImportError:
        png_bytes = src_path.read_bytes()
        try:
            pack_png_as_ico_stdlib(png_bytes, out_path)
        except ValueError as exc:
            print(f"[FAIL] {exc}", file=sys.stderr)
            return 1
        print(f"[OK] Generated PNG-encoded Windows ICO (stdlib fallback) -> {out_path}")

    return check_ico(out_path)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert a PNG logo into a valid Windows Tauri icon.ico or validate an existing .ico."
    )
    parser.add_argument("--check", metavar="ICO_PATH", help="Validate an existing .ico file")
    parser.add_argument("source", nargs="?", help="Input PNG/image path")
    parser.add_argument("output", nargs="?", help="Output icon.ico path")
    args = parser.parse_args()

    if args.check:
        return check_ico(Path(args.check))

    if not args.source or not args.output:
        parser.error("Provide <source> <output>, or use --check <ico_path>.")

    return build_ico(Path(args.source), Path(args.output))


if __name__ == "__main__":
    raise SystemExit(main())
