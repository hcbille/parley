#!/usr/bin/env python3
"""Clean-room Parley Theme Visualizer server (Python 3 stdlib only).

Serves the real T3 Code web client (read-only from the installed desktop app's
`app.asar`, or `--client-dir`) backed by an in-memory mock T3 Code HTTP +
WebSocket Effect-RPC server with Parley showcase fixtures and live theme builds.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import math
import os
import re
import struct
import sys
import urllib.parse
import webbrowser
import zlib
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import install  # noqa: E402
from visualizer.asar_client import ClientAssets  # noqa: E402
from visualizer import fixtures  # noqa: E402

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
OVERLAY_PATH = Path(__file__).resolve().parent / "overlay.js"


def generate_sample_wallpaper_png(width: int = 1280, height: int = 800) -> bytes:
    """Generate a subtle atmospheric mountain-ridge PNG using Python stdlib only."""
    # Layered alpine ridges with calm teal-indigo twilight sky and warm horizon glow
    raw = bytearray()
    # Precompute ridge profiles across x
    xs = [x / max(1, width - 1) for x in range(width)]
    ridge1 = [
        0.54
        + 0.065 * math.sin(x * 4.4 + 0.5)
        + 0.032 * math.sin(x * 11.2 - 0.8)
        + 0.014 * math.cos(x * 23.0 + 1.1)
        for x in xs
    ]
    ridge2 = [
        0.66
        + 0.055 * math.cos(x * 5.2 - 0.9)
        + 0.028 * math.sin(x * 13.7 + 0.4)
        + 0.011 * math.sin(x * 29.0)
        for x in xs
    ]
    ridge3 = [
        0.78
        + 0.045 * math.sin(x * 3.8 + 2.1)
        + 0.022 * math.cos(x * 9.5 - 0.3)
        for x in xs
    ]

    for y in range(height):
        raw.append(0)  # PNG filter type 0 (None)
        yf = y / max(1, height - 1)
        # Sky gradient: deep twilight -> coastal teal -> soft warm amber horizon
        sky_r = int(14 + 34 * (yf ** 1.35) + 46 * math.exp(-((yf - 0.56) / 0.22) ** 2))
        sky_g = int(34 + 62 * (yf ** 1.1) + 42 * math.exp(-((yf - 0.54) / 0.24) ** 2))
        sky_b = int(52 + 56 * (yf ** 0.95) + 18 * math.exp(-((yf - 0.44) / 0.28) ** 2))
        row = bytearray(width * 3)
        for x in range(width):
            if yf >= ridge3[x]:
                t = min(1.0, (yf - ridge3[x]) * 4.0)
                r = int(12 * (1 - t) + 7 * t)
                g = int(28 * (1 - t) + 18 * t)
                b = int(38 * (1 - t) + 25 * t)
            elif yf >= ridge2[x]:
                t = min(1.0, (yf - ridge2[x]) * 4.5)
                r = int(20 * (1 - t) + 15 * t)
                g = int(46 * (1 - t) + 36 * t)
                b = int(58 * (1 - t) + 48 * t)
            elif yf >= ridge1[x]:
                t = min(1.0, (yf - ridge1[x]) * 5.0)
                r = int(31 * (1 - t) + 24 * t)
                g = int(66 * (1 - t) + 52 * t)
                b = int(78 * (1 - t) + 66 * t)
            else:
                # Subtle radial sun/moon glow around (0.68, 0.34)
                dx = xs[x] - 0.68
                dy = (yf - 0.34) * (height / width)
                glow = math.exp(-(dx * dx + dy * dy) / 0.055)
                r = min(255, int(sky_r + 68 * glow))
                g = min(255, int(sky_g + 56 * glow))
                b = min(255, int(sky_b + 38 * glow))
            idx = x * 3
            row[idx] = r
            row[idx + 1] = g
            row[idx + 2] = b
        raw.extend(row)

    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def available_textures() -> list[dict[str, str]]:
    out = [{"id": "plain", "label": "Plain (dots in Messenger)"}]
    tex_dir = Path(install.THEME_DIR) / "textures"
    for fn in sorted(os.listdir(tex_dir)):
        if fn.endswith(".css") and not fn.startswith("._"):
            text = (tex_dir / fn).read_text(encoding="utf-8")
            m = re.search(r"/\* name: (.+)", text)
            label = m.group(1).strip() if m else fn[:-4].capitalize()
            out.append({"id": fn[:-4], "label": label})
    out.append({"id": "wallpaper", "label": "Custom Wallpaper"})
    return out


class ThemeState:
    """Mutable Parley theme configuration compiled live via install.py."""

    def __init__(
        self,
        *,
        palette: str = install.DEFAULT_PALETTE,
        accent: Optional[str] = None,
        custom_colours: Optional[dict[str, str]] = None,
        texture: str = "topographic",
        auto: bool = False,
        projects: Optional[list[str]] = None,
        default_chat: bool = True,
        hover_actions: bool = True,
        sidebar_hover: bool = False,
        wallpaper_path: Optional[Path] = None,
        wallpaper_opacity: float = 0.28,
    ):
        self.palette = palette
        self.accent = accent
        self.custom_colours = dict(custom_colours or {})
        self.texture = texture
        self.auto = auto
        self.projects = ["Juniper"] if projects is None else list(projects)
        self.default_chat = default_chat
        self.hover_actions = hover_actions
        self.sidebar_hover = sidebar_hover
        self.wallpaper_path = wallpaper_path
        self.wallpaper_opacity = wallpaper_opacity
        self.revision = 1
        self._sample_wallpaper: Optional[bytes] = None
        self.theme_id = "parley-demo"
        self.built_theme: dict[str, Any] = {}
        self.meta: dict[str, Any] = {}
        self.rebuild()

    def wallpaper_bytes(self) -> tuple[bytes, str]:
        if self.wallpaper_path is not None and self.wallpaper_path.is_file():
            ext = self.wallpaper_path.suffix.lower()
            mime = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
            }.get(ext, "image/png")
            return self.wallpaper_path.read_bytes(), mime
        if self._sample_wallpaper is None:
            self._sample_wallpaper = generate_sample_wallpaper_png()
        return self._sample_wallpaper, "image/png"

    def rebuild(self) -> None:
        palettes = install.load_palettes()
        pid = install.normalize_palette(self.palette, palettes)
        self.palette = pid
        colours, theme_name, appearance = install.palette_colours(
            pid, self.accent, self.custom_colours
        )

        pair_colours = None
        pair_appearance = None
        auto_mode = self.auto
        if auto_mode:
            pair_id = palettes[pid].get("pair")
            if pair_id and pair_id in palettes:
                pair_colours, _, pair_appearance = install.palette_colours(
                    pair_id, self.accent, self.custom_colours
                )
                family = install.auto_family_name(palettes[pid], palettes[pair_id])
                accent_label = theme_name[len(palettes[pid]["name"]):].strip()
                theme_name = f"{family} {accent_label}".strip()
            else:
                auto_mode = False
                self.auto = False

        # Resolve project IDs from our mock fixtures
        proj_id_map = {p["title"]: [p["id"]] for p in fixtures.build_projects()}
        proj_pairs = [(name, proj_id_map.get(name, [])) for name in self.projects]

        settings = {
            "projects": self.projects,
            "palette": pid,
            "accent": self.accent,
            "colours": self.custom_colours,
            "default_chat": self.default_chat,
            "sidebar_hover": self.sidebar_hover,
            "hover_actions": self.hover_actions,
            "auto": auto_mode,
        }
        css = install.build(
            proj_pairs,
            self.default_chat,
            colours,
            settings,
            self.sidebar_hover,
            hover_actions=self.hover_actions,
            pair_colours=pair_colours,
            pair_appearance=pair_appearance,
        )

        tex_label = ""
        if self.texture == "wallpaper":
            css = css + "\n" + install.wallpaper_css(self.wallpaper_opacity)
            tex_label = " · Wallpaper"
        elif self.texture and self.texture != "plain":
            tex_file = Path(install.THEME_DIR) / "textures" / f"{self.texture}.css"
            if tex_file.is_file():
                tex_src = tex_file.read_text(encoding="utf-8")
                m = re.search(r"/\* name: (.+)", tex_src)
                tex_label = f" · {m.group(1).strip() if m else self.texture}"
                tex_filled = install.fill_texture(
                    tex_src, colours, appearance, pair_colours, pair_appearance
                )
                css = css + f"\n\n/* Texture (textures/{self.texture}.css) */\n" + tex_filled

        compacted = install.compact(css)
        full_name = f"Parley · {theme_name}{tex_label}"[:48]
        # Give each build a fresh revisioned ID so T3 Code re-applies CSS immediately
        self.revision += 1
        self.theme_id = f"parley-demo-{self.revision}"

        env_theme: dict[str, Any] = dict(
            install.role_colours(colours),
            id=self.theme_id,
            version=1,
            name=full_name,
            appearance=appearance,
            css=compacted,
        )
        if pair_colours and pair_appearance:
            env_theme["variants"] = {
                pair_appearance: install.role_colours(pair_colours)["colors"]
            }
        if self.texture == "wallpaper":
            env_theme["background"] = f"rev-{self.revision}"

        self.built_theme = env_theme
        self.meta = {
            "palette": self.palette,
            "accent": self.accent,
            "custom_colours": self.custom_colours,
            "texture": self.texture,
            "auto": auto_mode,
            "projects": self.projects,
            "default_chat": self.default_chat,
            "hover_actions": self.hover_actions,
            "sidebar_hover": self.sidebar_hover,
            "wallpaper_opacity": self.wallpaper_opacity,
            "appearance": appearance,
            "themeName": full_name,
            "accentHex": colours["accent"],
            "cssLength": len(compacted),
        }

    def update(self, patch: dict[str, Any]) -> None:
        if "palette" in patch and patch["palette"]:
            self.palette = str(patch["palette"])
        if "accent" in patch:
            self.accent = patch["accent"] or None
        if "custom_colours" in patch:
            self.custom_colours = dict(patch["custom_colours"] or {})
        if "texture" in patch and patch["texture"]:
            self.texture = str(patch["texture"])
        if "auto" in patch:
            self.auto = bool(patch["auto"])
        if "projects" in patch and isinstance(patch["projects"], list):
            self.projects = [str(p) for p in patch["projects"]]
        if "default_chat" in patch:
            self.default_chat = bool(patch["default_chat"])
        if "hover_actions" in patch:
            self.hover_actions = bool(patch["hover_actions"])
        if "sidebar_hover" in patch:
            self.sidebar_hover = bool(patch["sidebar_hover"])
        if "wallpaper_opacity" in patch and patch["wallpaper_opacity"] is not None:
            self.wallpaper_opacity = float(patch["wallpaper_opacity"])
        self.rebuild()


# ---- Minimal RFC 6455 WebSocket helpers (stdlib only) -------------------------

async def ws_read_frame(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    hdr = await reader.readexactly(2)
    b1, b2 = hdr[0], hdr[1]
    opcode = b1 & 0x0F
    masked = bool(b2 & 0x80)
    length = b2 & 0x7F
    if length == 126:
        length = struct.unpack(">H", await reader.readexactly(2))[0]
    elif length == 127:
        length = struct.unpack(">Q", await reader.readexactly(8))[0]
    mask = await reader.readexactly(4) if masked else b""
    payload = bytearray(await reader.readexactly(length))
    if masked:
        for i in range(length):
            payload[i] ^= mask[i & 3]
    return opcode, bytes(payload)


def ws_encode_frame(payload: bytes, opcode: int = 0x1) -> bytes:
    n = len(payload)
    out = bytearray([0x80 | opcode])
    if n < 126:
        out.append(n)
    elif n < 65536:
        out.append(126)
        out.extend(struct.pack(">H", n))
    else:
        out.append(127)
        out.extend(struct.pack(">Q", n))
    out.extend(payload)
    return bytes(out)


class VisualizerServer:
    """Async HTTP + WebSocket mock T3 Code server."""

    def __init__(
        self,
        assets: ClientAssets,
        theme_state: ThemeState,
        app_version: str = "0.1.14-nightly",
        verbose: bool = False,
    ):
        self.assets = assets
        self.theme_state = theme_state
        self.app_version = app_version
        self.verbose = verbose
        self.env_descriptor = fixtures.build_environment_descriptor(app_version)
        self.projects = fixtures.build_projects()
        self.thread_shells, self.projections = fixtures.build_threads_and_projections()
        self.providers = fixtures.build_providers()
        self._config_subscribers: list[tuple[asyncio.StreamWriter, str]] = []
        self._server: Optional[asyncio.AbstractServer] = None

    def _log(self, msg: str) -> None:
        if self.verbose:
            print(f"[visualizer] {msg}", flush=True)

    def _server_config(self) -> dict[str, Any]:
        return {
            "environment": self.env_descriptor,
            "auth": fixtures.build_auth_descriptor(),
            "cwd": "/Users/demo/parley",
            "hostname": "parley-demo",
            "keybindingsConfigPath": "/Users/demo/.t3/userdata/keybindings.json",
            "keybindings": [],
            "issues": [],
            "providers": self.providers,
            "availableEditors": ["cursor", "vscode"],
            "observability": {
                "logsDirectoryPath": "/Users/demo/.t3/userdata/logs",
                "localTracingEnabled": False,
                "otlpTracesEnabled": False,
                "otlpMetricsEnabled": False,
                "otlpLogsEnabled": False,
            },
            "settings": {
                "sidebarWorkingShelfEnabled": False,
                "providerInstances": {
                    "antigravity-work": {
                        "driver": "antigravity",
                        "displayName": "Antigravity Work",
                        "accentColor": "#22c55e",
                        "enabled": True,
                    },
                },
            },
            "shellResumeCompletionMarker": True,
            "threadResumeCompletionMarker": True,
            "serverTime": fixtures.iso(0),
        }

    def _shell_snapshot(self) -> dict[str, Any]:
        return {
            "schemaVersion": 2,
            "snapshotSequence": 1,
            "projects": self.projects,
            "threads": self.thread_shells,
            "archivedThreads": [],
        }

    def _http_response(
        self,
        status: int,
        reason: str,
        body: bytes,
        content_type: str = "application/octet-stream",
        extra_headers: Optional[dict[str, str]] = None,
    ) -> bytes:
        headers = {
            "Content-Type": content_type,
            "Content-Length": str(len(body)),
            "Cache-Control": "no-store",
            "Connection": "close",
        }
        if extra_headers:
            headers.update(extra_headers)
        head = f"HTTP/1.1 {status} {reason}\r\n" + "".join(
            f"{k}: {v}\r\n" for k, v in headers.items()
        ) + "\r\n"
        return head.encode("ascii") + body

    def _json_response(self, data: Any, status: int = 200, reason: str = "OK") -> bytes:
        body = json.dumps(data).encode("utf-8")
        return self._http_response(status, reason, body, "application/json; charset=utf-8")

    async def broadcast_themes(self) -> None:
        alive: list[tuple[asyncio.StreamWriter, str]] = []
        event = {
            "version": 1,
            "type": "environmentThemesUpdated",
            "payload": {"themes": [self.theme_state.built_theme]},
        }
        for writer, req_id in self._config_subscribers:
            if writer.is_closing():
                continue
            try:
                frame = {
                    "_tag": "Chunk",
                    "requestId": req_id,
                    "values": [event],
                }
                writer.write(ws_encode_frame(json.dumps(frame).encode("utf-8")))
                await writer.drain()
                alive.append((writer, req_id))
            except OSError:
                pass
        self._config_subscribers = alive

    async def handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            req_line = await asyncio.wait_for(reader.readline(), timeout=15.0)
            if not req_line:
                return
            parts = req_line.decode("latin-1").strip().split(" ")
            if len(parts) < 2:
                return
            method, raw_target = parts[0], parts[1]
            headers: dict[str, str] = {}
            while True:
                line = await reader.readline()
                if line in (b"\r\n", b"\n", b""):
                    break
                k, _, v = line.decode("latin-1").partition(":")
                headers[k.strip().lower()] = v.strip()

            parsed = urllib.parse.urlsplit(raw_target)
            path = urllib.parse.unquote(parsed.path)
            query = urllib.parse.parse_qs(parsed.query)

            if headers.get("upgrade", "").lower() == "websocket" and path == "/ws":
                await self._handle_ws(reader, writer, headers)
                return

            body = b""
            cl = int(headers.get("content-length", "0") or "0")
            if cl > 0:
                body = await reader.readexactly(cl)

            resp = await self._handle_http(method, path, query, body)
            writer.write(resp)
            await writer.drain()
        except (asyncio.IncompleteReadError, asyncio.TimeoutError, ConnectionError):
            pass
        except Exception as exc:
            self._log(f"HTTP error: {exc!r}")
            try:
                writer.write(
                    self._json_response({"error": str(exc)}, status=500, reason="Internal Server Error")
                )
                await writer.drain()
            except OSError:
                pass
        finally:
            if not writer.is_closing():
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    pass

    async def _handle_http(
        self, method: str, path: str, query: dict[str, list[str]], body: bytes
    ) -> bytes:
        self._log(f"HTTP {method} {path}")

        # ── Parley visualizer control endpoints ──
        if path == "/__parley/overlay.js":
            return self._http_response(
                200, "OK", OVERLAY_PATH.read_bytes(), "application/javascript; charset=utf-8"
            )
        if path == "/__parley/state":
            palettes = install.load_palettes()
            return self._json_response(
                {
                    "appVersion": self.app_version,
                    "environmentId": fixtures.ENV_ID,
                    "themeId": self.theme_state.theme_id,
                    "theme": self.theme_state.built_theme,
                    "config": self.theme_state.meta,
                    "palettes": [
                        {"id": pid, "name": p["name"], "appearance": p["appearance"], "pair": p.get("pair")}
                        for pid, p in palettes.items()
                    ],
                    "textures": available_textures(),
                    "threads": [
                        {"id": fixtures.THREAD_JUNIPER_MAIN, "label": "Juniper (Messenger)"},
                        {"id": fixtures.THREAD_JUNIPER_LIVE, "label": "Juniper (Typing)"},
                        {"id": fixtures.THREAD_JUNIPER_ERROR, "label": "Juniper (Error)"},
                        {"id": fixtures.THREAD_PARLEY_DEV, "label": "parley (Default Chat)"},
                        {"id": fixtures.THREAD_HOMELAB_DNS, "label": "Home Lab"},
                    ],
                }
            )
        if path == "/__parley/apply" and method == "POST":
            patch = json.loads(body.decode("utf-8") or "{}")
            self.theme_state.update(patch)
            await self.broadcast_themes()
            return self._json_response(
                {
                    "ok": True,
                    "themeId": self.theme_state.theme_id,
                    "config": self.theme_state.meta,
                }
            )

        # ── T3 Code HTTP API endpoints ──
        if path == "/.well-known/t3/environment":
            return self._json_response(self.env_descriptor)
        if path == "/api/auth/session":
            return self._json_response(fixtures.build_auth_session())
        if path == "/api/auth/browser-session" and method == "POST":
            s = fixtures.build_auth_session()
            return self._json_response(
                {
                    "authenticated": True,
                    "scopes": s["scopes"],
                    "permissions": s["permissions"],
                    "sessionMethod": "browser-session-cookie",
                    "expiresAt": s["expiresAt"],
                }
            )
        if path.startswith("/api/auth/websocket-ticket") and method == "POST":
            return self._json_response(
                {"ticket": "parley-demo-ws-ticket", "expiresAt": fixtures.iso(3600)}
            )
        if path == "/api/orchestration/shell":
            return self._json_response(self._shell_snapshot())
        if path == "/api/projects":
            return self._json_response({"projects": self.projects})

        m_thr = re.fullmatch(r"/api/orchestration/threads/([^/]+)(?:/(bounded|history|transcript))?", path)
        if m_thr:
            tid = m_thr.group(1)
            sub = m_thr.group(2)
            proj = self.projections.get(tid)
            if proj is None:
                return self._json_response({"error": "thread not found"}, 404, "Not Found")
            if sub == "bounded":
                return self._json_response(
                    {
                        "snapshotSequence": 1,
                        "projection": proj,
                        "historyCursor": None,
                        "hasMoreHistory": False,
                        "latestLocalTurnOrdinal": len(proj["turnItems"]),
                    }
                )
            if sub == "history":
                return self._json_response(
                    {
                        "snapshotSequence": 1,
                        "items": [],
                        "nextCursor": None,
                        "hasMoreHistory": False,
                    }
                )
            if sub == "transcript":
                return self._json_response(
                    {
                        "threadId": tid,
                        "title": proj["thread"]["title"],
                        "updatedAt": proj["updatedAt"],
                        "items": proj["visibleTurnItems"],
                    }
                )
            return self._json_response(
                {
                    "snapshotSequence": 1,
                    "projection": proj,
                    "historyCursor": None,
                    "hasMoreHistory": False,
                    "latestLocalTurnOrdinal": len(proj["turnItems"]),
                }
            )

        if path.startswith("/api/assets/"):
            img_bytes, mime = self.theme_state.wallpaper_bytes()
            return self._http_response(200, "OK", img_bytes, mime)

        if path.startswith("/api/"):
            return self._json_response({})

        # ── Static web client assets from app.asar / --client-dir ──
        if path != "/":
            found = self.assets.read(path)
            if found is not None:
                content, mime = found
                return self._http_response(200, "OK", content, mime)

        # SPA fallback -> index.html with bootstrap script for current Parley theme
        html_entry = self.assets.read("index.html")
        if html_entry is None:
            return self._http_response(404, "Not Found", b"index.html not found", "text/plain")
        html = html_entry[0].decode("utf-8")

        # Pre-seed localStorage before T3 Code's boot script so the chosen Parley theme
        # renders on first paint with zero flash of stock themes.
        theme_obj = self.theme_state.built_theme
        appearance = self.theme_state.meta["appearance"]
        auto_mode = self.theme_state.meta["auto"]
        forced_mode = query.get("appearance", [None])[0]
        if forced_mode in ("light", "dark"):
            effective_follow = "false"
            effective_mode = forced_mode
        elif auto_mode:
            effective_follow = "true"
            effective_mode = "system"
        else:
            effective_follow = "false"
            effective_mode = appearance

        boot_payload = json.dumps(
            {
                "themeId": theme_obj["id"],
                "envThemes": [theme_obj],
                "followSystem": effective_follow,
                "appearanceMode": effective_mode,
                "defaultRoute": f"/{fixtures.ENV_ID}/{fixtures.THREAD_JUNIPER_MAIN}",
            }
        )
        clean_mode = query.get("clean", ["0"])[0] == "1"
        boot_script = (
            "<script>(()=>{"
            f"const b={boot_payload};"
            'localStorage.setItem("t3code:environment-themes:v1", JSON.stringify(b.envThemes));'
            'localStorage.setItem("t3code:theme", b.themeId);'
            'localStorage.setItem("t3code:theme-follow-system", b.followSystem);'
            'localStorage.setItem("t3code:theme-appearance-mode", b.appearanceMode);'
            'if (location.pathname === "/") { history.replaceState(null, "", b.defaultRoute + location.search); }'
            "})();</script>"
        )
        overlay_tag = "" if clean_mode else '<script defer src="/__parley/overlay.js"></script>'
        html = html.replace("<head>", "<head>\n" + boot_script, 1)
        if overlay_tag:
            html = html.replace("</body>", overlay_tag + "\n</body>", 1)
        return self._http_response(200, "OK", html.encode("utf-8"), "text/html; charset=utf-8")

    async def _handle_ws(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        headers: dict[str, str],
    ) -> None:
        key = headers.get("sec-websocket-key", "")
        accept = base64.b64encode(hashlib.sha1((key + WS_GUID).encode("ascii")).digest()).decode("ascii")
        handshake = (
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
        )
        writer.write(handshake.encode("ascii"))
        await writer.drain()
        self._log("WS connected")

        async def send_json(obj: Any) -> None:
            writer.write(ws_encode_frame(json.dumps(obj).encode("utf-8")))
            await writer.drain()

        async def send_exit(req_id: str, value: Any) -> None:
            await send_json(
                {"_tag": "Exit", "requestId": req_id, "exit": {"_tag": "Success", "value": value}}
            )

        async def send_chunk(req_id: str, values: list[Any]) -> None:
            await send_json({"_tag": "Chunk", "requestId": req_id, "values": values})

        try:
            while True:
                opcode, payload = await ws_read_frame(reader)
                if opcode == 0x8:  # Close
                    writer.write(ws_encode_frame(b"", opcode=0x8))
                    await writer.drain()
                    break
                if opcode == 0x9:  # Ping
                    writer.write(ws_encode_frame(payload, opcode=0xA))
                    await writer.drain()
                    continue
                if opcode not in (0x1, 0x2):
                    continue

                decoded = json.loads(payload.decode("utf-8"))
                messages = decoded if isinstance(decoded, list) else [decoded]
                for msg in messages:
                    tag = msg.get("_tag")
                    if tag == "Ping":
                        await send_json({"_tag": "Pong"})
                    elif tag in ("Ack", "Interrupt", "Eof"):
                        continue
                    elif tag == "Request":
                        await self._dispatch_rpc(msg, writer, send_json, send_exit, send_chunk)
        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        finally:
            self._config_subscribers = [
                (w, rid) for (w, rid) in self._config_subscribers if w is not writer
            ]
            self._log("WS closed")

    async def _dispatch_rpc(
        self,
        msg: dict[str, Any],
        writer: asyncio.StreamWriter,
        send_json,
        send_exit,
        send_chunk,
    ) -> None:
        req_id = msg.get("id")
        method = msg.get("tag", "")
        payload = msg.get("payload") or {}
        self._log(f"RPC {method} (id={req_id})")

        if method == "subscribeServerConfig":
            self._config_subscribers.append((writer, req_id))
            await send_chunk(
                req_id,
                [
                    {"version": 1, "type": "snapshot", "config": self._server_config()},
                    {
                        "version": 1,
                        "type": "environmentThemesUpdated",
                        "payload": {"themes": [self.theme_state.built_theme]},
                    },
                ],
            )
            return

        if method == "subscribeServerLifecycle":
            await send_chunk(
                req_id,
                [
                    {
                        "version": 1,
                        "sequence": 1,
                        "type": "welcome",
                        "payload": {
                            "environment": self.env_descriptor,
                            "cwd": "/Users/demo/parley",
                            "projectName": "parley",
                            "bootstrapStatus": "complete",
                            "bootstrapProjectId": fixtures.PROJECT_JUNIPER,
                            "bootstrapThreadId": fixtures.THREAD_JUNIPER_MAIN,
                        },
                    },
                    {
                        "version": 1,
                        "sequence": 2,
                        "type": "ready",
                        "payload": {
                            "at": fixtures.iso(0),
                            "environment": self.env_descriptor,
                        },
                    },
                ],
            )
            return

        if method == "orchestration.subscribeShell":
            await send_chunk(
                req_id,
                [{"kind": "snapshot", "snapshot": self._shell_snapshot()}],
            )
            return

        if method == "orchestration.subscribeThread":
            tid = payload.get("threadId")
            proj = self.projections.get(tid)
            if proj is not None:
                await send_chunk(
                    req_id,
                    [
                        {
                            "kind": "snapshot",
                            "snapshotSequence": 1,
                            "projection": proj,
                            "historyCursor": None,
                            "hasMoreHistory": False,
                            "latestLocalTurnOrdinal": len(proj["turnItems"]),
                        },
                        {"kind": "synchronized"},
                    ],
                )
            else:
                await send_chunk(req_id, [{"kind": "synchronized"}])
            return

        if method == "orchestration.getThreadProjection":
            tid = payload.get("threadId")
            proj = self.projections.get(tid)
            await send_exit(
                req_id,
                {
                    "snapshotSequence": 1,
                    "projection": proj,
                    "historyCursor": None,
                    "hasMoreHistory": False,
                },
            )
            return

        if method == "orchestration.getArchivedShellSnapshot":
            await send_exit(
                req_id,
                {
                    "schemaVersion": 2,
                    "snapshotSequence": 1,
                    "threads": [],
                    "archivedThreads": [],
                },
            )
            return

        if method == "orchestration.getThreadTitles":
            await send_exit(req_id, {t["id"]: t["title"] for t in self.thread_shells})
            return

        if method == "orchestration.getThreadFamily":
            tid = payload.get("threadId", "")
            await send_exit(req_id, {"rootThreadId": tid, "threads": []})
            return

        if method == "orchestration.getWorktreeThreadIds":
            await send_exit(req_id, {"threadIds": []})
            return

        if method == "assets.createUrl":
            resource = payload.get("resource") or {}
            if resource.get("_tag") == "environment-theme-background":
                tid = resource.get("themeId", "parley")
                await send_exit(
                    req_id,
                    {
                        "relativeUrl": f"/api/assets/parley-demo/{tid}-background.png",
                        "expiresAt": 4102444800000,
                        "fileRevision": f"rev-{self.theme_state.revision}",
                    },
                )
                return
            await send_json(
                {
                    "_tag": "Exit",
                    "requestId": req_id,
                    "exit": {
                        "_tag": "Failure",
                        "cause": [
                            {
                                "_tag": "Fail",
                                "error": {
                                    "_tag": "AssetProjectFaviconNotFoundError",
                                    "projectId": resource.get("projectId", ""),
                                },
                            }
                        ],
                    },
                }
            )
            return

        if method == "server.probe":
            await send_exit(req_id, {"serverTime": fixtures.iso(0)})
            return

        if method == "server.getConfig":
            await send_exit(req_id, self._server_config())
            return

        if method == "git.status":
            await send_exit(
                req_id,
                {
                    "branch": "main",
                    "hasWorkingTreeChanges": False,
                    "workingTree": {"files": [], "insertions": 0, "deletions": 0},
                    "hasUpstream": True,
                    "aheadCount": 0,
                    "behindCount": 0,
                    "pr": None,
                },
            )
            return

        if method == "git.listBranches":
            await send_exit(
                req_id,
                {
                    "branches": [{"name": "main", "current": True, "isDefault": True}],
                    "isRepo": True,
                    "hasOriginRemote": True,
                },
            )
            return

        if method == "projects.listEntries":
            await send_exit(req_id, {"entries": [], "truncated": False})
            return

        if method == "server.refreshProviders":
            await send_exit(req_id, {"providers": self.providers})
            return

        if method in (
            "subscribeTerminalMetadata",
            "subscribeAuthAccess",
            "subscribeResourceTelemetry",
            "subscribeDiscoveredLocalServers",
            "subscribeDeviceState",
            "subscribeProjectClones",
            "subscribeVcsBranch",
            "subscribeVcsStatus",
            "workflows.subscribe",
            "scheduledTasks.subscribe",
            "orchestration.subscribePromptSuggestion",
        ) or method.startswith("subscribe"):
            # Keep quiet streaming subscriptions open cleanly without emitting errors
            if method == "subscribeAuthAccess":
                await send_chunk(
                    req_id,
                    [{"version": 1, "type": "snapshot", "payload": {"pairingLinks": [], "clientSessions": []}}],
                )
            elif method == "subscribeDiscoveredLocalServers":
                await send_chunk(req_id, [{"servers": [], "scannedAt": fixtures.iso(0)}])
            elif method == "workflows.subscribe":
                await send_chunk(req_id, [{"type": "snapshot", "runs": [], "definitions": []}])
            elif method == "scheduledTasks.subscribe":
                await send_chunk(req_id, [{"type": "snapshot", "tasks": []}])
            return

        if method == "workflows.counts":
            await send_exit(req_id, {"running": 0, "waiting": 0, "failed": 0})
            return

        # Default benign acknowledgement for any optional background RPC
        await send_exit(req_id, {})

    async def start(self, host: str = "127.0.0.1", port: int = 4173) -> tuple[str, int]:
        self._server = await asyncio.start_server(self.handle_client, host, port)
        sock = self._server.sockets[0]
        actual_host, actual_port = sock.getsockname()[:2]
        return actual_host, actual_port

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()


def resolve_client_assets(
    app_arg: Optional[str] = None, client_dir_arg: Optional[str] = None
) -> tuple[ClientAssets, str]:
    if client_dir_arg:
        return ClientAssets(client_dir=Path(client_dir_arg)), "custom-build"
    asar_path, version = install.find_asar(app_arg)
    if not asar_path:
        raise FileNotFoundError(
            "Could not locate T3 Code's app.asar. Pass --app '/path/to/T3 Code.app' "
            "or --client-dir '/path/to/apps/web/dist'."
        )
    return ClientAssets(asar_path=Path(asar_path)), version or "nightly"


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Run the clean-room Parley Theme Visualizer against T3 Code's web client."
    )
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=4173)
    ap.add_argument("--app", help="Path to T3 Code.app or app.asar")
    ap.add_argument("--client-dir", help="Path to a built T3 Code web client directory")
    ap.add_argument("--palette", default=install.DEFAULT_PALETTE)
    ap.add_argument("--accent", default=None)
    ap.add_argument("--texture", default="topographic")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--wallpaper", type=Path, default=None)
    ap.add_argument("--wallpaper-opacity", type=float, default=0.28)
    ap.add_argument("--open", action="store_true", help="Open the visualizer in your browser")
    ap.add_argument("--verbose", action="store_true")
    return ap.parse_args(argv)


async def _run(args: argparse.Namespace) -> None:
    assets, version = resolve_client_assets(args.app, args.client_dir)
    state = ThemeState(
        palette=args.palette,
        accent=args.accent,
        texture="wallpaper" if args.wallpaper else args.texture,
        auto=args.auto,
        wallpaper_path=args.wallpaper,
        wallpaper_opacity=args.wallpaper_opacity,
    )
    srv = VisualizerServer(assets, state, app_version=version, verbose=args.verbose)
    host, port = await srv.start(args.host, args.port)
    url = f"http://{host}:{port}/{fixtures.ENV_ID}/{fixtures.THREAD_JUNIPER_MAIN}"
    print(f"Parley Visualizer ready on {url}")
    print(f"  Client:  {assets.source_label} (T3 Code {version})")
    print(f"  Theme:   {state.meta['themeName']}")
    print("  Press Ctrl+C to stop.")
    if args.open:
        webbrowser.open(url)
    try:
        await asyncio.Future()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        await srv.stop()


def main() -> None:
    try:
        asyncio.run(_run(parse_args()))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
