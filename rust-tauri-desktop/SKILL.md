---
name: rust-tauri-desktop
description: >
  Architecture, Rust backend patterns, Tauri v2 configuration, CI-first error prevention, and GitHub Actions Windows release pipeline (MSI, NSIS Setup, Portable ZIP, Standalone EXE, and SHA256SUMS.txt) for building desktop apps with Rust + Tauri v2 without running Rust or Cargo locally. Composes with the `rust-best-practices` skill by default for all Rust code while keeping all builds in GitHub Actions. Use this skill whenever the user wants to create, scaffold, port, refactor, debug, or package a Rust + Tauri desktop application, Windows installer/portable app, Tauri v2 backend commands, or GitHub Actions Tauri release workflow — even if they just say "build a desktop app", "make a Tauri app", "package my app for Windows", "add a Rust command", or "set up GitHub Actions releases with SHA256". Strictly covers Rust, Tauri v2, IPC contract, and CI/CD (never web UI styling or layout).
---

# Rust + Tauri v2 Desktop Apps (GitHub Actions Build-First)

Build clean, lean, reliable **Rust + Tauri v2** Windows desktop applications using a battle-tested project layout and a **100% cloud-compiled GitHub Actions release pipeline** (`.msi`, `-setup.exe`, Portable `.zip`, Standalone `.exe`, and `SHA256SUMS.txt`) — **with zero local Rust toolchain execution**.

---

## 1. Non-Negotiable Core Rules

### 1.1 Always Load `rust-best-practices` by Default
Before writing or editing any `.rs` file, **read and apply the `rust-best-practices` skill** (borrowing `&T`/`&str`/`&[T]`/`&Path` over `.clone()`, `Result<T, E>` without `.unwrap()`/`.expect()` in production, `///` & `//!` doc comments, idiomatic iterators, clean error propagation with `?`, descriptive unit tests).

**Critical Override:** Even though `rust-best-practices` mentions running `cargo clippy`, `cargo fmt`, and `cargo test` locally, **never run Rust toolchain commands locally** when using this skill. Apply all of its *coding and design* guidelines strictly in code, and let GitHub Actions compile, test, and bundle in the cloud.

### 1.2 Zero Local Rust Commands
Do **not** execute `cargo`, `rustc`, `rustup`, `rustfmt`, `clippy`, or `tauri` CLI commands locally.
- **Why:** The user builds exclusively via GitHub Actions so their local machine does not need Rust, MSVC C++ Build Tools, WiX, or NSIS installed.
- **How we stay error-free without a local compiler:**
  1. Reuse the exact proven `Cargo.toml`, `build.rs`, `tauri.conf.json`, `capabilities/default.json`, and module architecture from [references/tauri-architecture.md](references/tauri-architecture.md).
  2. Follow every static check in [references/ci-error-prevention.md](references/ci-error-prevention.md) before committing.
  3. Run the bundled zero-Rust Python auditor (`scripts/audit_tauri.py`) before declaring done.

### 1.3 Strictly Backend, Tauri & CI Scope (No Web UI Rules)
This skill covers **only** Rust code, Tauri v2 configuration, IPC command wiring, native OS integration, local persistence, packaging, and GitHub Actions CI/CD.
- Do **not** prescribe HTML structure, CSS styling, colors, fonts, or UI design here (defer UI choices to the user or a dedicated frontend skill).
- Touch `web/` only for the minimal `window.__TAURI__.core.invoke` IPC bridge contract or confirming `web/index.html` exists for `frontendDist`.

---

## 2. Standard Project Structure

Use this exact layout across every Rust + Tauri v2 desktop app so `tauri.conf.json`, `Swatinem/rust-cache@v2`, and `release.yml` work together with zero path drift:

```text
<app-root>/
├── .github/
│   └── workflows/
│       └── release.yml             # Windows x64 CI/CD: MSI + NSIS + Portable ZIP + Standalone EXE + SHA256SUMS.txt
├── .gitignore                      # Ignores /src-tauri/target/, /src-tauri/gen/, /src-tauri/WixTools/, /target/, logs
├── README.md                       # App summary & GitHub Releases download guide
├── INSTRUCTIONS.md                 # Zero-local-Rust push/tag/release guide for the user
├── web/                            # Static frontend served by Tauri ("frontendDist": "../web")
│   └── index.html                  # Must exist for tauri::generate_context!() to compile
├── payload/                        # Optional: static runtime assets bundled into installers & portable ZIP
└── src-tauri/
    ├── Cargo.toml                  # edition = "2021", rust-version = "1.77.2", [lib] + minimal deps
    ├── build.rs                    # fn main() { tauri_build::build() }
    ├── tauri.conf.json             # Tauri v2 schema, frontendDist "../web", withGlobalTauri: true, msi + nsis
    ├── capabilities/
    │   └── default.json            # Tauri v2 ACL capability matching window label "main"
    ├── icons/
    │   └── icon.ico                # Valid Windows .ico (mandatory for tauri-build, WiX, and NSIS)
    └── src/
        ├── main.rs                 # Thin entry point with windows_subsystem = "windows"
        ├── lib.rs                  # Module tree, #[tauri::command] handlers, run() builder, #[cfg(test)] mod tests
        ├── config.rs               # App-wide compile-time constants
        ├── paths.rs                # RESOURCE_DIR RwLock, OS/Known Folder lookup, portable/installed path resolution, sandbox override
        ├── state.rs                # Atomic versioned JSON persistence in %APPDATA%\<ProductName>\state.json
        ├── safety.rs               # Optional (whenever touching user filesystem): root allowlist, symlink/junction checks, retry_io
        └── <domain>/               # Pure-Rust domain modules (testable in sandbox without GUI)
```

---

## 3. Step-by-Step Build Workflow

1. **Confirm Project Identity First** (ask only what is missing):
   - **Product Name** (PascalCase, e.g., `MyDesktopApp` — used for window title, `productName`, `%APPDATA%\<ProductName>`, portable EXE & ZIP names).
   - **Cargo Package Name** (kebab-case, e.g., `my-desktop-app` — determines compiled binary `src-tauri/target/release/my-desktop-app.exe`) and **Library Name** (snake_case + `_lib`, e.g., `my_desktop_app_lib`).
   - **Bundle Identifier** (reverse-DNS, e.g., `com.author.mydesktopapp`).
   - **Optional runtime assets** (`payload/` or similar) and **app icon** (`.ico` or source `.png` to convert via `scripts/make_icon.py`).
   - **Domain backend responsibilities** (commands to expose, persistence schema, OS interactions).

2. **Load `rust-best-practices` & Read the Architecture Reference**:
   - Read the `rust-best-practices` skill first.
   - Read [references/tauri-architecture.md](references/tauri-architecture.md) for the exact proven `Cargo.toml`, `build.rs`, `tauri.conf.json`, `capabilities/default.json`, `main.rs`, `lib.rs`, `paths.rs`, `state.rs`, `safety.rs`, and JS IPC bridge contract.

3. **Prepare Valid Windows Icon (`src-tauri/icons/icon.ico`)**:
   - Tauri v2 fails at compile time if `icons/icon.ico` is missing or malformed.
   - If the user provides a `.png`, generate a valid `.ico` without Cargo/Rust using:
     ```bash
     python <skill-dir>/scripts/make_icon.py <source.png> <project-root>/src-tauri/icons/icon.ico
     ```
   - If the user provides an `.ico`, validate it with `--check`.

4. **Implement the Rust Backend (`src-tauri/src/`)**:
   - Keep `main.rs` minimal (6 lines, `#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]`).
   - Place `#[tauri::command]` functions as **private `fn`** in `lib.rs` (never `pub fn` in `lib.rs` — avoids the Tauri v2 `__cmd__*` macro visibility collision!), or inside a dedicated `pub mod commands;` submodule referenced as `commands::my_cmd`.
   - Keep dependencies minimal (`tauri = "2"`, `serde` with `derive`, `serde_json`, plus only strictly necessary crates). Prefer `std` or small gated Win32 FFI over heavy transitive crate trees that slow CI or introduce C-linker issues.
   - Write atomic JSON persistence (`state.rs`) and 3-tier resource resolution (`paths.rs`: `resource_dir` -> next to `.exe` -> `current_dir`) so the **installed MSI/NSIS build** and **Portable ZIP build** behave identically.
   - Add `#[cfg(test)]` unit tests (using an isolated temp/sandbox directory) so GitHub Actions verifies backend logic automatically before bundling.

5. **Configure GitHub Actions Release Pipeline & Docs**:
   - Read [references/github-actions-release.md](references/github-actions-release.md).
   - Create `.github/workflows/release.yml`, `.gitignore`, `README.md`, and `INSTRUCTIONS.md`.
   - Double-check that the compiled binary name (`src-tauri\target\release\<cargo-pkg-name>.exe`), optional `payload/` copy steps, and `bundle.resources` are 100% consistent.

6. **Run Zero-Compiler CI Verification Before Finishing**:
   - Review every item in [references/ci-error-prevention.md](references/ci-error-prevention.md).
   - Run the static Python auditor (zero Rust required):
     ```bash
     python <skill-dir>/scripts/audit_tauri.py <project-root>
     ```
   - Fix every reported error and high-impact warning before handing the project back to the user to push to GitHub.

---

## 4. High-Impact CI Guardrails (Why Each Exists)

- **Private `#[tauri::command]` in `lib.rs`**: Marking `#[tauri::command] pub fn foo` at the crate root collides with Tauri v2's generated `__cmd__foo` macro re-export and fails `rustc` in CI. Keep crate-root commands `fn` (private) or move them to `mod commands`.
- **Exact Name & Version Triplet Alignment**: `Cargo.toml` `[package] name` (kebab-case) becomes the `.exe` filename in `target/release/`; `[lib] name` (snake_case) is called by `main.rs`; `Cargo.toml` `version` and `tauri.conf.json` `version` must match as strict `X.Y.Z` (WiX MSI rejects non-numeric suffixes).
- **No `--locked` on `cargo tauri build`**: Because no local `Cargo.lock` is generated when developing without Rust, only `cargo install tauri-cli --version "^2.0.0" --locked` uses `--locked`; `cargo test` and `cargo tauri build` resolve dependencies cleanly in CI and cache via `Swatinem/rust-cache@v2`.
- **Portable + Installer Parity**: Always package MSI (`*.msi`), NSIS (`*-setup.exe`), Portable ZIP (`<ProductName>_Windows_x64_Portable.zip`), Standalone EXE (`<ProductName>_Standalone.exe`), and `SHA256SUMS.txt`. Resolution order (`resource_dir` -> `exe_dir` -> `cwd`) ensures both installed and unzipped portable builds find bundled assets.
- **No `bundle.resources` Ghost Paths**: Only include `"resources"` in `tauri.conf.json` and the `Copy-Item "payload"` line in `release.yml` when the repository actually contains those files — missing resource paths abort `cargo tauri build`.

---

## 5. Bundled Resources

| Resource | When to read / run |
|---|---|
| [references/tauri-architecture.md](references/tauri-architecture.md) | Scaffolding `Cargo.toml`, `build.rs`, `tauri.conf.json`, `capabilities/default.json`, `main.rs`, `lib.rs`, `paths.rs`, `state.rs`, `safety.rs`, and the JS IPC invoke contract |
| [references/github-actions-release.md](references/github-actions-release.md) | Creating `.github/workflows/release.yml` (MSI + NSIS + Portable ZIP + Standalone EXE + `SHA256SUMS.txt`), `.gitignore`, and `INSTRUCTIONS.md` |
| [references/ci-error-prevention.md](references/ci-error-prevention.md) | Checking every Rust, Tauri v2, WiX/NSIS, and Windows CI pitfall manually without a local Rust compiler |
| `scripts/audit_tauri.py` | Zero-Rust static audit of project layout, cross-file names/versions, icon headers, capabilities, Rust command pitfalls, and `release.yml` |
| `scripts/make_icon.py` | Converting a `.png` into a valid Windows `src-tauri/icons/icon.ico` (or validating an existing `.ico` with `--check`) using Python only |
