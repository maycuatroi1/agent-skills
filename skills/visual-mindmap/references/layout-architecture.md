# Layout Architecture and Camera Math

Blueprint proven on `1920x1080` interactive mindmaps built for both Antigravity standalone artifacts and 16:9 screen-recording.

## Coordinate system

- **Viewport (`#viewport`):** `100vw x 100vh`, `overflow: hidden`, subtle dot-grid background:
  ```css
  background-image: radial-gradient(color-mix(in srgb, var(--foreground) 14%, transparent) 1.2px, transparent 1.2px);
  background-size: 28px 28px;
  ```
- **Stage (`#stage`):** fixed `1920px x 1080px`, `position: absolute; top: 0; left: 0; transform-origin: 0 0;`, animated with `transition: transform 0.55s cubic-bezier(0.22, 1, 0.36, 1)`. Add `.no-anim` during active pointer drag or mouse-wheel zoom.

## Recommended zone map (`1920 x 1080`)

| Zone | Coordinates (`left, top, width, height`) | Role |
|---|---|---|
| Top flow strip | `555, 36, 770, 122` | 3-4 numbered loop steps |
| Center anchor (left) | `615, 418, 270, 152` | Primary parent/topic hub (dark brand gradient) |
| Center partner (right) | `975, 408, 295, 172` | Deal vehicle, core thesis, or platform hub (dashed primary border) |
| Left column (2-3 nodes) | `x: 75..480`, `y: 85..880` | Drivers, constraints, sub-leaves |
| Right column (3 nodes) | `x: 1380..1835`, `y: 58..980` | Targets, tech modules, cash-cow actors, alert leaves |
| Bottom verdict strip | `555, 882, 770, 112` | 3 watchlist numbers or open questions |

Leave at least `90px` horizontal breathing room between the left/right columns and the center hubs (`480..615` and `1270..1380`) so organic cubic Bezier curves and pill labels never touch card borders.

## Node card anatomy

```html
<div class="mm-node bg-[var(--card)] border-2 p-4 flex items-center gap-3.5 shadow-lg"
     data-id="auto" data-group="auto"
     style="left:75px;top:85px;width:405px;height:225px;border-color:#f59e0b;">
  <img class="art-thumb" src="__ART_AUTO__" alt="..." />
  <div class="min-w-0 flex-1 space-y-2">
    <div class="flex flex-wrap items-center gap-1.5">
      <span class="logo-chip"><img src="__LOGO_BRAND__" alt="..." style="height:22px;width:auto;" /></span>
    </div>
    <div>
      <div class="text-2xl font-extrabold font-mono leading-none" style="color:var(--warning)">0,4%</div>
      <div class="text-xs font-semibold mt-1">One short punchy claim</div>
    </div>
    <div class="flex flex-wrap gap-1 text-xs">
      <span class="px-2 py-0.5 rounded bg-[var(--background)] border border-[var(--border)]">Short chip</span>
    </div>
  </div>
</div>
```

- Keep `.art-thumb` at `132px x 132px`, `border-radius: 16px`, `object-fit: cover`, `background: #faf9f6`.
- Keep all body text at `12px` (`text-xs`) or larger.
- Never place more than 3 short lines of text inside a canvas card; put detailed bullet points and source URLs/dates in the JS `details[id]` map for the Inspector popover.

## SVG organic branches

Place one `<svg width="1920" height="1080" viewBox="0 0 1920 1080" style="position:absolute;inset:0;pointer-events:none;">` as the first child of `#stage`:

- **Primary curved branches:** cubic Bezier (`M x1 y1 C cx1 y1, cx2 y2, x2 y2`), `stroke-width="6"`, `stroke-linecap="round"`.
- **Sleek arrowheads:** `markerWidth="4.5" markerHeight="4.5" refX="7" refY="5"` with `<path d="M 0 1.2 L 9 5 L 0 8.8 z" />`.
- **Animated flow or hidden ownership links:** add `.flow-dash` (`stroke-dasharray: 10 10; animation: flowMove 1.4s linear infinite;`).
- **Branch label pills:** wrap `<rect rx="13">` and `<text font-size="12" font-weight="700">` in `<g class="mm-branch" data-group="...">` so inactive labels dim cleanly during Story Tour steps.

## Story Tour camera math

```js
function fitToRegion(rx, ry, rw, rh, hasCaption = false) {
  const vw = viewport.clientWidth;
  const vh = viewport.clientHeight;
  const padX = 36;
  const topSafe = 60;
  const bottomSafe = hasCaption ? 128 : 68;
  const usableW = Math.max(260, vw - padX * 2);
  const usableH = Math.max(220, vh - topSafe - bottomSafe);
  const s = Math.min(usableW / rw, usableH / rh, 1.3);
  state.scale = s;
  state.x = (vw - rw * s) / 2 - rx * s;
  state.y = topSafe + (usableH - rh * s) / 2 - ry * s;
  applyTransform(true);
}
```

- Step 0 uses `[55, 28, 1800, 975]` with `groups: null` and `caption: ""`.
- Each numbered step specifies a tight bounding box `[rx, ry, rw, rh]` covering the center hub + active branch group(s), dims all non-matching `.mm-node` and `.mm-branch` elements (`opacity: 0.22; filter: grayscale(0.4)`), and displays `#tour-caption` centered at `bottom-16` above the step toolbar.

## Interaction invariants

- **Pointer drag threshold:** record `(downX, downY)` on `pointerdown`; set `wasDragged = true` only after `Math.hypot(e.clientX - downX, e.clientY - downY) > 6`, and reset `wasDragged` on `setTimeout(..., 0)` after `pointerup`. Ignore `.mm-node` clicks when `wasDragged` is true.
- **Wheel zoom toward cursor:** scale clamped to `[0.28, 2.2]`, updating `state.x` and `state.y` around `(e.clientX, e.clientY)` with `{ passive: false }`.
- **Keyboard shortcuts:** `ArrowRight` advances tour step, `ArrowLeft` goes back, `Escape` closes the Inspector and clears `.focused`.
- **Floating surfaces:** use solid `bg-[var(--card)]` (no `/95` opacity modifier on CSS variables) on `#top-bar`, `#tour-caption`, `#inspector`, and the bottom toolbar.
