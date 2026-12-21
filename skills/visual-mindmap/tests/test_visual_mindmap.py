import base64
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import pack_assets
import verify_mindmap


def make_png_bytes(size, color, mode="RGBA"):
    img = Image.new(mode, size, color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class PackAssetsTests(unittest.TestCase):
    def test_pack_and_inject_art_logo_and_svg_raster(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "art.png").write_bytes(make_png_bytes((600, 400), (240, 200, 120, 255)))
            (root / "logo.png").write_bytes(make_png_bytes((400, 200), (20, 140, 80, 180)))
            inner_b64 = base64.b64encode(make_png_bytes((120, 120), (30, 100, 220, 255))).decode("ascii")
            (root / "wrapped.svg").write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg"><image href="data:image/png;base64,{inner_b64}" /></svg>',
                encoding="utf-8",
            )

            manifest = {
                "ART_SAMPLE": {"path": "art.png", "kind": "art"},
                "LOGO_BRAND": {"path": "logo.png", "kind": "logo"},
                "LOGO_ICON": {"path": "wrapped.svg", "kind": "logo"},
            }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            out_json = root / "assets.json"

            packed = pack_assets.pack_manifest(manifest_path, out_json)
            self.assertEqual(set(packed), {"ART_SAMPLE", "LOGO_BRAND", "LOGO_ICON"})
            for uri in packed.values():
                self.assertTrue(uri.startswith("data:image/"))

            html_path = root / "map.html"
            html_path.write_text(
                '<img src="__ART_SAMPLE__"><img src="__LOGO_BRAND__"><img src="__LOGO_ICON__">',
                encoding="utf-8",
            )
            pack_assets.inject_assets(html_path, out_json)
            rendered = html_path.read_text(encoding="utf-8")
            self.assertNotIn("__ART_", rendered)
            self.assertNotIn("__LOGO_", rendered)

    def test_inject_rejects_leftover_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            assets_path = root / "assets.json"
            assets_path.write_text(json.dumps({"ART_ONE": "data:image/webp;base64,AA=="}), encoding="utf-8")
            html_path = root / "map.html"
            html_path.write_text('<img src="__ART_ONE__"><img src="__LOGO_MISSING__">', encoding="utf-8")
            with self.assertRaises(ValueError):
                pack_assets.inject_assets(html_path, assets_path)


class VerifyMindmapStaticTests(unittest.TestCase):
    def test_clean_html_passes(self):
        html = (
            '<!DOCTYPE html><html><head>'
            '<script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>'
            '</head><body class="bg-[var(--card)]"><img src="data:image/webp;base64,AA==" /></body></html>'
        )
        self.assertEqual(verify_mindmap.static_check(html), [])

    def test_catches_all_prohibited_patterns(self):
        bad = (
            "<style>:root { --background: #fff; }</style>"
            '<div class="bg-[var(--card)]/95">a\u00b7b \u2014 c \u2013 d</div>'
            '<img src="__ART_LEFT__"><img src="https://evil.example/logo.png">'
        )
        errors = verify_mindmap.static_check(bad)
        joined = "\n".join(errors)
        self.assertIn("U+00B7", joined)
        self.assertIn("em-dash", joined)
        self.assertIn("en-dash", joined)
        self.assertIn("__ART_LEFT__", joined)
        self.assertIn(":root", joined)
        self.assertIn("bg-[var(--card)]", joined)
        self.assertIn("evil.example", joined)


if __name__ == "__main__":
    unittest.main()
