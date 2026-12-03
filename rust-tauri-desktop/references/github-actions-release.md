# GitHub Actions Windows Build, Release & SHA-256 Pipeline

This is the exact, battle-tested CI/CD pipeline used to compile and publish Windows 10/11 (64-bit) Tauri v2 releases entirely in GitHub Actions — zero local Rust installation required.

---

## 1. `.github/workflows/release.yml` Template

Replace the placeholders:
- `<PRODUCT_NAME>` — matches `productName` in `src-tauri/tauri.conf.json` (e.g., `MyDesktopApp`)
- `<CARGO_PKG_NAME>` — matches `[package] name` in `src-tauri/Cargo.toml` (e.g., `my-desktop-app`)
- `<DISPLAY_TITLE>` — human-readable app title for release notes
- Keep the `Copy-Item "payload" ...` line **only** if the repository contains a `payload/` folder (remove it if there is no `payload/` folder, or replace with whatever runtime folder the app bundles).

```yaml
name: Build & Release Windows (MSI + Portable + SHA256)

on:
  # Trigger automatically when you push a version tag like v1.0.0
  push:
    tags:
      - "v*"
  # Also allow clicking "Run workflow" manually in the GitHub Actions tab at any time
  workflow_dispatch:

permissions:
  contents: write

jobs:
  build-windows:
    name: Build Windows x64 (MSI, Setup & Portable)
    runs-on: windows-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Install Rust stable toolchain (x86_64-pc-windows-msvc)
        uses: dtolnay/rust-toolchain@stable
        with:
          targets: x86_64-pc-windows-msvc

      - name: Cache Rust cargo dependencies
        uses: Swatinem/rust-cache@v2
        with:
          workspaces: "src-tauri -> target"

      - name: Run Rust unit tests
        working-directory: src-tauri
        run: cargo test

      - name: Install Tauri CLI v2
        run: cargo install tauri-cli --version "^2.0.0" --locked

      - name: Build Tauri application (MSI + NSIS + EXE)
        working-directory: src-tauri
        run: cargo tauri build

      - name: Assemble Release Artifacts (MSI, Setup, Portable ZIP, SHA256SUMS.txt)
        shell: pwsh
        run: |
          $ErrorActionPreference = "Stop"
          $distDir = "release_Output"
          New-Item -ItemType Directory -Force -Path $distDir | Out-Null

          # 1. Copy MSI installer
          Get-ChildItem "src-tauri\target\release\bundle\msi\*.msi" | ForEach-Object {
            Copy-Item $_.FullName -Destination (Join-Path $distDir $_.Name) -Force
          }

          # 2. Copy NSIS Setup (.exe) installer
          Get-ChildItem "src-tauri\target\release\bundle\nsis\*-setup.exe" | ForEach-Object {
            Copy-Item $_.FullName -Destination (Join-Path $distDir $_.Name) -Force
          }

          # 3. Create Portable folder & ZIP (<PRODUCT_NAME>.exe + optional runtime assets)
          $portableDir = "portable_stage\<PRODUCT_NAME>_Portable"
          New-Item -ItemType Directory -Force -Path $portableDir | Out-Null
          Copy-Item "src-tauri\target\release\<CARGO_PKG_NAME>.exe" -Destination (Join-Path $portableDir "<PRODUCT_NAME>.exe") -Force
          # Uncomment / keep ONLY if this repository has a payload/ folder:
          # Copy-Item "payload" -Destination (Join-Path $portableDir "payload") -Recurse -Force

          $zipPath = Join-Path $distDir "<PRODUCT_NAME>_Windows_x64_Portable.zip"
          Compress-Archive -Path "$portableDir\*" -DestinationPath $zipPath -Force

          # 4. Also copy standalone <PRODUCT_NAME>_Standalone.exe
          Copy-Item "src-tauri\target\release\<CARGO_PKG_NAME>.exe" -Destination (Join-Path $distDir "<PRODUCT_NAME>_Standalone.exe") -Force

          # 5. Generate SHA256SUMS.txt for all produced files
          $hashLines = @()
          Get-ChildItem $distDir -File | Sort-Object Name | ForEach-Object {
            $h = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()
            $hashLines += "$h  $($_.Name)"
          }
          $hashLines | Set-Content -Path (Join-Path $distDir "SHA256SUMS.txt") -Encoding UTF8

          Write-Host "=== Generated Release Files & SHA-256 Checksums ==="
          Get-Content (Join-Path $distDir "SHA256SUMS.txt")

      - name: Upload Build Artifacts (Downloadable from Actions tab)
        uses: actions/upload-artifact@v4
        with:
          name: <PRODUCT_NAME>-Windows-x64-Release
          path: release_Output/*
          if-no-files-found: error

      - name: Publish GitHub Release (when triggered by a v* tag)
        if: startsWith(github.ref, 'refs/tags/v')
        uses: softprops/action-gh-release@v2
        with:
          files: release_Output/*
          generate_release_notes: true
          body: |
            ## <DISPLAY_TITLE> — Windows 10 / 11 (64-bit)

            ### Available Downloads:
            - **MSI Installer (`*.msi`)**: Standard Windows installer.
            - **NSIS Setup (`*-setup.exe`)**: One-click Windows installer.
            - **Portable Archive (`<PRODUCT_NAME>_Windows_x64_Portable.zip`)**: No installation or admin rights required — extract and run `<PRODUCT_NAME>.exe`.
            - **Standalone Executable (`<PRODUCT_NAME>_Standalone.exe`)**: Direct single-file executable.
            - **Checksums (`SHA256SUMS.txt`)**: SHA-256 integrity hashes for all release files.
```

---

## 2. Why Every Detail in `release.yml` Matters

- **`permissions: contents: write`**: Required for `softprops/action-gh-release@v2` to create Releases and upload assets using the default `GITHUB_TOKEN`. Without it, the release step fails with `403 Resource not accessible by integration`.
- **`Swatinem/rust-cache@v2` with `workspaces: "src-tauri -> target"`**: Caches Cargo crates and compiled artifacts inside `src-tauri/target`, cutting repeat CI build times dramatically.
- **`cargo test` before `cargo tauri build`**: Runs unit tests on `windows-latest` in seconds and fails fast if anything in Rust fails to compile or breaks logic, before installing `tauri-cli` and running WiX/NSIS bundling.
- **`cargo install tauri-cli --version "^2.0.0" --locked`**: Pins Tauri CLI to v2 with a lockfile so upstream transient updates do not break CLI installation.
- **No `--locked` on `cargo test` / `cargo tauri build`**: Because no local Rust commands are run, there is no locally updated `Cargo.lock`; Cargo resolves dependencies cleanly in CI.
- **`$ErrorActionPreference = "Stop"`**: Ensures PowerShell aborts immediately if an expected `.msi`, `-setup.exe`, `.exe`, or `payload/` file is missing rather than publishing an incomplete release.
- **`SHA256SUMS.txt` format (`<64-char-lowercase-hex>  <filename>`)**: Matches standard `sha256sum` / `CertUtil` verification format, sorted deterministically by filename and printed to the Actions log for transparency.
- **`actions/upload-artifact@v4` + `workflow_dispatch`**: Lets the user run a test build from the GitHub Actions tab at any time and download the exact MSI/NSIS/Portable/SHA256 bundle **without** creating a public Release tag first.
- **`if: startsWith(github.ref, 'refs/tags/v')`**: Publishes a GitHub Release automatically only when pushing a version tag (`v1.0.0`, `v1.1.0`, etc.).

---

## 3. `.gitignore` Template

```gitignore
# Rust / Tauri build artifacts
/src-tauri/target/
/src-tauri/gen/
/src-tauri/WixTools/
/target/

# Sandbox & temporary test directories
/sandbox_dev/

# OS / Editor files
.DS_Store
Thumbs.db
*.log
```

---

## 4. `INSTRUCTIONS.md` Template (Zero-Local-Rust Release Workflow)

Include a concise `INSTRUCTIONS.md` at the repo root so releasing future versions is always copy-pasteable:

1. **First push & `v1.0.0` release:**
   ```powershell
   git init
   git branch -M main
   git add .
   git commit -m "Initial release of <PRODUCT_NAME> (Rust + Tauri v2)"
   git remote add origin https://github.com/YOUR_USERNAME/<REPO_NAME>.git
   git push -u origin main
   git tag v1.0.0
   git push origin v1.0.0
   ```
2. **Test build without creating a Release:**
   - Push to `main`, open the GitHub **Actions** tab, select **Build & Release Windows (MSI + Portable + SHA256)**, click **Run workflow**, and download `<PRODUCT_NAME>-Windows-x64-Release` from the run summary.
3. **Publishing a new version (e.g., `1.1.0`):**
   - Bump `"version"` in **both**:
     - `src-tauri/tauri.conf.json` -> `"version": "1.1.0"`
     - `src-tauri/Cargo.toml` -> `version = "1.1.0"`
   - Commit, push `main`, tag `v1.1.0`, and push the tag:
     ```powershell
     git add .
     git commit -m "Bump version to 1.1.0"
     git push origin main
     git tag v1.1.0
     git push origin v1.1.0
     ```
   - GitHub Actions compiles and publishes Release `v1.1.0` with `.msi`, `-setup.exe`, Portable `.zip`, Standalone `.exe`, and `SHA256SUMS.txt`.
