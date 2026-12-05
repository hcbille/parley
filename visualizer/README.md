# Parley Theme Visualizer

A clean-room, zero-dependency Python 3 visualizer and screenshot generator for Parley.

Instead of cloning or patching T3 Code, it reads the built web client directly (read-only) out of your installed T3 Code desktop app (`app.asar`) — or any `--client-dir` build — and serves an in-memory mock T3 Code HTTP + WebSocket RPC server populated with Parley showcase threads.

## Interactive browser preview

```sh
python3 visualizer/server.py --open
```

Click the **Parley** pill at the bottom-right to switch palettes, accents, light/dark `--auto` mode, backgrounds (including custom wallpaper), Messenger mode, hover actions, and sidebar-on-hover live against the real T3 Code UI.

Useful flags:

- `--palette solarized-dark` — initial palette
- `--accent magenta` — initial accent hue or `#hex`
- `--texture topographic` — `plain`, `topographic`, `grain`, `plus`, or `wallpaper`
- `--auto` — enable paired light/dark switching
- `--wallpaper ~/Pictures/bg.jpg` — preview your own wallpaper image
- `--app "/path/to/T3 Code.app"` — explicit app or `app.asar` path
- `--client-dir /path/to/dist/client` — serve a locally built T3 Code web client instead of `app.asar`

## Regenerate README screenshots

Requires Chrome, Chromium, Brave, or Edge (driven via Chrome DevTools Protocol with Python's standard library only):

```sh
python3 visualizer/capture.py
```

Pass `--only hero,work-log` to recapture a subset, or `--chrome /path/to/chrome` for a custom browser path. Groups: `hero`, `styles`, `work-log`, `gif`, `hover-gif`, `sidebar-gif`, `custom`, `palettes`, `backgrounds`, `assets`. The three GIF groups record `screenshots/work-log-toggle.gif`, `screenshots/hover-actions.gif` and `screenshots/sidebar-on-hover.gif`, and need `ffmpeg` on your `PATH`. They move the real pointer over CDP, so CSS `:hover` effects show up in the recording.
