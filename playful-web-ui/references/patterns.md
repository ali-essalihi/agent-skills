# Reusable Vanilla JS & HTML Patterns

Every app stays framework-free, offline-safe (`file://`), and cleanly encapsulated. Copy and adapt only the patterns needed by the current app.

## 1. Minimal `index.html` Skeleton

Keep URLs relative (no leading `/`), declare `lang="fr"`, include a polite `aria-live` region, and put native `<dialog>` elements outside `<main>`.

```html
<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nom de l'application</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <header>
    <span id="hdr-logo" style="font-size:40px" aria-hidden="true">✨</span>
    <b>Nom de l'application</b>
    <button type="button" class="btn s" id="bHome">🏠 Accueil</button>
  </header>

  <div id="live-status" class="sr-only" aria-live="polite" aria-atomic="true"></div>
  <main id="app"></main>

  <!-- Only include if the app has management/admin features (triggered via Ctrl+Shift+G) -->
  <dialog id="adm" aria-labelledby="adm-t"></dialog>

  <script src="data.js"></script>
  <script src="app.js"></script>
</body>
</html>
```

---

## 2. IIFE Core, Escaping, View Renderer & `aria-live`

Wrap all logic in an IIFE with `'use strict'` so nothing leaks onto `window`. Escape any dynamic/user text with `esc()` before inserting into `innerHTML`.

```js
(() => {
  'use strict';

  const $ = s => document.querySelector(s);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;'
  }[c]));

  const app = $('#app');
  const liveEl = $('#live-status');

  function announce(msg) {
    if (liveEl) liveEl.textContent = msg;
  }

  /* Central view renderer: clears page-level key listeners and converts emojis to local SVGs */
  const view = html => {
    window.onkeydown = window.onkeyup = null;
    app.innerHTML = getEmojiImg(html);
  };
```

---

## 3. Offline Twemoji SVG Pipeline (`getEmojiImg`)

Splits HTML strings on tags (`/(<[^>]*>)/`) so attributes and tags are never corrupted, then replaces every matched emoji with `<img class="emoji" ...>` pointing to a local SVG in `assets/emoji/`.

```js
  const TWEMOJI = 'assets/emoji/';
  const EMOJI_RE = /(?:[\uD83C-\uD83E][\uDC00-\uDFFF]|[\u231A\u231B\u2328\u23CF\u23E9-\u23F3\u23F8-\u23FA\u25B6\u25C0\u2600-\u2604\u260E\u2611\u2614\u2615\u2618\u261D\u2620\u2622\u2623\u2626\u262A\u262E\u262F\u2638-\u263A\u2648-\u2653\u265F\u2660\u2663\u2665\u2666\u2668\u267B\u267E\u267F\u2692-\u2697\u2699\u269B\u269C\u26A0\u26A1\u26AA\u26AB\u26B0\u26B1\u26BD\u26BE\u26C4\u26C5\u26CE\u26D4\u26EA\u26F2-\u26F5\u26FA\u26FD\u2702\u2705\u2708-\u270D\u270F\u2712\u2714\u2716\u271D\u2721\u2728\u2733\u2734\u2744\u2747\u274C\u274E\u2753-\u2755\u2757\u2763\u2764\u2795-\u2797\u27A1\u27B0\u27BF\u2B05-\u2B07\u2B1B\u2B1C\u2B50\u2B55])(?:\uD83C[\uDFFB-\uDFFF])?\uFE0F?(?:\u200D(?:[\uD83C-\uD83E][\uDC00-\uDFFF]|[\u2640\u2642\u2695\u2696\u2708\u2764])\uFE0F?)*/g;

  function getEmojiImg(str) {
    return String(str).split(/(<[^>]*>)/).map((part, i) => i % 2 ? part : part.replace(EMOJI_RE, m => {
      let cps = Array.from(m).map(c => c.codePointAt(0).toString(16));
      if (cps.indexOf('200d') < 0) cps = cps.filter(c => c !== 'fe0f');
      return `<img class="emoji" draggable="false" alt="${m}" src="${TWEMOJI}${cps.join('-')}.svg">`;
    })).join('');
  }
```

**Important startup step:** Also convert static emojis placed directly in `index.html` (header logo, header buttons) once on boot:
```js
  document.querySelectorAll('header [id]').forEach(el => {
    el.innerHTML = getEmojiImg(el.textContent);
  });
```
And whenever you write a dynamic hint or status message containing an emoji, pass it through `getEmojiImg()` (escaping user text first!):
```js
  hintEl.innerHTML = getEmojiImg('💡 ' + esc(message));
```

Run `scripts/fetch_emoji.py` once during development to populate `assets/emoji/` with every SVG referenced by the project.

---

## 4. Data-Driven Content (`data.js`)

Separate content from UI logic in `data.js` so adding an item means adding one plain object:

```js
/* Content table: adding an item = adding one object here */
window.APP_DATA = {
  items: [
    { id: 'item-1', title: 'Exemple', icon: '📌', description: 'Texte simple en français.' }
  ]
};
```

---

## 5. Versioned State Persistence (`localStorage` + Optional Host Bridge)

Always version stored state (`{ v: 1, ... }`) and guard `localStorage` inside `try/catch` (private browsing or restricted file contexts can throw):

```js
  const STORAGE_KEY = 'my_app_state';
  let S = { v: 1, items: [] };

  function loadState() {
    try {
      const raw = JSON.parse(localStorage.getItem(STORAGE_KEY));
      if (raw && raw.v === 1) return raw;
    } catch (e) {}
    return null;
  }

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(S));
    } catch (e) {}
  }
```

If the app is later embedded inside a local HTTP server, Eel, or Tauri host, wrap `loadState` / `saveState` in a small async `Bridge` object that tries the host API first and falls back seamlessly to `localStorage` so `file://` preview keeps working unchanged.

---

## 6. Management / Admin Modal (`Ctrl+Shift+G`)

Whenever an app requires management, configuration, import/export, or admin CRUD actions, put them inside a native `<dialog id="adm" aria-labelledby="adm-t">` triggered by **`Ctrl+Shift+G`**.

Key behaviors:
- Uses `e.code === 'KeyG'` (layout-independent) with `e.ctrlKey && e.shiftKey && !e.altKey && !e.metaKey` and `e.preventDefault()`.
- Saves and pauses any active `window.onkeydown` / `window.onkeyup` handlers while the dialog is open, restoring them on `close` unless an action inside the modal navigated away.
- Closes on `Esc` (native `<dialog>`) AND has a visible « Fermer » button.
- Destructive buttons inside the modal use **two-click confirmation** (no `window.confirm()`).

```js
  const adm = $('#adm');
  let admKeys = null;
  let admNavigated = false;

  function admRender() {
    adm.innerHTML = getEmojiImg(`
      <h2 id="adm-t">⚙️ Gestion</h2>
      <div class="mrow">
        <div>
          <b>Élément exemple</b><br>
          <small>Détails secondaires</small>
        </div>
        <div class="mrow-actions">
          <button type="button" class="btn danger" data-del="1">🗑️ Supprimer</button>
        </div>
      </div>
      <div style="margin-top:14px">
        <button type="button" class="btn" id="adm-add">➕ Ajouter</button>
        <button type="button" class="btn ghost" id="adm-close">Fermer</button>
      </div>
      <p><small>Raccourci clavier : <span class="kb">Ctrl</span> + <span class="kb">Maj</span> + <span class="kb">G</span></small></p>
    `);

    /* Two-click destructive confirmation */
    adm.querySelectorAll('[data-del]').forEach(btn => {
      btn.onclick = () => {
        if (!btn.dataset.arm) {
          btn.dataset.arm = '1';
          btn.innerHTML = getEmojiImg('⚠️ Sûr ? Clique encore');
          return;
        }
        const id = btn.dataset.del;
        /* Perform deletion, saveState(), re-render */
        admRender();
      };
    });

    $('#adm-close').onclick = () => adm.close();
  }

  function admOpen() {
    if (!adm) return;
    if (adm.open) return adm.close();
    admKeys = [window.onkeydown, window.onkeyup];
    admNavigated = false;
    window.onkeydown = window.onkeyup = null;
    admRender();
    adm.showModal();
  }

  if (adm) {
    adm.addEventListener('close', () => {
      if (!admNavigated && admKeys) [window.onkeydown, window.onkeyup] = admKeys;
      admKeys = null;
    });

    document.addEventListener('keydown', e => {
      if (e.ctrlKey && e.shiftKey && !e.altKey && !e.metaKey && e.code === 'KeyG') {
        e.preventDefault();
        admOpen();
      }
    });
  }
```

---

## 7. Optional Polish Helpers

- **Offline Confetti** (only if `js/lib/confetti.browser.min.js` was included):
  ```js
  if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    try { confetti({ particleCount: 140, spread: 80, origin: { y: 0.6 } }); } catch (e) {}
  }
  ```
- **Kiosk / Classroom Right-Click Guard** (include only when building a controlled classroom/kiosk app where accidental context menus distract beginners):
  ```js
  document.addEventListener('contextmenu', e => e.preventDefault());
  ```
