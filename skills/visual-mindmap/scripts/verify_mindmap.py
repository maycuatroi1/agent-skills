#!/usr/bin/env python3
"""Static hygiene checks and headless Chrome screenshots for visual mindmap HTML artifacts."""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ALLOWLISTED_URL = "https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"
LEFTOVER_TOKEN_RE = re.compile(r"__(?:ART|LOGO)_[A-Z0-9_]+__")
ROOT_COLOR_RE = re.compile(r":root\s*\{[^}]*--(?:background|foreground|card|border|primary)", re.IGNORECASE | re.S)
EXTERNAL_SRC_RE = re.compile(r'(?:src|href)=["\'](https?://[^"\']+)["\']', re.IGNORECASE)
CARD_OPACITY_RE = re.compile(r"bg-\[var\(--card\)\]/\d+")

LIGHT_THEME_CSS = """
:root {
  --background: #f8fafc;
  --foreground: #0f172a;
  --card: #ffffff;
  --card-foreground: #0f172a;
  --muted: #f1f5f9;
  --muted-foreground: #475569;
  --border: #cbd5e1;
  --primary: #2563eb;
  --primary-foreground: #ffffff;
  --success: #059669;
  --warning: #d97706;
  --error: #dc2626;
}
"""

DARK_THEME_CSS = """
:root {
  --background: #0f172a;
  --foreground: #f1f5f9;
  --card: #1e293b;
  --card-foreground: #f1f5f9;
  --muted: #334155;
  --muted-foreground: #94a3b8;
  --border: #334155;
  --primary: #3b82f6;
  --primary-foreground: #ffffff;
  --success: #10b981;
  --warning: #f59e0b;
  --error: #f87171;
}
"""

CHROME_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome",
    "chromium",
    "chromium-browser",
)


def static_check(html_text):
    errors = []
    if "\u00b7" in html_text or "&middot;" in html_text.lower():
        errors.append("contains prohibited middle-dot separator (U+00B7)")
    if "\u2014" in html_text:
        errors.append("contains prohibited em-dash (U+2014)")
    if "\u2013" in html_text:
        errors.append("contains prohibited en-dash (U+2013)")

    leftover = sorted(set(LEFTOVER_TOKEN_RE.findall(html_text)))
    if leftover:
        errors.append(f"unreplaced asset placeholder(s): {', '.join(leftover)}")

    if ROOT_COLOR_RE.search(html_text):
        errors.append("declares :root theme color fallback inside artifact HTML")

    if CARD_OPACITY_RE.search(html_text):
        errors.append("uses bg-[var(--card)]/<opacity> which can bleed through in CDN Tailwind; use solid bg-[var(--card)]")

    disallowed = [u for u in EXTERNAL_SRC_RE.findall(html_text) if u != ALLOWLISTED_URL]
    if disallowed:
        errors.append(f"external URL(s) blocked by CSP: {', '.join(sorted(set(disallowed)))}")

    return errors


def find_chrome():
    for candidate in CHROME_CANDIDATES:
        if candidate.startswith("/"):
            if Path(candidate).is_file():
                return candidate
        else:
            found = shutil.which(candidate)
            if found:
                return found
    return None


def capture_screenshots(html_path, out_dir, step_idx=1, node_id=None):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        for alt_py in ("/opt/anaconda3/bin/python", "/opt/homebrew/bin/python3"):
            if Path(alt_py).is_file() and Path(alt_py).resolve() != Path(sys.executable).resolve():
                cmd = [alt_py, str(Path(__file__).resolve()), str(html_path), str(out_dir), "--step", str(step_idx)]
                if node_id:
                    cmd.extend(["--node-id", node_id])
                proc = subprocess.run(cmd, check=False)
                return proc.returncode, []
        return 2, ["playwright is not installed in the active Python environment"]

    chrome = find_chrome()
    out_dir.mkdir(parents=True, exist_ok=True)
    url = html_path.resolve().as_uri()
    runtime_errors = []

    with sync_playwright() as p:
        launch_kwargs = {"headless": True}
        if chrome:
            launch_kwargs["executable_path"] = chrome
        browser = p.chromium.launch(**launch_kwargs)
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        page.on("pageerror", lambda err: runtime_errors.append(f"pageerror: {err}"))
        page.on("console", lambda msg: runtime_errors.append(f"console.{msg.type}: {msg.text}") if msg.type == "error" else None)

        page.goto(url, wait_until="networkidle")
        page.add_style_tag(content=LIGHT_THEME_CSS)
        page.wait_for_timeout(700)
        page.screenshot(path=str(out_dir / "preview_light.png"))

        step_btn = page.locator(f'button[data-step="{step_idx}"]')
        if step_btn.count() > 0:
            step_btn.first.click()
            page.wait_for_timeout(700)
            page.screenshot(path=str(out_dir / f"preview_step{step_idx}.png"))

        reset_btn = page.locator('button[data-step="0"]')
        if reset_btn.count() > 0:
            reset_btn.first.click()
            page.wait_for_timeout(700)

        page.add_style_tag(content=DARK_THEME_CSS)
        page.wait_for_timeout(250)
        target_node = page.locator(f'.mm-node[data-id="{node_id}"]') if node_id else page.locator(".mm-node").first
        if target_node.count() > 0:
            target_node.first.click()
            page.wait_for_timeout(300)
        page.screenshot(path=str(out_dir / "preview_dark_inspector.png"))
        browser.close()

    return (1 if runtime_errors else 0), runtime_errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path, help="path to the mindmap HTML artifact")
    parser.add_argument("out_dir", type=Path, nargs="?", help="directory to save QA PNG screenshots")
    parser.add_argument("--step", type=int, default=1, help="Story Tour step index to capture (default: 1)")
    parser.add_argument("--node-id", default=None, help="data-id of a node to click for Inspector QA")
    parser.add_argument("--static-only", action="store_true", help="skip Playwright browser screenshots")
    args = parser.parse_args(argv)

    html_text = args.html.read_text(encoding="utf-8")
    static_errors = static_check(html_text)
    if static_errors:
        for err in static_errors:
            print(f"FAIL static: {err}", file=sys.stderr)
        return 1
    print(f"OK   static checks clean ({len(html_text) / 1024:.1f} KiB)")

    if args.static_only or not args.out_dir:
        return 0

    code, runtime_errors = capture_screenshots(args.html, args.out_dir, step_idx=args.step, node_id=args.node_id)
    for err in runtime_errors:
        print(f"FAIL runtime: {err}", file=sys.stderr)
    if code == 0:
        print(f"OK   screenshots written to {args.out_dir}")
    return code


if __name__ == "__main__":
    sys.exit(main())
