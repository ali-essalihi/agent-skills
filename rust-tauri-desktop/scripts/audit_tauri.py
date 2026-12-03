#!/usr/bin/env python3
"""Zero-Rust static auditor for Rust + Tauri v2 projects built via GitHub Actions.

Validates project structure, Cargo.toml / tauri.conf.json / main.rs / release.yml
cross-consistency, valid binary icon headers, bundle.resources paths, Tauri v2
capabilities, Rust static CI pitfalls (including crate-root `pub fn` with
`#[tauri::command]`), `rust-best-practices` production safety rules, and the
GitHub Actions Windows release + SHA256SUMS.txt workflow.

Requires only Python 3.9+ standard library (zero Rust/Cargo commands executed).

Usage:
  python audit_tauri.py path/to/project
  python audit_tauri.py path/to/project --strict
"""

from __future__ import annotations

import argparse
import glob
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ImportError:
    tomllib = None  # type: ignore[assignment]


SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")


def parse_toml_minimal(text: str) -> dict[str, Any]:
    """Minimal fallback parser for Cargo.toml if Python < 3.11 (no tomllib)."""
    data: dict[str, Any] = {}
    section: dict[str, Any] = data
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        sec_m = re.match(r"^\[([A-Za-z0-9_.-]+)\]$", line)
        if sec_m:
            name = sec_m.group(1)
            section = data.setdefault(name, {})
            continue
        kv_m = re.match(r'^([A-Za-z0-9_-]+)\s*=\s*(.+)$', line)
        if not kv_m:
            continue
        key, val = kv_m.group(1), kv_m.group(2).strip()
        if val.startswith('"') and val.endswith('"'):
            section[key] = val[1:-1]
        elif val.startswith("[") and val.endswith("]"):
            items = re.findall(r'"([^"]*)"', val)
            section[key] = items
        elif val.startswith("{") and val.endswith("}"):
            inline: dict[str, Any] = {}
            ver_m = re.search(r'version\s*=\s*"([^"]*)"', val)
            if ver_m:
                inline["version"] = ver_m.group(1)
            feat_m = re.search(r"features\s*=\s*\[([^\]]*)\]", val)
            if feat_m:
                inline["features"] = re.findall(r'"([^"]*)"', feat_m.group(1))
            section[key] = inline
        else:
            section[key] = val
    return data


def load_toml(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    if tomllib is not None:
        return tomllib.loads(raw.decode("utf-8"))
    return parse_toml_minimal(raw.decode("utf-8"))


def strip_rust_comments_and_strings(src: str) -> str:
    """Replace Rust comments and string/char literals with spaces for safe regex/brace scanning."""
    out: list[str] = []
    i = 0
    n = len(src)
    block_depth = 0
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if block_depth > 0:
            if ch == "/" and nxt == "*":
                block_depth += 1
                out.append("  ")
                i += 2
            elif ch == "*" and nxt == "/":
                block_depth -= 1
                out.append("  ")
                i += 2
            else:
                out.append("\n" if ch == "\n" else " ")
                i += 1
            continue
        # Line comment
        if ch == "/" and nxt == "/":
            while i < n and src[i] != "\n":
                out.append(" ")
                i += 1
            continue
        # Block comment
        if ch == "/" and nxt == "*":
            block_depth = 1
            out.append("  ")
            i += 2
            continue
        # Raw string r#"..."# or br#"..."#
        if (ch == "r" or (ch == "b" and nxt == "r")) and i + 1 < n:
            start = i + (2 if ch == "b" else 1)
            j = start
            while j < n and src[j] == "#":
                j += 1
            if j < n and src[j] == '"':
                hashes = j - start
                out.extend(" " * (j - i + 1))
                i = j + 1
                end_seq = '"' + ("#" * hashes)
                while i < n:
                    if src.startswith(end_seq, i):
                        out.extend(" " * len(end_seq))
                        i += len(end_seq)
                        break
                    out.append("\n" if src[i] == "\n" else " ")
                    i += 1
                continue
        # Byte/normal string
        if ch == '"' or (ch == "b" and nxt == '"'):
            if ch == "b":
                out.append(" ")
                i += 1
            out.append(" ")
            i += 1
            while i < n:
                if src[i] == "\\" and i + 1 < n:
                    out.append("  ")
                    i += 2
                elif src[i] == '"':
                    out.append(" ")
                    i += 1
                    break
                else:
                    out.append("\n" if src[i] == "\n" else " ")
                    i += 1
            continue
        # Char literal (avoid lifetimes like &'a or 'static)
        if ch == "'" and i + 2 < n:
            if src[i + 1] == "\\" and i + 3 < n:
                k = i + 2
                while k < n and src[k] != "'" and src[k] != "\n":
                    k += 1
                if k < n and src[k] == "'":
                    out.extend(" " * (k - i + 1))
                    i = k + 1
                    continue
            elif src[i + 2] == "'" and src[i + 1] != "\n":
                out.extend("   ")
                i += 3
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def split_prod_and_test(src: str) -> str:
    """Return the portion of a Rust file before `#[cfg(test)]` (best-effort)."""
    m = re.search(r"#\[\s*cfg\s*\(\s*test\s*\)\s*\]", src)
    return src[: m.start()] if m else src


class TauriAuditor:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.tauri_dir = self.root / "src-tauri"
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.passes: list[str] = []

        self.cargo_data: dict[str, Any] = {}
        self.conf_data: dict[str, Any] = {}
        self.pkg_name: str | None = None
        self.lib_name: str | None = None
        self.cargo_version: str | None = None
        self.product_name: str | None = None

    def ok(self, msg: str) -> None:
        self.passes.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def fail(self, msg: str) -> None:
        self.errors.append(msg)

    def read_text(self, rel: str) -> str | None:
        p = self.root / rel
        if not p.is_file():
            return None
        try:
            return p.read_text(encoding="utf-8")
        except OSError:
            return None

    def run(self) -> None:
        self._check_structure()
        self._check_cargo_toml()
        self._check_tauri_conf_and_assets()
        self._check_capabilities()
        self._check_rust_sources()
        self._check_github_workflow()
        self._check_gitignore()

    def _check_structure(self) -> None:
        required = [
            "src-tauri/Cargo.toml",
            "src-tauri/build.rs",
            "src-tauri/tauri.conf.json",
            "src-tauri/capabilities/default.json",
            "src-tauri/src/main.rs",
            "src-tauri/src/lib.rs",
            ".github/workflows/release.yml",
            ".gitignore",
        ]
        missing = [r for r in required if not (self.root / r).is_file()]
        if missing:
            for m in missing:
                self.fail(f"Missing required file: {m}")
        else:
            self.ok("Core Rust + Tauri v2 + GitHub Actions file layout matches blueprint")

        build_rs = self.read_text("src-tauri/build.rs")
        if build_rs and "tauri_build::build()" in build_rs:
            self.ok("src-tauri/build.rs invokes tauri_build::build()")
        elif build_rs is not None:
            self.fail("src-tauri/build.rs does not call tauri_build::build()")

    def _check_cargo_toml(self) -> None:
        cargo_path = self.tauri_dir / "Cargo.toml"
        if not cargo_path.is_file():
            return
        try:
            self.cargo_data = load_toml(cargo_path)
        except Exception as exc:
            self.fail(f"Failed to parse src-tauri/Cargo.toml: {exc}")
            return

        pkg = self.cargo_data.get("package", {})
        self.pkg_name = pkg.get("name")
        self.cargo_version = pkg.get("version")
        edition = str(pkg.get("edition", ""))

        if not self.pkg_name:
            self.fail("src-tauri/Cargo.toml is missing [package] name")
        else:
            self.ok(f"Cargo package name: '{self.pkg_name}'")

        if not self.cargo_version:
            self.fail("src-tauri/Cargo.toml is missing [package] version")
        elif not SEMVER_RE.match(str(self.cargo_version)):
            self.fail(
                f"Cargo.toml version '{self.cargo_version}' is not strict X.Y.Z semver (WiX MSI requires numeric MAJOR.MINOR.PATCH)"
            )
        else:
            self.ok(f"Cargo.toml version '{self.cargo_version}' is valid MSI semver")

        if edition == "2021":
            self.ok("Rust edition = '2021' (proven CI compatibility)")
        elif edition == "2024":
            self.warn(
                "Rust edition = '2024' makes std::env::set_var unsafe and changes lints; edition = '2021' is safer without local rustc"
            )
        else:
            self.warn(f"Unexpected Rust edition '{edition}' in Cargo.toml (expected '2021')")

        lib = self.cargo_data.get("lib", {})
        self.lib_name = lib.get("name")
        if not self.lib_name:
            self.fail("src-tauri/Cargo.toml is missing [lib] name (required for main.rs -> <lib>::run())")
        else:
            crate_types = lib.get("crate-type", [])
            if all(ct in crate_types for ct in ("staticlib", "cdylib", "rlib")):
                self.ok(f"[lib] name = '{self.lib_name}' with staticlib/cdylib/rlib crate-types")
            else:
                self.warn(
                    f"[lib] crate-type is {crate_types}; expected ['staticlib', 'cdylib', 'rlib']"
                )

        deps = self.cargo_data.get("dependencies", {})
        bdeps = self.cargo_data.get("build-dependencies", {})

        def dep_ver(section: dict[str, Any], name: str) -> str | None:
            v = section.get(name)
            if isinstance(v, str):
                return v
            if isinstance(v, dict):
                return str(v.get("version", ""))
            return None

        tauri_v = dep_ver(deps, "tauri")
        tbuild_v = dep_ver(bdeps, "tauri-build")
        if tauri_v and tauri_v.lstrip("^~").startswith("2"):
            self.ok(f"tauri dependency targets v2 ('{tauri_v}')")
        else:
            self.fail(f"tauri dependency must target v2 (found '{tauri_v}')")

        if tbuild_v and tbuild_v.lstrip("^~").startswith("2"):
            self.ok(f"tauri-build build-dependency targets v2 ('{tbuild_v}')")
        else:
            self.fail(f"tauri-build build-dependency must target v2 (found '{tbuild_v}')")

        # Check serde derive feature if any .rs file derives Serialize/Deserialize
        rs_files = list((self.tauri_dir / "src").rglob("*.rs")) if (self.tauri_dir / "src").is_dir() else []
        uses_serde_derive = False
        for rf in rs_files:
            txt = rf.read_text(encoding="utf-8", errors="ignore")
            if re.search(r"#\[derive\([^\]]*\b(Serialize|Deserialize)\b", txt):
                uses_serde_derive = True
                break
        if uses_serde_derive:
            serde_dep = deps.get("serde")
            feats = serde_dep.get("features", []) if isinstance(serde_dep, dict) else []
            if "derive" in feats:
                self.ok("serde dependency enables the 'derive' feature")
            else:
                self.fail(
                    "Rust code uses #[derive(Serialize/Deserialize)] but Cargo.toml serde is missing features = ['derive']"
                )

    def _check_tauri_conf_and_assets(self) -> None:
        conf_path = self.tauri_dir / "tauri.conf.json"
        if not conf_path.is_file():
            return
        try:
            self.conf_data = json.loads(conf_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            self.fail(f"Invalid JSON in src-tauri/tauri.conf.json: {exc}")
            return

        schema = str(self.conf_data.get("$schema", ""))
        if "config/2" in schema:
            self.ok("tauri.conf.json uses Tauri v2 schema")
        else:
            self.warn("tauri.conf.json $schema should be 'https://schema.tauri.app/config/2'")

        self.product_name = self.conf_data.get("productName")
        conf_ver = self.conf_data.get("version")
        if not self.product_name:
            self.fail("tauri.conf.json is missing 'productName'")
        if not conf_ver:
            self.fail("tauri.conf.json is missing 'version'")
        elif self.cargo_version and str(conf_ver) != str(self.cargo_version):
            self.fail(
                f"Version mismatch: Cargo.toml has '{self.cargo_version}' but tauri.conf.json has '{conf_ver}'"
            )
        elif self.cargo_version:
            self.ok(f"Cargo.toml and tauri.conf.json versions match ('{conf_ver}')")

        if not self.conf_data.get("identifier"):
            self.fail("tauri.conf.json is missing 'identifier' (e.g. 'com.author.app')")

        # frontendDist
        build_cfg = self.conf_data.get("build", {})
        frontend_dist = build_cfg.get("frontendDist")
        if not frontend_dist:
            self.fail("tauri.conf.json is missing build.frontendDist")
        else:
            dist_path = (self.tauri_dir / frontend_dist).resolve()
            if not dist_path.is_dir():
                self.fail(f"build.frontendDist directory does not exist: {frontend_dist} -> {dist_path}")
            elif not (dist_path / "index.html").is_file():
                self.fail(f"build.frontendDist is missing index.html: {dist_path / 'index.html'}")
            else:
                self.ok(f"build.frontendDist ('{frontend_dist}') exists with index.html")

        # withGlobalTauri check for non-bundled static frontends
        app_cfg = self.conf_data.get("app", {})
        has_pkg_json = (self.root / "package.json").is_file()
        if not has_pkg_json:
            if app_cfg.get("withGlobalTauri") is True:
                self.ok("app.withGlobalTauri is enabled for zero-bundler frontend IPC")
            else:
                self.warn(
                    "No root package.json detected, but app.withGlobalTauri is not true (window.__TAURI__.core.invoke won't be exposed)"
                )

        # Bundle targets & icons & resources
        bundle = self.conf_data.get("bundle", {})
        if bundle.get("active") is not True:
            self.fail("bundle.active must be true in tauri.conf.json to produce installers")

        targets = bundle.get("targets", [])
        if targets == "all" or (isinstance(targets, list) and "msi" in targets and "nsis" in targets):
            self.ok(f"bundle.targets configured for Windows installers ({targets})")
        else:
            self.warn(f"bundle.targets is {targets}; expected ['msi', 'nsis'] for standard release workflow")

        icons = bundle.get("icon", [])
        if not icons:
            self.fail("bundle.icon is empty in tauri.conf.json")
        else:
            has_valid_ico = False
            for ic in icons:
                ic_path = (self.tauri_dir / ic).resolve()
                if not ic_path.is_file():
                    self.fail(f"Declared icon file missing: src-tauri/{ic}")
                    continue
                raw = ic_path.read_bytes()
                if ic.lower().endswith(".ico"):
                    if len(raw) >= 6:
                        reserved, img_type, count = struct.unpack("<HHH", raw[:6])
                        if reserved == 0 and img_type == 1 and count >= 1:
                            has_valid_ico = True
                            self.ok(f"Valid binary Windows ICO icon: src-tauri/{ic} ({count} image(s))")
                        else:
                            self.fail(
                                f"Malformed ICO header in src-tauri/{ic} (reserved={reserved}, type={img_type}, count={count})"
                            )
                    else:
                        self.fail(f"Icon file too small/corrupt: src-tauri/{ic}")
                elif ic.lower().endswith(".png"):
                    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
                        self.ok(f"Valid PNG icon: src-tauri/{ic}")
                    else:
                        self.fail(f"Invalid PNG magic bytes in src-tauri/{ic}")
            if not has_valid_ico:
                self.fail(
                    "No valid .ico file declared in bundle.icon (Windows MSI/NSIS builds require a valid icons/icon.ico)"
                )

        resources = bundle.get("resources")
        if resources is not None:
            patterns = list(resources.keys()) if isinstance(resources, dict) else list(resources)
            for pat in patterns:
                full_pat = str((self.tauri_dir / pat).resolve())
                matches = glob.glob(full_pat, recursive=True)
                if not matches:
                    self.fail(
                        f"bundle.resources pattern '{pat}' matches ZERO files (cargo tauri build will fail in CI)"
                    )
                else:
                    self.ok(f"bundle.resources pattern '{pat}' matches {len(matches)} file(s)")

    def _check_capabilities(self) -> None:
        cap_dir = self.tauri_dir / "capabilities"
        if not cap_dir.is_dir():
            self.fail("Missing src-tauri/capabilities/ directory")
            return

        covered_windows: set[str] = set()
        cap_files = list(cap_dir.glob("*.json"))
        if not cap_files:
            self.fail("No capability JSON files found in src-tauri/capabilities/")
            return

        for cf in cap_files:
            try:
                cdata = json.loads(cf.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                self.fail(f"Invalid JSON in capability file {cf.name}: {exc}")
                continue
            wins = cdata.get("windows", [])
            if isinstance(wins, list):
                covered_windows.update(str(w) for w in wins)
            perms = cdata.get("permissions", [])
            if not perms:
                self.warn(f"Capability file {cf.name} has empty permissions list")

        app_windows = self.conf_data.get("app", {}).get("windows", [])
        labels = [w.get("label", "main") for w in app_windows if isinstance(w, dict)]
        missing_labels = [lbl for lbl in labels if lbl not in covered_windows and "*" not in covered_windows]
        if missing_labels:
            self.fail(
                f"Window label(s) {missing_labels} in tauri.conf.json are not covered by any src-tauri/capabilities/*.json"
            )
        elif labels:
            self.ok(f"Capabilities cover all declared window label(s): {labels}")

    def _check_rust_sources(self) -> None:
        src_dir = self.tauri_dir / "src"
        if not src_dir.is_dir():
            return

        main_rs = self.read_text("src-tauri/src/main.rs")
        if main_rs:
            if 'windows_subsystem = "windows"' in main_rs:
                self.ok("main.rs configures #![cfg_attr(not(debug_assertions), windows_subsystem = \"windows\")]")
            else:
                self.fail("main.rs is missing #![cfg_attr(not(debug_assertions), windows_subsystem = \"windows\")]")

            if self.lib_name:
                if f"{self.lib_name}::run()" in main_rs:
                    self.ok(f"main.rs calls {self.lib_name}::run() matching Cargo.toml [lib]")
                else:
                    self.fail(
                        f"main.rs does not call '{self.lib_name}::run()' (mismatch with Cargo.toml [lib] name)"
                    )

        lib_rs = self.read_text("src-tauri/src/lib.rs")
        if not lib_rs:
            return

        # 1. CRITICAL: Check for crate-root `#[tauri::command] pub fn` in lib.rs
        lib_clean = strip_rust_comments_and_strings(lib_rs)
        pub_cmd_matches = re.findall(
            r"#\[\s*tauri::command(?:\([^\)]*\))?\s*\]\s*(?:#\[[^\]]*\]\s*)*pub(?:\([^\)]*\))?\s+(?:async\s+)?fn\s+([A-Za-z0-9_]+)",
            lib_clean,
        )
        if pub_cmd_matches:
            self.fail(
                f"CRITICAL Tauri v2 CI bug: crate-root #[tauri::command] function(s) {pub_cmd_matches} in lib.rs are marked `pub fn`! "
                "Keep them private `fn` in lib.rs or move them to a submodule (e.g. `pub mod commands;`)."
            )
        else:
            self.ok("No crate-root `pub fn` #[tauri::command] macro visibility collisions in lib.rs")

        # 2. Collect all #[tauri::command] functions across src/
        defined_cmds: dict[str, str] = {}  # fn_name -> relative file
        for rf in src_dir.rglob("*.rs"):
            raw = rf.read_text(encoding="utf-8", errors="ignore")
            cleaned = strip_rust_comments_and_strings(raw)
            rel = str(rf.relative_to(self.root)).replace("\\", "/")

            # Brace balance sanity check
            if cleaned.count("{") != cleaned.count("}"):
                self.fail(
                    f"Unbalanced curly braces in {rel} ('{{'={cleaned.count('{')}, '}}'={cleaned.count('}')})"
                )
            if cleaned.count("(") != cleaned.count(")"):
                self.fail(
                    f"Unbalanced parentheses in {rel} ('('={cleaned.count('(')}, ')'={cleaned.count(')')})"
                )

            for m in re.finditer(
                r"#\[\s*tauri::command(?:\([^\)]*\))?\s*\]\s*(?:#\[[^\]]*\]\s*)*(?:pub(?:\([^\)]*\))?\s+)?(?:async\s+)?fn\s+([A-Za-z0-9_]+)",
                cleaned,
            ):
                defined_cmds[m.group(1)] = rel

            # rust-best-practices production checks (exclude #[cfg(test)] tail)
            prod = split_prod_and_test(cleaned)
            unwraps = list(re.finditer(r"\.unwrap\s*\(\s*\)", prod))
            if unwraps:
                self.warn(
                    f"{rel}: {len(unwraps)} `.unwrap()` call(s) in production code (rust-best-practices: use `?`, `if let`, or `.unwrap_or_*`)"
                )

            # Ignore the standard top-level tauri run() expect
            prod_no_run_expect = re.sub(
                r"\.run\s*\(\s*tauri::generate_context!\s*\(\s*\)\s*\)\s*\.expect\s*\(",
                ".run(tauri::generate_context!())._ok_expect(",
                prod,
            )
            expects = list(re.finditer(r"\.expect\s*\(", prod_no_run_expect))
            if expects:
                self.warn(
                    f"{rel}: {len(expects)} `.expect(...)` call(s) in production code outside tauri::run()"
                )

            for macro in ("todo!", "unimplemented!"):
                if re.search(rf"\b{re.escape(macro)}\s*\(", prod):
                    self.fail(f"{rel} contains `{macro}()` in production code")

        # 3. Compare defined commands against tauri::generate_handler![...]
        handler_m = re.search(r"tauri::generate_handler!\s*\[([^\]]*)\]", lib_clean, re.S)
        if not handler_m:
            self.warn("No tauri::generate_handler![...] found in src-tauri/src/lib.rs")
        else:
            raw_entries = [e.strip() for e in handler_m.group(1).split(",") if e.strip()]
            registered_names = [e.split("::")[-1].strip() for e in raw_entries]

            missing_def = [name for name in registered_names if name not in defined_cmds]
            unregistered = [name for name in defined_cmds if name not in registered_names]

            if missing_def:
                self.fail(
                    f"tauri::generate_handler! references {missing_def}, which have no #[tauri::command] definition"
                )
            else:
                self.ok(f"All {len(registered_names)} handler(s) in generate_handler! match #[tauri::command] definitions")

            if unregistered:
                self.warn(
                    f"#[tauri::command] function(s) {unregistered} are defined but not listed in generate_handler![]"
                )

        # 4. tauri::Manager trait import check in lib.rs
        uses_manager_method = bool(
            re.search(r"\.(path|manage|state|get_webview_window)\s*(?:::<[^>]+>)?\s*\(", lib_clean)
        )
        if uses_manager_method:
            imports_manager = bool(
                re.search(r"use\s+tauri::(?:Manager\b|\{[^}]*\bManager\b[^}]*\})", lib_clean)
            )
            if imports_manager:
                self.ok("lib.rs imports tauri::Manager for Manager extension methods")
            else:
                self.fail(
                    "lib.rs calls .path()/.manage()/.state()/.get_webview_window() without `use tauri::Manager;`"
                )

    def _check_github_workflow(self) -> None:
        wf = self.read_text(".github/workflows/release.yml")
        if not wf:
            return

        if re.search(r"contents:\s*write", wf):
            self.ok("release.yml grants `permissions: contents: write` for GitHub Releases")
        else:
            self.fail("release.yml is missing `permissions: contents: write` (GitHub Release upload will fail with 403)")

        if "workflow_dispatch" in wf and re.search(r"tags:\s*\n\s*-\s*['\"]?v\*['\"]?", wf):
            self.ok("release.yml triggers on both v* tags and manual workflow_dispatch")
        else:
            self.warn("release.yml should trigger on both `push: tags: ['v*']` and `workflow_dispatch`")

        checks = [
            ("windows-latest", "runs-on: windows-latest"),
            ("actions/checkout@v4", "actions/checkout@v4"),
            ("dtolnay/rust-toolchain@stable", "dtolnay/rust-toolchain@stable"),
            ("Swatinem/rust-cache@v2", "Swatinem/rust-cache@v2"),
            ("tauri-cli", "Tauri CLI v2 install step"),
            ("cargo tauri build", "cargo tauri build step"),
            ("Get-FileHash", "SHA-256 hash generation (Get-FileHash)"),
            ("SHA256SUMS.txt", "SHA256SUMS.txt artifact"),
            ("Compress-Archive", "Portable ZIP archive step"),
            ("actions/upload-artifact@v4", "actions/upload-artifact@v4 step"),
            ("softprops/action-gh-release@v2", "softprops/action-gh-release@v2 step"),
        ]
        for needle, label in checks:
            if needle not in wf:
                self.fail(f"release.yml is missing expected step/token: {label} ('{needle}')")

        # Verify binary name in release.yml matches Cargo.toml [package] name
        if self.pkg_name:
            expected_exe = f"src-tauri\\target\\release\\{self.pkg_name}.exe"
            expected_exe_fwd = f"src-tauri/target/release/{self.pkg_name}.exe"
            if expected_exe in wf or expected_exe_fwd in wf:
                self.ok(f"release.yml references exact Cargo release binary '{self.pkg_name}.exe'")
            else:
                self.fail(
                    f"release.yml does not reference '{expected_exe}' matching Cargo.toml [package] name='{self.pkg_name}'"
                )

        # Ensure cargo tauri build / cargo test don't pass --locked when no Cargo.lock exists
        has_lock = (self.tauri_dir / "Cargo.lock").is_file()
        if not has_lock:
            if re.search(r"cargo\s+tauri\s+build[^\n]*--locked", wf):
                self.fail(
                    "release.yml passes --locked to `cargo tauri build` but src-tauri/Cargo.lock does not exist"
                )
            if re.search(r"cargo\s+test[^\n]*--locked", wf):
                self.fail(
                    "release.yml passes --locked to `cargo test` but src-tauri/Cargo.lock does not exist"
                )

        # Check payload copy parity (ignore commented-out PowerShell lines)
        active_wf_lines = "\n".join(
            line for line in wf.splitlines() if not line.lstrip().startswith("#")
        )
        copies_payload = bool(re.search(r'Copy-Item\s+["\']?payload["\']?', active_wf_lines))
        has_payload_dir = (self.root / "payload").is_dir() and any((self.root / "payload").iterdir())
        if copies_payload and not has_payload_dir:
            self.fail(
                "release.yml copies 'payload' into Portable ZIP, but no non-empty payload/ directory exists in repo"
            )
        elif has_payload_dir and not copies_payload:
            self.warn(
                "Repository has a non-empty payload/ directory, but release.yml does not copy it into the Portable ZIP"
            )

    def _check_gitignore(self) -> None:
        gi = self.read_text(".gitignore")
        if not gi:
            return
        if "src-tauri/target" in gi or "/target/" in gi:
            self.ok(".gitignore excludes Rust/Tauri build target directories")
        else:
            self.warn(".gitignore should exclude /src-tauri/target/, /src-tauri/gen/, and /src-tauri/WixTools/")

    def report(self, strict: bool) -> int:
        print(f"=== Rust + Tauri v2 CI Audit: {self.root} ===\n")
        for p in self.passes:
            print(f"  [PASS] {p}")
        for w in self.warnings:
            print(f"  [WARN] {w}")
        for e in self.errors:
            print(f"  [FAIL] {e}")

        print(
            f"\nSummary: {len(self.passes)} passed, {len(self.warnings)} warning(s), {len(self.errors)} failure(s)"
        )
        if self.errors:
            return 1
        if strict and self.warnings:
            return 1
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Zero-Rust static auditor for Rust + Tauri v2 GitHub Actions projects."
    )
    parser.add_argument("project_root", help="Path to the Tauri project root directory")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero on warnings as well as failures",
    )
    args = parser.parse_args()

    root = Path(args.project_root)
    if not root.is_dir():
        print(f"Error: project directory not found: {root}", file=sys.stderr)
        return 2

    auditor = TauriAuditor(root)
    auditor.run()
    return auditor.report(strict=args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
