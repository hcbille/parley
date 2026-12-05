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
import math
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from visualizer import fixtures  # noqa: E402
from visualizer.cdp import CDPBrowser, find_chrome  # noqa: E402
from visualizer.server import ThemeState, VisualizerServer, resolve_client_assets  # noqa: E402

SHOTS_DIR = REPO_ROOT / "screenshots"
ASSETS_DIR = REPO_ROOT / "assets"

AUTO_PAIRS: list[tuple[str, str, str]] = [
    ("solarized-pair", "solarized-light", "solarized-dark"),
    ("nord-pair", "nord-light", "nord"),
    ("dracula-pair", "dracula-alucard", "dracula"),
    ("gruvbox-pair", "gruvbox-light", "gruvbox-dark"),
    ("one-pair", "one-light", "one-dark"),
    ("tokyo-night-pair", "tokyo-night-day", "tokyo-night"),
    ("catppuccin-pair", "catppuccin-latte", "catppuccin-mocha"),
    ("rose-pine-pair", "rose-pine-dawn", "rose-pine"),
    ("trans-pair", "trans-light", "trans-dark"),
    ("palestine-pair", "palestine-light", "palestine-dark"),
    ("irish-pair", "irish-light", "irish-dark"),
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


async def render_social_preview(br: CDPBrowser, out_path: Path) -> None:
    """Render Parley's 1280x640 GitHub social preview from repo SVGs, texture, and Solarized pair shot."""
    icon_svg = (ASSETS_DIR / "icon.svg").read_text(encoding="utf-8")
    topo_css = (REPO_ROOT / "theme" / "textures" / "topographic.css").read_text(encoding="utf-8")
    m = re.search(r'url\("([^"]+)"\)', topo_css)
    if not m:
        raise RuntimeError("Could not find topographic texture data URL in theme/textures/topographic.css")
    topo_url = m.group(1).replace("TEXTUREHEX", "93a1a1")

    shot_path = SHOTS_DIR / "palettes" / "solarized-pair.png"
    if not shot_path.is_file():
        raise RuntimeError(f"Missing {shot_path}; run with --only palettes,assets first.")
    shot_b64 = base64.b64encode(shot_path.read_bytes()).decode("ascii")

    html = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1280px;
    height: 640px;
    overflow: hidden;
    background: #002b36;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", Helvetica, Arial, sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .card {{
    position: relative;
    width: 1280px;
    height: 640px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 54px 0 64px;
    background-color: #002b36;
    background-image:
      radial-gradient(ellipse 85% 90% at 18% 22%, rgba(42, 161, 152, 0.10), transparent 60%),
      radial-gradient(ellipse 70% 80% at 88% 82%, rgba(0, 18, 24, 0.55), transparent 65%),
      url("{topo_url}");
    background-size: 100% 100%, 100% 100%, 1280px 800px;
    background-position: center, center, center;
  }}
  .left {{
    width: 432px;
    display: flex;
    flex-direction: column;
    gap: 28px;
    z-index: 2;
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 18px;
  }}
  .brand-icon {{
    width: 76px;
    height: 76px;
    flex-shrink: 0;
  }}
  .brand-icon svg {{
    width: 76px;
    height: 76px;
    display: block;
  }}
  .brand-text {{
    display: flex;
    flex-direction: column;
    gap: 4px;
  }}
  .brand-title {{
    font-size: 46px;
    font-weight: 800;
    letter-spacing: -0.025em;
    line-height: 1;
    color: #fdf6e3;
  }}
  .brand-sub {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.22em;
    color: #2aa198;
    padding-left: 2px;
  }}
  .tagline {{
    font-size: 30px;
    line-height: 1.32;
    color: #93a1a1;
    font-weight: 400;
    letter-spacing: -0.015em;
  }}
  .tagline strong {{
    color: #fdf6e3;
    font-weight: 650;
  }}
  .pills {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }}
  .pill {{
    padding: 9px 16px;
    border-radius: 999px;
    font-size: 14.5px;
    font-weight: 500;
    color: #c2cece;
    background: rgba(7, 54, 66, 0.76);
    border: 1px solid rgba(147, 161, 161, 0.22);
    letter-spacing: 0.005em;
  }}
  .dots {{
    display: flex;
    align-items: center;
    gap: 11px;
    margin-top: 4px;
  }}
  .dot {{
    width: 19px;
    height: 19px;
    border-radius: 50%;
  }}
  .window {{
    width: 672px;
    border-radius: 14px;
    overflow: hidden;
    background: #073642;
    border: 1px solid rgba(147, 161, 161, 0.22);
    box-shadow:
      0 28px 68px rgba(0, 0, 0, 0.54),
      0 6px 18px rgba(0, 0, 0, 0.30);
    z-index: 2;
    flex-shrink: 0;
  }}
  .titlebar {{
    height: 32px;
    background: #072d37;
    border-bottom: 1px solid rgba(147, 161, 161, 0.14);
    display: flex;
    align-items: center;
    justify-content: center;
    position: relative;
    padding: 0 14px;
  }}
  .lights {{
    position: absolute;
    left: 14px;
    display: flex;
    gap: 7px;
  }}
  .light {{
    width: 10px;
    height: 10px;
    border-radius: 50%;
  }}
  .win-title {{
    font-size: 12px;
    font-weight: 500;
    color: #93a1a1;
    letter-spacing: 0.01em;
  }}
  .shot {{
    display: block;
    width: 672px;
    height: 420px;
    object-fit: cover;
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="left">
      <div class="brand">
        <div class="brand-icon">{icon_svg}</div>
        <div class="brand-text">
          <div class="brand-title">PARLEY</div>
          <div class="brand-sub">T3 CODE THEMES</div>
        </div>
      </div>
      <div class="tagline">
        <strong>Calm chat themes</strong><br />for T3 Code.
      </div>
      <div class="pills">
        <div class="pill">More than 10 Palettes</div>
        <div class="pill">Auto Light &amp; Dark</div>
        <div class="pill">Textures &amp; Wallpapers</div>
        <div class="pill">Zero Dependencies</div>
      </div>
      <div class="dots">
        <span class="dot" style="background:#2aa198"></span>
        <span class="dot" style="background:#88c0d0"></span>
        <span class="dot" style="background:#61afef"></span>
        <span class="dot" style="background:#7aa2f7"></span>
        <span class="dot" style="background:#bd93f9"></span>
        <span class="dot" style="background:#cba6f7"></span>
        <span class="dot" style="background:#ebbcba"></span>
        <span class="dot" style="background:#fe8019"></span>
      </div>
    </div>
    <div class="window">
      <div class="titlebar">
        <div class="lights">
          <span class="light" style="background:#ff5f56"></span>
          <span class="light" style="background:#ffbd2e"></span>
          <span class="light" style="background:#27c93f"></span>
        </div>
        <div class="win-title">T3 Code — Parley · Solarized Auto</div>
      </div>
      <img class="shot" src="data:image/png;base64,{shot_b64}" alt="Parley Solarized Auto" />
    </div>
  </div>
</body>
</html>"""
    data_url = "data:text/html;base64," + base64.b64encode(html.encode("utf-8")).decode("ascii")
    await br.set_viewport(1280, 640, 1.0)
    await br.navigate(data_url)
    await br.wait_for("document.querySelector('img').complete", timeout=5.0)
    await asyncio.sleep(0.25)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    await br.screenshot(out_path)


async def render_icon_512(br: CDPBrowser, out_path: Path) -> None:
    """Rasterize assets/icon.svg to a transparent 512x512 PNG."""
    svg_b64 = base64.b64encode((ASSETS_DIR / "icon.svg").read_bytes()).decode("ascii")
    html = f"""<!doctype html><html><body style="margin:0;overflow:hidden;background:transparent">
    <canvas id="c" width="512" height="512"></canvas>
    <script>
    window.__done = new Promise((resolve, reject) => {{
      const img = new Image();
      img.onload = () => {{
        const c = document.getElementById("c");
        const ctx = c.getContext("2d");
        ctx.clearRect(0, 0, 512, 512);
        ctx.drawImage(img, 0, 0, 512, 512);
        resolve(c.toDataURL("image/png").split(",")[1]);
      }};
      img.onerror = reject;
      img.src = "data:image/svg+xml;base64,{svg_b64}";
    }});
    </script></body></html>"""
    data_url = "data:text/html;base64," + base64.b64encode(html.encode("utf-8")).decode("ascii")
    await br.navigate(data_url)
    await br.wait_for("window.__done !== undefined", timeout=5.0)
    b64_out = await br.eval_js("window.__done", await_promise=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(base64.b64decode(b64_out))


GIF_CURSOR_JS = """(() => {
    let c = document.getElementById("parley-demo-cursor");
    if (!c) {
        c = document.createElement("div");
        c.id = "parley-demo-cursor";
        c.style.cssText = "position:fixed;left:0;top:0;width:22px;height:28px;z-index:2147483647;pointer-events:none;";
        c.innerHTML = '<svg width="22" height="28" viewBox="0 0 22 28"><path d="M2 2 L2 22 L7.5 17 L11 25.5 L14.5 24 L11 15.8 L18.5 15.8 Z" fill="#fff" stroke="#000" stroke-width="1.6" stroke-linejoin="round"/></svg>';
        const ring = document.createElement("div");
        ring.id = "parley-demo-ring";
        ring.style.cssText = "position:fixed;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;border:2px solid rgba(255,255,255,.85);z-index:2147483646;pointer-events:none;opacity:0;";
        document.body.append(ring, c);
    }
})()"""


# Empty space below the last bubble: the pointer rests here without hovering any row.
GIF_REST: tuple[float, float] = (1000.0, 660.0)
# Top of that empty band: paths kept below it pass no bubble.
BELOW_BUBBLES = 615.0


async def _gif_target(br: CDPBrowser, selector: str) -> tuple[float, float, float, float]:
    """Centre and size (cx, cy, w, h) of the element `selector` matches."""
    rect = await br.eval_js(
        f"""(() => {{
            const el = document.querySelector({json.dumps(selector)});
            if (!el) return null;
            const r = el.getBoundingClientRect();
            return [r.left + r.width / 2, r.top + r.height / 2, r.width, r.height];
        }})()"""
    )
    if not rect:
        raise RuntimeError(f"GIF target not found: {selector}")
    return float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3])


class GifRecorder:
    """Moves a drawn cursor (and the real pointer, so CSS :hover fires) and collects frames.

    Pointer moves imitate a hand on a mouse: a curved path, a minimum-jerk speed
    profile (slow start, fast middle, slow arrival), a duration that grows with
    the log of the distance (Fitts's law), a small overshoot and correction on
    long moves, imprecise aim inside the target, and slight tremor. The random
    choices come from a seeded generator, so a rerun records the same GIF.

    Frames come from CDP screenshots; ffmpeg (not Python stdlib) assembles the GIF.
    """

    def __init__(self, br: CDPBrowser, frames_dir: Path, fps: int, start: tuple[float, float], seed: str):
        self.br = br
        self.frames_dir = frames_dir
        self.fps = fps
        self.pos = list(start)
        self.count = 0
        self.rng = random.Random(seed)

    async def snap(self, hold: Optional[float] = None) -> None:
        n = max(1, round((hold or 1.0 / self.fps) * self.fps))
        png = await self.br.screenshot_bytes()
        for _ in range(n):
            (self.frames_dir / f"f{self.count:05d}.png").write_bytes(png)
            self.count += 1

    async def place(self, x: float, y: float, ring: float = 0.0) -> None:
        await self.br.eval_js(
            f"""(() => {{
                const c = document.getElementById("parley-demo-cursor");
                c.style.transform = "translate({x - 2:.1f}px, {y - 2:.1f}px)";
                const r = document.getElementById("parley-demo-ring");
                r.style.left = "{x:.1f}px"; r.style.top = "{y:.1f}px";
                r.style.opacity = "{ring:.2f}";
                r.style.transform = "scale({0.6 + (1 - ring) * 0.8:.2f})";
            }})()"""
        )
        await self.br.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})

    async def move_to(self, x: float, y: float, *, min_y: Optional[float] = None) -> None:
        """Move like a hand would. `min_y` keeps the whole path at or below that line."""
        rng = self.rng
        sx, sy = self.pos
        dx, dy = x - sx, y - sy
        dist = math.hypot(dx, dy)
        if dist < 1:
            return
        secs = 0.2 + 0.11 * math.log2(1 + dist / 24) + rng.uniform(-0.04, 0.06)
        steps = max(3, round(secs * self.fps))
        # A wrist pivots, so the path bows to one side of the straight line.
        nx, ny = -dy / dist, dx / dist
        bend = rng.uniform(0.05, 0.14) * rng.choice((-1, 1)) * dist
        along = rng.uniform(0.35, 0.6)
        cx, cy = sx + dx * along + nx * bend, sy + dy * along + ny * bend
        # Long moves land a little past the target, then correct back.
        over = min(16.0, dist * 0.035) if dist > 140 else 0.0
        ex = x + dx / dist * over + rng.uniform(-2.5, 2.5) * (over > 0)
        ey = y + dy / dist * over + rng.uniform(-2.5, 2.5) * (over > 0)

        def clamp(px: float, py: float) -> tuple[float, float]:
            px = min(max(px, 1.0), 1279.0)
            py = min(max(py, 1.0), 799.0)
            if min_y is not None:
                py = max(py, min_y)
            return px, py

        for i in range(1, steps + 1):
            t = i / steps
            e = t * t * t * (10 - 15 * t + 6 * t * t)  # minimum-jerk position profile
            px = (1 - e) ** 2 * sx + 2 * (1 - e) * e * cx + e * e * ex
            py = (1 - e) ** 2 * sy + 2 * (1 - e) * e * cy + e * e * ey
            if i < steps:
                px += rng.gauss(0, 0.5)
                py += rng.gauss(0, 0.5)
            await self.place(*clamp(px, py))
            await self.snap()
        if over:
            fx, fy = clamp(ex, ey)
            n = rng.randint(3, 5)
            for i in range(1, n + 1):
                e = 1 - (1 - i / n) ** 2
                await self.place(*clamp(fx + (x - fx) * e, fy + (y - fy) * e))
                await self.snap()
        self.pos = list(clamp(x, y))

    async def move_to_el(self, selector: str, *, aim: float = 0.25, min_y: Optional[float] = None) -> None:
        """Move to a point near the element's centre: within `aim` of its width and height."""
        cx, cy, w, h = await _gif_target(self.br, selector)
        x = cx + self.rng.uniform(-aim, aim) * w
        y = cy + self.rng.uniform(-aim, aim) * h
        await self.move_to(x, y, min_y=min_y)

    async def click(self, selector: str, settle: float = 0.35) -> None:
        x, y = self.pos
        await self.snap(self.rng.uniform(0.12, 0.3))  # a beat to confirm the target before pressing
        for ring in (1.0, 0.6):
            await self.place(x, y, ring)
            await self.snap()
        await self.br.eval_js(f"document.querySelector({json.dumps(selector)}).click()")
        await asyncio.sleep(settle)
        await self.place(x, y, 0.3)
        await self.snap()
        await self.place(x, y, 0.0)

    async def watch(self, secs: float) -> None:
        """Capture frames in real time while a CSS transition plays."""
        loop = asyncio.get_running_loop()
        end = loop.time() + secs
        while loop.time() < end:
            t0 = loop.time()
            await self.snap()
            await asyncio.sleep(max(0.0, 1.0 / self.fps - (loop.time() - t0)))


async def record_gif(
    br: CDPBrowser,
    out_path: Path,
    script: Any,
    *,
    fps: int = 20,
    width: int = 960,
    start: tuple[float, float] = GIF_REST,
) -> None:
    """Run `script(recorder)` on the loaded page and encode its frames as a looping GIF."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("The GIF groups need ffmpeg on PATH (macOS: `brew install ffmpeg`).")
    await br.eval_js(GIF_CURSOR_JS)
    with tempfile.TemporaryDirectory(prefix="parley-gif-") as tmp:
        rec = GifRecorder(br, Path(tmp), fps, start, seed=out_path.name)
        await rec.place(*start)
        await script(rec)
        # Park the real pointer off the page so later captures show no hover.
        await br.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 1279, "y": 799})

        palette = Path(tmp) / "palette.png"
        pattern = str(Path(tmp) / "f%05d.png")
        scale = f"fps={fps},scale={width}:-1:flags=lanczos"
        subprocess.run(
            [ffmpeg, "-v", "error", "-y", "-framerate", str(fps), "-i", pattern,
             "-vf", f"{scale},palettegen=stats_mode=diff", str(palette)],
            check=True,
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [ffmpeg, "-v", "error", "-y", "-framerate", str(fps), "-i", pattern, "-i", str(palette),
             "-lavfi", f"{scale}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle",
             "-loop", "0", str(out_path)],
            check=True,
        )


MESSENGER_GIF_THEME: dict[str, Any] = {
    "palette": "solarized-dark", "accent": None, "custom_colours": {}, "texture": "topographic",
    "auto": False, "projects": ["Juniper"], "hover_actions": True, "sidebar_hover": False,
}


async def record_work_log_gif(br: CDPBrowser, base_url: str, state: ThemeState, out_path: Path) -> None:
    """Messenger chat -> Thread Details on (work log shown) -> off."""
    await load_view(br, base_url, state, fixtures.THREAD_JUNIPER_MAIN, MESSENGER_GIF_THEME, details_open=False)
    toggle_sel = '[data-chat-header] button[aria-label="Toggle thread details panel"]'
    fold_sel = '[data-timeline-row-kind="turn-fold"] button'
    steps_sel = '[data-timeline-row-kind="work-toggle"] button[aria-expanded="false"]'

    async def script(rec: GifRecorder) -> None:
        await rec.snap(1.6)
        # Open Thread Details: the work log appears between the bubbles.
        await rec.move_to_el(toggle_sel)
        await rec.click(toggle_sel)
        await rec.snap(1.4)
        # Expand the "Worked for …" fold to show the tool steps.
        await rec.move_to_el(fold_sel)
        await rec.click(fold_sel)
        await rec.snap(0.8)
        # Open the step summary card: thoughts, searches, edits and commands.
        await rec.move_to_el(steps_sel)
        await rec.click(steps_sel, settle=0.1)
        await br.eval_js(
            """(() => {
                for (const b of document.querySelectorAll('[data-timeline-row-kind="thinking"] button[aria-expanded="false"]')) b.click();
            })()"""
        )
        await asyncio.sleep(0.3)
        await rec.snap(3.2)
        # Close Thread Details: back to pure conversation.
        await rec.move_to_el(toggle_sel)
        await rec.click(toggle_sel)
        await rec.move_to(*GIF_REST)
        await rec.snap(1.0)

    await record_gif(br, out_path, script)


async def record_hover_actions_gif(br: CDPBrowser, base_url: str, state: ThemeState, out_path: Path) -> None:
    """Messenger chat: pointing at a bubble reveals its copy/edit/fork/reply buttons."""
    await load_view(br, base_url, state, fixtures.THREAD_JUNIPER_MAIN, MESSENGER_GIF_THEME, details_open=False)
    agent_rows = '[data-timeline-row-kind="message"][data-message-role="assistant"]'
    user_rows = '[data-timeline-row-kind="message"][data-message-role="user"]'

    async def last(rows: str) -> str:
        n = await br.eval_js(f"document.querySelectorAll({json.dumps(rows)}).length")
        if not n:
            raise RuntimeError(f"No rows match {rows}")
        await br.eval_js(
            f"""(() => {{
                const all = document.querySelectorAll({json.dumps(rows)});
                all.forEach(e => e.removeAttribute("data-parley-gif"));
                all[all.length - 1].setAttribute("data-parley-gif", "1");
            }})()"""
        )
        return f'{rows}[data-parley-gif="1"]'

    async def script(rec: GifRecorder) -> None:
        await rec.snap(1.2)
        # Your bubble: actions fade in beside its outer bottom corner.
        await rec.move_to_el(await last(user_rows) + " [data-user-message-bubble] p")
        await rec.watch(0.3)
        await rec.snap(1.8)
        # The agent's reply: its own actions appear on the other side.
        await rec.move_to_el(await last(agent_rows) + " p")
        await rec.watch(0.3)
        await rec.snap(1.8)
        # Away from the bubbles: the chat is clean again.
        await rec.move_to(*GIF_REST)
        await rec.watch(0.3)
        await rec.snap(1.0)

    await record_gif(br, out_path, script)


async def record_sidebar_on_hover_gif(br: CDPBrowser, base_url: str, state: ThemeState, out_path: Path) -> None:
    """--sidebar-on-hover: the sidebar slides in at the left edge and out again."""
    await load_view(
        br, base_url, state, fixtures.THREAD_JUNIPER_MAIN,
        {**MESSENGER_GIF_THEME, "sidebar_hover": True}, details_open=False,
    )
    container = '[data-slot="sidebar"][data-side="left"] > [data-slot="sidebar-container"]'

    async def script(rec: GifRecorder) -> None:
        await rec.snap(1.4)
        # Point at the window's left edge: the sidebar slides in over the chat.
        await rec.move_to(1.0, GIF_REST[1], min_y=BELOW_BUBBLES)  # the edge is a wall: no overshoot past it
        await rec.watch(0.6)
        await rec.snap(0.4)
        # It stays while the pointer is inside it (on empty space, so no thread preview opens).
        box = await br.eval_js(
            f"""(() => {{
                const r = document.querySelector({json.dumps(container)}).getBoundingClientRect();
                return [r.left, r.top, r.width, r.height];
            }})()"""
        )
        await rec.move_to(box[0] + box[2] * 0.45, GIF_REST[1] - 20, min_y=BELOW_BUBBLES)
        await rec.snap(1.2)
        # Leave it: after a short delay it slides away and the chat takes the room again.
        await rec.move_to(*GIF_REST, min_y=BELOW_BUBBLES)
        await rec.watch(0.8)
        await rec.snap(1.2)

    await record_gif(br, out_path, script)


async def capture_all(args: argparse.Namespace) -> None:
    groups = set(args.only.split(",")) if args.only else {
        "hero", "styles", "work-log", "gif", "hover-gif", "sidebar-gif", "custom", "palettes",
        "backgrounds", "assets",
    }
    needs_app = bool(groups - {"assets"})
    srv = None
    state = None
    base_url = ""
    chrome = find_chrome(args.chrome)
    if needs_app:
        assets, version = resolve_client_assets(args.app, args.client_dir)
        state = ThemeState(palette="solarized-dark", texture="topographic")
        srv = VisualizerServer(assets, state, app_version=version, verbose=False)
        host, port = await srv.start("127.0.0.1", 0)
        base_url = f"http://{host}:{port}/{fixtures.ENV_ID}"
        print(f"Capturing screenshots with T3 Code {version} via {chrome.name}...")
    else:
        print(f"Rendering repo assets via {chrome.name}...")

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

            # 3b. Animated work-log toggle (needs ffmpeg)
            if "gif" in groups:
                await record_work_log_gif(br, base_url, state, SHOTS_DIR / "work-log-toggle.gif")
                print("  ✓ screenshots/work-log-toggle.gif")

            # 3c. Animated hover actions in Messenger (needs ffmpeg)
            if "hover-gif" in groups:
                await record_hover_actions_gif(br, base_url, state, SHOTS_DIR / "hover-actions.gif")
                print("  ✓ screenshots/hover-actions.gif")

            # 3d. Animated --sidebar-on-hover (needs ffmpeg)
            if "sidebar-gif" in groups:
                await record_sidebar_on_hover_gif(br, base_url, state, SHOTS_DIR / "sidebar-on-hover.gif")
                print("  ✓ screenshots/sidebar-on-hover.gif")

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

            # 7. Repo PNG assets (1280x640 GitHub social preview + 512x512 icon)
            if "assets" in groups:
                await render_social_preview(br, ASSETS_DIR / "social-preview.png")
                print("  ✓ assets/social-preview.png")
                await render_icon_512(br, ASSETS_DIR / "icon-512.png")
                print("  ✓ assets/icon-512.png")
                await br.set_viewport(1280, 800, 1.5)

    finally:
        if srv is not None:
            await srv.stop()
    print("Done.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Capture Parley README screenshots and repo PNG assets.")
    ap.add_argument("--only", help="Comma-separated groups: hero,styles,work-log,gif,hover-gif,sidebar-gif,custom,palettes,backgrounds,assets")
    ap.add_argument("--app", help="Path to T3 Code.app or app.asar")
    ap.add_argument("--client-dir", help="Path to a built T3 Code web client directory")
    ap.add_argument("--chrome", help="Path to Chrome/Chromium executable")
    asyncio.run(capture_all(ap.parse_args()))


if __name__ == "__main__":
    main()
