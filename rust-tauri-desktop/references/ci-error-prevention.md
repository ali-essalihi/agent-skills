# Zero-Local-Compiler CI Error Prevention Playbook

When Rust is never compiled locally, every subtle syntax, macro, config, or bundling mistake costs a full GitHub Actions round-trip (~5–8 minutes). Walk through this checklist carefully before finishing any code change, and always finish by running `scripts/audit_tauri.py`.

---

## 1. Tauri v2 Macro & Compilation Traps

### 1.1 NEVER Use `pub fn` on Crate-Root `#[tauri::command]` Functions
**The Trap (real CI failure observed in Tauri v2):**
In `src-tauri/src/lib.rs`, writing:
```rust
#[tauri::command]
pub fn load_state() -> Value { ... } // FAILS IN CI!
```
causes `#[tauri::command]` to generate a `#[macro_export]` helper `__cmd__load_state` at the crate root that collides with visibility/re-export rules when `tauri::generate_handler![load_state]` runs.

**The Fix:**
- Keep `#[tauri::command]` functions **private (`fn`)** inside `src-tauri/src/lib.rs`:
  ```rust
  #[tauri::command]
  fn load_state() -> Value { ... }
  ```
- OR place them in a dedicated submodule `pub mod commands;` as `pub fn` and pass `commands::load_state` to `tauri::generate_handler![commands::load_state]`.

### 1.2 Every Command Must Be Registered (and Vice Versa)
- Every `#[tauri::command]` function intended for JS must appear inside `tauri::generate_handler![...]`.
- Every symbol listed inside `tauri::generate_handler![...]` must have `#[tauri::command]` above it — otherwise `rustc` fails with `cannot find macro __cmd__...`.

### 1.3 Import `tauri::Manager` Whenever Using Manager Extension Methods
In Tauri v2, `.path()`, `.manage(...)`, `.state::<T>()`, and `.get_webview_window(...)` live on the `tauri::Manager` trait. If you call `app.path().resource_dir()` in `.setup(|app| ...)` without `use tauri::Manager;`, CI fails with `no method named 'path' found`.

### 1.4 Command Parameter & Return Types Must Implement `serde` Traits
- Every non-extractor command parameter must implement `serde::Deserialize`.
- Every return type `T` (or both `T` and `E` in `Result<T, E>`) must implement `serde::Serialize`.
- **Note:** `std::io::Error` does **not** implement `Serialize`! Always convert internal errors to `String` (`.map_err(|e| e.to_string())`) or a `#[derive(Serialize)]` error enum at the command boundary.
- **Note:** Tauri v2 maps Rust `snake_case` parameters to JavaScript `camelCase` by default (`member_name` -> `memberName`), unless you explicitly annotate `#[tauri::command(rename_all = "snake_case")]`.

### 1.5 `async` Commands & Managed State Must Be `Send + Sync`
- If using `tauri::State<'_, AppState>`, wrap mutable fields in `std::sync::Mutex` or `std::sync::RwLock` (never `RefCell` or `Rc`).
- Never hold a `std::sync::MutexGuard` across an `.await` point inside an `async fn` command.
- Keep commands synchronous (`fn`) unless genuinely performing async I/O.

---

## 2. Config, Icon & Bundling Traps (`tauri-build`, WiX MSI, NSIS)

### 2.1 `src-tauri/icons/icon.ico` Must Exist and Be Valid Binary ICO
`tauri::generate_context!()` validates icon files at compile time, and WiX/NSIS fail if `icon.ico` is missing, empty, or actually a renamed `.png`.
- Always verify `icons/icon.ico` starts with the 4-byte ICO header `\x00\x00\x01\x00`.
- Use `scripts/make_icon.py` to generate or verify `src-tauri/icons/icon.ico` locally with Python.

### 2.2 `frontendDist` Directory Must Exist with `index.html`
`tauri::generate_context!()` checks `"frontendDist": "../web"` at compile time. Ensure `web/index.html` exists in the repository before pushing.

### 2.3 `bundle.resources` Must Match Real Files
If `tauri.conf.json` declares `"resources": { "../payload/*": "payload/" }`, at least one file must exist inside `payload/` in git (git does not track empty directories!). If the app has no external payload folder, **omit `"resources"` completely** from `tauri.conf.json` AND omit the `Copy-Item "payload"` line in `release.yml`.

### 2.4 Strict 3-Part Semver & Version Parity
- `src-tauri/Cargo.toml` `version` and `src-tauri/tauri.conf.json` `"version"` must match identically.
- WiX MSI rejects versions like `1.0.0-beta.1` or `1.0` — always use numeric `MAJOR.MINOR.PATCH` (e.g., `1.0.0`, `1.2.3`).

### 2.5 Exact Binary & Library Name Mapping
Check all four places whenever naming or renaming an app:
1. `src-tauri/Cargo.toml` `[package] name = "my-app"`
2. `src-tauri/Cargo.toml` `[lib] name = "my_app_lib"`
3. `src-tauri/src/main.rs` -> `my_app_lib::run();`
4. `.github/workflows/release.yml` -> `src-tauri\target\release\my-app.exe`

A hyphen/underscore mismatch in #4 fails the PowerShell packaging step right after a 6-minute build!

### 2.6 Capabilities Window Label Parity
`src-tauri/capabilities/default.json` `"windows": ["main"]` must include the exact `"label"` defined in `src-tauri/tauri.conf.json` `app.windows[*].label`. Missing capability entries silently block IPC calls at runtime.

---

## 3. Rust Static Code Review Checklist (Pre-Push)

Since `rustc` and `clippy` are not running locally, manually audit every new or modified `.rs` file for:

1. **Imports & Visibility**
   - Every referenced module is declared (`pub mod foo;` in `lib.rs` or `mod bar;` in a parent `mod.rs`).
   - Every trait whose methods are called is in scope (`std::io::Write`, `std::io::Read`, `tauri::Manager`, `serde::{Serialize, Deserialize}`, `std::os::windows::fs::MetadataExt` inside `#[cfg(target_os = "windows")]`).
   - No dangling imports of removed items or crates missing from `Cargo.toml`.

2. **Types, Lifetimes & Ownership (`rust-best-practices`)**
   - Parameters use `&str`, `&Path`, `&[T]` instead of unnecessary `String`, `PathBuf`, `Vec<T>`.
   - `Option<String>` passed to functions expecting `Option<&str>` uses `.as_deref()`.
   - Integer casts are explicit and safe (`usize` vs `u32` vs `u64` vs `i64` — Rust never implicitly widens integers).
   - No borrowing a value mutably while an immutable borrow of the same variable is still alive.
   - `PathBuf::join` / `Path::parent` returns `Option<&Path>`, never unwrapped in production.

3. **Windows-Only / Cross-Platform Gating**
   - Every `extern "system"` Win32 block and `std::os::windows::*` import is wrapped in `#[cfg(target_os = "windows")]`.
   - Every `#[cfg(target_os = "windows")] fn helper(...)` has a matching `#[cfg(not(target_os = "windows"))] fn helper(...)` stub if called unconditionally.
   - Raw pointer / FFI blocks are minimal, null-checked, and always free OS allocations (`CoTaskMemFree`, `LocalFree`, `CloseHandle`) on every branch.

4. **Error Handling & Zero Production Panics (`rust-best-practices`)**
   - Zero `.unwrap()` or `.expect(...)` outside `#[cfg(test)]` (except the single `.expect("error while running tauri application")` in `lib.rs::run()`).
   - No `unreachable!()` / `todo!()` / `unimplemented!()` left in committed code.
   - Every `Result` uses `?`, `.map_err(...)`, or explicit `match` / `if let`.

5. **Unit Test Hygiene**
   - Tests in `#[cfg(test)]` create unique temp directories using `std::process::id()` (and/or test name) so parallel `cargo test` threads never collide on shared files or env vars!
   - If multiple tests read the same process-global env var (like `MYAPP_SANDBOX`), consolidate them into a single sequential integration test function or guard with a `static TEST_LOCK: Mutex<()>` so parallel test threads do not race on `env::set_var`.
   - Remember: in Rust 2021 (`edition = "2021"`), `env::set_var` is safe; do **not** bump to `edition = "2024"` unless you intentionally wrap `env::set_var` in `unsafe` and update `rust-version`! Staying on `edition = "2021"` avoids unexpected edition-2024 compiler errors in CI.

---

## 4. Final Automated Gate (Zero Rust Required)

Before concluding any task, run:
```bash
python <skill-dir>/scripts/audit_tauri.py <project-root>
```
Resolve every `[FAIL]` item (guaranteed CI blocker) and review every `[WARN]` item.
