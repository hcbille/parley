"""Read-only static asset loader for T3 Code's built web client.

Reads `apps/server/dist/client/` directly out of an installed T3 Code desktop
`app.asar` (never modifying it) or from a plain directory (`--client-dir`).
"""

from __future__ import annotations

import json
import mimetypes
import struct
from pathlib import Path
from typing import Optional

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("application/manifest+json", ".webmanifest")


def guess_mime(path: str) -> str:
    mime, _ = mimetypes.guess_type(path)
    return mime or "application/octet-stream"


class ClientAssets:
    """Serve T3 Code's prebuilt web client assets from an ASAR or directory."""

    def __init__(self, asar_path: Optional[Path] = None, client_dir: Optional[Path] = None):
        self.asar_path = asar_path
        self.client_dir = client_dir
        self._data_offset = 0
        self._index: dict[str, tuple[int, int]] = {}
        self.source_label = ""

        if client_dir is not None:
            if not (client_dir / "index.html").is_file():
                raise FileNotFoundError(f"No index.html in {client_dir}")
            self.source_label = str(client_dir)
        elif asar_path is not None:
            self._load_asar_index(asar_path)
            self.source_label = str(asar_path)
        else:
            raise ValueError("Either asar_path or client_dir is required.")

    def _load_asar_index(self, asar_path: Path) -> None:
        with asar_path.open("rb") as fh:
            fh.read(4)
            header_size = struct.unpack("<I", fh.read(4))[0]
            fh.read(4)
            json_size = struct.unpack("<I", fh.read(4))[0]
            header = json.loads(fh.read(json_size))
        self._data_offset = 8 + header_size

        node = header
        for part in ("apps", "server", "dist", "client"):
            files = node.get("files") if isinstance(node, dict) else None
            if not isinstance(files, dict) or part not in files:
                raise FileNotFoundError(
                    f"Could not find apps/server/dist/client inside {asar_path}"
                )
            node = files[part]

        def walk(curr: dict, prefix: str = "") -> None:
            for name, entry in curr.get("files", {}).items():
                rel = f"{prefix}/{name}" if prefix else name
                if "files" in entry:
                    walk(entry, rel)
                elif "offset" in entry and "size" in entry:
                    self._index[rel] = (int(entry["offset"]), int(entry["size"]))

        walk(node)
        if "index.html" not in self._index:
            raise FileNotFoundError(f"No index.html inside {asar_path}")

    def read(self, rel_path: str) -> Optional[tuple[bytes, str]]:
        clean = rel_path.lstrip("/")
        if ".." in clean.split("/"):
            return None
        if self.client_dir is not None:
            target = (self.client_dir / clean).resolve()
            root = self.client_dir.resolve()
            if root not in target.parents and target != root:
                return None
            if not target.is_file():
                return None
            return target.read_bytes(), guess_mime(clean)

        loc = self._index.get(clean)
        if loc is None or self.asar_path is None:
            return None
        offset, size = loc
        with self.asar_path.open("rb") as fh:
            fh.seek(self._data_offset + offset)
            return fh.read(size), guess_mime(clean)
