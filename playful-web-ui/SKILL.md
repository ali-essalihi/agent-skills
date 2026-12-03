---
name: playful-web-ui
description: >
  Design system, reusable UI components, offline Twemoji SVG pipeline, local typography, and vanilla HTML/CSS/JS architecture for building consistent, playful-yet-educational web applications. Use this skill whenever the user wants to create, style, redesign, or prototype a web app, interactive tool, static website, classroom utility, or desktop webview frontend in their signature visual style (rounded cards, pressable pill buttons with hard bottom shadows, dark single-accent palettes, Fredoka + Nunito fonts, offline Twemoji SVG icons, French UI tone, Ctrl+Shift+G management modal) — even if they just say "build a web app", "make an HTML tool", "keep it consistent with my other apps", or "add a management panel".
---

# Playful Web UI — Consistent Offline Design System & App Architecture

Use this skill to give every new web app the same cohesive, tactile, calm, educational look-and-feel and clean vanilla architecture.

## 1. Visual & Architectural Identity

**Style in one sentence:** Playful yet calm and readable — big rounded shapes, thick borders, pressable pill buttons with a hard bottom shadow, generous typography, local Twemoji SVG icons instead of bitmap images or icon fonts, a dark background, and **one cohesive color family per app**.

### Why the hard rules exist
- **Plain HTML + CSS + JavaScript only** (no framework, no build step, no CDN, no runtime network request): every app must open cleanly by double-clicking `index.html` (`file://`) on any machine, even completely offline.
- **Relative URLs only** (never a leading `/`): ensures the app works identically on `file://`, on a local server, or hosted under a sub-path like `https://site.com/my-app/`.
- **Local fonts & local Twemoji SVGs**: system fonts and OS emojis vary wildly across Windows 7/10/11, macOS, and Linux. Bundling Fredoka + Nunito `.ttf` files and local Twemoji `.svg` assets guarantees pixel-consistent rendering everywhere offline.
- **Calm motion**: keep animation limited to tactile hover/press feedback, `<dialog>` opening (`pop`), and deliberate target pulses. Avoid flashy idle animations, and skip sound effects unless explicitly requested.
- **Clean vanilla JS**: wrap code in an IIFE (`(() => { 'use strict'; ... })()`) with zero global leaks, zero console errors, HTML escaping (`esc()`) before any `innerHTML` write, and a data-driven `data.js` table so adding content means adding one object.
- **French UI by default** (unless the user explicitly asks for another language): address the user with « tu », use short everyday words, start primary/action buttons with an emoji (`➕`, `🚀`, `⬅`, `🔁`, `🗑️`) while keeping ghost buttons plain text, and phrase errors constructively with `💡` (say what to do next, never scold). Keep code comments in English.

## 2. Quick Workflow for Building a New App

Follow this order so assets, styles, emojis, and logic stay consistent from the start:

1. **Copy local fonts (and optional confetti) into the project:**
   Run the bundled helper script from this skill directory:
   ```bash
   python <skill-dir>/scripts/init_assets.py <target-web-dir>
   # Add --with-confetti only if the app celebrates completions with confetti
   python <skill-dir>/scripts/init_assets.py <target-web-dir> --with-confetti
   ```
   This copies `assets/fonts/Fredoka/` and `assets/fonts/Nunito/` (and optionally `js/lib/confetti.browser.min.js`) using the exact relative paths expected by the CSS.

2. **Choose or design a single-accent dark palette:**
   Read [references/palettes.md](references/palettes.md) to pick an existing palette or craft a fresh one following the exact token set (`--ink`, `--plate`, `--card`, `--card-hi`, `--line`, `--text`, `--muted`, `--accent`, `--accent-sh`, `--shadow`, plus `--ok` `#5ee38a` and `--danger` `#ff5a5f`/`#b02a30`). Never mix multiple competing bright accents.

3. **Assemble CSS from the component specs:**
   Read [references/components.md](references/components.md) for the exact `@font-face` declarations, base reset, typography scale, pressable `.btn` variants, `.card`, clickable `.kc`/`.tile` cards with `@media (hover:hover)` lift, `.chip` & `.status-pill`, white-field inputs inside `<label>`, native `<dialog>`, keycaps, step cards, trees, checklists, playground stage, and `@media print`.

4. **Implement JS logic using the standard patterns:**
   Read [references/patterns.md](references/patterns.md) for:
   - The IIFE app skeleton, `esc()` sanitizer, and `view()` renderer
   - The `getEmojiImg()` Twemoji SVG converter (HTML-tag-safe)
   - Versioned `localStorage` persistence (`{ v: 1, ... }`) inside `try/catch` (plus optional `Bridge` adapter when backed by Eel/Tauri/local HTTP)
   - The **`Ctrl+Shift+G` Management `<dialog>`** pattern (use this whenever the user asks for management, settings, admin tools, or CRUD controls)
   - Two-click destructive confirmation (`⚠️ Sûr ? Clique encore`)
   - `aria-live="polite"` feedback announcements

5. **Download all used Twemoji SVGs once at dev time:**
   After writing the HTML, CSS, `data.js`, and `app.js`, run the bundled scanner so every emoji used anywhere in the project is saved locally under `<target-web-dir>/assets/emoji/`:
   ```bash
   python <skill-dir>/scripts/fetch_emoji.py --src <target-web-dir> --out <target-web-dir>/assets/emoji
   ```
   You can verify zero missing SVGs afterward with `--check` (exits non-zero if anything is missing). Remember to pass static header/button emojis through `getEmojiImg()` on startup as well, so zero native emojis slip through.

## 3. Core Design Guardrails (At a Glance)

- **Typography**:
  - **Fredoka** (`500`, `700`): `h1` (`38–40px`), `h2` (`26–30px`), `h3` (`22px`), `.btn` (`20–22px`, small `.s` `18px`), header brand `<b>` (`24–25px`), big character/icon displays.
  - **Nunito** (`600`, `800`): body (`600 19–20px/1.5`), hints/chips/labels (`800`), small text never below `15px`.
- **Contrast & Semantics**:
  - Text on an accent-colored surface is always the dark ink color (`var(--ink)`), never white. Maintain `>= 4.5:1` contrast everywhere.
  - Show validation/error hints as an amber/accent `.hint` line (`💡 ...`), never red text on a dark background.
  - Reserve `#ff5a5f` (shadow `#b02a30`) strictly for destructive `.btn.danger` buttons, always guarded by a two-click confirmation.
- **Hover & Press**:
  - Gate all `:hover` styles inside `@media (hover:hover)` so touch devices do not get stuck states.
  - Clickable tiles/cards lift (`translateY(-3px)`), lighten surface (`var(--card-hi)`), highlight border/content in the accent color, and deepen their hard shadow (`0.12s` transition).
  - Pressable buttons sink on `:active` (`translateY(3px)` with bottom shadow shrinking from `4px` to `1px`).
- **Management / Admin UI**:
  - Whenever an app needs management, configuration, or administration features, place them inside a native `<dialog>` opened via **`Ctrl+Shift+G`** (`e.ctrlKey && e.shiftKey && !e.altKey && !e.metaKey && e.code === 'KeyG'`, calling `e.preventDefault()`). Show the shortcut hint inside the dialog using `.kb` keycaps, pause any page-level `window.onkeydown`/`onkeyup` handlers while open, restore them on `close`, and always provide a visible « Fermer » button alongside `Esc`.
  - Only add a visible header button for the management modal if the user explicitly wants one visible to end-users; otherwise keeping it on `Ctrl+Shift+G` keeps the main interface calm and uncluttered.

## 4. Accessibility Checklist (Verify Before Finishing)

- [ ] Visible `:focus-visible` ring (`outline: 4px solid #fff; outline-offset: 3px`) on every interactive element
- [ ] All click/tap targets `>= 44px` (`min-height: 44px`)
- [ ] Contrast `>= 4.5:1` for text (dark `--ink` text on accent surfaces)
- [ ] Semantic `<button type="button">` / `<a>` elements (never clickable `<div>`s), with French `aria-label` whenever icon/text alone is insufficient
- [ ] `<div id="live-status" class="sr-only" aria-live="polite" aria-atomic="true"></div>` for dynamic status/feedback announcements
- [ ] Native `<dialog>` uses `showModal()` / `close()`, `aria-labelledby`, closes on `Esc`, and has a visible « Fermer » button
- [ ] `@media (prefers-reduced-motion: reduce)` disables all animations and transitions; smooth scroll only under `@media (prefers-reduced-motion: no-preference)`
- [ ] State is never communicated by color alone (pair with icons, text, or borders)
- [ ] `@media print` stylesheet included whenever the app has a printable result, summary, or certificate view

## 5. Bundled Resources

| Resource | When to read / run |
|---|---|
| [references/palettes.md](references/palettes.md) | Picking or creating the app's dark single-accent color tokens |
| [references/components.md](references/components.md) | Copying exact CSS for fonts, layout, buttons, cards, dialogs, trees, checklists, keycaps, print |
| [references/patterns.md](references/patterns.md) | Implementing IIFE scaffold, `getEmojiImg()`, `esc()`, `localStorage`/Bridge, `Ctrl+Shift+G` modal, two-click delete |
| `scripts/init_assets.py` | Copying bundled Fredoka + Nunito fonts (and optional `confetti.browser.min.js`) into a new project |
| `scripts/fetch_emoji.py` | Scanning source files for emojis and downloading missing Twemoji SVGs locally into `assets/emoji/` |
| `assets/fonts/` | Local Fredoka (500, 700) & Nunito (600, 800) `.ttf` files + OFL licenses |
| `assets/js/lib/confetti.browser.min.js` | Optional offline confetti library (10 KB) |
