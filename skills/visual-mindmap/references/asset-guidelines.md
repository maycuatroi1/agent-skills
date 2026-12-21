# Logo and Illustration Guidelines

## Real company and product logos

1. **Fetch from primary sources first:** official homepage `<header>` SVG or PNG, press kit, or Wikimedia Commons. Never fabricate a fake brand logo with AI image generation.
2. **Inspect every logo before embedding:** open each downloaded file with `read_file` to verify transparent edges, legible wordmark, and no HTML error page saved as `.png`.
3. **Handle SVG wrappers carefully:** if a downloaded `.svg` is actually a base64 PNG/JPG wrapped inside `<image xlink:href="data:image/..."/>`, let `scripts/pack_assets.py` extract and shrink the raster cleanly instead of embedding a bloated raw SVG.
4. **Keep pure vector logos inline:** clean simple `<svg>` marks (under ~4 KB, single color or few paths) can be pasted inline on a hero hub (for example, a white logo on a deep navy hub card).
5. **Guarantee dual-theme contrast:**
   - Dark or multicolored logos: place inside `.logo-chip` (`background: #ffffff; border-radius: 8px; padding: 4px 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.08);`).
   - White-only logos: place inside a solid brand-color pill (e.g., `background: #008647; border-radius: 10px; padding: 6px 12px;`).

## Custom flat editorial illustrations

Generate 4 to 5 visual anchors (one per major outer branch) in parallel so all assets share one visual voice.

### Prompt template (copy and fill only the subject)

```text
Minimalist flat editorial vector illustration on a clean warm off-white (#faf9f6) solid background.
Subject: <1-2 concrete visual metaphors, e.g. a sleek glass car showroom beside a tilted gold balance scale holding a tall stack of boxes on one side and one tiny coin on the other>.
Style: crisp soft slate-navy outlines, clean geometric shapes, subtle flat shading, cohesive modern editorial palette (slate blue, warm amber, emerald green, soft coral red), centered composition with generous empty margin around the subject.
Strict rules: NO TEXT, NO LETTERS, NO NUMBERS, NO WORDS, NO LOGOS, NO WATERMARKS anywhere in the image.
```

### Visual QA checklist for generated art

- Every illustration has the same warm `#faf9f6` ground and line weight so the map looks authored by one illustrator.
- Zero gibberish letters, digits, currency symbols, or pseudo-UI labels anywhere in the drawing. If text appears, regenerate that illustration with an explicit negative cue describing the offending element.
- Subject reads clearly even when shrunk to a `132px x 132px` rounded square thumbnail.

## Asset budget

`scripts/pack_assets.py` targets:
- Illustrations (`kind: "art"`): square center-crop `280x280`, WebP quality `82` (~4 to 8 KB each).
- Logos (`kind: "logo"`): preserve aspect ratio, max height `80px` (max width `260px`), WebP quality `92` with alpha channel preserved (~1.5 to 8 KB each).
- Typical total HTML artifact size with 5 illustrations and 6 logos: **90 to 150 KB** (fast instant load, zero external requests).
