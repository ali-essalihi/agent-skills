# Color Palettes & Token Rules

Every app in this family uses **one cohesive dark color family** plus **one main accent**. Keeping the background, surfaces, and borders within the same hue family prevents the "rainbow/clown" look and makes the single accent immediately guide the user's eye to the primary action.

## Token Structure (Required for Every App)

Define these CSS custom properties on `:root`:

```css
:root {
  --ink:       /* darkest page background & text color ON accent buttons */
  --plate:     /* slightly darker surface for header, panels, code/tree boxes */
  --card:      /* main elevated card background */
  --card-hi:   /* lighter card background for hover & ghost buttons */
  --line:      /* 2px–3px crisp border color separating surfaces */
  --text:      /* near-white primary text, subtly tinted to match the hue */
  --muted:     /* softer secondary text (contrast >= 4.5:1 on --card and --ink) */
  --accent:    /* single vibrant main accent (primary buttons, h1/brand, highlights) */
  --accent-sh: /* darker shade of --accent for the hard bottom button shadow */
  --shadow:    /* very dark shade of --ink for card & ghost button bottom shadows */
  --ok:        #5ee38a; /* success border / positive state */
  --danger:    #ff5a5f; /* destructive button surface only */
  --danger-sh: #b02a30; /* destructive button hard bottom shadow */
}
```

## Contrast & Usage Rules

- **Text on `--accent` surfaces is always `var(--ink)`** (never white). Pick an `--accent` bright enough that `var(--ink)` on `var(--accent)` easily exceeds **4.5:1** contrast (aim for 7:1+).
- **Errors and validation hints** use `var(--accent)` (amber/yellow) with a `💡` prefix — never red text on a dark background, which is harsh and low-contrast.
- **Success** uses `var(--ok)` (`#5ee38a`) for borders or check indicators, always paired with a `✅` icon or label (never color alone).
- **Danger** (`--danger` / `--danger-sh`) is reserved strictly for destructive buttons (delete/reset) paired with dark `--ink` text and a two-click confirmation.

---

## Proven Ready-to-Use Palettes

### Palette A: Deep Indigo + Amber (Calm Reference / Keyboard Apps)
Best for calm, focused utility, typing, or learning tools.

```css
:root {
  --ink: #15132a;
  --plate: #0f0e1f;
  --card: #232047;
  --card-hi: #2f2b5c;
  --line: #413d78;
  --text: #f5f3ff;
  --muted: #c4c0ea;
  --accent: #ffc857;
  --accent-sh: #b98a1f;
  --shadow: #0c0a1c;
  --ok: #5ee38a;
  --danger: #ff5a5f;
  --danger-sh: #b02a30;
}
/* Page background: flat var(--ink); dialog::backdrop: #050b1ecc */
```

### Palette B: Deep Teal + Warm Folder Yellow (Structured Tools / Workspaces)
Crisp, fresh, high-readability blue-green family paired with warm yellow.

```css
:root {
  --ink: #0d2229;
  --plate: #08171c;
  --card: #15343f;
  --card-hi: #1d4654;
  --line: #2e6678;
  --text: #f0f9fc;
  --muted: #a9d1de;
  --accent: #ffc857;
  --accent-sh: #b98a1f;
  --shadow: #061115;
  --ok: #5ee38a;
  --danger: #ff5a5f;
  --danger-sh: #b02a30;
}
/* Page background: flat var(--ink); dialog::backdrop: #041014cc */
```

### Palette C: Royal Blue + Yellow + Turquoise (Playful Interactive Apps)
Slightly livelier, with a subtle top-left radial glow and optional secondary turquoise accent for playground zones.

```css
:root {
  --ink: #10204b;
  --plate: #0a1530;
  --card: #1b3270;
  --card-hi: #24408d;
  --line: #3a5bb8;
  --text: #f4f7ff;
  --muted: #b9caf5;
  --accent: #ffd23f;
  --accent-sh: #c9a000;
  --secondary: #2ee6d6;
  --secondary-sh: #14a99c;
  --shadow: #081129;
  --ok: #5ee38a;
  --danger: #ff5a5f;
  --danger-sh: #b02a30;
}
/* Page background: radial-gradient(circle at 20% 0%, #1d3a8a, #10204b 65%) fixed; */
```

---

## Designing a New Palette for a New App

When creating a brand-new app, give it its own identity while staying in the same family:

1. Pick one base hue `H` (e.g., forest green `155°`, slate blue `215°`, warm plum `280°`, deep burgundy `340°`, espresso brown `28°`).
2. Derive the dark surfaces from that single hue with low-to-medium saturation:
   - `--shadow`: L ~5%
   - `--plate`: L ~8%
   - `--ink`: L ~11%
   - `--card`: L ~18–21%
   - `--card-hi`: L ~24–27%
   - `--line`: L ~35–42%
   - `--muted`: L ~74–80%
   - `--text`: L ~96–98%
3. Pick **one** high-contrast bright accent (warm yellow `#ffc857`, mint `#4be8b0`, coral-orange `#ff9f5a`, sky `#6ad4ff`, etc.) and darken its lightness by ~20–25% for `--accent-sh`.
4. Verify contrast: `--text` on `--card` >= 7:1, `--muted` on `--card` >= 4.5:1, `--ink` on `--accent` >= 7:1.
