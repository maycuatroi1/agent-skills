---
name: visual-mindmap
description: >-
  Build a self-contained interactive visual mindmap HTML artifact with real company or product
  logos, cohesive custom flat illustrations, organic SVG branches, click-to-inspect source
  cards, smooth pan and zoom, and a camera-guided Story Tour mode ready for quick comprehension
  or video screen-recording. Use for "vẽ mindmap", "bản đồ tư duy", "visual mindmap",
  "mindmap có logo và hình minh họa", "visualize dạng mindmap", "mindmap tương tác", or
  whenever turning a multi-actor business case, tech investigation, or system architecture
  into an airy visual canvas instead of dense text boxes and tabs.
version: 1.0.0
---

# Visual Mindmap

Turn a complex topic into a single, self-contained HTML mindmap (`1920x1080` logical stage) that reads at a glance, pairs real logos with custom no-text flat illustrations, and doubles as a camera-guided presentation canvas for video screen-recording.

## When to use

- The user wants a visual mindmap rather than a tabbed dashboard, report, or wall of text cards.
- The topic has 1 central hub (or hub pair) branching into 4 to 6 actors, drivers, or stages with causal or financial links.
- The output will be viewed standalone in Antigravity artifacts or screen-recorded as an explainer walkthrough.

Skip when the request is a simple chart, a flat data table, or an inline widget under 450px tall.

## Workflow

### 1. Lock the story spine before drawing

Compress the research into a visual outline so the canvas stays spacious:

- **Center hub (1 or 2 nodes):** the anchor entity (e.g., parent company and deal vehicle).
- **4 to 6 primary branches:** group by role with distinct branch colors (for example: amber for core business, red for risk or pressure, lime for acquisition, indigo for tech engine, emerald for cash cow).
- **Top flow strip (optional):** 3 to 4 numbered steps showing the closed loop or end-to-end journey.
- **Bottom verdict strip (optional):** 3 concrete watchlist numbers or open questions.
- **Story Tour steps (Step 0 + 4 to 6 zooms):** Step 0 frames the whole map; each numbered step pans and zooms into one causal beat while dimming unrelated branches and showing a short bottom caption.

Keep every canvas card scannable: **logo + illustration + 1 bold headline number + 2 to 4 short chips**. Put full explanations, caveats, and source citations inside the **click-to-open Inspector popover**, never on the canvas.

### 2. Gather real logos and cohesive illustrations

Read [references/asset-guidelines.md](./references/asset-guidelines.md) for sourcing, contrast pills, and prompt details.

1. **Official logos:** fetch from official sites or press assets into a scratch directory. Prefer inline `<svg>` for simple vector marks; extract embedded rasters when an SVG only wraps a `<image>` tag. Inspect every logo visually with `read_file` before use.
2. **Custom illustrations:** generate 4 to 5 cohesive flat editorial illustrations in parallel via the `image-generator` subagent (or the `generate-image` skill if unavailable). Lock one shared warm off-white background (`#faf9f6`), flat vector line weight, and accent palette across every prompt, and enforce **zero text, letters, or numbers** inside the art. Visually inspect every generated image and regenerate any image that leaks text.

### 3. Build the HTML stage with placeholder tokens

Read [references/layout-architecture.md](./references/layout-architecture.md) for the exact `1920x1080` layout skeleton, SVG Bezier arrows, camera math, and theme rules.

Follow these non-negotiable rules:

- **CSP and self-containment:** load only `https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js`. Never reference external `http(s)://` images or fonts. Put `__ART_<NAME>__` and `__LOGO_<NAME>__` tokens in the HTML, then inject compact WebP data URIs in step 4.
- **Semantic theme tokens only:** use `var(--background)`, `var(--card)`, `var(--border)`, `var(--foreground)`, `var(--muted-foreground)`, `var(--primary)`, `var(--primary-foreground)`, `var(--success)`, `var(--warning)`, `var(--error)`. Never declare `:root` color fallbacks inside the artifact HTML.
- **Opaque overlays:** use solid `bg-[var(--card)]` (never `bg-[var(--card)]/95`) on floating bars, tour captions, and the Inspector popover so canvas cards never bleed through.
- **Dual-theme contrast:** wrap dark/colored raster logos in a white `.logo-chip` pill and white logos in a brand-color pill. Use semantic CSS vars (`var(--success)`, `var(--warning)`, `var(--error)`) for colored card text instead of dark-only hexes.
- **Zero-overlap tour camera:** place `#tour-caption` centered above the bottom toolbar (`bottom-16`) and reserve `topSafe = 60` and `bottomSafe = hasCaption ? 128 : 68` in `fitToRegion()`.
- **Clean SVG branches:** use sleek arrowheads (`markerWidth="4.5" markerHeight="4.5" refX="7"`), and apply `class="mm-branch"` to both `<path>` curves and `<g>` branch label pills so labels dim with their branch.
- **Pan vs click safety:** track pointer movement (`> 6px` counts as a drag) so releasing a drag on a card does not trigger the Inspector. Bind `ArrowLeft`, `ArrowRight`, and `Escape`.
- **Standalone delivery:** save as a user-facing HTML artifact (`UserFacing: true`) and link it directly via `file://`; never embed a full-screen mindmap in `<agent-embed>`.

### 4. Pack and inject compact WebP assets

Write a scratch manifest JSON mapping each token name (without underscores) to `{ "path": "...", "kind": "art" | "logo" }`, then run:

```bash
python3 scripts/pack_assets.py pack --manifest scratch/manifest.json --out scratch/assets_webp.json
python3 scripts/pack_assets.py inject --html path/to/mindmap.html --assets scratch/assets_webp.json
```

Illustrations resize to `280x280` WebP and logos resize to max height `80px` with alpha preserved, keeping the finished self-contained HTML around 80 to 160 KB.

### 5. Run automated QA and visual inspection

Run static hygiene checks and capture Light, Dark + Inspector, and Tour-zoom screenshots:

```bash
python3 scripts/verify_mindmap.py path/to/mindmap.html scratch/qa --step 3
```

The script checks for zero console or page errors, zero leftover `__ART_`/`__LOGO_` tokens, zero `:root` fallback declarations, zero external image URLs, and zero `U+00B7` middle dots, em-dashes, or en-dashes.

Inspect every generated PNG in `scratch/qa/` with `read_file`:
- Confirm every logo and illustration renders sharp and unclipped in both light and dark modes.
- Fix any overlapping branch label, awkward 1-word line wrap, clipped tour zoom, or dim dark-mode text, then re-run `verify_mindmap.py`.
- Run the `stop-slop` blacklist check on Vietnamese or English prose inside the HTML before delivery.
