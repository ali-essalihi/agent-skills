# Optional `i18n` & Battle-Tested Arabic RTL Playbook

Only create `src/i18n/` when the user wants **multi-language support**, **centralized translations**, or **Arabic / RTL**. If the app is a simple single-language LTR app and the user did not ask for i18n, you may keep strings clean and direct (or use a minimal `strings.ts`) without adding unnecessary indirection.

When the user asks for **Arabic** (Arabic-only OR bilingual including Arabic), follow **every rule below**. These rules solve real React Native / Expo Go Android RTL bugs that otherwise break alignment silently.

---

## 1. Why Standard `I18nManager.forceRTL(true)` Alone Fails

On modern React Native (Android), relying solely on `I18nManager.forceRTL(true)` fails in two major ways:
1. **Expo Go on English/French (LTR) phones:** Expo Go's Android Activity stays LTR even when JS calls `forceRTL(true)`, causing `flexDirection: 'row'` to stay left-to-right and `textAlign: 'left'/'start'` to pin Arabic text to the physical left!
2. **Android `Gravity.START` bug:** Even inside a Yoga `direction: 'rtl'` container, an Android `TextView` running inside an LTR Activity still interprets `Gravity.START` as physical left if the `<Text>` stretches full width.

### The Battle-Tested Fix (Works Identically in Expo Go AND Standalone APKs)

Combine **both** native `I18nManager` (for native Android dialogs & standalone APKs) **and** explicit Yoga `direction: 'rtl'` + `rtlText` styling:

1. **Native RTL bootstrap** (top of `src/i18n/I18nContext.tsx` when Arabic-only or switching to RTL):
   ```ts
   import { I18nManager } from 'react-native';

   try {
     I18nManager.allowRTL(true);
     if (!I18nManager.isRTL) {
       I18nManager.forceRTL(true);
     }
   } catch {
     // ignore on platforms without I18nManager support
   }
   ```
2. **Yoga `direction: 'rtl'` on EVERY layout root & portal boundary:**
   - Root wrapper `<View style={{ flex: 1, direction: 'rtl' }}>` in `src/app/_layout.tsx`
   - Stack `screenOptions.contentStyle: { backgroundColor: colors.background, direction: 'rtl' }`
   - Every screen's `<SafeAreaView style={[styles.safe, { direction: 'rtl' }]}>`
   - **CRITICAL — Every `<Modal>` portal!** React Native `<Modal>` renders in a separate native root view and does **not** inherit `direction: 'rtl'` from the parent tree. Always put `direction: 'rtl'` on the modal's `KeyboardAvoidingView` AND `backdrop` style!
   - Cards (`ClassCard`, `StudentCard`, etc.) and `SearchBar` containers can also declare `direction: 'rtl'` defensively.
   - If using Bottom Tabs (`(tabs)/_layout.tsx`), set `direction: 'rtl'` on BOTH `sceneStyle` AND `tabBarStyle` so tab 0 renders on the physical right (`Right -> Center -> Left`).
3. **The `rtlText` style for all Arabic `<Text>` elements:**
   ```ts
   const RTL_TEXT_STYLE: TextStyle = {
     alignSelf: 'flex-start', // inside direction:'rtl', flex-start === physical RIGHT
     maxWidth: '100%',
     textAlign: 'auto',       // Arabic script draws multi-line lines flush right
     writingDirection: 'rtl',
   };
   ```
   - **Why `alignSelf: 'flex-start'` + `maxWidth: '100%'` + `textAlign: 'auto'`:** Shrink-wrapping the `<Text>` to its natural width and pinning it to Yoga's `flex-start` (physical right inside `direction: 'rtl'`) completely bypasses Android LTR Activity's `Gravity.START` left-pinning bug, while `textAlign: 'auto'` keeps wrapped multi-line Arabic paragraphs right-aligned!
   - **Parent wrapper rule:** Whenever a `<View>` holds right-aligned Arabic `<Text>` children inside a `flexDirection: 'row'` (e.g., card body, header titles, action text wraps), set `alignItems: 'flex-start'` on that `<View>` (never `alignItems: 'stretch'` without `rtlText`).

---

## 2. Directional Helpers in `I18nContext.tsx`

Expose semantic direction tokens from `useI18n()` so components stay clean and readable:

```ts
interface I18nContextValue {
  locale: 'ar' | 'en' | 'fr'; // or single-locale 'ar' if Arabic-only
  isRTL: boolean;
  /** 'row' flows Right->Left when container has direction:'rtl', and Left->Right in 'ltr' */
  row: 'row';
  dir: 'rtl' | 'ltr';
  /** Apply to non-centered Arabic/RTL Text elements */
  rtlText: TextStyle;
  /** Physical alignment for TextInput */
  inputTextAlign: 'right' | 'left';
  writingDirection: 'rtl' | 'ltr';
  /** Forward list chevron: 'chevron-back' (‹) in RTL, 'chevron-forward' (›) in LTR */
  chevronForward: 'chevron-back' | 'chevron-forward';
  /** Header back button icon: 'arrow-forward' (→) in RTL, 'arrow-back' (←) in LTR */
  backIcon: 'arrow-forward' | 'arrow-back';
  t: (key: TranslationKey, params?: Record<string, string | number>) => string;
}
```

### Stack Transitions in RTL
In `src/app/_layout.tsx`, set `animation: 'slide_from_left'` on `<Stack screenOptions={...}>` when `isRTL` is true (forward navigation enters from the left, matching natural RTL mental models; use `'slide_from_right'` in LTR).

### Logical Positioning for FABs & Edges
Always use logical `end` / `start` (e.g., `end: SPACING.xl` on a FAB) instead of `right` / `left`. Inside `direction: 'rtl'`, `end` automatically places the FAB at the **physical bottom-left** (leaving the thumb-friendly right side unobstructed for card titles/content).

---

## 3. LTR Islands Inside Arabic RTL UI

Certain content MUST stay left-to-right even inside an Arabic screen:
- **Phone numbers, codes, emails, URLs, version tags (`v1.0.0`):**
  - Display `<Text>` with `writingDirection: 'ltr'` (keep `rtlText` if you still want the box pinned to the right edge, e.g., `[styles.callNumber, rtlText, { writingDirection: 'ltr' }]`).
  - Phone `<TextInput>` uses `textAlign: inputTextAlign` (aligned right visually) + `writingDirection: 'ltr'` so `+213 612...` doesn't jump its `+` sign to the wrong end.
- **Centered numeric badges** (order numbers, stats): use `textAlign: 'center'` and `fontVariant: ['tabular-nums']` (do NOT attach `rtlText` to centered text).

---

## 4. Arabic & Persian Digit Normalization

Users on Arabic keyboards often enter Eastern Arabic (`٠١٢٣٤٥٦٧٨٩`) or Persian (`۰۱۲۳۴۵۶۷۸۹`) numerals, and Arabic comma (`،`). Always normalize before parsing numbers, dialing phones, or searching SQLite:

```ts
export function normalizeArabicDigits(value: string): string {
  return value
    .replace(/[\u200E\u200F\u202A-\u202E\u2066-\u2069]/g, '') // strip invisible BiDi marks
    .replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x0660))
    .replace(/[۰-۹]/g, (d) => String(d.charCodeAt(0) - 0x06f0));
}
```

When building CSV/Excel paste parsers for Arabic apps, support all 4 delimiters: tab (`\t`), semicolon (`;`), comma (`,`), and Arabic comma (`،`).

---

## 5. Arabic Typography & Translation Dictionary

- **Recommended Arabic font (unless user requests another):** `@expo-google-fonts/cairo` (or Tajawal / IBM Plex Sans Arabic), loading **only 3 weights individually**:
  ```ts
  import { Cairo_400Regular } from '@expo-google-fonts/cairo/400Regular';
  import { Cairo_500Medium } from '@expo-google-fonts/cairo/500Medium';
  import { Cairo_700Bold } from '@expo-google-fonts/cairo/700Bold';
  ```
- **Type-safe `translations.ts`:** Define `export const AR_STRINGS = { ... } as const;` and `export type TranslationKey = keyof typeof AR_STRINGS;`. Use simple `{{param}}` interpolation in `translate(key, params)` — zero heavy i18n library (`i18next` not needed).
- **Dynamic Bilingual Switching (if user asks for both Arabic + English/French):**
  - Persist `locale` in SQLite `app_settings` (`getSetting('app_locale')`).
  - Pass `direction: isRTL ? 'rtl' : 'ltr'` dynamically from `useI18n().dir` onto the root wrapper, screen `SafeAreaView`s, modals, and tab bar so switching languages flips layout **instantly** without requiring an app restart!

---

## 6. Arabic RTL Pre-Flight Checklist

- [ ] `I18nManager.allowRTL(true)` + `forceRTL(true)` wrapped in `try/catch` (for Arabic-only apps)
- [ ] `direction: 'rtl'` on root `_layout.tsx` wrapper and `Stack.screenOptions.contentStyle`
- [ ] `direction: 'rtl'` on every screen's `SafeAreaView`
- [ ] `direction: 'rtl'` on EVERY `<Modal>`'s `KeyboardAvoidingView` and `backdrop`
- [ ] `direction: 'rtl'` on `Tabs.screenOptions.sceneStyle` AND `tabBarStyle` (when tabs are used)
- [ ] `rtlText` applied to non-centered Arabic `<Text>` elements; `alignItems: 'flex-start'` on text column wrappers
- [ ] Directional icons mirrored (`chevron-back` forward, `arrow-forward` back)
- [ ] Phone numbers / codes wrapped with `writingDirection: 'ltr'`
- [ ] `end:` used instead of `right:` for FAB / edge positioning
- [ ] Arabic/Persian numerals & invisible BiDi marks normalized in parsers, search, and dialers
