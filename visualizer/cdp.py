"""Minimal zero-dependency Chrome DevTools Protocol (CDP) driver (stdlib only)."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import platform
import shutil
import struct
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Optional


def find_chrome(explicit: Optional[str] = None) -> Path:
    if explicit:
        p = Path(explicit)
        if p.is_file():
            return p
        raise FileNotFoundError(f"Browser not found at {explicit}")

    candidates: list[str] = []
    system = platform.system()
    if system == "Darwin":
        candidates = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        ]
    elif system == "Windows":
        for root in (
            os.environ.get("PROGRAMFILES", ""),
            os.environ.get("PROGRAMFILES(X86)", ""),
            os.environ.get("LOCALAPPDATA", ""),
        ):
            if root:
                candidates.extend(
                    [
                        os.path.join(root, "Google", "Chrome", "Application", "chrome.exe"),
                        os.path.join(root, "Chromium", "Application", "chrome.exe"),
                        os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe"),
                    ]
                )
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "brave-browser"):
            found = shutil.which(name)
            if found:
                candidates.append(found)

    for c in candidates:
        if os.path.isfile(c):
            return Path(c)
    raise FileNotFoundError(
        "Could not locate Chrome, Chromium, Brave, or Edge. Pass --chrome /path/to/chrome."
    )


def _encode_client_frame(payload: bytes, opcode: int = 0x1) -> bytes:
    mask = os.urandom(4)
    n = len(payload)
    out = bytearray([0x80 | opcode])
    if n < 126:
        out.append(0x80 | n)
    elif n < 65536:
        out.append(0x80 | 126)
        out.extend(struct.pack(">H", n))
    else:
        out.append(0x80 | 127)
        out.extend(struct.pack(">Q", n))
    out.extend(mask)
    masked = bytearray(payload)
    for i in range(n):
        masked[i] ^= mask[i & 3]
    out.extend(masked)
    return bytes(out)


async def _read_server_frame(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    hdr = await reader.readexactly(2)
    b1, b2 = hdr[0], hdr[1]
    opcode = b1 & 0x0F
    length = b2 & 0x7F
    if length == 126:
        length = struct.unpack(">H", await reader.readexactly(2))[0]
    elif length == 127:
        length = struct.unpack(">Q", await reader.readexactly(8))[0]
    payload = await reader.readexactly(length)
    return opcode, payload


class CDPBrowser:
    """Headless Chrome controller over raw CDP WebSocket."""

    def __init__(self, chrome_path: Path, width: int = 1280, height: int = 800, scale: float = 2.0):
        self.chrome_path = chrome_path
        self.width = width
        self.height = height
        self.scale = scale
        self._tmpdir: Optional[tempfile.TemporaryDirectory[str]] = None
        self._proc: Optional[subprocess.Popen[bytes]] = None
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None
        self._rx_task: Optional[asyncio.Task[None]] = None
        self._pending: dict[int, asyncio.Future[dict[str, Any]]] = {}
        self._next_id = 0
        self.console_logs: list[str] = []
        self.exceptions: list[str] = []

    async def __aenter__(self) -> "CDPBrowser":
        self._tmpdir = tempfile.TemporaryDirectory(prefix="parley-cdp-")
        user_data = self._tmpdir.name
        cmd = [
            str(self.chrome_path),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--disable-sync",
            "--disable-extensions",
            "--hide-scrollbars",
            f"--window-size={self.width},{self.height}",
            f"--user-data-dir={user_data}",
            "--remote-debugging-port=0",
            "about:blank",
        ]
        self._proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        # Wait for DevToolsActivePort written inside user_data
        port_file = Path(user_data) / "DevToolsActivePort"
        port = 0
        for _ in range(300):
            if port_file.is_file():
                lines = port_file.read_text(encoding="utf-8").splitlines()
                if lines and lines[0].strip().isdigit():
                    port = int(lines[0].strip())
                    break
            if self._proc.poll() is not None:
                err = (self._proc.stderr.read() if self._proc.stderr else b"").decode("utf-8", errors="ignore")
                await self.__aexit__()
                raise RuntimeError(f"Chrome exited early: {err}")
            await asyncio.sleep(0.05)
        if not port:
            await self.__aexit__()
            raise RuntimeError("Timed out waiting for Chrome DevTools port.")

        # Fetch page target WebSocket URL
        ws_url = ""
        for _ in range(60):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2.0) as resp:
                    targets = json.loads(resp.read().decode("utf-8"))
                page_targets = [t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
                if page_targets:
                    ws_url = page_targets[0]["webSocketDebuggerUrl"]
                    break
            except OSError:
                pass
            await asyncio.sleep(0.05)
        if not ws_url:
            raise RuntimeError("Could not find Chrome page target.")

        await self._connect_ws(ws_url)
        await self.send("Page.enable")
        await self.send("Runtime.enable")
        await self.send("Log.enable")
        await self.set_viewport(self.width, self.height, self.scale)
        return self

    async def __aexit__(self, *_exc: Any) -> None:
        if self._rx_task is not None:
            self._rx_task.cancel()
        if self._writer is not None and not self._writer.is_closing():
            self._writer.close()
        if self._proc is not None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        if self._tmpdir is not None:
            self._tmpdir.cleanup()

    async def _connect_ws(self, ws_url: str) -> None:
        parsed = urllib.parse.urlsplit(ws_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
        self._reader, self._writer = await asyncio.open_connection(host, port, limit=64 * 1024 * 1024)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self._writer.write(req.encode("ascii"))
        await self._writer.drain()
        status = await self._reader.readline()
        if b"101" not in status:
            raise RuntimeError(f"CDP WebSocket handshake failed: {status!r}")
        while True:
            line = await self._reader.readline()
            if line in (b"\r\n", b"\n", b""):
                break
        self._rx_task = asyncio.create_task(self._rx_loop())

    async def _rx_loop(self) -> None:
        assert self._reader is not None and self._writer is not None
        try:
            while True:
                opcode, payload = await _read_server_frame(self._reader)
                if opcode == 0x8:
                    break
                if opcode == 0x9:
                    self._writer.write(_encode_client_frame(payload, opcode=0xA))
                    await self._writer.drain()
                    continue
                if opcode != 0x1:
                    continue
                msg = json.loads(payload.decode("utf-8"))
                if "id" in msg:
                    fut = self._pending.pop(msg["id"], None)
                    if fut is not None and not fut.done():
                        fut.set_result(msg)
                else:
                    method = msg.get("method")
                    params = msg.get("params") or {}
                    if method == "Runtime.consoleAPICalled":
                        ctype = params.get("type", "log")
                        parts = []
                        for a in params.get("args", []):
                            if "value" in a:
                                parts.append(str(a["value"]))
                            elif "preview" in a and a["preview"].get("properties"):
                                props = ", ".join(
                                    f"{p.get('name')}: {p.get('value')}"
                                    for p in a["preview"]["properties"][:10]
                                )
                                parts.append("{" + props + "}")
                            else:
                                parts.append(str(a.get("description", "")))
                        self.console_logs.append(f"[{ctype}] {' '.join(parts)}")
                    elif method == "Runtime.exceptionThrown":
                        det = params.get("exceptionDetails") or {}
                        exc = det.get("exception") or {}
                        self.exceptions.append(exc.get("description") or det.get("text") or str(det))
        except asyncio.CancelledError:
            pass
        except Exception:
            pass

    async def send(self, method: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        assert self._writer is not None
        self._next_id += 1
        req_id = self._next_id
        fut: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._pending[req_id] = fut
        body = json.dumps({"id": req_id, "method": method, "params": params or {}}).encode("utf-8")
        self._writer.write(_encode_client_frame(body))
        await self._writer.drain()
        resp = await asyncio.wait_for(fut, timeout=30.0)
        if "error" in resp:
            raise RuntimeError(f"CDP {method} failed: {resp['error']}")
        return resp.get("result") or {}

    async def set_viewport(self, width: int, height: int, scale: float = 2.0) -> None:
        await self.send(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": width,
                "height": height,
                "deviceScaleFactor": scale,
                "mobile": False,
            },
        )

    async def set_color_scheme(self, scheme: str) -> None:
        await self.send(
            "Emulation.setEmulatedMedia",
            {"features": [{"name": "prefers-color-scheme", "value": scheme}]},
        )

    async def navigate(self, url: str) -> None:
        self.console_logs.clear()
        self.exceptions.clear()
        await self.send("Page.navigate", {"url": url})

    async def eval_js(self, expr: str, await_promise: bool = True) -> Any:
        res = await self.send(
            "Runtime.evaluate",
            {
                "expression": expr,
                "returnByValue": True,
                "awaitPromise": await_promise,
            },
        )
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return (res.get("result") or {}).get("value")

    async def wait_for(self, predicate_js: str, timeout: float = 15.0) -> bool:
        deadline = asyncio.get_running_loop().time() + timeout
        while asyncio.get_running_loop().time() < deadline:
            try:
                ok = await self.eval_js(f"Boolean({predicate_js})")
                if ok:
                    return True
            except Exception:
                pass
            await asyncio.sleep(0.15)
        return False

    async def screenshot(
        self,
        out_path: Path,
        *,
        clip: Optional[dict[str, float]] = None,
    ) -> None:
        params: dict[str, Any] = {"format": "png", "fromSurface": True}
        if clip is not None:
            params["clip"] = {**clip, "scale": clip.get("scale", self.scale)}
        res = await self.send("Page.captureScreenshot", params)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(base64.b64decode(res["data"]))

    async def screenshot_bytes(self, *, clip: Optional[dict[str, float]] = None) -> bytes:
        params: dict[str, Any] = {"format": "png", "fromSurface": True}
        if clip is not None:
            params["clip"] = {**clip, "scale": clip.get("scale", self.scale)}
        res = await self.send("Page.captureScreenshot", params)
        return base64.b64decode(res["data"])
