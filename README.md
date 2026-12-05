<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/logo-light.svg" />
    <img src="assets/logo-dark.svg" alt="Parley — T3 Code Themes" height="68" />
  </picture>
</p>

<p align="center">
  <strong>Calm chat themes for <a href="https://github.com/pingdotgg/t3code">T3 Code</a>.</strong><br />
  Two chat styles · 22 palettes (11 auto light/dark pairs) · 4 textures + custom wallpapers · Python stdlib only.
</p>

<p align="center">
  <a href="#quick-install">Quick Install</a> ·
  <a href="#two-chat-styles">Two Styles</a> ·
  <a href="#work-log-on-demand">Work Log</a> ·
  <a href="#palettes">Palettes</a> ·
  <a href="#backgrounds--custom-wallpaper">Backgrounds</a> ·
  <a href="#options">Options</a> ·
  <a href="#theme-visualizer">Visualizer</a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/hero-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="screenshots/hero-light.png" />
  <img src="screenshots/hero-dark.png" alt="Parley Messenger style in T3 Code — Solarized with topographic contours" />
</picture>

> Captured on T3 Code's own web client using Parley's clean-room [Theme Visualizer](#theme-visualizer). Switches automatically between Solarized Dark and Solarized Light to match your GitHub theme.

## Quick install

Requires the T3 Code desktop app (opened at least once) and Python 3. No third-party packages needed.

```sh
git clone https://github.com/hcbille/parley.git
cd parley
python3 install.py
```

No git? Download the **Source code (zip)** from the [latest release](https://github.com/hcbille/parley/releases/latest), unzip it, and run `python3 install.py` inside the folder.

The interactive installer reads your local T3 Code projects (read-only), lets you pick which ones get the Messenger look, choose a palette and accent, and installs all four background variants together under `"Parley · …"` in T3 Code's settings.

Or pass flags directly:

```sh
python3 install.py --project "Juniper" --palette solarized-dark --auto
```

Then pick any **Parley** theme in T3 Code's settings. If one is already active, switch to another theme and back to reload the CSS.

---

## Two chat styles

Parley lets you keep everyday coding sessions focused while turning conversational projects into a quiet messaging app:

- **Messenger** (projects you pick): two-sided chat bubbles, recessed fenced code blocks, the project as a contact in the header, a pill-shaped composer (`"Message ‹project›"`), hover-revealed message actions, and background work tucked away until you ask for it.
- **Default chat** (every other project): your messages in bubbles, replies with a thin accent rail, tool steps as quiet cards, and `"Worked for …"` dividers.

| Default chat (coding projects) | Messenger (with a magenta accent) |
| --- | --- |
| ![Default chat style in parley](screenshots/default-chat.png) | ![Messenger style with a magenta accent](screenshots/accent-magenta.png) |

In Messenger projects the bubbles stay clean until you point at one: its copy, edit, fork, and reply buttons fade in beside the bubble's outer bottom corner (turn them off with `--no-hover-actions`):

![Pointing at bubbles in a Messenger project: your bubble shows its action buttons on the left, the agent's reply shows its own on the right, and both hide again](screenshots/hover-actions.gif)

---

## Work log on demand

In a Messenger project, the chat shows only the conversation: your messages, the agent's replies, and a typing bubble while it works. Tool calls, file edits, shell commands, thoughts, and `"Worked for …"` dividers stay hidden while you chat.

Toggle the **thread details panel** (top-right button or its shortcut) whenever you want to inspect what happened. Everything appears in order right between the bubbles — quiet step cards, dashed thought bubbles, `"Worked for …"` pills, and a `work log` tag in the header:

![Toggling Thread Details in a Messenger project: the work log appears between the bubbles, expands into tool steps, and hides again](screenshots/work-log-toggle.gif)

Side by side:

| While you chat | Thread Details toggled open |
| --- | --- |
| ![Clean Messenger conversation](screenshots/hero-dark.png) | ![Messenger work log revealed with tool steps and thoughts](screenshots/work-log-open.png) |

Toggle the panel off and the thread returns to pure conversation. Nothing is removed — it's T3 Code's own rows shown or hidden, so live updates keep streaming. **Errors, approval requests, interactive prompts, and usage-limit notices always stay visible** so you never miss one.

---

## Palettes

Twenty-two curated palettes (11 light/dark pairs) with automatic WCAG AA bubble contrast. Every palette supports `--auto` to switch smoothly between light and dark with your system appearance:

```sh
python3 install.py --palette nord --auto
```

| [Solarized](https://ethanschoonover.com/solarized/) · `solarized-dark` / `solarized-light` (default, cyan) | [Nord](https://www.nordtheme.com) · `nord` / `nord-light` (cyan) |
| --- | --- |
| ![Solarized Light and Dark split](screenshots/palettes/solarized-pair.png) | ![Nord Light and Dark split](screenshots/palettes/nord-pair.png) |
| **[Dracula](https://draculatheme.com)** · `dracula` / `dracula-alucard` (violet) | **[Gruvbox](https://github.com/morhetz/gruvbox)** · `gruvbox-dark` / `gruvbox-light` (orange) |
| ![Dracula Alucard and Dark split](screenshots/palettes/dracula-pair.png) | ![Gruvbox Light and Dark split](screenshots/palettes/gruvbox-pair.png) |
| **[One](https://github.com/atom/atom/tree/master/packages/one-dark-syntax)** · `one-dark` / `one-light` (blue) | **[Tokyo Night](https://github.com/enkia/tokyo-night-vscode-theme)** · `tokyo-night` / `tokyo-night-day` (blue) |
| ![One Light and Dark split](screenshots/palettes/one-pair.png) | ![Tokyo Night Day and Night split](screenshots/palettes/tokyo-night-pair.png) |
| **[Catppuccin](https://catppuccin.com)** · `catppuccin-mocha` / `catppuccin-latte` (violet) | **[Rosé Pine](https://rosepinetheme.com)** · `rose-pine` / `rose-pine-dawn` (violet) |
| ![Catppuccin Latte and Mocha split](screenshots/palettes/catppuccin-pair.png) | ![Rosé Pine Dawn and Rosé Pine split](screenshots/palettes/rose-pine-pair.png) |

| **[Trans](https://github.com/jessthespacer/lgbtq-ohmyposh-themes)** · `trans-dark` / `trans-light` (magenta; try `--accent blue`) | **Palestine** · `palestine-dark` / `palestine-light` (green; try `--accent red`) | **Irish** · `irish-dark` / `irish-light` (orange; try `--accent green`) |
| --- | --- | --- |
| ![Trans Light and Dark split](screenshots/palettes/trans-pair.png) | ![Palestine Light and Dark split](screenshots/palettes/palestine-pair.png) | ![Irish Light and Dark split](screenshots/palettes/irish-pair.png) |

Missing your favourite palette? Request one (or upvote an existing request) in the [Theme & palette requests](https://github.com/hcbille/parley/issues/13) thread.

### Accents & your own colours

The accent tints your bubbles, links, buttons, and `"typing…"`. Use any palette hue (`yellow`, `orange`, `red`, `magenta`, `violet`, `blue`, `cyan`, `green`) or any `#hex` colour — and override any slot with `--colour`:

```sh
python3 install.py --palette solarized-dark --accent magenta
python3 install.py --palette nord --accent "#f2a65a" --colour background=#232831 --colour surface=#2f3542
```

![Nord with an orange accent and a darker custom canvas](screenshots/custom.png)

<details>
<summary>Colour slots &amp; <code>--colour</code> reference</summary>

| Slot | Used for |
| --- | --- |
| `background` | The chat canvas |
| `surface` | Panels, the composer, and the agent's bubbles |
| `subtle`, `muted` | Faint lines and secondary text |
| `text`, `strong`, `bright`, `me-text` | Body text, emphasised text, highlights, and text in your bubbles (auto-adjusted for WCAG AA contrast by default) |
| `yellow` … `green` | The eight hues: accents, warnings, errors, syntax |
| `sidebar` | Sidebar surface (defaults to slightly darker than `background`) |

Run `python3 install.py --list-palettes` to see every palette ID and pair, or `--reset-colours` to drop custom overrides.

</details>

---

## Backgrounds & custom wallpaper

Every install writes four themes sharing your chosen palette — differing only in the canvas texture. All textures inherit their ink colour from your active palette.

| Plain (dots in Messenger) | Topographic |
| --- | --- |
| ![Plain background with faint dots](screenshots/backgrounds/dots.png) | ![Smooth topographic contour lines](screenshots/backgrounds/topographic.png) |
| **Grain** | **Plus marks** |
| ![Fine film grain](screenshots/backgrounds/grain.png) | ![Small plus marks on a grid](screenshots/backgrounds/plus.png) |

### Custom wallpaper (`--wallpaper`)

Pass any `.webp`, `.png`, `.jpg`, or `.jpeg` image (up to 16 MB) to add a fifth `"… · Wallpaper"` theme rendered through T3 Code's native `var(--theme-background-image)` under a palette-tinted scrim:

```sh
python3 install.py --wallpaper ~/Pictures/horizon.jpg --wallpaper-opacity 0.30
```

![Parley with a custom mountain wallpaper under a palette-tinted scrim](screenshots/backgrounds/wallpaper.png)

---

## Options

The installer saves your choices inside the installed theme so future runs remember them automatically.

**Chat & layout**
```sh
python3 install.py --project "Juniper" --project "Notes"   # Messenger look for these projects
python3 install.py --no-projects                            # Default chat style everywhere
python3 install.py --no-default-chat                        # Keep T3 Code's stock look on non-Messenger projects
python3 install.py --hover-actions                          # Reveal copy/edit/fork/reply on bubble hover (default)
python3 install.py --no-hover-actions                       # Hide message action buttons in Messenger projects
python3 install.py --sidebar-on-hover                       # Slide open sidebar out until you hover the left edge
python3 install.py --no-sidebar-on-hover                    # Keep the sidebar pinned
```

With `--sidebar-on-hover`, the open sidebar hides off the left edge and the chat takes its room. Point at the window's left edge and it slides in over the chat; move away and it slides out again after a short delay:

![--sidebar-on-hover: the pointer reaches the left edge, the sidebar slides in over the chat, and slides away again when the pointer leaves](screenshots/sidebar-on-hover.gif)

**Colours & backgrounds**
```sh
python3 install.py --palette nord --accent green            # Palette ID or display name + hue or #hex
python3 install.py --palette solarized-dark --auto          # Pair light & dark variants for OS appearance
python3 install.py --no-auto                                # Switch back to a single light or dark theme
python3 install.py --wallpaper ~/Pictures/bg.jpg            # Add a custom Wallpaper theme
python3 install.py --wallpaper-opacity 0.30                 # Tune wallpaper visibility (0.0–1.0, default 0.25)
python3 install.py --no-wallpaper                           # Remove the custom Wallpaper theme
python3 install.py --reset-colours                          # Clear custom --accent / --colour overrides
```

**Maintenance**
```sh
python3 install.py --check                                  # Verify all selectors against your installed T3 Code
python3 install.py --dry-run                                # Preview files that would be written or removed
python3 install.py --uninstall                              # Back up and remove installed Parley themes
```

---

## Theme visualizer

Parley includes a clean-room, zero-dependency browser visualizer under [`visualizer/`](visualizer/README.md). It reads the real built web client directly (read-only) out of your installed T3 Code app and serves an in-memory mock server with Messenger, Default Chat, Work Log, live typing, and error showcase threads:

```sh
python3 visualizer/server.py --open
```

Use the **Parley** control pill in the bottom-right corner to switch palettes, accents, light/dark `--auto` mode, textures, wallpaper, and toggles live in your browser. To regenerate the README screenshots at Retina resolution (using installed Chrome/Chromium over CDP):

```sh
python3 visualizer/capture.py
```

The animated GIFs (`--only gif,hover-gif,sidebar-gif`) also need [ffmpeg](https://ffmpeg.org) on your `PATH`; every other group is stdlib only.

---

## Under the hood

<details>
<summary><strong>How the Messenger look works</strong></summary>

T3 Code applies one theme across the whole app, but custom CSS can inspect which project is currently open via the sidebar's active row (`aria-current="page"`). Every Messenger rule lives inside a scoped selector written by `install.py`:

```css
:root:has([aria-current="page"]:is([data-sidebar-parent*="<project id>"], [aria-label$=", Juniper"])) {
  /* rules here apply only while a Juniper thread is open */
}
```

`install.py` reads your project IDs from T3 Code's local database (read-only), so hooks work whether threads are flat or grouped in folders, and also injects the project name into the composer placeholder and avatar initials.

In a Messenger project:
- **Work log:** hidden while you chat (errors, approvals, and interactive prompts stay visible); revealed in order between bubbles when Thread Details is open.
- **Calm chrome:** hides the thread title, attach button, and footer meta row; reveals copy/edit/fork/reply beside each bubble on hover (disable with `--no-hover-actions`); shows the model picker only while the composer is empty.
- **Inline times & live typing:** timestamps sit on the last line of each bubble; while the agent runs, the header avatar shows a pulsing dot, `"typing…"` appears, and a three-dot bubble animates in the stream.

</details>

<details>
<summary><strong>Make it yours (theme files &amp; tokens)</strong></summary>

Everything lives in [`theme/`](theme):

| File | Purpose |
| --- | --- |
| [`theme/theme.css`](theme/theme.css) | Token table (Part 1) + lettered, commented feature sections you can tweak or remove |
| [`theme/palettes.json`](theme/palettes.json) | All 22 palettes and `--auto` pair links — add your own and pass `--palette <id>` |
| [`theme/colours.json`](theme/colours.json) | App-wide T3 Code colour roles written with `mix(...)` and `contrast(...)` expressions |
| [`theme/textures/`](theme/textures) | One `.css` file per texture theme; adjust `STRENGTH` in [`make-textures.py`](theme/textures/make-textures.py) or drop in extra `.css` files |

Re-run `python3 install.py` after any edit to rebuild and install.

</details>

<details>
<summary><strong>After a T3 Code update, tests &amp; uninstall</strong></summary>

**Check compatibility after a T3 Code update:**
```sh
python3 install.py --check
```
Inspects every attribute, value, class, and CSS variable Parley relies on against your installed `app.asar` (read-only) and flags anything missing. Pass `--app "/path/to/T3 Code.app"` for custom install locations.

**Run unit tests (stdlib only):**
```sh
python3 -m unittest discover -s tests -v
```

**Uninstall cleanly:**
```sh
python3 install.py --uninstall
```
Backs up replaced or removed themes to `~/.t3/userdata/theme-backups/` (keeping the latest 5 backups per theme) and removes any companion wallpaper image.

</details>

## Values

Parley is built and maintained by a leftist trans woman. Software isn't neutral, and neither am I: I stand for trans liberation, a free Palestine, anti-colonial solidarity, and a world where technology serves people rather than profit or oppression. If that bothers you, you're free to fork it or use something else.

## Notes & License

- Unofficial community theme, not affiliated with T3 Code or the colour schemes' authors. Each palette uses its authors' published colours (linked above).
- Tested on macOS with T3 Code (Nightly) 0.1.14; `install.py` auto-detects default data and app paths on macOS, Windows, and Linux (`--userdata` and `--app` override both).
- T3 Code caps custom CSS at 100,000 characters. `install.py` strips comments and indentation automatically (the largest `--auto` Topographic theme is ~82,000 chars) and refuses to write if a theme exceeds the cap.
- Licensed under [MIT](LICENSE).

Made in 2026 by HC Bille 🏳️‍⚧️
