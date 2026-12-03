#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Copy bundled offline fonts (Fredoka + Nunito) and optional confetti lib into a target web project."""

import argparse
import os
import shutil
import sys

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(SKILL_DIR, "assets")

FONT_FILES = [
    ("fonts/Fredoka/OFL.txt", "assets/fonts/Fredoka/OFL.txt"),
    ("fonts/Fredoka/static/Fredoka-Medium.ttf", "assets/fonts/Fredoka/static/Fredoka-Medium.ttf"),
    ("fonts/Fredoka/static/Fredoka-Bold.ttf", "assets/fonts/Fredoka/static/Fredoka-Bold.ttf"),
    ("fonts/Nunito/OFL.txt", "assets/fonts/Nunito/OFL.txt"),
    ("fonts/Nunito/static/Nunito-SemiBold.ttf", "assets/fonts/Nunito/static/Nunito-SemiBold.ttf"),
    ("fonts/Nunito/static/Nunito-ExtraBold.ttf", "assets/fonts/Nunito/static/Nunito-ExtraBold.ttf"),
]

CONFETTI_FILES = [
    ("js/lib/confetti.browser.min.js", "js/lib/confetti.browser.min.js"),
]


def copy_items(target_dir, pairs, force=False):
    copied = []
    skipped = []
    for rel_src, rel_dst in pairs:
        src = os.path.join(ASSETS_DIR, *rel_src.split("/"))
        dst = os.path.join(target_dir, *rel_dst.split("/"))
        if not os.path.isfile(src):
            raise FileNotFoundError("Missing bundled asset: {}".format(src))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.isfile(dst) and not force:
            skipped.append(rel_dst)
            continue
        shutil.copy2(src, dst)
        copied.append(rel_dst)
    return copied, skipped


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Copy Fredoka & Nunito local fonts (and optional confetti lib) into a web project."
    )
    parser.add_argument(
        "target_dir",
        help="Root web directory of the target project (where index.html lives).",
    )
    parser.add_argument(
        "--with-confetti",
        action="store_true",
        help="Also copy js/lib/confetti.browser.min.js for celebration effects.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing asset files in the target directory.",
    )
    args = parser.parse_args(argv)

    target = os.path.abspath(args.target_dir)
    os.makedirs(target, exist_ok=True)

    pairs = list(FONT_FILES)
    if args.with_confetti:
        pairs.extend(CONFETTI_FILES)

    copied, skipped = copy_items(target, pairs, force=args.force)

    print("Target: {}".format(target))
    if copied:
        print("Copied {} file(s):".format(len(copied)))
        for item in copied:
            print("  + {}".format(item))
    if skipped:
        print("Skipped {} existing file(s) (use --force to overwrite):".format(len(skipped)))
        for item in skipped:
            print("  = {}".format(item))

    return 0


if __name__ == "__main__":
    sys.exit(main())
