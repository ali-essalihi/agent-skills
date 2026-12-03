# APK Size Optimizations, Assets & EAS Build Configuration

Keep offline mobile apps fast to install and small on low-end Android devices by combining minimal dependencies, lean font loading, Android build shrinking, and clean `.easignore` hygiene.

---

## 1. Minimal Dependency Discipline

Always install with `npx expo install <package>` (or `bunx expo install <package>` if `bun.lock` exists).

### Core Lean Stack
- `expo`, `expo-router`, `expo-sqlite`, `expo-font`, `expo-splash-screen`, `expo-status-bar`, `expo-constants`, `expo-linking`
- `react-native-safe-area-context`, `react-native-screens`
- `@expo/vector-icons` (import only the specific icon family you use, e.g., `import Ionicons from '@expo/vector-icons/Ionicons';` — never barrel-import all icon families)
- `expo-build-properties` (for Android release shrinking)
- Optional (only if feature needs them):
  - `expo-file-system`, `expo-document-picker`, `expo-sharing` (for JSON backup/restore)
  - Single `@expo-google-fonts/<family>` package (if using a custom Google font)

### What to Avoid (Prevents 10–30 MB Bloat)
- **No UI component libraries** (React Native Paper, NativeBase, Tamagui, Gluestack) — hand-crafted `StyleSheet` components are faster, smaller, and 100% theme-controlled.
- **No state/data libraries** (Redux Toolkit, Zustand, TanStack Query, AsyncStorage) — SQLite + `DataContext` revision counter + `app_settings` table cover everything.
- **No `i18next` / `react-i18next`** — a typed `translations.ts` map + `I18nContext` is < 2 KB.
- **No `react-native-reanimated` or `lottie`** unless complex gesture-driven animations are explicitly requested — RN built-in `Animated` (`useNativeDriver: true`) + `LayoutAnimation` add 0 KB.
- **Never barrel-import Google fonts:**
  ```ts
  // GOOD — bundles ONLY 3 .ttf files (~150–250 KB)
  import { Cairo_400Regular } from '@expo-google-fonts/cairo/400Regular';
  import { Cairo_500Medium } from '@expo-google-fonts/cairo/500Medium';
  import { Cairo_700Bold } from '@expo-google-fonts/cairo/700Bold';

  // BAD — can bundle all 7–9 weights
  import { Cairo_400Regular, ... } from '@expo-google-fonts/cairo';
  ```

---

## 2. `app.json` Android Size & Native Optimization Template

Always configure `expo-build-properties` and `expo-splash-screen` in `app.json`:

```json
{
  "expo": {
    "name": "AppName",
    "slug": "app-slug",
    "scheme": "app-slug",
    "version": "1.0.0",
    "orientation": "portrait",
    "icon": "./assets/images/icon.png",
    "userInterfaceStyle": "automatic",
    "ios": {
      "supportsTablet": true,
      "icon": "./assets/images/icon.png",
      "bundleIdentifier": "com.example.appslug"
    },
    "android": {
      "package": "com.example.appslug",
      "adaptiveIcon": {
        "foregroundImage": "./assets/images/adaptive-icon.png",
        "backgroundImage": "./assets/images/adaptive-icon-background.png",
        "monochromeImage": "./assets/images/adaptive-icon-monochrome.png",
        "backgroundColor": "#PRIMARY_HEX"
      },
      "predictiveBackGestureEnabled": false
    },
    "web": {
      "favicon": "./assets/images/favicon.png"
    },
    "plugins": [
      "expo-router",
      "expo-sqlite",
      "expo-font",
      [
        "expo-splash-screen",
        {
          "backgroundColor": "#LIGHT_BG",
          "image": "./assets/images/splash-icon-tile.png",
          "imageWidth": 200,
          "resizeMode": "contain",
          "dark": {
            "backgroundColor": "#DARK_BG",
            "image": "./assets/images/splash-icon-tile.png"
          }
        }
      ],
      [
        "expo-build-properties",
        {
          "android": {
            "enableMinifyInReleaseBuilds": true,
            "enableShrinkResourcesInReleaseBuilds": true,
            "enableBundleCompression": true,
            "buildArchs": ["arm64-v8a", "armeabi-v7a"],
            "gifEnabled": false,
            "webpEnabled": false,
            "useDayNightTheme": true
          }
        }
      ]
    ],
    "experiments": {
      "typedRoutes": true
    }
  }
}
```

### Why Each `expo-build-properties` Flag Matters
- `enableMinifyInReleaseBuilds: true` — Enables Android R8 bytecode shrinking & obfuscation.
- `enableShrinkResourcesInReleaseBuilds: true` — Strips unused drawables, layouts, and resources from transitive native AARs.
- `enableBundleCompression: true` — Compresses the Hermes JS bundle inside the APK.
- `buildArchs: ["arm64-v8a", "armeabi-v7a"]` — Drops desktop emulator ABIs (`x86`, `x86_64`) from release APKs, cutting native `.so` size roughly in half!
- `gifEnabled: false` & `webpEnabled: false` — Excludes Fresco animated GIF / WebP native decoders when the app only uses PNGs and vector icons (enable only if the app displays GIFs/WebPs).
- `useDayNightTheme: true` — Keeps Android system dialogs and splash screen aligned with the user's light/dark mode.
- Add `manifestQueries` inside `android` if the app opens external intents like `tel:` (`android.intent.action.DIAL` with `scheme: "tel"`).

---

## 3. `.easignore` & `eas.json`

### `.easignore`
Always exclude store listing graphics, source design files, archives, and sample data from EAS build uploads:
```gitignore
node_modules/
.expo/
dist/
assets/store/
*.zip
test-data.txt
```

### `eas.json`
Provide 3 clean profiles: `development` (dev client), `preview` (installable `.apk` for direct Android testing/sharing), and `production` (`.aab` app-bundle for Play Store with `autoIncrement: true`):
```json
{
  "cli": {
    "version": ">= 14.0.0",
    "appVersionSource": "remote"
  },
  "build": {
    "development": {
      "developmentClient": true,
      "distribution": "internal"
    },
    "preview": {
      "distribution": "internal",
      "android": {
        "buildType": "apk"
      }
    },
    "production": {
      "autoIncrement": true,
      "android": {
        "buildType": "app-bundle"
      }
    }
  },
  "submit": {
    "production": {}
  }
}
```

---

## 4. Required Asset Matrix (`assets/images/` & `assets/store/`)

| Path | Size (px) | Purpose |
|---|---|---|
| `assets/images/icon.png` | `1024x1024` | iOS App Icon & general Expo icon (opaque background recommended) |
| `assets/images/adaptive-icon.png` | `1024x1024` | Android Adaptive Icon foreground (keep logo centered in safe ~66% zone) |
| `assets/images/adaptive-icon-background.png` | `1024x1024` | Android Adaptive Icon solid/branded background |
| `assets/images/adaptive-icon-monochrome.png` | `1024x1024` | Android 13+ themed monochrome icon (white silhouette on transparent) |
| `assets/images/splash-icon.png` | `1024x1024` | Clean transparent splash mark |
| `assets/images/splash-icon-tile.png` | `1024x1024` | Rounded tile splash icon used by `expo-splash-screen` |
| `assets/images/favicon.png` | `48x48` | Web favicon |
| `assets/images/notification-icon.png` | `96x96` | White monochrome Android notification icon |
| `assets/store/play-store-icon-512.png` | `512x512` | Google Play Store listing icon (excluded from APK via `.easignore`) |

Use `python <skill-dir>/scripts/generate_assets.py <logo.png> --out <project-root> --bg "#HEX"` to generate the entire matrix from a single source logo PNG, or run with `--check --out <project-root>` to verify manually supplied images.

---

## 5. Verification & Build Commands

```bash
npx tsc --noEmit                                    # Typecheck
npx expo lint                                       # Lint (if configured)
npx expo-doctor                                     # Check SDK & config alignment
npx expo start                                      # Test on physical phone via Expo Go
npx eas-cli@latest build -p android --profile preview     # Build optimized .apk
npx eas-cli@latest build -p android --profile production  # Build Play Store .aab
```
