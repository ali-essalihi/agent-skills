# UI Rules, Design System Tokens & Reusable Components

This reference defines the **layout, spacing, radius, interaction, and component rules**. Do **not** copy any specific app's colors or font blindly — always choose colors, theme mood, and typography based on the user's discovery answers, while applying these structural UI rules consistently.

---

## 1. Design Tokens (`src/theme/typography.ts` & `src/theme/colors.ts`)

### Spacing & Radius Rhythm (`src/theme/typography.ts`)
Keep the exact 4pt spacing scale and rounded card geometry:

```ts
export const FONTS = {
  regular: '<Font>_400Regular', // or system font if user prefers default
  medium: '<Font>_500Medium',
  bold: '<Font>_700Bold',
} as const;

export const SPACING = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
} as const;

export const RADIUS = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  full: 999,
} as const;
```

### Semantic Color Contract (`src/theme/colors.ts`)
Regardless of the chosen brand palette, always structure `ThemeColors` semantically with both `LIGHT_COLORS` and `DARK_COLORS` (and a soft tint companion for every accent color so icon boxes, badges, and pills stay harmonious in both light and dark modes):

| Token | Purpose |
|---|---|
| `background` | Screen canvas (subtle cool/warm tint in light mode; deep slate/charcoal in dark mode — avoid pure `#000000` canvas) |
| `surface` | Elevated cards, inputs, modals, bottom sheets (`#FFFFFF` in light; lifted dark surface in dark) |
| `surfaceSecondary` | Subtle nested chips, secondary icon buttons, cancel buttons |
| `primary` / `primarySoft` / `primaryText` | Main brand action, FAB, active tab, primary buttons (`primaryText` must maintain `>= 4.5:1` contrast against `primary` in BOTH light and dark modes) |
| `accent` / `accentSoft` | Secondary highlight (e.g., bulk actions, category tags, secondary CTAs) |
| `success` / `successSoft` / `successText` | Positive actions / offline trust banners (or domain-specific token like `call`/`callSoft`) |
| `danger` / `dangerSoft` | Destructive actions, delete icons, validation errors, danger zone card border |
| `warning` / `warningSoft` | Non-blocking warnings (e.g., duplicate skipped notices) |
| `text` / `textSecondary` / `textMuted` | 3-tier readable text hierarchy |
| `border` | 1px crisp card/input/divider outlines (prefer crisp 1px borders over heavy drop shadows) |
| `overlay` | Modal backdrop (`rgba(15, 23, 42, 0.5)` light / `rgba(0, 0, 0, 0.7)` dark) |
| `tabBar` / `shadow` | Optional tab bar surface and subtle shadow tint |

### Persisted Theme Context (`src/theme/ThemeContext.tsx`)
- Support `ThemeMode = 'system' | 'light' | 'dark'`.
- Read initial value synchronously from SQLite (`getSetting('theme_mode')`) inside `useState(readSavedThemeMode)` so there is zero flash on startup.
- Compute `isDark = mode === 'dark' || (mode === 'system' && systemScheme === 'dark')`.
- Persist changes via `setSetting('theme_mode', next)`.

---

## 2. Layout & Typography Rules

- **Screen container:** Always wrap screens in `<SafeAreaView style={{ flex: 1, backgroundColor: colors.background }} edges={['top']}>` (or `['top', 'bottom']` for stack detail screens without a tab bar).
- **Horizontal screen gutter:** `SPACING.lg` (`16px`) consistently across headers, search bars, action rows, and list content.
- **Typography scale:**
  - App / Primary Screen Header Title: `22–24px` Bold (`lineHeight: 30–32`)
  - Detail Screen Header Title: `19px` Bold (`lineHeight: 26`, `numberOfLines={1}`)
  - Modal / Sheet Title: `18–21px` Bold
  - Card Title: `15–16px` Bold (`lineHeight: 22–24`, `numberOfLines={1}`)
  - Body / Input text: `14–15px` Regular
  - Section Labels (Settings): `13px` Bold (`colors.textSecondary`, `marginTop: 16`, `marginBottom: 8`, `paddingHorizontal: 4`)
  - Subtitles / Hints / Badges / Tab Labels: `11–13px` Regular/Medium/Bold
  - Tabular numbers: Add `fontVariant: ['tabular-nums']` on numeric badges/counters so numbers align cleanly.
- **Touch targets & spacing:**
  - All primary buttons and inputs: `minHeight: 44–48px`.
  - Small icon buttons (`34–42px` square with `RADIUS.md` or `RADIUS.sm + 2`): always add `hitSlop={8}` or `hitSlop={10}`.
  - Inside interactive cards with inline edit/delete buttons, call `e.stopPropagation()` on inline button presses.
- **List polish:**
  - `FlatList` uses `keyboardShouldPersistTaps="handled"`, `showsVerticalScrollIndicator={false}`, and generous bottom padding (`paddingBottom: 96` when a FAB is present, `SPACING.xxl` otherwise).
  - When the list is empty, apply `contentContainerStyle={[styles.listContent, items.length === 0 && { flexGrow: 1, justifyContent: 'center' }]}` so `EmptyState` centers vertically.
- **Floating Action Button (FAB):**
  - `58x58`, `borderRadius: 29`, `position: 'absolute'`, `bottom: SPACING.xl`, **`end: SPACING.xl`** (logical `end` automatically places it bottom-right in LTR and bottom-left in RTL!), `elevation: 5`, soft shadow.
- **Subtle, calm motion:**
  - Use `PressableScale` (`scaleTo = 0.975`, `90ms` timing in, spring out with `speed: 24, bounciness: 4`, `useNativeDriver: true`, `opacity: disabled ? 0.55 : 1`) on cards, action buttons, segmented buttons, and FABs.
  - Use `LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut)` before list add/delete mutations. No heavy animation libraries needed.

---

## 3. Core Component Blueprints (`src/components/`)

Build clean, self-contained components following these exact patterns:

1. **`PressableScale.tsx`**
   - Wraps `Animated.createAnimatedComponent(Pressable)` with native-driver scale feedback and disabled opacity (`0.55`).
2. **`SearchBar.tsx`**
   - Single-row pill/rounded bar: `height: 48`, `borderRadius: RADIUS.lg`, `borderWidth: 1`, `backgroundColor: colors.surface`, `paddingHorizontal: SPACING.md`.
   - Leading search icon (`20px`, `colors.textMuted`), flexible `TextInput` (`autoCorrect={false}`, `returnKeyType="search"`), and trailing clear (`close-circle`) button with `hitSlop={10}` when `value.length > 0`.
3. **`EmptyState.tsx`**
   - Centered layout (`paddingHorizontal: 24`, `paddingVertical: 48`), `72x72` circular icon container (`colors.primarySoft`), bold `18px` title, muted `14px` subtitle (`maxWidth: 300`, `lineHeight: 22`), and optional primary + secondary action buttons (`flexWrap: 'wrap'`, `gap: SPACING.sm`).
4. **List Cards (`<Entity>Card.tsx`)**
   - `borderRadius: RADIUS.lg`, `borderWidth: 1`, `backgroundColor: colors.surface`, `borderColor: colors.border`, `padding: 12–14`, `marginBottom: 10–12`, subtle `elevation: 1`.
   - Anatomy: Leading `44–46px` rounded icon/badge box (`RADIUS.md`, `colors.primarySoft`) -> flexible middle column (`flex: 1`, bold title + metadata pill badges) -> trailing quick actions or status indicator + forward chevron.
5. **Settings Screen Cards & Controls**
   - Group related settings inside `borderRadius: RADIUS.lg`, `borderWidth: 1`, `padding: SPACING.lg` cards under muted section titles.
   - Use hairline dividers (`height: StyleSheet.hairlineWidth`, `marginVertical: SPACING.lg`) between action rows inside the same card.
   - **Theme selector:** 3-option segmented control (`System` / `Light` / `Dark`) inside a `colors.background` track (`borderRadius: RADIUS.md`, `padding: 4`, `gap: 4`) where the active segment fills with `colors.primary` and `colors.primaryText`.
   - **Action rows:** `44x44` soft-tinted icon box (`RADIUS.md`) + title (`15px` Bold) + subtitle (`12px` Regular) + `ActivityIndicator` spinner while async actions (export/import) run.
   - **Danger Zone card:** Red section title (`colors.danger`), subtle red border (`colors.dangerSoft`), disabled automatically when there is no data to wipe.
6. **Centered Form Modals (`<Entity>FormModal.tsx`)**
   - `<Modal transparent animationType="fade" statusBarTranslucent onRequestClose={onClose}>`
   - Wrap backdrop in `<KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : 'height'} style={{ flex: 1 }}>`.
   - Backdrop dismisses on press; inner card (`width: '100%'`, `maxWidth: 420`, `borderRadius: RADIUS.xl`, `padding: SPACING.xl`) stops propagation.
   - Inline field validation errors shown right beneath the field with red border (`colors.danger`) and cleared as the user types.
   - Dual equal-width footer buttons (`Cancel` in `surfaceSecondary`, `Save` in `primary`).
7. **Bottom Sheets (`<Entity>DetailSheet.tsx` / Bulk Import Sheets)**
   - `<Modal transparent animationType="slide" statusBarTranslucent onRequestClose={onClose}>`
   - Backdrop uses `justifyContent: 'flex-end'`.
   - Sheet has `borderTopLeftRadius: 24`, `borderTopRightRadius: 24`, `borderTopWidth: 1`, top drag handle (`40x4`, `borderRadius: 2`, centered), safe-area bottom padding (`Math.max(insets.bottom, SPACING.lg) + SPACING.sm`), and `maxHeight: '88%'` for scrollable/textarea sheets.
8. **`ConfirmDialog.tsx` (with Optional Mandatory Checkbox)**
   - Centered fade modal (`maxWidth: 380`, `borderRadius: RADIUS.xl`, `padding: SPACING.xl`), centered `48x48` soft-tinted circular icon, title, message.
   - Supports **2 buttons side-by-side** or **3+ buttons stacked vertically** (`buttons.length > 2`).
   - Supports `checkboxLabel` + per-button `requiresCheckbox: true` — resets `checked` to `false` every time the modal opens, keeping destructive "Reset All Data" buttons disabled until the user explicitly ticks the confirmation box.

---

## 4. Opt-In Bottom Tabs Pattern (`src/app/(tabs)/_layout.tsx`)

> **CRITICAL:** Use this tab layout **ONLY** if the user explicitly asks for bottom tabs or selects tabs during the pre-code discovery interview. Otherwise use a clean root `<Stack>` without `(tabs)/`.

When bottom tabs are requested, follow this clean, safe-area-aware tab bar style:

```tsx
import Ionicons from '@expo/vector-icons/Ionicons';
import { Tabs } from 'expo-router';
import React from 'react';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useTheme } from '@/theme/ThemeContext';
import { FONTS } from '@/theme/typography';

export default function TabsLayout() {
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();

  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        sceneStyle: { backgroundColor: colors.background }, // add direction: 'rtl' if RTL
        tabBarActiveTintColor: colors.primary,
        tabBarInactiveTintColor: colors.textMuted,
        tabBarStyle: {
          // add direction: 'rtl' if RTL
          backgroundColor: colors.tabBar,
          borderTopColor: colors.border,
          borderTopWidth: 1,
          height: 60 + insets.bottom,
          paddingBottom: Math.max(insets.bottom, 6),
          paddingTop: 6,
        },
        tabBarLabelStyle: {
          fontFamily: FONTS.medium,
          fontSize: 12,
        },
      }}
    >
      {/* Use filled Ionicons when focused, '-outline' variant when unfocused */}
    </Tabs>
  );
}
```

- Always use `useSafeAreaInsets()` so the tab bar clears Android gesture navigation bars and iOS home indicators cleanly (`height: 60 + insets.bottom`, `paddingBottom: Math.max(insets.bottom, 6)`).
- Pair focused/unfocused icons (`'home'` / `'home-outline'`, `'search'` / `'search-outline'`, `'settings'` / `'settings-outline'`).
