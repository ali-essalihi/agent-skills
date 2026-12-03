---
name: expo-offline-sqlite
description: >
  Architecture, SQLite data layer, semantic theming, reusable UI rules, optional i18n/Arabic RTL playbook, asset pipeline, and APK size optimizations for building 100% offline-first Expo / React Native mobile apps. Use this skill whenever the user wants to create, scaffold, structure, redesign, or extend an offline mobile app, Expo/React Native app, SQLite mobile app, Android APK/EAS build app, or Arabic RTL mobile app — even if they just say "build me a mobile app", "make an Expo app", "create an offline Android app", "keep the same mobile architecture", or "add SQLite storage/backup". Always run the pre-code discovery interview before writing code.
---

# Expo Offline SQLite — Mobile App Architecture & UI System

Build fast, lightweight, **100% offline-first** Expo / React Native (TypeScript) mobile apps backed by `expo-sqlite`, with clean modular architecture, consistent tactile UI rules, optional i18n + rock-solid Arabic RTL support, and aggressive APK size optimization.

---

## 1. Mandatory Pre-Code Discovery Interview

**Stop and ask the user BEFORE writing any application code, creating screens, or installing domain packages.** Even if the user gave a short prompt like *"make me an expense tracker app"*, gather the missing pieces in one concise, friendly round of questions (skip anything the user already answered):

1. **Behavior & Data Model**:
   - What does the app do day-to-day? What are the main entities/lists and relationships?
   - What key workflows are needed? (e.g., search, filters, quick actions, bulk paste/import, JSON backup & restore, reset-all-data danger zone)
2. **Navigation Structure**:
   - Should the app use a **simple Stack** (single home screen + detail screens), **Bottom Tabs** (like a 2–4 tab bar for primary sections + Search/Settings), or another layout?
   - **Important:** Do **not** add bottom tabs by default. Only implement the bottom-tab navigator pattern if the user asks for tabs or chooses tabs here.
3. **Visual Style & Design Preferences**:
   - **Colors**: Any brand/primary + secondary accent colors, or a mood (calm blue, warm terracotta, emerald, slate, etc.)?
   - **Theme**: Support System + Light + Dark toggle (recommended), or Light-only / Dark-only?
   - **Typography**: Preferred font family (loaded with max 3 weights: Regular 400, Medium 500, Bold 700), or clean default?
4. **Language, i18n & RTL**:
   - What language(s) will the UI use?
   - Single-language strings or multi-language `i18n` switcher?
   - If **Arabic** (or another RTL language) is requested, confirm whether the app is Arabic-only RTL or bilingual RTL/LTR — then follow [references/i18n-and-arabic-rtl.md](references/i18n-and-arabic-rtl.md) strictly.
5. **App Identity & Logo Images**:
   - Ask for the **App Name**, **package ID / slug** (e.g., `com.yourname.appname`), and **logo/icon images** before coding:
     - Ask the user to drop their logo image (ideally a square `1024x1024` PNG, plus optional adaptive foreground/monochrome/splash assets) into the project or share the path so `assets/images/` and `assets/store/` can be wired properly from the start.
     - Let them know that if they only have **one high-res logo PNG** (and a brand background hex), we can auto-generate all required Expo, Android Adaptive Icon, Splash, Favicon, Notification, and Play Store (`512x512`) PNGs automatically with `scripts/generate_assets.py`.
     - If they want to build first and supply artwork later, confirm using temporary placeholders and remind them before the final build.

Wait for the user's answers before generating app code.

---

## 2. Standard Project Structure

Keep every project organized identically so code stays predictable and easy to maintain:

```text
<app-root>/
├── app.json                    # Expo config + expo-build-properties APK optimizations
├── eas.json                    # EAS Build profiles (development, preview .apk, production .aab)
├── .easignore                  # Excludes assets/store/, zips, test data from builds
├── package.json
├── tsconfig.json               # strict: true + "@/*": ["./src/*"] path alias
├── assets/
│   ├── images/                 # App-bundled icons & splash (referenced in app.json)
│   │   ├── icon.png
│   │   ├── adaptive-icon.png
│   │   ├── adaptive-icon-background.png
│   │   ├── adaptive-icon-monochrome.png
│   │   ├── splash-icon.png
│   │   ├── splash-icon-tile.png
│   │   ├── favicon.png
│   │   └── notification-icon.png
│   └── store/                  # Store listing assets (excluded from APK via .easignore)
│       └── play-store-icon-512.png
└── src/
    ├── app/                    # Expo Router screens ONLY (no non-route files here)
    │   ├── _layout.tsx         # SplashScreen, 3-weight fonts, eager DB init, Providers, Stack
    │   ├── (tabs)/             # ONLY when user wants bottom tabs
    │   │   ├── _layout.tsx
    │   │   └── ...
    │   └── <feature>/[id].tsx  # Detail / stack routes
    ├── components/             # Reusable UI primitives + feature cards/modals/sheets
    ├── db/                     # SQLite layer (schema, database, repository, DataContext)
    ├── i18n/                   # ONLY when i18n or Arabic/RTL is requested
    ├── theme/                  # colors.ts, typography.ts, ThemeContext.tsx
    └── utils/                  # backup.ts, parsers, sanitizers, domain helpers
```

---

## 3. Build Workflow (Step-by-Step)

1. **Check Expo SDK version & package manager first**:
   - Read the installed `expo` major version in `package.json` and check whether `bun.lock` is present (`bunx` vs `npx`).
   - Always install packages with `npx expo install <pkg>` (never raw `npm install <pkg>`) so native modules match the installed SDK.
   - Never manually create or edit `ios/` or `android/` if using CNG (Continuous Native Generation) — configure native behavior in `app.json` and config plugins.
2. **Prepare logo & splash assets**:
   - Once the user provides a source logo PNG, run:
     ```bash
     python <skill-dir>/scripts/generate_assets.py <source-logo.png> --out <project-root> --bg "#HEX"
     ```
   - Or if the user provided all individual PNGs manually, validate them with `--check`.
3. **Implement the SQLite & Data Layer** (`src/db/`):
   - Read [references/architecture-sqlite.md](references/architecture-sqlite.md).
   - Build `schema.ts` (TypeScript models + `SCHEMA_SQL` with `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`, `app_settings` KV table, and targeted indexes), `database.ts` (lazy singleton + idempotent `runMigrations`), `repository.ts` (synchronous `expo-sqlite` queries, `withTransactionSync` + `prepareSync` for bulk writes, `getSetting`/`setSetting`, and JSON export/import), and `DataContext.tsx` (lightweight `revision` counter reactivity).
4. **Implement Theme & UI Primitives** (`src/theme/`, `src/components/`):
   - Read [references/ui-and-theme.md](references/ui-and-theme.md).
   - Create `colors.ts` (the user's chosen palette mapped to semantic `ThemeColors` for Light & Dark), `typography.ts` (`FONTS`, `SPACING`, `RADIUS`), and `ThemeContext.tsx` (persisting `system | light | dark` in SQLite `app_settings`).
   - Create core reusable primitives as needed: `PressableScale`, `ConfirmDialog` (supports mandatory confirmation checkbox for destructive resets), `EmptyState`, `SearchBar`, list cards, bottom sheets, and centered `KeyboardAvoidingView` form modals.
5. **Implement Optional `i18n` & Arabic RTL** (`src/i18n/` — only if requested):
   - Read [references/i18n-and-arabic-rtl.md](references/i18n-and-arabic-rtl.md).
   - If the app is in Arabic (or includes Arabic), apply **every** guardrail in the RTL playbook — especially Yoga `direction: 'rtl'` on root/screens/modals/tabs and the `rtlText` style that eliminates React Native Android's `Gravity.START` bug in Expo Go on LTR phones.
6. **Build Screens & Navigation** (`src/app/`):
   - Wire `_layout.tsx` with `SplashScreen.preventAutoHideAsync()`, eager `getDatabase()`, 3-weight font loading, and provider tree (`SafeAreaProvider -> ThemeProvider -> [I18nProvider] -> DataProvider -> RootNavigator`).
   - Add `(tabs)/_layout.tsx` **only if requested**; otherwise keep a clean root `Stack`.
   - Use `LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut)` on list add/delete mutations for calm, zero-dependency transitions.
7. **Configure Build & APK Size Optimizations**:
   - Read [references/build-and-optimization.md](references/build-and-optimization.md).
   - Configure `app.json` (`expo-build-properties` Android R8 minification, resource shrinking, bundle compression, `arm64-v8a`/`armeabi-v7a`, disabling unused GIF/WebP decoders), `eas.json`, and `.easignore`.
8. **Verify Before Declaring Done**:
   - Run TypeScript typecheck (`npx tsc --noEmit`), Expo lint (`npx expo lint` if configured), and `npx expo-doctor`.
   - Run the bundled skill auditor (add `--rtl` if the app uses Arabic/RTL):
     ```bash
     python <skill-dir>/scripts/audit_app.py <project-root>
     python <skill-dir>/scripts/audit_app.py <project-root> --rtl
     ```
   - Fix any errors or high-impact warnings reported by the audit.

---

## 4. Core Engineering Guardrails (Why They Matter)

- **100% Offline-First, Zero Network Assumptions**: Never require a backend, remote font CDN, or network call at runtime. Store user preferences (theme, language) in SQLite's `app_settings` table instead of pulling in AsyncStorage.
- **Synchronous `expo-sqlite` + Revision Counter**: Local SQLite reads on-device take sub-milliseconds. Synchronous queries paired with a tiny `DataContext` (`revision` integer + `notifyDataChanged()`) eliminate loading-spinner flicker, Redux/Zustand boilerplate, and stale cache bugs.
- **Small APK Discipline**: Every dependency ships native or JS bytes into the APK. Stick to Expo built-in modules (`expo-sqlite`, `expo-router`, `expo-font`, `expo-file-system`, `expo-document-picker`, `expo-sharing`, `@expo/vector-icons/Ionicons`) and React Native built-ins (`Animated`, `LayoutAnimation`, `Modal`). Import only 3 font weights individually (`400`, `500`, `700`) — never import an entire `@expo-google-fonts/*` barrel.
- **Design Rules Without Visual Lock-In**: Preserve the clean spacing rhythm, card border/radius system, tactile press scale, clear hierarchy, bottom sheets, centered modals, and generous touch targets (`>= 44px` or `hitSlop`), while letting every app choose its own brand colors, theme mood, and font.

---

## 5. Bundled Resources

| Resource | When to read / run |
|---|---|
| [references/architecture-sqlite.md](references/architecture-sqlite.md) | Designing `src/db/*` (schema, WAL, migrations, sync repository, transactions, `DataContext`), `src/utils/backup.ts`, and `src/app/_layout.tsx` |
| [references/ui-and-theme.md](references/ui-and-theme.md) | Applying layout/spacing/radius rules, semantic `ThemeColors`, `ThemeContext`, reusable components, modals/sheets, and the opt-in Bottom Tabs pattern |
| [references/i18n-and-arabic-rtl.md](references/i18n-and-arabic-rtl.md) | Adding optional `src/i18n/` dictionaries and implementing bug-free Arabic RTL in both Expo Go (on LTR devices) and standalone APKs |
| [references/build-and-optimization.md](references/build-and-optimization.md) | Configuring `app.json` (`expo-build-properties`), `eas.json`, `.easignore`, minimal dependencies, per-weight fonts, and asset dimensions |
| `scripts/generate_assets.py` | Generating all `assets/images/*` and `assets/store/play-store-icon-512.png` from one source logo PNG (or validating with `--check`) |
| `scripts/audit_app.py` | Auditing project structure, APK size flags, `.easignore`, font imports, assets, and optional `--rtl` guardrails before finishing |
