#!/usr/bin/env python3
"""Audit an offline-first Expo + SQLite mobile project against skill guardrails.

Checks:
  1. Standard folder & file structure (src/app, src/db, src/theme, src/components, assets)
  2. SQLite best practices (WAL mode, foreign_keys=ON, app_settings KV, openDatabaseSync)
  3. APK size optimizations (expo-build-properties flags, .easignore, eas.json, lean deps,
     individual Google Font weight imports <= 3 weights)
  4. Asset existence & PNG validity for images referenced in app.json
  5. Optional --rtl mode: Arabic RTL guardrails (I18nManager, rtlText, direction:'rtl'
     on root layout, screens, every <Modal> portal, and tabs if present)

Usage:
  python audit_app.py path/to/project
  python audit_app.py path/to/project --rtl
  python audit_app.py path/to/project --rtl --strict
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path

HEAVY_DEPS: dict[str, str] = {
    "react-native-paper": "Heavy UI kit — prefer hand-crafted StyleSheet components",
    "native-base": "Heavy UI kit — prefer hand-crafted StyleSheet components",
    "@gluestack-ui/themed": "Heavy UI kit — prefer hand-crafted StyleSheet components",
    "tamagui": "Heavy UI kit — prefer hand-crafted StyleSheet components",
    "@reduxjs/toolkit": "Heavy state library — prefer SQLite + DataContext revision counter",
    "redux": "Heavy state library — prefer SQLite + DataContext revision counter",
    "zustand": "Extra state library — SQLite + DataContext usually suffices",
    "@tanstack/react-query": "Network cache library — unnecessary for 100% offline SQLite apps",
    "@react-native-async-storage/async-storage": "Redundant — persist settings in SQLite app_settings table",
    "i18next": "Heavy i18n library — prefer lightweight typed translations.ts + I18nContext",
    "react-i18next": "Heavy i18n library — prefer lightweight typed translations.ts + I18nContext",
    "moment": "Large date library — prefer native Intl / lightweight date helpers",
    "lodash": "Large utility library — prefer native ES methods",
}


class Auditor:
    def __init__(self, root: Path, check_rtl: bool) -> None:
        self.root = root
        self.check_rtl = check_rtl
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.passes: list[str] = []

    def ok(self, msg: str) -> None:
        self.passes.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def fail(self, msg: str) -> None:
        self.errors.append(msg)

    def read_text(self, rel: str) -> str | None:
        p = self.root / rel
        if not p.exists():
            return None
        try:
            return p.read_text(encoding="utf-8")
        except OSError:
            return None

    def run(self) -> None:
        self._check_structure()
        self._check_sqlite()
        self._check_app_json_and_assets()
        self._check_eas_and_ignore()
        self._check_package_and_fonts()
        if self.check_rtl:
            self._check_rtl_guardrails()

    def _check_structure(self) -> None:
        required_files = [
            "app.json",
            "package.json",
            "tsconfig.json",
            "src/app/_layout.tsx",
            "src/db/schema.ts",
            "src/db/database.ts",
            "src/db/repository.ts",
            "src/db/DataContext.tsx",
            "src/theme/colors.ts",
            "src/theme/typography.ts",
            "src/theme/ThemeContext.tsx",
        ]
        missing = [f for f in required_files if not (self.root / f).exists()]
        if missing:
            for f in missing:
                self.fail(f"Missing core file: {f}")
        else:
            self.ok("Core folder & file structure matches offline SQLite blueprint")

        if (self.root / "src/components").is_dir():
            self.ok("src/components directory present")
        else:
            self.warn("src/components directory not found")

        tsconfig = self.read_text("tsconfig.json")
        if tsconfig and '"@/*"' in tsconfig:
            self.ok('TypeScript "@/*" path alias configured')
        else:
            self.warn('tsconfig.json is missing "@/*": ["./src/*"] path alias')

    def _check_sqlite(self) -> None:
        schema = self.read_text("src/db/schema.ts")
        if schema:
            if re.search(r"PRAGMA\s+foreign_keys\s*=\s*ON", schema, re.I):
                self.ok("SQLite PRAGMA foreign_keys = ON enabled")
            else:
                self.fail("src/db/schema.ts is missing 'PRAGMA foreign_keys = ON;'")

            if re.search(r"PRAGMA\s+journal_mode\s*=\s*WAL", schema, re.I):
                self.ok("SQLite PRAGMA journal_mode = WAL enabled")
            else:
                self.warn("src/db/schema.ts is missing 'PRAGMA journal_mode = WAL;'")

            if "app_settings" in schema:
                self.ok("SQLite app_settings KV table defined")
            else:
                self.warn("src/db/schema.ts does not define an app_settings KV table")

        db_file = self.read_text("src/db/database.ts")
        if db_file:
            if "openDatabaseSync" in db_file:
                self.ok("src/db/database.ts uses synchronous openDatabaseSync")
            else:
                self.warn("src/db/database.ts does not use openDatabaseSync")

        root_layout = self.read_text("src/app/_layout.tsx")
        if root_layout:
            if "getDatabase()" in root_layout:
                self.ok("src/app/_layout.tsx initializes SQLite eagerly before providers")
            else:
                self.warn("src/app/_layout.tsx should call getDatabase() eagerly before ThemeProvider mounts")

    def _check_app_json_and_assets(self) -> None:
        raw = self.read_text("app.json")
        if not raw:
            return
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            self.fail(f"app.json is not valid JSON: {exc}")
            return

        expo = data.get("expo", {})
        plugins = expo.get("plugins", [])

        # Find expo-build-properties config
        build_props_android: dict | None = None
        for plugin in plugins:
            if isinstance(plugin, list) and len(plugin) >= 2 and plugin[0] == "expo-build-properties":
                if isinstance(plugin[1], dict):
                    build_props_android = plugin[1].get("android", {})
                break

        if build_props_android is None:
            self.fail("app.json is missing 'expo-build-properties' Android APK size optimizations")
        else:
            expected_bools = {
                "enableMinifyInReleaseBuilds": True,
                "enableShrinkResourcesInReleaseBuilds": True,
                "enableBundleCompression": True,
                "useDayNightTheme": True,
            }
            for flag, expected in expected_bools.items():
                if build_props_android.get(flag) is expected:
                    self.ok(f"expo-build-properties android.{flag} = {expected}")
                else:
                    self.fail(f"app.json should set expo-build-properties android.{flag} = {expected}")

            archs = build_props_android.get("buildArchs")
            if isinstance(archs, list) and archs:
                if any("x86" in a for a in archs):
                    self.warn(f"buildArchs includes emulator ABI ({archs}); dropping x86/x86_64 shrinks APK size")
                else:
                    self.ok(f"buildArchs targets mobile ABIs only: {archs}")
            else:
                self.warn('app.json should set android.buildArchs: ["arm64-v8a", "armeabi-v7a"] to reduce APK size')

            for opt_flag in ("gifEnabled", "webpEnabled"):
                if build_props_android.get(opt_flag) is False:
                    self.ok(f"expo-build-properties android.{opt_flag} = false")
                else:
                    self.warn(
                        f"Consider setting android.{opt_flag} = false in app.json if the app does not display GIF/WebP"
                    )

        # Verify image paths referenced in app.json
        referenced_images: list[str] = []
        if isinstance(expo.get("icon"), str):
            referenced_images.append(expo["icon"])
        adaptive = expo.get("android", {}).get("adaptiveIcon", {})
        for key in ("foregroundImage", "backgroundImage", "monochromeImage"):
            if isinstance(adaptive.get(key), str):
                referenced_images.append(adaptive[key])
        if isinstance(expo.get("web", {}).get("favicon"), str):
            referenced_images.append(expo["web"]["favicon"])
        for plugin in plugins:
            if isinstance(plugin, list) and len(plugin) >= 2 and plugin[0] == "expo-splash-screen":
                cfg = plugin[1] if isinstance(plugin[1], dict) else {}
                if isinstance(cfg.get("image"), str):
                    referenced_images.append(cfg["image"])
                dark_cfg = cfg.get("dark", {})
                if isinstance(dark_cfg, dict) and isinstance(dark_cfg.get("image"), str):
                    referenced_images.append(dark_cfg["image"])

        checked_paths: set[str] = set()
        for rel in referenced_images:
            if rel in checked_paths:
                continue
            checked_paths.add(rel)
            asset_path = (self.root / rel).resolve()
            if not asset_path.exists():
                self.fail(f"Asset referenced in app.json does not exist: {rel}")
            elif asset_path.suffix.lower() == ".png":
                try:
                    with asset_path.open("rb") as f:
                        hdr = f.read(24)
                    if len(hdr) >= 24 and hdr[:8] == b"\x89PNG\r\n\x1a\n":
                        w, h = struct.unpack(">II", hdr[16:24])
                        self.ok(f"Asset OK: {rel} ({w}x{h})")
                    else:
                        self.fail(f"Asset is not a valid PNG: {rel}")
                except OSError:
                    self.fail(f"Could not read asset: {rel}")

    def _check_eas_and_ignore(self) -> None:
        easignore = self.read_text(".easignore")
        if not easignore:
            self.warn(".easignore not found — create one to exclude assets/store/ and temp files from builds")
        else:
            if "assets/store" in easignore:
                self.ok(".easignore excludes assets/store/ from EAS builds")
            else:
                self.warn(".easignore should exclude assets/store/ so Play Store icons do not bloat uploads")

        eas_raw = self.read_text("eas.json")
        if not eas_raw:
            self.warn("eas.json not found — add development/preview(apk)/production(app-bundle) profiles")
        else:
            try:
                eas = json.loads(eas_raw)
                preview_type = eas.get("build", {}).get("preview", {}).get("android", {}).get("buildType")
                prod_type = eas.get("build", {}).get("production", {}).get("android", {}).get("buildType")
                if preview_type == "apk":
                    self.ok("eas.json preview profile builds installable .apk")
                else:
                    self.warn("eas.json preview profile should set android.buildType = 'apk'")
                if prod_type == "app-bundle":
                    self.ok("eas.json production profile builds Play Store .aab (app-bundle)")
                else:
                    self.warn("eas.json production profile should set android.buildType = 'app-bundle'")
            except json.JSONDecodeError as exc:
                self.fail(f"eas.json is not valid JSON: {exc}")

    def _check_package_and_fonts(self) -> None:
        raw = self.read_text("package.json")
        if not raw:
            return
        try:
            pkg = json.loads(raw)
        except json.JSONDecodeError as exc:
            self.fail(f"package.json is not valid JSON: {exc}")
            return

        deps = pkg.get("dependencies", {})
        if "expo-sqlite" in deps:
            self.ok("expo-sqlite present in dependencies")
        else:
            self.fail("expo-sqlite missing from package.json dependencies")

        if "expo-build-properties" in deps:
            self.ok("expo-build-properties present in dependencies")
        else:
            self.fail("expo-build-properties missing from package.json dependencies")

        for dep, reason in HEAVY_DEPS.items():
            if dep in deps:
                self.warn(f"Heavy dependency '{dep}' found: {reason}")

        # Scan src/ for Google Font barrel imports vs individual weight imports
        src_dir = self.root / "src"
        if src_dir.is_dir():
            barrel_pattern = re.compile(r"""from\s+['"](@expo-google-fonts/[^/'"]+)['"]""")
            weight_pattern = re.compile(r"""from\s+['"]@expo-google-fonts/[^/'"]+/([^'"]+)['"]""")
            weights_imported: set[str] = set()
            for ts_file in src_dir.rglob("*.ts*"):
                try:
                    content = ts_file.read_text(encoding="utf-8")
                except OSError:
                    continue
                rel = ts_file.relative_to(self.root).as_posix()
                for m in barrel_pattern.finditer(content):
                    self.fail(
                        f"Barrel font import '{m.group(1)}' in {rel} — import individual weights "
                        f"(e.g. '{m.group(1)}/400Regular') to keep APK small"
                    )
                for m in weight_pattern.finditer(content):
                    weights_imported.add(m.group(1))
            if weights_imported:
                if len(weights_imported) <= 3:
                    self.ok(f"Lean Google Font weights loaded individually ({len(weights_imported)}): {sorted(weights_imported)}")
                else:
                    self.warn(
                        f"{len(weights_imported)} Google Font weights loaded ({sorted(weights_imported)}); "
                        "limit to <= 3 weights (Regular, Medium, Bold) to keep APK small"
                    )

    def _check_rtl_guardrails(self) -> None:
        i18n_ctx = self.read_text("src/i18n/I18nContext.tsx")
        if not i18n_ctx:
            self.fail("--rtl enabled, but src/i18n/I18nContext.tsx was not found")
        else:
            if "I18nManager" in i18n_ctx and "allowRTL" in i18n_ctx:
                self.ok("I18nContext configures native I18nManager RTL")
            else:
                self.warn("src/i18n/I18nContext.tsx should configure I18nManager.allowRTL/forceRTL")

            if "alignSelf: 'flex-start'" in i18n_ctx or 'alignSelf: "flex-start"' in i18n_ctx:
                self.ok("I18nContext defines rtlText with alignSelf: 'flex-start' (Android Expo Go fix)")
            else:
                self.fail(
                    "src/i18n/I18nContext.tsx is missing rtlText (alignSelf: 'flex-start', textAlign: 'auto', writingDirection: 'rtl')"
                )

        root_layout = self.read_text("src/app/_layout.tsx") or ""
        if "direction: 'rtl'" in root_layout or "direction:" in root_layout:
            self.ok("src/app/_layout.tsx sets explicit Yoga direction")
        else:
            self.fail("src/app/_layout.tsx must set direction: 'rtl' (or dynamic dir) on root view & Stack contentStyle")

        # Check tabs layout if present
        tabs_layout = self.read_text("src/app/(tabs)/_layout.tsx")
        if tabs_layout:
            if "tabBarStyle" in tabs_layout and "direction" in tabs_layout:
                self.ok("src/app/(tabs)/_layout.tsx sets direction on tab bar / scene")
            else:
                self.fail("src/app/(tabs)/_layout.tsx must set direction: 'rtl' on both sceneStyle and tabBarStyle")

        # Check every screen and every component containing <Modal
        src_dir = self.root / "src"
        if src_dir.is_dir():
            for tsx in src_dir.rglob("*.tsx"):
                try:
                    content = tsx.read_text(encoding="utf-8")
                except OSError:
                    continue
                rel = tsx.relative_to(self.root).as_posix()
                if "<Modal" in content and "direction:" not in content:
                    self.fail(
                        f"Modal in {rel} is missing explicit direction: 'rtl' (Modals render in a native portal and do not inherit direction)"
                    )
                if rel.startswith("src/app/") and not rel.endswith("_layout.tsx"):
                    if "SafeAreaView" in content and "direction:" not in content:
                        self.warn(f"Screen {rel} should declare explicit direction: 'rtl' (or dir) on its SafeAreaView")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit an Expo offline SQLite mobile project for structure, APK size optimizations, and optional RTL guardrails."
    )
    parser.add_argument("project", help="Path to the Expo project root directory.")
    parser.add_argument(
        "--rtl",
        action="store_true",
        help="Also verify Arabic RTL guardrails (I18nContext, rtlText, Modals, screens, tabs).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero on warnings as well as errors.",
    )
    args = parser.parse_args()

    root = Path(args.project).resolve()
    if not root.is_dir():
        print(f"Error: Project directory not found: {root}", file=sys.stderr)
        return 2

    auditor = Auditor(root, check_rtl=args.rtl)
    auditor.run()

    print(f"=== Expo Offline SQLite Audit: {root.name} ===")
    for msg in auditor.passes:
        print(f"  [PASS] {msg}")
    for msg in auditor.warnings:
        print(f"  [WARN] {msg}")
    for msg in auditor.errors:
        print(f"  [FAIL] {msg}")

    print(
        f"\nSummary: {len(auditor.passes)} passed, {len(auditor.warnings)} warning(s), {len(auditor.errors)} error(s)."
    )
    if auditor.errors:
        return 1
    if args.strict and auditor.warnings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
