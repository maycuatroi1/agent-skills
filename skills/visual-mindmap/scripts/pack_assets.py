#!/usr/bin/env python3
"""Pack mindmap illustrations and logos into compact base64 WebP and inject into HTML."""

import argparse
import base64
import io
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

SVG_DATA_IMAGE_RE = re.compile(
    r'href=["\']data:image/(?:png|jpeg|jpg|webp);base64,([^"\']+)["\']',
    re.IGNORECASE,
)
LEFTOVER_TOKEN_RE = re.compile(r"__(?:ART|LOGO)_[A-Z0-9_]+__")


def open_source_image(path):
    if path.suffix.lower() == ".svg":
        raw = path.read_text(encoding="utf-8", errors="ignore")
        match = SVG_DATA_IMAGE_RE.search(raw)
        if not match:
            raise ValueError(f"{path}: pure vector SVG has no embedded raster; inline it directly in HTML")
        decoded = base64.b64decode(match.group(1))
        return Image.open(io.BytesIO(decoded))
    return Image.open(path)


def encode_image(img, kind, art_size=280, logo_max_h=80, logo_max_w=260):
    if kind == "art":
        work = ImageOps.fit(img.convert("RGB"), (art_size, art_size), method=Image.Resampling.LANCZOS)
        quality = 82
    elif kind == "logo":
        work = img.convert("RGBA")
        work.thumbnail((logo_max_w, logo_max_h), Image.Resampling.LANCZOS)
        quality = 92
    else:
        raise ValueError(f"unsupported asset kind {kind!r}; expected 'art' or 'logo'")

    buf = io.BytesIO()
    try:
        work.save(buf, format="WEBP", quality=quality, method=6)
        mime = "image/webp"
    except Exception:
        buf = io.BytesIO()
        work.save(buf, format="PNG", optimize=True)
        mime = "image/png"

    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def pack_manifest(manifest_path, out_path, art_size=280, logo_max_h=80):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    base_dir = manifest_path.parent
    packed = {}
    for key, spec in manifest.items():
        if isinstance(spec, str):
            raw_path = spec
            kind = "logo" if key.upper().startswith("LOGO_") else "art"
        else:
            raw_path = spec["path"]
            kind = spec.get("kind", "logo" if key.upper().startswith("LOGO_") else "art")
        src = Path(raw_path)
        if not src.is_absolute():
            src = (base_dir / src).resolve()
        if not src.is_file():
            raise FileNotFoundError(f"missing asset for {key}: {src}")
        with open_source_image(src) as img:
            packed[key.upper()] = encode_image(img, kind, art_size=art_size, logo_max_h=logo_max_h)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(packed, indent=2), encoding="utf-8")
    return packed


def inject_assets(html_path, assets_path):
    assets = json.loads(assets_path.read_text(encoding="utf-8"))
    html = html_path.read_text(encoding="utf-8")
    missing = []
    for key, uri in assets.items():
        token = f"__{key.upper()}__"
        if token not in html:
            missing.append(token)
        else:
            html = html.replace(token, uri)

    leftover = sorted(set(LEFTOVER_TOKEN_RE.findall(html)))
    if missing or leftover:
        parts = []
        if missing:
            parts.append(f"unused manifest token(s): {', '.join(missing)}")
        if leftover:
            parts.append(f"unreplaced HTML placeholder(s): {', '.join(leftover)}")
        raise ValueError("; ".join(parts))

    html_path.write_text(html, encoding="utf-8")
    return len(html)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pack = sub.add_parser("pack", help="convert manifest images into a base64 WebP JSON bundle")
    p_pack.add_argument("--manifest", required=True, type=Path)
    p_pack.add_argument("--out", required=True, type=Path)
    p_pack.add_argument("--art-size", type=int, default=280)
    p_pack.add_argument("--logo-max-height", type=int, default=80)

    p_inject = sub.add_parser("inject", help="replace __KEY__ placeholders in an HTML mindmap")
    p_inject.add_argument("--html", required=True, type=Path)
    p_inject.add_argument("--assets", required=True, type=Path)

    args = parser.parse_args(argv)
    if args.cmd == "pack":
        packed = pack_manifest(args.manifest, args.out, art_size=args.art_size, logo_max_h=args.logo_max_height)
        total_kb = sum(len(v) for v in packed.values()) / 1024
        print(f"packed {len(packed)} asset(s) ({total_kb:.1f} KiB) -> {args.out}")
        return 0

    size = inject_assets(args.html, args.assets)
    print(f"injected assets into {args.html} ({size / 1024:.1f} KiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
