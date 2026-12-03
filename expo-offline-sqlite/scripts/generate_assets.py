#!/usr/bin/env python3
"""Generate or validate all Expo mobile app icon, splash, and Play Store assets.

Usage:
  # Generate full asset matrix from one high-resolution source logo PNG:
  python generate_assets.py path/to/logo.png --out path/to/project --bg "#1E4D8C"

  # Validate existing assets in a project (pure stdlib, no Pillow required):
  python generate_assets.py --check --out path/to/project
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

EXPECTED_ASSETS: dict[str, tuple[int, int]] = {
    "assets/images/icon.png": (1024, 1024),
    "assets/images/adaptive-icon.png": (1024, 1024),
    "assets/images/adaptive-icon-background.png": (1024, 1024),
    "assets/images/adaptive-icon-monochrome.png": (1024, 1024),
    "assets/images/splash-icon.png": (1024, 1024),
    "assets/images/splash-icon-tile.png": (1024, 1024),
    "assets/images/favicon.png": (48, 48),
    "assets/images/notification-icon.png": (96, 96),
    "assets/store/play-store-icon-512.png": (512, 512),
}


def read_png_size(path: Path) -> tuple[int, int] | None:
    """Read (width, height) from a PNG IHDR chunk using stdlib only."""
    try:
        with path.open("rb") as f:
            header = f.read(24)
        if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        width, height = struct.unpack(">II", header[16:24])
        return width, height
    except OSError:
        return None


def parse_hex_color(hex_str: str) -> tuple[int, int, int, int]:
    cleaned = hex_str.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(c * 2 for c in cleaned)
    if len(cleaned) != 6:
        raise ValueError(f"Invalid hex color '{hex_str}'. Expected #RRGGBB.")
    r = int(cleaned[0:2], 16)
    g = int(cleaned[2:4], 16)
    b = int(cleaned[4:6], 16)
    return (r, g, b, 255)


def check_assets(project_root: Path) -> int:
    print(f"Checking Expo assets in: {project_root}")
    missing = 0
    mismatched = 0

    for rel_path, expected_size in EXPECTED_ASSETS.items():
        full_path = project_root / rel_path
        if not full_path.exists():
            print(f"  [MISSING]  {rel_path} (expected {expected_size[0]}x{expected_size[1]})")
            missing += 1
            continue
        actual_size = read_png_size(full_path)
        if actual_size is None:
            print(f"  [INVALID]  {rel_path} (not a readable PNG)")
            mismatched += 1
        elif actual_size != expected_size:
            print(
                f"  [WARN]     {rel_path}: {actual_size[0]}x{actual_size[1]} "
                f"(recommended {expected_size[0]}x{expected_size[1]})"
            )
            mismatched += 1
        else:
            kb = full_path.stat().st_size / 1024
            print(f"  [OK]       {rel_path} ({actual_size[0]}x{actual_size[1]}, {kb:.1f} KB)")

    if missing > 0:
        print(f"\nResult: {missing} missing, {mismatched} dimension/format issue(s).")
        return 1
    if mismatched > 0:
        print(f"\nResult: All files present, {mismatched} dimension/format warning(s).")
        return 0
    print("\nResult: All 9 Expo & Play Store assets look great!")
    return 0


def generate_assets(
    source_path: Path,
    project_root: Path,
    bg_hex: str,
    logo_scale: float,
    adaptive_scale: float,
    tile_radius: int,
) -> int:
    try:
        from PIL import Image, ImageDraw, ImageOps
    except ImportError:
        print(
            "Error: Pillow is required to generate PNG assets.\n"
            "Install it with: pip install pillow",
            file=sys.stderr,
        )
        return 2

    if not source_path.exists():
        print(f"Error: Source logo file not found: {source_path}", file=sys.stderr)
        return 1

    bg_rgba = parse_hex_color(bg_hex)
    src = Image.open(source_path).convert("RGBA")

    # Trim transparent border if present so scaling is visually predictable
    alpha_bbox = src.getchannel("A").getbbox()
    if alpha_bbox:
        src = src.crop(alpha_bbox)

    def fit_centered(canvas: Image.Image, mark: Image.Image, ratio: float) -> Image.Image:
        cw, ch = canvas.size
        target_max = max(1, int(min(cw, ch) * ratio))
        mw, mh = mark.size
        scale = min(target_max / mw, target_max / mh)
        nw = max(1, int(round(mw * scale)))
        nh = max(1, int(round(mh * scale)))
        resized = mark.resize((nw, nh), Image.Resampling.LANCZOS)
        out = canvas.copy()
        out.alpha_composite(resized, ((cw - nw) // 2, (ch - nh) // 2))
        return out

    def make_white_silhouette(mark: Image.Image) -> Image.Image:
        """Create a clean white silhouette preserving alpha (or inverted luminance if opaque)."""
        alpha = mark.getchannel("A")
        extrema = alpha.getextrema()
        if extrema == (255, 255):
            # Opaque source image: convert darker/lighter contrast into an alpha mask
            gray = ImageOps.grayscale(mark)
            # Treat near-white background as transparent
            mask = gray.point(lambda p: 0 if p > 240 else 255)
        else:
            mask = alpha
        white = Image.new("RGBA", mark.size, (255, 255, 255, 0))
        white.putalpha(mask)
        return white

    images_dir = project_root / "assets" / "images"
    store_dir = project_root / "assets" / "store"
    images_dir.mkdir(parents=True, exist_ok=True)
    store_dir.mkdir(parents=True, exist_ok=True)

    # 1. icon.png (1024x1024, solid brand background)
    solid_1024 = Image.new("RGBA", (1024, 1024), bg_rgba)
    icon_1024 = fit_centered(solid_1024, src, logo_scale).convert("RGB")
    icon_1024.save(images_dir / "icon.png", format="PNG", optimize=True)

    # 2. adaptive-icon-background.png (1024x1024 solid brand color)
    solid_1024.convert("RGB").save(
        images_dir / "adaptive-icon-background.png", format="PNG", optimize=True
    )

    # 3. adaptive-icon.png (1024x1024 transparent foreground inside Android safe zone)
    transparent_1024 = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    adaptive_fg = fit_centered(transparent_1024, src, adaptive_scale)
    adaptive_fg.save(images_dir / "adaptive-icon.png", format="PNG", optimize=True)

    # 4. adaptive-icon-monochrome.png (1024x1024 white silhouette in safe zone)
    silhouette = make_white_silhouette(src)
    adaptive_mono = fit_centered(transparent_1024, silhouette, adaptive_scale)
    adaptive_mono.save(images_dir / "adaptive-icon-monochrome.png", format="PNG", optimize=True)

    # 5. splash-icon.png (1024x1024 transparent centered mark)
    splash_mark = fit_centered(transparent_1024, src, logo_scale)
    splash_mark.save(images_dir / "splash-icon.png", format="PNG", optimize=True)

    # 6. splash-icon-tile.png (1024x1024 rounded-square tile with brand bg)
    tile_bg = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tile_bg)
    margin = 48
    draw.rounded_rectangle(
        [margin, margin, 1024 - margin, 1024 - margin],
        radius=tile_radius,
        fill=bg_rgba,
    )
    splash_tile = fit_centered(tile_bg, src, logo_scale * 0.88)
    splash_tile.save(images_dir / "splash-icon-tile.png", format="PNG", optimize=True)

    # 7. favicon.png (48x48)
    favicon = icon_1024.resize((48, 48), Image.Resampling.LANCZOS)
    favicon.save(images_dir / "favicon.png", format="PNG", optimize=True)

    # 8. notification-icon.png (96x96 white monochrome)
    transparent_96 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    notif = fit_centered(transparent_96, silhouette, 0.82)
    notif.save(images_dir / "notification-icon.png", format="PNG", optimize=True)

    # 9. assets/store/play-store-icon-512.png (512x512)
    play_store = icon_1024.resize((512, 512), Image.Resampling.LANCZOS)
    play_store.save(store_dir / "play-store-icon-512.png", format="PNG", optimize=True)

    print(f"Generated all 9 Expo & Play Store assets in {project_root} (bg={bg_hex}):")
    return check_assets(project_root)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate or validate Expo app icons, adaptive icons, splash, and Play Store assets."
    )
    parser.add_argument(
        "source",
        nargs="?",
        help="Path to the source high-resolution logo PNG (required unless --check is set).",
    )
    parser.add_argument(
        "--out",
        required=True,
        help="Path to the Expo project root directory.",
    )
    parser.add_argument(
        "--bg",
        default="#1E4D8C",
        help="Brand background hex color for opaque icons & adaptive background (default: #1E4D8C).",
    )
    parser.add_argument(
        "--logo-scale",
        type=float,
        default=0.70,
        help="Logo scale ratio on icon.png and splash-icon.png (default: 0.70).",
    )
    parser.add_argument(
        "--adaptive-scale",
        type=float,
        default=0.60,
        help="Logo scale ratio inside Android Adaptive Icon safe zone (default: 0.60).",
    )
    parser.add_argument(
        "--tile-radius",
        type=int,
        default=210,
        help="Corner radius in px for splash-icon-tile.png (default: 210).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Only verify that all required assets exist with expected PNG dimensions.",
    )

    args = parser.parse_args()
    project_root = Path(args.out).resolve()

    if args.check:
        return check_assets(project_root)

    if not args.source:
        parser.error("Provide a source logo PNG path, or pass --check to validate existing assets.")

    return generate_assets(
        source_path=Path(args.source).resolve(),
        project_root=project_root,
        bg_hex=args.bg,
        logo_scale=args.logo_scale,
        adaptive_scale=args.adaptive_scale,
        tile_radius=args.tile_radius,
    )


if __name__ == "__main__":
    raise SystemExit(main())
