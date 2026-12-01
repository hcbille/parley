# Parley

Chat themes for [T3 Code](https://github.com/pingdotgg/t3code), with thirteen colour palettes (five paired for automatic light/dark switching), four backgrounds, optional custom wallpapers and two chat styles:

- **Messenger**, for the projects you pick: chat bubbles on both sides, the project as a contact in the header, and a pill-shaped composer that says "Message ‹project›". The agent's background work stays hidden while you chat, and shows up in the chat when you want to see it (see [Work log on demand](#work-log-on-demand)).
- **Default chat**, for every other project: your messages in bubbles, replies with a thin accent line, steps as small cards, and "Worked for…" as a divider.

The default is Solarized Dark with a cyan accent. You can pick another palette or accent, pair a light and dark palette with `--auto`, or give your own hex colours.

![Messenger look in a project called t3code, Solarized Dark with the topographic background](screenshots/messenger.png)

| Default chat (every other project) | Messenger with a magenta accent |
| --- | --- |
| ![Default chat style](screenshots/default-chat.png) | ![Messenger look with a magenta accent](screenshots/accent-magenta.png) |

The screenshots are from T3 Code's own web app, running on sample data in the demo build from [t3-themes](https://github.com/SunkenInTime/t3-themes). The demo thread has no tool steps, so the step cards and the work log aren't shown here.

## Work log on demand

In a messenger project, the chat shows only the conversation: your messages, the agent's replies, and a typing bubble while it works. Everything it does in the background is hidden: tool calls, file edits, commands, thoughts and the "Worked for…" line after each run.

To look at that work, toggle the **thread details panel** (the button at the top right of the chat, or its keyboard shortcut). While it's open, the background work appears in the chat itself, in order between the bubbles:

- each step or group of tool calls as a quiet card on the agent's side, which you can expand and collapse as usual,
- thoughts in a dashed thought bubble,
- "Worked for…" as a small centred pill, like a date in a messaging app,
- a "work log" tag next to the project's name in the header, so you can see the mode is on.

Toggle the panel off and the chat is just the conversation again. Nothing is removed; it's the app's own rows, shown or hidden, so live updates keep working while the agent runs. Approval requests, interactive prompts, errors and usage-limit notices always show, so you never miss one.

## Backgrounds

Each install gives you four themes with the same colours. They differ only in the background. In T3 Code's settings they all start with "Parley", so they sit together. The screenshots use Topographic.

| Plain (dots in messenger projects) | Topographic |
| --- | --- |
| ![Plain background with a faint dot pattern](screenshots/backgrounds/dots.png) | ![Contour lines, like a map](screenshots/backgrounds/topographic.png) |
| **Grain** | **Plus marks** |
| ![Fine film grain](screenshots/backgrounds/grain.png) | ![Small plus marks on a grid](screenshots/backgrounds/plus.png) |

The plain theme has no texture in other projects. The textures take their colour from the palette, so they fit every palette.

## Palettes

| Palette | Mode | Accent | Pair (`--auto`) | |
| --- | --- | --- | --- | --- |
| [Solarized Dark](https://ethanschoonover.com/solarized/) (default) | dark | cyan | Solarized Light | ![Solarized Dark](screenshots/palettes/solarized-dark.png) |
| [Solarized Light](https://ethanschoonover.com/solarized/) | light | cyan | Solarized Dark | ![Solarized Light](screenshots/palettes/solarized-light.png) |
| [Nord](https://www.nordtheme.com) | dark | cyan | — | ![Nord](screenshots/palettes/nord.png) |
| [Dracula](https://draculatheme.com) | dark | violet | — | ![Dracula](screenshots/palettes/dracula.png) |
| [Gruvbox Dark](https://github.com/morhetz/gruvbox) | dark | orange | Gruvbox Light | ![Gruvbox Dark](screenshots/palettes/gruvbox-dark.png) |
| [Gruvbox Light](https://github.com/morhetz/gruvbox) | light | orange | Gruvbox Dark | |
| [One Dark](https://github.com/atom/atom/tree/master/packages/one-dark-syntax) | dark | blue | — | ![One Dark](screenshots/palettes/one-dark.png) |
| [Tokyo Night](https://github.com/enkia/tokyo-night-vscode-theme) | dark | blue | Tokyo Night Day | ![Tokyo Night](screenshots/palettes/tokyo-night.png) |
| [Tokyo Night Day](https://github.com/enkia/tokyo-night-vscode-theme) | light | blue | Tokyo Night | |
| [Catppuccin Mocha](https://catppuccin.com) | dark | violet | Catppuccin Latte | ![Catppuccin Mocha](screenshots/palettes/catppuccin-mocha.png) |
| [Catppuccin Latte](https://catppuccin.com) | light | violet | Catppuccin Mocha | |
| [Rosé Pine](https://rosepinetheme.com) | dark | violet | Rosé Pine Dawn | |
| [Rosé Pine Dawn](https://rosepinetheme.com) | light | violet | Rosé Pine | |

The palette shots show the default chat style. Pass `--auto` with any paired palette (for example `python3 install.py --palette catppuccin-mocha --auto`) to install a single theme that switches automatically between its light and dark variants with your system appearance.

### Accents and your own colours

The accent colours your bubbles, links, buttons and "typing…". It can be any of the palette's hues (yellow, orange, red, magenta, violet, blue, cyan, green) or a hex colour. You can also replace any of the palette's colours with your own:

```sh
python3 install.py --palette solarized-dark --accent magenta
python3 install.py --palette nord --accent "#f2a65a" --colour background=#232831 --colour surface=#2f3542
```

![Nord with an orange accent and a darker background](screenshots/custom.png)

| Colour | Used for |
| --- | --- |
| `background` | The chat |
| `surface` | Panels, the composer, the agent's bubbles |
| `subtle`, `muted` | Faint text and lines, secondary text |
| `text`, `strong`, `bright`, `me-text` | Body text, emphasised text, text on strong highlights, text in your bubbles (auto-adjusted for WCAG AA contrast by default) |
| `yellow` … `green` | The eight hues: accents, warnings, errors, code |
| `sidebar` | The sidebar (without it, a little darker than the background) |

`python3 install.py --list-palettes` lists them all. `--reset-colours` drops your own colours and accent again.

## Install

You need the T3 Code desktop app (opened at least once) and Python 3. On a Mac, Python 3 comes with the Xcode Command Line Tools. No other packages are needed.

```sh
git clone https://github.com/hcbille/parley.git
cd parley
python3 install.py
```

The installer lists your projects and palettes and asks three questions:

```
Which projects get the messenger look? Every other project gets the default chat style.
   1. Home Lab
   2. Juniper
Numbers or names, comma-separated. Enter keeps: none. '-' for none: 2

Colours:
   1. Solarized Dark     (dark, accent cyan)
   2. Solarized Light    (light, accent cyan)
   3. Nord               (dark, accent cyan)
   ...
Number or name. Enter keeps: Solarized Dark:
Accent (your bubbles, links, buttons): yellow, orange, red, magenta, violet, blue, cyan, green, or a hex colour like #ff6f91.
Enter keeps: cyan (the palette's own):

Colours: Solarized Dark Cyan
Juniper: messenger look
Installed "Parley · Solarized Dark Cyan"
Installed "Parley · Solarized Dark Cyan · Grain"
Installed "Parley · Solarized Dark Cyan · Plus marks"
Installed "Parley · Solarized Dark Cyan · Topographic"
```

Then pick one of the four themes in T3 Code's settings. If one was already picked, switch to another theme and back.

### Options

```sh
python3 install.py --project "Juniper" --project "Notes"   # skip the questions
python3 install.py --no-projects                            # default chat style everywhere
python3 install.py --no-default-chat                        # other projects keep T3 Code's own look
python3 install.py --default-chat                           # turn it back on
python3 install.py --sidebar-on-hover                       # open sidebar hides until you point at the left edge
python3 install.py --no-sidebar-on-hover                    # the sidebar stays put again
python3 install.py --hover-actions                          # reveal copy/edit/fork/reply on bubble hover (default)
python3 install.py --no-hover-actions                       # hide message action buttons in messenger projects
python3 install.py --palette nord --accent green            # colours, see above (accepts id or display name)
python3 install.py --palette solarized-dark --auto          # pair light and dark variants for system appearance
python3 install.py --no-auto                                # single light or dark theme again
python3 install.py --wallpaper ~/Pictures/bg.jpg            # add a Wallpaper theme using your own image (<= 16 MB)
python3 install.py --wallpaper ~/Pictures/bg.jpg --wallpaper-opacity 0.3
python3 install.py --no-wallpaper                           # remove the custom wallpaper theme
python3 install.py --uninstall                              # back up and remove installed Parley themes
python3 install.py --dry-run                                # show what would be written or removed
python3 install.py --check                                  # check the theme against the installed app
```

The installer saves your choices in the installed theme. Running it again asks with the same answers filled in, and when it runs with options or without a terminal it keeps the rest of them.

With `--sidebar-on-hover`, the sidebar takes no room while it's open: it waits off the left edge with a faint edge handle, and slides in over the chat when you point at the window's left edge. It stays while the pointer or the keyboard focus is in it. Close the sidebar in the app as usual for T3 Code's own hidden state. (A sidebar closed in the app can't open on hover: the app makes it ignore the mouse and keyboard while it's closed.)

With `--wallpaper`, the image (`.webp`, `.png`, `.jpg` or `.jpeg`, up to 16 MB) is copied beside a new `"… · Wallpaper"` theme and shown via T3 Code's native `var(--theme-background-image)` under a palette-tinted scrim so text stays readable in both light and dark modes. Tune the image's visibility with `--wallpaper-opacity` (`0.0` to `1.0`, default `0.25`).

## How the messenger look works

T3 Code has no per-project theme setting; a theme applies to the whole app. But a theme can include custom CSS, and CSS can tell which project is open. In the sidebar, the open thread's row has `aria-current="page"`, and its label ends with the project's name. So every messenger rule sits inside a block like this:

```css
:root:has([aria-current="page"]:is([data-sidebar-parent*="<project id>"], [aria-label$=", Juniper"])) {
  /* rules here apply only while a Juniper thread is open */
}
```

The installer writes these hooks for you. It finds each project's id in T3 Code's local database (read-only), so the hook works whether or not threads are grouped in project folders. It also writes the name into the composer placeholder and the avatar letters. A project you haven't created yet is matched by its name as soon as it exists. If you rename a project, run the installer again with the new name.

In a messenger project:

- **Work log:** hidden while you chat (errors, approvals and interactive prompts stay visible), shown between the bubbles while the thread details panel is open. See [Work log on demand](#work-log-on-demand).
- **Hidden / hover-only:** the thread title in the header, the attach button, and the row under the composer (branch, access mode). Message action buttons (copy, edit, fork, reply) reveal cleanly beside each bubble on hover by default (pass `--no-hover-actions` to hide them completely). The model picker only shows while the composer is empty.
- **Times:** each time sits on the last line of its message, the way messaging apps do it.
- **Typing:** while the agent works, the header avatar shows a pulsing status dot, the header says "typing…", and a bubble with three dots shows.

## Make it yours

Everything is in [`theme/`](theme):

| File | What it holds |
| --- | --- |
| [`theme.css`](theme/theme.css) | The styling. Part 1 holds every colour, size and text as a token (for example `--messenger-me` for your bubbles, `--messenger-typing-text` for "typing…"). Each feature after that is a lettered, commented section you can change or delete. |
| [`palettes.json`](theme/palettes.json) | The palettes. Add your own by copying one and changing its colours; `--palette` then finds it by its key. |
| [`colours.json`](theme/colours.json) | The app-wide colours (sidebar, panels, buttons, terminal) as T3 Code colour roles, written in palette colours like `surface` or `mix(accent 16%, background)`. |
| [`textures/`](theme/textures) | One CSS file per texture theme. To change a texture's strength, edit `STRENGTH` in [`make-textures.py`](theme/textures/make-textures.py) and run it. Any extra `.css` file you put here becomes another theme. |

`theme.css` is a template: the installer fills in the palette, the project hooks and the names, so install it with `install.py` rather than pasting it into T3 Code. After any edit, run `python3 install.py` again.

## After a T3 Code update

The theme styles the app's own markup, which can change in any release. When that happens, CSS doesn't show an error: a part of the theme just stops working. To find out what changed, run:

```sh
python3 install.py --check
```

It reads every attribute, class and variable the theme's selectors rely on, then looks for each one in the installed app (inside its `app.asar`, read-only). Anything missing is listed with the part of the theme that uses it:

```
T3 Code 0.1.14-nightly.20261130.5492: checked 122 names the theme relies on (33 attributes, 48 values, 29 classes, 12 variables).
All found. The theme matches this version of the app.
```

The installer runs the check at the end, too. It looks for the app in the standard macOS, Windows and Linux locations. For a copy somewhere else, pass `--app "/path/to/T3 Code.app"` or the path to its `app.asar`.

## Tests

Run the unit test suite (standard library only, no extra packages):

```sh
python3 -m unittest discover -s tests -v
```

## Undo

Pick another theme in T3 Code's settings. To remove installed Parley themes cleanly (including any wallpaper image), run:

```sh
python3 install.py --uninstall
```

Each install and uninstall backs up any replaced or removed theme to `~/.t3/userdata/theme-backups/` (keeping the latest 5 backups per theme).

## Notes

- This is an unofficial theme, not affiliated with T3 Code or with the colour schemes' authors. The palettes use each scheme's published colours; follow the links above for the originals.
- Tested on macOS with T3 Code (Nightly) 0.1.14. The installer auto-detects default data and app paths on macOS, Windows and Linux, and accepts `--userdata` and `--app` for custom setups.
- Only the CSS can change per project. The app-wide colours in `colours.json` apply everywhere.
- T3 Code allows 100,000 characters of CSS per theme. The installer leaves out the comments and indentation of `theme.css`, so with one messenger project the largest theme (topographic) is about 64,000 (about 82,000 with `--auto` light/dark). It stops if a theme goes over. `--build` prints the CSS with its comments.

## License

[MIT](LICENSE). The colour palettes are their authors' published colours; see the links under [Palettes](#palettes).
