# Component CSS Reference

Copy the base blocks into `style.css`, then include only the component blocks the app actually uses. Always adapt `:root` to the app's chosen palette (see `palettes.md`).

## Table of Contents
1. [Local Fonts & Base Reset](#1-local-fonts--base-reset)
2. [Header, Main & Accessibility Helpers](#2-header-main--accessibility-helpers)
3. [Twemoji Inline SVG Sizing](#3-twemoji-inline-svg-sizing)
4. [Pressable Pill Buttons](#4-pressable-pill-buttons)
5. [Cards & Clickable Tiles / Key Cards](#5-cards--clickable-tiles--key-cards)
6. [Chips, Status Pills & Banners](#6-chips-status-pills--banners)
7. [Inputs, Selects & Labels](#7-inputs-selects--labels)
8. [Native Dialog](#8-native-dialog)
9. [Hints, Keycaps & Step Cards](#9-hints-keycaps--step-cards)
10. [Decorated Tree, Checklists & Playground Stage](#10-decorated-tree-checklists--playground-stage)
11. [Reduced Motion & Print Stylesheet](#11-reduced-motion--print-stylesheet)

---

## 1. Local Fonts & Base Reset

Relative URLs only (no leading `/`) so fonts load on `file://` and sub-paths.

```css
/* ---------- Local offline fonts ---------- */
@font-face{font-family:"Fredoka";font-weight:500;font-style:normal;font-display:swap;src:url("assets/fonts/Fredoka/static/Fredoka-Medium.ttf") format("truetype")}
@font-face{font-family:"Fredoka";font-weight:700;font-style:normal;font-display:swap;src:url("assets/fonts/Fredoka/static/Fredoka-Bold.ttf") format("truetype")}
@font-face{font-family:"Nunito";font-weight:600;font-style:normal;font-display:swap;src:url("assets/fonts/Nunito/static/Nunito-SemiBold.ttf") format("truetype")}
@font-face{font-family:"Nunito";font-weight:800;font-style:normal;font-display:swap;src:url("assets/fonts/Nunito/static/Nunito-ExtraBold.ttf") format("truetype")}

*{box-sizing:border-box}
html{scroll-behavior:auto}
@media (prefers-reduced-motion:no-preference){html{scroll-behavior:smooth}}

body{
  margin:0;
  font:600 19px/1.5 "Nunito",sans-serif;
  color:var(--text);
  min-height:100vh;
  background:var(--ink);
}

h1,h2,h3,.btn,header b{font-family:"Fredoka",sans-serif;margin:.2em 0}
h1{font-size:38px;line-height:1.15;font-weight:700;color:var(--accent)}
h2{font-size:27px;line-height:1.2;font-weight:700}
h3{font-size:22px;line-height:1.25;font-weight:700}
small{font-size:16px;color:var(--muted)} /* never smaller than 15px */
```

---

## 2. Header, Main & Accessibility Helpers

Simple non-sticky header: emoji logo + accent brand `<b>` + optional small action buttons. Centered `main` container (`max-width: 1000px`).

```css
header{
  display:flex;
  gap:10px;
  align-items:center;
  padding:10px 20px;
  background:var(--plate);
  border-bottom:2px solid var(--line);
  flex-wrap:wrap;
}
header b{
  flex:1;
  font-size:25px;
  color:var(--accent);
  min-width:200px;
}

main{
  max-width:1000px;
  margin:20px auto;
  padding:0 16px 40px;
}

:focus-visible{
  outline:4px solid #fff;
  outline-offset:3px;
}

.sr-only{
  position:absolute;
  width:1px;
  height:1px;
  margin:-1px;
  padding:0;
  overflow:hidden;
  clip:rect(0 0 0 0);
  white-space:nowrap;
  border:0;
}
```

---

## 3. Twemoji Inline SVG Sizing

Every emoji rendered by `getEmojiImg()` becomes `<img class="emoji" ...>`, scaling seamlessly with its parent `font-size`.

```css
img.emoji{
  display:inline-block;
  width:1em;
  height:1em;
  vertical-align:-0.12em;
  pointer-events:none;
  border:none;
  margin:0;
  padding:0;
  background:none;
  box-shadow:none;
  max-width:none;
  user-select:none;
  -webkit-user-drag:none;
}
```

---

## 4. Pressable Pill Buttons

Fully rounded (`40px`), `min-height: 44px`, tactile hard bottom shadow that compresses on `:active`.

```css
.btn{
  display:inline-flex;
  align-items:center;
  justify-content:center;
  gap:8px;
  font-family:"Fredoka",sans-serif;
  font-size:20px;
  font-weight:700;
  padding:9px 22px;
  min-height:44px;
  border:0;
  border-radius:40px;
  background:var(--accent);
  color:var(--ink);
  cursor:pointer;
  text-decoration:none;
  box-shadow:0 4px 0 var(--accent-sh);
  margin:4px 4px 8px;
  transition:transform .12s,filter .12s,box-shadow .12s;
}
.btn:active:not(:disabled){
  transform:translateY(3px);
  box-shadow:0 1px 0 var(--accent-sh);
}
.btn.ghost,.btn.s{
  background:var(--card-hi);
  color:var(--text);
  border:2px solid var(--line);
  box-shadow:0 4px 0 var(--shadow);
}
.btn.ghost:active:not(:disabled),.btn.s:active:not(:disabled){
  transform:translateY(3px);
  box-shadow:0 1px 0 var(--shadow);
}
.btn.s{
  font-size:18px;
  padding:8px 18px;
}
.btn.danger{
  background:var(--danger);
  color:var(--ink);
  box-shadow:0 5px 0 var(--danger-sh);
  font-size:18px;
  padding:8px 18px;
}
.btn.danger:active:not(:disabled){
  transform:translateY(3px);
  box-shadow:0 1px 0 var(--danger-sh);
}
.btn:disabled{
  opacity:.42;
  cursor:not-allowed;
}
@media (hover:hover){
  .btn:hover:not(:disabled){filter:brightness(1.08)}
}
```

---

## 5. Cards & Clickable Tiles / Key Cards

### Surface Card
```css
.card{
  background:var(--card);
  border-radius:24px;
  padding:22px;
  margin-bottom:16px;
  border:3px solid var(--line);
}
.card.accent{border-color:var(--accent)}
.card.ok{border-color:var(--ok)}
```

### Compact Clickable Character / Key Card (`.kc`)
Always use a real `<button type="button">`. Hover lifts, lightens surface, highlights border & character in accent color, and deepens the hard shadow.

```css
.grid{
  display:grid;
  grid-template-columns:repeat(auto-fill,minmax(112px,1fr));
  gap:12px;
}
.kc{
  display:flex;
  flex-direction:column;
  align-items:center;
  justify-content:center;
  gap:2px;
  min-height:96px;
  padding:8px 6px;
  font:inherit;
  color:var(--text);
  text-align:center;
  cursor:pointer;
  background:var(--card);
  border:2px solid var(--line);
  border-radius:16px;
  box-shadow:0 4px 0 var(--shadow);
  transition:transform .12s,background-color .12s,border-color .12s,box-shadow .12s;
}
.kc .ch{font:700 36px/1.1 "Fredoka",sans-serif}
@media (hover:hover){
  .kc:hover:not(:disabled){
    transform:translateY(-3px);
    background:var(--card-hi);
    border-color:var(--accent);
    box-shadow:0 7px 0 var(--shadow);
  }
  .kc:hover:not(:disabled) .ch{color:var(--accent)}
}
.kc:active:not(:disabled){transform:translateY(2px);box-shadow:0 1px 0 var(--shadow)}
.kc:focus-visible{border-color:var(--accent)}
```

### Medium Feature / Item Tile Grid (`.tiles`)
For larger clickable cards (modules, tools, categories, entries).

```css
.tiles{
  display:grid;
  grid-template-columns:repeat(auto-fill,minmax(270px,1fr));
  gap:14px;
  margin-bottom:28px;
}
.tile{
  display:flex;
  flex-direction:column;
  align-items:center;
  justify-content:space-between;
  gap:6px;
  width:100%;
  font:inherit;
  color:var(--text);
  cursor:pointer;
  text-align:center;
  margin:0;
  box-shadow:0 5px 0 var(--shadow);
  transition:transform .12s,background-color .12s,border-color .12s,box-shadow .12s;
}
.tile.ok{border-color:var(--ok)}
.tile.lock,.tile:disabled{opacity:.4;cursor:not-allowed}
@media (hover:hover){
  .tile:not(.lock):not(:disabled):hover{
    transform:translateY(-3px);
    background:var(--card-hi);
    border-color:var(--accent);
    box-shadow:0 8px 0 var(--shadow);
  }
}
.tile:not(.lock):not(:disabled):active{
  transform:translateY(2px);
  box-shadow:0 2px 0 var(--shadow);
}
```

### Sections
Use `h2` + one muted intro paragraph (`max-width: 70ch; color: var(--muted)`) + grid, with `margin-bottom: 38px`. Avoid sticky nav bars or cluttered top filter strips unless requested.

---

## 6. Chips, Status Pills & Banners

```css
.chip{
  display:inline-flex;
  align-items:center;
  gap:6px;
  background:var(--plate);
  border:2px solid var(--line);
  border-radius:30px;
  padding:6px 16px;
  margin:4px;
  font-weight:800;
}
.chip.on{
  background:var(--accent);
  color:var(--ink);
  border-color:var(--accent-sh);
}

.status-pill{
  display:inline-flex;
  align-items:center;
  gap:8px;
  padding:8px 18px;
  border-radius:30px;
  background:var(--plate);
  border:2px solid var(--line);
  font:700 20px "Fredoka",sans-serif;
  color:var(--accent);
  margin:6px 0;
}
.status-pill.ready{
  background:var(--accent);
  color:var(--ink);
  border-color:var(--accent-sh);
}

.env-banner{
  max-width:1000px;
  margin:12px auto 0;
  padding:12px 18px;
  border-radius:16px;
  background:var(--plate);
  border:3px solid var(--accent);
  color:var(--accent);
  font-weight:800;
  font-size:18px;
}
```

---

## 7. Inputs, Selects & Labels

Always crisp white background with dark `var(--ink)` text on the dark UI, wrapped inside a `<label>`.

```css
label{
  display:block;
  font-weight:800;
  margin:8px 0;
}
input,select,textarea{
  font:inherit;
  padding:10px 14px;
  border-radius:14px;
  border:3px solid var(--line);
  width:100%;
  margin:4px 0;
  background:#fff;
  color:var(--ink);
  min-height:44px;
}
input:focus-visible,select:focus-visible,textarea:focus-visible{
  outline:4px solid #fff;
}
```

---

## 8. Native Dialog

Use native `<dialog>` with `showModal()` / `close()`, `aria-labelledby`, `Esc` support, and an explicit « Fermer » button.

```css
dialog{
  width:min(680px,94vw);
  max-height:90vh;
  overflow:auto;
  padding:22px;
  color:var(--text);
  background:var(--card);
  border:3px solid var(--line);
  border-radius:24px;
}
dialog::backdrop{background:#041014cc}
dialog[open]{animation:pop .18s ease-out}
@keyframes pop{from{opacity:0;transform:scale(.97)}to{opacity:1;transform:none}}
dialog h2{margin-top:0;color:var(--accent)}

/* Row pattern inside management dialogs */
.mrow{
  display:flex;
  align-items:center;
  justify-content:space-between;
  gap:12px;
  flex-wrap:wrap;
  background:var(--plate);
  border:2px solid var(--line);
  border-radius:16px;
  padding:12px 16px;
  margin:10px 0;
}
.mrow-actions{
  display:flex;
  align-items:center;
  gap:8px;
  flex-wrap:wrap;
}
```

---

## 9. Hints, Keycaps & Step Cards

```css
/* Constructive guidance or validation feedback (amber/accent, never red) */
.hint{
  min-height:36px;
  color:var(--accent);
  font-weight:800;
  font-size:22px;
  margin:8px 0;
}

/* Inline shortcut badge (e.g. Ctrl + Maj + G) */
.kb{
  display:inline-block;
  background:var(--plate);
  border:2px solid var(--line);
  border-radius:8px;
  padding:1px 8px;
  font-size:16px;
  font-weight:800;
}

/* 3D keycap chip (for keyboard/shortcut apps: use "+" for combos, "puis" for sequences) */
.key{
  display:inline-flex;
  align-items:center;
  justify-content:center;
  min-width:38px;
  height:38px;
  padding:0 11px;
  border-radius:10px;
  font:700 19px/1 "Fredoka",sans-serif;
  color:#fff;
  background:linear-gradient(#626268,#3a3a3f);
  box-shadow:0 3px 0 #17171a,inset 0 1px 0 #ffffff33;
}

/* Numbered visual steps */
.step-grid{
  display:grid;
  grid-template-columns:repeat(auto-fit,minmax(240px,1fr));
  gap:14px;
  margin:14px 0;
}
.step-card{
  background:var(--plate);
  border:3px solid var(--line);
  border-radius:20px;
  padding:18px 16px;
  text-align:center;
  display:flex;
  flex-direction:column;
  align-items:center;
  justify-content:center;
  gap:10px;
}
.step-num{
  display:inline-flex;
  align-items:center;
  justify-content:center;
  width:38px;
  height:38px;
  border-radius:50%;
  background:var(--accent);
  color:var(--ink);
  font:700 22px/1 "Fredoka",sans-serif;
  box-shadow:0 3px 0 var(--accent-sh);
}
.step-text{
  font:700 22px/1.25 "Fredoka",sans-serif;
  color:var(--text);
}
```

---

## 10. Decorated Tree, Checklists & Playground Stage

```css
/* Decorated hierarchy / folder tree */
.ftree{
  background:var(--plate);
  border:3px solid var(--line);
  border-radius:20px;
  padding:16px 20px;
  margin-top:10px;
}
.ftree-root{
  font:700 22px/1.3 "Fredoka",sans-serif;
  display:flex;
  align-items:center;
  gap:8px;
  margin-bottom:6px;
}
.ftree ul{
  list-style:none;
  margin:4px 0 4px 14px;
  padding-left:20px;
  border-left:3px solid var(--line);
}
.ftree li{position:relative;padding:4px 0;font-size:19px}
.ftree li::before{
  content:"";
  position:absolute;
  left:-20px;
  top:18px;
  width:14px;
  border-top:3px solid var(--line);
}
.ftree-node{
  display:inline-flex;
  align-items:center;
  gap:8px;
  padding:3px 12px;
  border-radius:12px;
}
.ftree-node.highlight{
  background:var(--card-hi);
  border:2px solid var(--accent);
  color:var(--accent);
  font-weight:800;
}

/* Verification / feedback rows */
.chk-list{display:flex;flex-direction:column;gap:10px;margin:16px 0;text-align:left}
.chk-row{background:var(--plate);border:3px solid var(--line);border-radius:18px;padding:14px 18px}
.chk-row.ok{border-color:var(--ok)}
.chk-row.fail{border-color:var(--accent)}
.chk-head{display:flex;align-items:center;gap:10px;font:700 21px/1.3 "Fredoka",sans-serif}
.chk-hint{margin-top:8px;color:var(--accent);font-weight:800;font-size:19px}

/* Interactive activity playground zone */
.stage{
  position:relative;
  height:380px;
  background:var(--plate);
  border-radius:20px;
  border:3px dashed var(--accent);
  overflow:hidden;
  user-select:none;
  touch-action:none;
}
.lit{filter:drop-shadow(0 0 16px var(--accent));animation:pulse 1s infinite}
@keyframes pulse{50%{transform:translate(-50%,-50%) scale(1.18)}}
```

---

## 11. Reduced Motion & Print Stylesheet

Always include `@media (prefers-reduced-motion: reduce)`. Include `@media print` whenever the app displays results, summaries, or printable pages.

```css
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{
    animation:none!important;
    transition:none!important;
  }
}

@media print{
  header,.btn,.env-banner{display:none!important}
  body{background:#fff!important;color:#000!important}
  .card{background:#fff!important;border-color:#000!important;color:#000!important}
  h1,h2,h3{color:#000!important}
  .chip{background:#eee!important;color:#000!important;border-color:#000!important}
}
```
