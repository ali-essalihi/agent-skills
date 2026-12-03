#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Scan project source files for emojis and download any missing Twemoji SVGs locally."""

import argparse
import os
import re
import sys
import urllib.request

TWEMOJI_URLS = [
    "https://cdn.jsdelivr.net/gh/jdecked/twemoji@15.1.0/assets/svg/{cp}.svg",
    "https://raw.githubusercontent.com/jdecked/twemoji/v15.1.0/assets/svg/{cp}.svg",
]

DEFAULT_EXTS = (".html", ".htm", ".css", ".js", ".mjs", ".json", ".py")
IGNORE_DIRS = {".git", "node_modules", "__pycache__", "dist", "build", ".venv", "venv"}

# Matches the exact emoji set handled by getEmojiImg() in JS
EMOJI_PATTERN = re.compile(
    r"(?:[\U0001F000-\U0001FAFF]"
    r"|[\u231A\u231B\u2328\u23CF\u23E9-\u23F3\u23F8-\u23FA\u25B6\u25C0"
    r"\u2600-\u2604\u260E\u2611\u2614\u2615\u2618\u261D\u2620\u2622\u2623"
    r"\u2626\u262A\u262E\u262F\u2638-\u263A\u2648-\u2653\u265F\u2660\u2663"
    r"\u2665\u2666\u2668\u267B\u267E\u267F\u2692-\u2697\u2699\u269B\u269C"
    r"\u26A0\u26A1\u26AA\u26AB\u26B0\u26B1\u26BD\u26BE\u26C4\u26C5\u26CE"
    r"\u26D4\u26EA\u26F2-\u26F5\u26FA\u26FD\u2702\u2705\u2708-\u270D\u270F"
    r"\u2712\u2714\u2716\u271D\u2721\u2728\u2733\u2734\u2744\u2747\u274C"
    r"\u274E\u2753-\u2755\u2757\u2763\u2764\u2795-\u2797\u27A1\u27B0\u27BF"
    r"\u2B05-\u2B07\u2B1B\u2B1C\u2B50\u2B55])"
    r"(?:[\U0001F3FB-\U0001F3FF])?\uFE0F?"
    r"(?:\u200D(?:[\U0001F000-\U0001FAFF]|[\u2640\u2642\u2695\u2696\u2708\u2764])\uFE0F?)*"
)


def emoji_to_codepoint_name(emoji_str):
    """Convert an emoji string to its Twemoji filename stem (matching getEmojiImg in JS)."""
    cps = ["{:x}".format(ord(c)) for c in emoji_str]
    if "200d" not in cps:
        cps = [c for c in cps if c != "fe0f"]
    return "-".join(cps)


def iter_source_files(sources, exts):
    seen = set()
    for src in sources:
        abs_src = os.path.abspath(src)
        if os.path.isfile(abs_src):
            if abs_src not in seen:
                seen.add(abs_src)
                yield abs_src
        elif os.path.isdir(abs_src):
            for root, dirs, files in os.walk(abs_src):
                dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
                for fname in sorted(files):
                    low = fname.lower()
                    if low.endswith(".min.js") or low.endswith(".min.css"):
                        continue
                    if low.endswith(exts):
                        full = os.path.join(root, fname)
                        if full not in seen:
                            seen.add(full)
                            yield full


def scan_all_emojis(sources, exts):
    """Return dict mapping codepoint_stem -> emoji_str found across all scanned files."""
    found = {}
    for path in iter_source_files(sources, exts):
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        except OSError:
            continue
        for match in EMOJI_PATTERN.finditer(text):
            em = match.group(0)
            cp = emoji_to_codepoint_name(em)
            if cp:
                found[cp] = em
    return found


def download_svg(cp, out_dir):
    """Download <cp>.svg from Twemoji CDN/GitHub into <out_dir>/<cp>.svg."""
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, "{}.svg".format(cp))
    last_err = None
    for tmpl in TWEMOJI_URLS:
        url = tmpl.format(cp=cp)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read()
            if data and b"<svg" in data:
                with open(dst, "wb") as f:
                    f.write(data)
                return True
        except Exception as exc:
            last_err = exc
    raise RuntimeError("Failed to download {}.svg: {}".format(cp, last_err))


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Scan source files for emojis and fetch missing local Twemoji SVGs."
    )
    parser.add_argument(
        "--src",
        action="append",
        help="Source file or directory to scan (can be passed multiple times). Defaults to current directory.",
    )
    parser.add_argument(
        "--out",
        help="Output directory for emoji SVGs. Defaults to <first --src>/assets/emoji.",
    )
    parser.add_argument(
        "--ext",
        default=",".join(DEFAULT_EXTS),
        help="Comma-separated file extensions to scan (default: {}).".format(",".join(DEFAULT_EXTS)),
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Dry run: report missing SVGs and exit with code 1 if any are missing.",
    )
    args = parser.parse_args(argv)

    sources = args.src if args.src else ["."]
    if args.out:
        out_dir = os.path.abspath(args.out)
    else:
        base = os.path.abspath(sources[0])
        if os.path.isfile(base):
            base = os.path.dirname(base)
        out_dir = os.path.join(base, "assets", "emoji")

    exts = tuple(e.strip().lower() for e in args.ext.split(",") if e.strip())

    found = scan_all_emojis(sources, exts)
    print("Scanned sources: {} unique emoji(s) found.".format(len(found)))

    missing = []
    for cp in sorted(found.keys()):
        if not os.path.isfile(os.path.join(out_dir, "{}.svg".format(cp))):
            missing.append(cp)

    if not missing:
        print("All {} emoji SVG(s) are present in {}.".format(len(found), out_dir))
        return 0

    if args.check:
        print("Missing {} emoji SVG(s) in {}: {}".format(len(missing), out_dir, ", ".join(missing)))
        return 1

    print("Downloading {} missing emoji SVG(s) into {}...".format(len(missing), out_dir))
    failures = []
    for cp in missing:
        try:
            download_svg(cp, out_dir)
            print("  + Downloaded {}.svg ({})".format(cp, found[cp]))
        except RuntimeError as err:
            print("  ! {}".format(err), file=sys.stderr)
            failures.append(cp)

    if failures:
        print("Failed to download {} SVG(s): {}".format(len(failures), ", ".join(failures)), file=sys.stderr)
        return 1

    print("All emoji SVGs are now present in {}!".format(out_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
