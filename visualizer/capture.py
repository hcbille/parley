#!/usr/bin/env python3
"""Regenerate Parley's README screenshots using the clean-room visualizer.

Drives installed Chrome/Chromium over Chrome DevTools Protocol (Python 3 stdlib
only — zero external dependencies).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import sys
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from visualizer import fixtures  # noqa: E402
from visualizer.cdp import CDPBrowser, find_chrome  # noqa: E402
from visualizer.server import ThemeState, VisualizerServer, resolve_client_assets  # noqa: E402

SHOTS_DIR = REPO_ROOT / "screenshots"

AUTO_PAIRS: list[tuple[str, str, str]] = [
    ("solarized-pair", "solarized-light", "solarized-dark"),
    ("nord-pair", "nord-light", "nord"),
    ("dracula-pair", "dracula-alucard", "dracula"),
    ("gruvbox-pair", "gruvbox-light", "gruvbox-dark"),
    ("one-pair", "one-light", "one-dark"),
    ("tokyo-night-pair", "tokyo-night-day", "tokyo-night"),
    ("catppuccin-pair", "catppuccin-latte", "catppuccin-mocha"),
    ("rose-pine-pair", "rose-pine-dawn", "rose-pine"),
]

DARK_ONLY_PALETTES: list[str] = []

BACKGROUNDS: list[tuple[str, str]] = [
    ("dots", "plain"),
    ("topographic", "topographic"),
    ("grain", "grain"),
    ("plus", "plus"),
]


async def set_thread_details(br: CDPBrowser, open_panel: bool) -> None:
    await br.eval_js(
        f"""(() => {{
            const btn = document.querySelector('[data-chat-header] button[aria-label="Toggle thread details panel"]');
            if (!btn) return;
            const isOpen = btn.getAttribute("aria-pressed") === "true";
            if (isOpen !== {str(open_panel).lower()}) btn.click();
        }})()"""
    )
    await asyncio.sleep(0.35)


async def expand_work_log(br: CDPBrowser, *, expand_inner: bool = True) -> None:
    await br.eval_js(
        """(() => {
            const btn = document.querySelector('[data-timeline-row-kind="turn-fold"] button');
            if (btn) btn.click();
        })()"""
    )
    await asyncio.sleep(0.35)
    if expand_inner:
        await br.eval_js(
            """(() => {
                for (const b of document.querySelectorAll(
                    '[data-timeline-row-kind="work-toggle"] button[aria-expanded="false"], ' +
                    '[data-timeline-row-kind="thinking"] button[aria-expanded="false"]'
                )) {
                    b.click();
                }
            })()"""
        )
        await asyncio.sleep(0.35)


async def load_view(
    br: CDPBrowser,
    base_url: str,
    state: ThemeState,
    thread_id: str,
    theme_patch: dict[str, Any],
    *,
    appearance: Optional[str] = None,
    details_open: bool = False,
    wait_wallpaper: bool = False,
    scroll_top: bool = False,
) -> None:
    state.update(theme_patch)
    eff_appearance = appearance or state.meta["appearance"]
    await br.set_color_scheme(eff_appearance)
    url = f"{base_url}/{thread_id}?clean=1&appearance={eff_appearance}"
    await br.navigate(url)

    tid = json.dumps(state.theme_id)
    pred = (
        f'document.documentElement.dataset.themeId === {tid} '
        '&& document.querySelector("[data-timeline-row-kind]") !== null'
    )
    if wait_wallpaper:
        pred += ' && getComputedStyle(document.documentElement).getPropertyValue("--theme-background-image").includes("blob:")'
    ok = await br.wait_for(pred, timeout=15.0)
    if not ok:
        raise RuntimeError(f"Timed out rendering {thread_id} with theme {state.theme_id}")
    await asyncio.sleep(0.45)
    await set_thread_details(br, details_open)
    if scroll_top:
        await br.eval_js(
            """(() => {
                const sc = document.querySelector(".messages-timeline-scroll");
                if (sc) sc.scrollTop = 0;
            })()"""
        )
        await asyncio.sleep(0.2)


async def compose_split_pair(
    br: CDPBrowser,
    light_png: bytes,
    dark_png: bytes,
    out_path: Path,
) -> None:
    """Stitch light (top-left) and dark (bottom-right) shots with a crisp diagonal seam."""
    light_b64 = base64.b64encode(light_png).decode("ascii")
    dark_b64 = base64.b64encode(dark_png).decode("ascii")
    html = f"""<!doctype html><html><body style="margin:0;overflow:hidden;background:#000">
    <canvas id="c"></canvas>
    <script>
    window.__done = new Promise(async (resolve) => {{
      const load = (src) => new Promise((res, rej) => {{
        const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = src;
      }});
      const [lightImg, darkImg] = await Promise.all([
        load("data:image/png;base64,{light_b64}"),
        load("data:image/png;base64,{dark_b64}"),
      ]);
      const w = lightImg.width, h = lightImg.height;
      const c = document.getElementById("c");
      c.width = w; c.height = h;
      const ctx = c.getContext("2d");

      // Draw dark base
      ctx.drawImage(darkImg, 0, 0);

      // Diagonal split (subtle editorial slant from 54% top to 46% bottom)
      const xTop = Math.round(w * 0.54);
      const xBot = Math.round(w * 0.46);
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(xTop, 0);
      ctx.lineTo(xBot, h);
      ctx.lineTo(0, h);
      ctx.closePath();
      ctx.clip();
      ctx.drawImage(lightImg, 0, 0);
      ctx.restore();

      // Subtle shadow + crisp hairline along the split seam
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(xTop, 0);
      ctx.lineTo(xBot, h);
      ctx.strokeStyle = "rgba(0,0,0,0.28)";
      ctx.lineWidth = Math.max(4, Math.round(w / 420));
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(xTop, 0);
      ctx.lineTo(xBot, h);
      ctx.strokeStyle = "rgba(255,255,255,0.42)";
      ctx.lineWidth = Math.max(2, Math.round(w / 900));
      ctx.stroke();
      ctx.restore();

      resolve(c.toDataURL("image/png").split(",")[1]);
    }});
    </script></body></html>"""
    data_url = "data:text/html;base64," + base64.b64encode(html.encode("utf-8")).decode("ascii")
    await br.navigate(data_url)
    await br.wait_for("window.__done !== undefined", timeout=5.0)
    b64_out = await br.eval_js("window.__done", await_promise=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(base64.b64decode(b64_out))


async def capture_all(args: argparse.Namespace) -> None:
    groups = set(args.only.split(",")) if args.only else {
        "hero", "styles", "work-log", "custom", "palettes", "backgrounds"
    }
    assets, version = resolve_client_assets(args.app, args.client_dir)
    state = ThemeState(palette="solarized-dark", texture="topographic")
    srv = VisualizerServer(assets, state, app_version=version, verbose=False)
    host, port = await srv.start("127.0.0.1", 0)
    base_url = f"http://{host}:{port}/{fixtures.ENV_ID}"
    chrome = find_chrome(args.chrome)
    print(f"Capturing screenshots with T3 Code {version} via {chrome.name}...")

    try:
        async with CDPBrowser(chrome, width=1280, height=800, scale=1.5) as br:
            # 1. Adaptive Dark / Light Hero
            if "hero" in groups:
                await load_view(
                    br, base_url, state, fixtures.THREAD_JUNIPER_MAIN,
                    {"palette": "solarized-dark", "accent": None, "custom_colours": {}, "texture": "topographic", "auto": False, "projects": ["Juniper"]},
                    details_open=False,
                )
                await br.screenshot(SHOTS_DIR / "hero-dark.png")
                print("  ✓ screenshots/hero-dark.png")

                await load_view(
                    br, base_url, state, fixtures.THREAD_JUNIPER_MAIN,
                    {"palette": "solarized-light", "accent": None, "custom_colours": {}, "texture": "topographic", "auto": False, "projects": ["Juniper"]},
                    details_open=False,
                )
                await br.screenshot(SHOTS_DIR / "hero-light.png")
                print("  ✓ screenshots/hero-light.png")

            # 2. Two Styles (Default Chat + Accent Magenta)
            if "styles" in groups:
                await load_view(
                    br, base_url, state, fixtures.THREAD_PARLEY_DEV,
                    {"palette": "solarized-dark", "accent": None, "custom_colours": {}, "texture": "topographic", "auto": False, "projects": ["Juniper"]},
                    details_open=False,
                )
                await expand_work_log(br, expand_inner=True)
                await br.screenshot(SHOTS_DIR / "default-chat.png")
                print("  ✓ screenshots/default-chat.png")

                await load_view(
                    br, base_url, state, fixtures.THREAD_JUNIPER_MAIN,
                    {"palette": "solarized-dark", "accent": "magenta", "custom_colours": {}, "texture": "topographic", "auto": False, "projects": ["Juniper"]},
                    details_open=False,
                )
                await br.screenshot(SHOTS_DIR / "accent-magenta.png")
                print("  ✓ screenshots/accent-magenta.png")

            # 3. Work Log on Demand (Thread Details Open + expanded tool steps & thought bubble)
            if "work-log" in groups:
                await load_view(
                    br, base_url, state, fixtures.THREAD_JUNIPER_MAIN,
                    {"palette": "solarized-dark", "accent": None, "custom_colours": {}, "texture": "topographic", "auto": False, "projects": ["Juniper"]},
                    details_open=True,
                )
                await expand_work_log(br, expand_inner=True)
                await br.screenshot(SHOTS_DIR / "work-log-open.png")
                print("  ✓ screenshots/work-log-open.png")

            # 4. Custom hex accent + overridden canvas/surface
            if "custom" in groups:
                await load_view(
                    br, base_url, state, fixtures.THREAD_JUNIPER_MAIN,
                    {
                        "palette": "nord",
                        "accent": "#f2a65a",
                        "custom_colours": {"background": "#232831", "surface": "#2f3542"},
                        "texture": "topographic",
                        "auto": False,
                        "projects": ["Juniper"],
                    },
                    details_open=False,
                )
                await br.screenshot(SHOTS_DIR / "custom.png")
                print("  ✓ screenshots/custom.png")

            # 5. All 16 Palettes (8 split Light/Dark --auto pair cards)
            if "palettes" in groups:
                await br.set_viewport(1280, 800, 1.25)
                for slug, light_id, dark_id in AUTO_PAIRS:
                    await load_view(
                        br, base_url, state, fixtures.THREAD_JUNIPER_MAIN,
                        {"palette": light_id, "accent": None, "custom_colours": {}, "texture": "topographic", "auto": False, "projects": ["Juniper"]},
                        details_open=False,
                    )
                    light_bytes = await br.screenshot_bytes()
                    await load_view(
                        br, base_url, state, fixtures.THREAD_JUNIPER_MAIN,
                        {"palette": dark_id, "accent": None, "custom_colours": {}, "texture": "topographic", "auto": False, "projects": ["Juniper"]},
                        details_open=False,
                    )
                    dark_bytes = await br.screenshot_bytes()
                    out = SHOTS_DIR / "palettes" / f"{slug}.png"
                    await compose_split_pair(br, light_bytes, dark_bytes, out)
                    print(f"  ✓ screenshots/palettes/{slug}.png")

                for pid in DARK_ONLY_PALETTES:
                    await load_view(
                        br, base_url, state, fixtures.THREAD_JUNIPER_MAIN,
                        {"palette": pid, "accent": None, "custom_colours": {}, "texture": "topographic", "auto": False, "projects": ["Juniper"]},
                        details_open=False,
                    )
                    await br.screenshot(SHOTS_DIR / "palettes" / f"{pid}.png")
                    print(f"  ✓ screenshots/palettes/{pid}.png")
                await br.set_viewport(1280, 800, 1.5)

            # 6. Backgrounds (4 cropped texture swatches + full-width custom wallpaper banner)
            if "backgrounds" in groups:
                # Cropped swatch over chat bubbles + rich texture field + pill composer
                swatch_clip = {"x": 360.0, "y": 400.0, "width": 760.0, "height": 392.0, "scale": 1.5}
                for out_name, tex_id in BACKGROUNDS:
                    await load_view(
                        br, base_url, state, fixtures.THREAD_JUNIPER_MAIN,
                        {"palette": "solarized-dark", "accent": None, "custom_colours": {}, "texture": tex_id, "auto": False, "projects": ["Juniper"]},
                        details_open=False,
                    )
                    await br.screenshot(SHOTS_DIR / "backgrounds" / f"{out_name}.png", clip=swatch_clip)
                    print(f"  ✓ screenshots/backgrounds/{out_name}.png")

                # Full-window Custom Wallpaper showcase
                await load_view(
                    br, base_url, state, fixtures.THREAD_JUNIPER_MAIN,
                    {
                        "palette": "solarized-dark",
                        "accent": None,
                        "custom_colours": {},
                        "texture": "wallpaper",
                        "wallpaper_opacity": 0.34,
                        "auto": False,
                        "projects": ["Juniper"],
                    },
                    details_open=False,
                    wait_wallpaper=True,
                )
                await br.screenshot(SHOTS_DIR / "backgrounds" / "wallpaper.png")
                print("  ✓ screenshots/backgrounds/wallpaper.png")

    finally:
        await srv.stop()
    print("Done.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Capture Parley README screenshots.")
    ap.add_argument("--only", help="Comma-separated groups: hero,styles,work-log,custom,palettes,backgrounds")
    ap.add_argument("--app", help="Path to T3 Code.app or app.asar")
    ap.add_argument("--client-dir", help="Path to a built T3 Code web client directory")
    ap.add_argument("--chrome", help="Path to Chrome/Chromium executable")
    asyncio.run(capture_all(ap.parse_args()))


if __name__ == "__main__":
    main()
