# Rust + Tauri v2 Architecture Blueprint

This blueprint reproduces the exact, CI-proven Rust + Tauri v2 layout and backend patterns. All Rust code follows the `rust-best-practices` skill (borrowing over cloning, `Result<T, E>` without production `.unwrap()`/`.expect()`, doc comments `//!` and `///`, minimal dependencies, idiomatic iterators) without requiring any local `cargo` execution.

---

## 1. Core Tauri v2 Configuration Files

### 1.1 `src-tauri/Cargo.toml`
Keep dependencies lean and pure-Rust whenever possible. Fewer crates mean faster GitHub Actions builds and zero native C/C++ linker surprises on `windows-latest`.

```toml
[package]
name = "my-desktop-app"
version = "1.0.0"
description = "Short description of the application"
authors = ["YourName"]
edition = "2021"
rust-version = "1.77.2"

[lib]
name = "my_desktop_app_lib"
crate-type = ["staticlib", "cdylib", "rlib"]

[build-dependencies]
tauri-build = { version = "2", features = [] }

[dependencies]
tauri = { version = "2", features = [] }
serde = { version = "1", features = ["derive"] }
serde_json = "1"
```

**Naming Rules:**
- `[package] name` (kebab-case, e.g. `my-desktop-app`) determines the compiled release executable: `src-tauri\target\release\my-desktop-app.exe`.
- `[lib] name` (snake_case + `_lib`, e.g. `my_desktop_app_lib`) is imported by `src-tauri/src/main.rs` (`my_desktop_app_lib::run();`).
- `version` must be strict 3-part semver (`MAJOR.MINOR.PATCH`, e.g. `1.0.0`) and match `src-tauri/tauri.conf.json` exactly.
- Always keep `serde = { version = "1", features = ["derive"] }` whenever any struct uses `#[derive(Serialize, Deserialize)]`.

### 1.2 `src-tauri/build.rs`
```rust
fn main() {
    tauri_build::build()
}
```

### 1.3 `src-tauri/tauri.conf.json`
```json
{
  "$schema": "https://schema.tauri.app/config/2",
  "productName": "MyDesktopApp",
  "version": "1.0.0",
  "identifier": "com.author.mydesktopapp",
  "build": {
    "frontendDist": "../web"
  },
  "app": {
    "withGlobalTauri": true,
    "windows": [
      {
        "label": "main",
        "title": "My Desktop App",
        "width": 1100,
        "height": 800,
        "minWidth": 820,
        "minHeight": 620,
        "resizable": true,
        "center": true
      }
    ],
    "security": {
      "csp": null
    }
  },
  "bundle": {
    "active": true,
    "targets": ["msi", "nsis"],
    "icon": [
      "icons/icon.ico"
    ],
    "windows": {
      "webviewInstallMode": {
        "type": "downloadBootstrapper"
      }
    }
  }
}
```

**Optional `bundle.resources` (only include when the project actually ships static runtime files like `payload/`):**
```json
    "resources": {
      "../payload/*": "payload/"
    },
```
- Never leave `"resources"` pointing to an empty or non-existent directory — `cargo tauri build` fails in CI if any resource glob matches zero files.
- Keep `"withGlobalTauri": true` when the frontend loads without a JS bundler (`frontendDist: "../web"`), so JavaScript can call `window.__TAURI__.core.invoke(...)` directly with zero npm build step.
- `"targets": ["msi", "nsis"]` builds both the standard Windows MSI installer and the one-click NSIS `-setup.exe` installer on `windows-latest`.

### 1.4 `src-tauri/capabilities/default.json`
Tauri v2 enforces an explicit ACL capability system. Always ship `capabilities/default.json` whose `"windows"` array matches the `"label"` (`"main"`) in `tauri.conf.json`:

```json
{
  "$schema": "../gen/schemas/desktop-schema.json",
  "identifier": "default",
  "description": "Default capability for main window",
  "windows": ["main"],
  "permissions": [
    "core:default"
  ]
}
```
If you add a Tauri v2 plugin later (e.g., `tauri-plugin-dialog`), add its Rust dependency in `Cargo.toml`, register `.plugin(tauri_plugin_dialog::init())` in `lib.rs`, AND add its permission string (e.g., `"dialog:default"`) here.

---

## 2. Entry Points & Command Registration

### 2.1 `src-tauri/src/main.rs`
Keep `main.rs` strictly thin. The `windows_subsystem = "windows"` attribute prevents a blank console window from flashing behind the desktop app in release builds:

```rust
// Prevents additional console window on Windows in release, DO NOT REMOVE!!
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    my_desktop_app_lib::run();
}
```

### 2.2 `src-tauri/src/lib.rs`
Declare modules, keep `#[tauri::command]` functions **private (`fn`, NOT `pub fn`)** at the crate root (or move them to `pub mod commands;` and pass `commands::my_cmd`), capture `resource_dir()` during `.setup()`, and keep an inline `#[cfg(test)] mod tests` suite for CI verification:

```rust
//! Main Tauri application library and exposed IPC commands.

pub mod config;
pub mod paths;
pub mod state;
// Add pub mod safety; and domain modules as needed.

use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use tauri::Manager;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CommandStatus {
    pub ok: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub error: Option<String>,
}

// IMPORTANT: Keep crate-root #[tauri::command] functions private (`fn`, not `pub fn`)
// to avoid Tauri v2's `__cmd__*` macro re-export collision at the crate root.
#[tauri::command]
fn load_state() -> Value {
    state::load_state()
}

#[tauri::command]
fn save_state(data: Value) -> CommandStatus {
    match state::save_state(data) {
        Ok(()) => CommandStatus { ok: true, error: None },
        Err(e) => CommandStatus { ok: false, error: Some(e) },
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .setup(|app| {
            if let Ok(res_dir) = app.path().resource_dir() {
                paths::set_resource_dir(res_dir);
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            load_state,
            save_state
        ])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
```

**Structured vs. `Result<T, String>` Commands:**
- Prefer typed `#[derive(Debug, Clone, Serialize, Deserialize)]` DTO structs for rich responses, using `#[serde(skip_serializing_if = "Option::is_none")]` on optional fields.
- Returning either `Result<T, String>` (which rejects the JS Promise with the error string on `Err`) or a consistent `{ ok, error }` DTO (which never throws an unhandled rejection) works cleanly — pick one convention per app and stay consistent.
- Never panic inside a command; map every fallible I/O or parse step into a clean `Result<_, String>` or error response.

---

## 3. Proven Backend Modules

### 3.1 `src-tauri/src/config.rs`
Centralize compile-time constants (app directory name, schema version, limits, mode flags) so no magic strings are scattered across modules:

```rust
//! Application-wide compile-time constants.

/// Folder name under `%APPDATA%\<APP_DIR_NAME>` for persistent state and backups.
pub const APP_DIR_NAME: &str = "MyDesktopApp";

/// Environment variable that redirects filesystem & AppData paths during sandboxed tests.
pub const SANDBOX_ENV_VAR: &str = "MYAPP_SANDBOX";
```

### 3.2 `src-tauri/src/paths.rs` (Portable + Installed + Sandbox Parity)
A critical reason this architecture works seamlessly across **MSI/NSIS installers**, **Portable ZIPs**, and **CI `cargo test`** is the 3-tier path resolver combined with `RESOURCE_DIR` and an optional sandbox environment variable:

1. **Startup registration:** `static RESOURCE_DIR: RwLock<Option<PathBuf>> = RwLock::new(None);` populated in `lib.rs::run()` via `app.path().resource_dir()`.
2. **3-tier bundled resource lookup** (e.g., for `payload/` or static data folders):
   - Tier 1: `RESOURCE_DIR.join("payload")` (installed MSI / NSIS app).
   - Tier 2: `env::current_exe().parent().join("payload")` (portable ZIP build where `payload/` sits right next to `<ProductName>.exe`), walking up parents if needed during dev/test.
   - Tier 3: `env::current_dir().join("payload")` and its parent (CI `cargo test` running inside `src-tauri/`).
3. **AppData persistence directory (`get_appdata_dir()`):**
   - If sandbox env var is set and non-empty: `<SANDBOX>\AppData\<APP_DIR_NAME>`.
   - Otherwise on Windows: resolve `RoamingAppData` (`{3EB685DB-65F9-4CF6-A03A-E3EF65729F3D}`) via `SHGetKnownFolderPath`, falling back to `env::var("APPDATA")` and finally `.`.
   - Always call `let _ = fs::create_dir_all(&dir);` before returning.
4. **Zero-dependency Windows Known Folder FFI (when needed):**
   - If the app needs `Desktop`, `Downloads`, `Documents`, `Pictures`, `Music`, `Videos`, or `RoamingAppData`, call `SHGetKnownFolderPath` + `CoTaskMemFree` directly from `shell32` / `ole32` inside `#[cfg(target_os = "windows")]` with a `#[cfg(not(target_os = "windows"))]` stub returning `None` (falling back to `USERPROFILE`/`HOME`).
   - Always wrap `unsafe` FFI calls tightly, free `CoTaskMemFree(path_ptr)` on **both** success and non-null error paths, and expose a safe Rust API (`pub fn get_known_folder(key: &str) -> Result<PathBuf, String>`).

### 3.3 `src-tauri/src/state.rs` (Atomic Versioned JSON Persistence)
Never write directly over `state.json` (a crash or power loss mid-write corrupts the file). Use atomic temp-file + `sync_all()` + `fs::rename()`:

```rust
//! Persistent atomic versioned JSON state in `%APPDATA%\<AppName>\state.json`.

use serde_json::{json, Value};
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::process;
use std::time::{SystemTime, UNIX_EPOCH};

use crate::paths;

fn atomic_write_json(target_path: &Path, data: &Value) -> Result<(), String> {
    if let Some(parent) = target_path.parent() {
        let _ = fs::create_dir_all(parent);
    }
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_nanos())
        .unwrap_or(0);
    let tmp_name = format!(".tmp_{}_{}.json", process::id(), nanos);
    let tmp_path = target_path
        .parent()
        .unwrap_or_else(|| Path::new("."))
        .join(tmp_name);

    let serialized = serde_json::to_string_pretty(data).map_err(|e| e.to_string())?;
    {
        let mut f = fs::File::create(&tmp_path).map_err(|e| e.to_string())?;
        f.write_all(serialized.as_bytes())
            .map_err(|e| e.to_string())?;
        let _ = f.sync_all();
    }
    fs::rename(&tmp_path, target_path).map_err(|e| {
        let _ = fs::remove_file(&tmp_path);
        e.to_string()
    })
}

pub fn get_state_path() -> PathBuf {
    paths::get_appdata_dir().join("state.json")
}

pub fn default_state() -> Value {
    json!({ "v": 1 })
}

pub fn load_state() -> Value {
    let st_path = get_state_path();
    if !st_path.is_file() {
        return default_state();
    }
    if let Ok(raw) = fs::read_to_string(&st_path) {
        if let Ok(val) = serde_json::from_str::<Value>(&raw) {
            if val.get("v").and_then(Value::as_i64) == Some(1) && val.is_object() {
                return val;
            }
        }
    }
    default_state()
}

pub fn save_state(mut data: Value) -> Result<(), String> {
    let obj = data
        .as_object_mut()
        .ok_or_else(|| "Invalid state format: expected JSON object".to_string())?;
    obj.insert("v".to_string(), json!(1));
    atomic_write_json(&get_state_path(), &data)
}
```
Note: On Windows, `fs::rename` over an existing file works in Rust std (using `MoveFileExW` with `MOVEFILE_REPLACE_EXISTING`). Still always remove `tmp_path` on `Err` so failed writes leave no clutter.

### 3.4 `src-tauri/src/safety.rs` (When App Modifies User Filesystem)
Whenever an app creates, copies, moves, or deletes files inside user directories, isolate all mutations behind a dedicated `safety.rs` module implementing:
- **Lexical path normalization** (resolving `.` and `..` via `Path::components()` without following leaf symlinks).
- **Allowed-root prefix check + forbidden exact-root guard** (refuse drive roots `len <= 3`, `USERPROFILE`, sandbox root, and exact Known Folder roots themselves).
- **Symlink & Windows junction rejection** using `fs::symlink_metadata(path)` and `(meta.file_attributes() & 0x0400) != 0` (`FILE_ATTRIBUTE_REPARSE_POINT`, gated under `#[cfg(target_os = "windows")]`).
- **Windows file-lock retry loop (`retry_io`)** — 4 attempts with linear backoff (`120ms * (attempt + 1)`) and clearing the `readonly` flag on error, returning a friendly user-facing error on raw OS errors `5` (`ACCESS_DENIED`) or `32` (`SHARING_VIOLATION`).

### 3.5 Domain Modules & Unit Tests
- Keep domain logic in focused modules (`src/<domain>/mod.rs`, etc.) that take `&Path` / `&str` / `&[T]` and never depend on a running `tauri::WebviewWindow` unless strictly required.
- Write `#[cfg(test)]` tests using `std::env::temp_dir().join(format!("<app>_test_{}", std::process::id()))`, setting the sandbox env var so tests never touch real user directories and always clean up afterward.

---

## 4. Minimal JS ↔ Rust IPC Bridge Contract (No UI)

Because `tauri.conf.json` sets `"withGlobalTauri": true`, any frontend inside `web/` can call Rust commands directly without npm or `@tauri-apps/api`:

```js
const hasTauri = () =>
  typeof window.__TAURI__ !== 'undefined' &&
  window.__TAURI__.core &&
  typeof window.__TAURI__.core.invoke === 'function';

const invoke = (cmd, args) => window.__TAURI__.core.invoke(cmd, args || {});
```

**Critical Tauri v2 Argument Naming Rule:**
By default, `#[tauri::command]` converts snake_case Rust parameter names to **camelCase** on the JavaScript side:
- Rust: `fn start_task(level_id: u32, member_name: Option<String>)`
- JS must pass: `{ levelId: 1, memberName: 'Alice' }`
- If you prefer snake_case in JS, annotate the command explicitly:
  ```rust
  #[tauri::command(rename_all = "snake_case")]
  fn start_task(level_id: u32, member_name: Option<String>) -> Value { ... }
  ```
- Always include an offline/browser fallback in the JS bridge (e.g., `localStorage` for state) if the user may open `web/index.html` directly in a browser to preview the frontend without building Tauri.
