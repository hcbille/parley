#!/usr/bin/env python3
"""Install Parley, chat themes for T3 Code.

    python3 install.py                           ask for projects, palette and accent
    python3 install.py --project "Notes"         messenger look for Notes (repeat for more)
    python3 install.py --no-projects             no messenger projects: default chat everywhere
    python3 install.py --palette nord            colour palette (--list-palettes shows them)
    python3 install.py --auto                    pair with light/dark counterpart for system mode
    python3 install.py --no-auto                 single light or dark theme again
    python3 install.py --accent magenta          accent: a hue of the palette, or a hex colour
    python3 install.py --colour background=#1b1d23   your own colour for any palette slot (repeat)
    python3 install.py --reset-colours           back to the palette's own colours
    python3 install.py --no-default-chat         keep T3's own chat style outside messenger projects
    python3 install.py --default-chat            turn the default chat style back on
    python3 install.py --sidebar-on-hover        open sidebar hides until you point at the left edge
    python3 install.py --no-sidebar-on-hover     the sidebar stays put again
    python3 install.py --hover-actions           reveal copy/edit/reply/fork on hover in messenger (default)
    python3 install.py --no-hover-actions        hide message action buttons in messenger
    python3 install.py --wallpaper photo.jpg     add a wallpaper theme using your own image
    python3 install.py --wallpaper-opacity 0.25  how strongly the wallpaper shows through (0..1)
    python3 install.py --no-wallpaper            remove the wallpaper theme
    python3 install.py --uninstall               back up and remove installed Parley themes
    python3 install.py --dry-run                 show what would be written or removed
    python3 install.py --check                   only check the theme against the installed app
    python3 install.py --build                   print the base theme's CSS, comments included

What it does
  1. Reads theme/theme.css, theme/colours.json, theme/palettes.json and
     theme/textures/*.css.
  2. Finds each messenger project on this computer by name (read-only, in
     T3 Code's own database) to get its id. A name it can't find still
     works: the theme also matches the project by name.
  3. Fills in the colours, the project hooks and the project names, and
     writes one theme per texture into T3 Code's themes folder (old versions
     are backed up first, keeping the latest 5 per theme). Pick one in
     T3 Code's settings.
  4. Checks that the installed app still has everything the CSS relies on.

Your choices are saved in the installed theme, so running it again (after
editing the CSS, or on a new T3 Code version) starts from the same
projects and colours. Nothing here needs a network connection.
"""
import argparse, json, os, plistlib, re, shutil, sqlite3, struct, sys, time, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
THEME_DIR = os.path.join(HERE, "theme")
CSS_LIMIT = 100_000          # T3 Code's limit for a theme's CSS
SETTINGS_TAG = "/* install.py settings: "
DEFAULT_PALETTE = "solarized-dark"
BACKUP_KEEP = 5
WALLPAPER_EXTS = (".webp", ".png", ".jpg", ".jpeg")
MAX_WALLPAPER_BYTES = 16 * 1024 * 1024   # T3 Code's 16 MB limit
DEFAULT_WALLPAPER_OPACITY = 0.25

SLOTS = ["background", "surface", "subtle", "muted", "text", "strong", "bright"]
HUES = ["yellow", "orange", "red", "magenta", "violet", "blue", "cyan", "green"]
CUSTOM_SLOTS = SLOTS + HUES + ["sidebar", "me-text"]
PALETTE_TOKENS = SLOTS + ["me-text"] + HUES + ["accent", "sidebar", "shadow"]
OWN_VAR_PREFIXES = (
    "--palette-", "--app-texture", "--sidebar-hover-", "--step-",
    "--default-chat-", "--messenger-", "--bubble-", "--wallpaper-",
    "--chat-bubble", "--step-card", "--step-line",
)


# ---- Platform paths -------------------------------------------------------------

def default_userdata():
    """Default T3 Code userdata folder across macOS, Linux, and Windows."""
    if os.environ.get("T3_USERDATA"):
        return os.environ["T3_USERDATA"]
    home_t3 = os.path.join(os.path.expanduser("~"), ".t3", "userdata")
    if sys.platform == "win32" and not os.path.isdir(home_t3):
        for env_var in ("APPDATA", "LOCALAPPDATA"):
            base = os.environ.get(env_var)
            if base:
                for sub in ("T3 Code", "t3-code", os.path.join("T3 Code", "userdata")):
                    cand = os.path.join(base, sub)
                    if os.path.isdir(cand):
                        return cand
    return home_t3


def app_candidates():
    """Candidate T3 Code install locations for the current platform."""
    if sys.platform == "darwin":
        return [
            "/Applications/T3 Code (Nightly).app",
            "/Applications/T3 Code.app",
            "~/Applications/T3 Code (Nightly).app",
            "~/Applications/T3 Code.app",
        ]
    if sys.platform == "win32":
        cands = []
        for env_var in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
            base = os.environ.get(env_var)
            if not base:
                continue
            for sub in (
                os.path.join("Programs", "T3 Code (Nightly)"),
                os.path.join("Programs", "T3 Code"),
                "T3 Code (Nightly)",
                "T3 Code",
            ):
                cands.append(os.path.join(base, sub))
        return cands
    return [
        "/opt/T3 Code (Nightly)",
        "/opt/T3 Code",
        "/usr/lib/t3-code",
        "/usr/share/t3-code",
        "~/.local/share/t3-code",
        "~/.local/share/T3 Code (Nightly)",
        "~/.local/share/T3 Code",
    ]


# ---- Colours --------------------------------------------------------------------

def load_palettes():
    with open(os.path.join(THEME_DIR, "palettes.json"), encoding="utf-8") as f:
        data = json.load(f)
    return {k: v for k, v in data.items() if not k.startswith("_")}


def _fold(text):
    """Lowercase, ASCII-folded, whitespace/underscore normalized lookup key."""
    nfkd = unicodedata.normalize("NFKD", text or "")
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"[\s_]+", "-", stripped.strip().lower())


def normalize_palette(value, palettes=None):
    """Resolve a palette id or display name (case- and accent-insensitive)."""
    palettes = palettes if palettes is not None else load_palettes()
    if value in palettes:
        return value
    folded = _fold(value)
    for pid, p in palettes.items():
        if folded in (_fold(pid), _fold(p["name"])):
            return pid
    sys.exit(f"No palette {value!r}. Palettes: {', '.join(palettes)}")


def is_hex(value):
    return re.fullmatch(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", value or "") is not None


def full_hex(value):
    v = value.lower()
    return "#" + "".join(c * 2 for c in v[1:]) if len(v) == 4 else v


def normalize_accent(value):
    """Validate and normalize an accent hue name or hex colour."""
    v = (value or "").strip().lower()
    if v in HUES:
        return v
    if is_hex(v):
        return full_hex(v)
    sys.exit(f"Accent {value!r}: use one of {', '.join(HUES)}, or a hex colour like #ff6f91.")


def parse_colours(items):
    """Validate and parse --colour SLOT=#HEX options."""
    out = {}
    for item in items or []:
        slot, sep, value = item.partition("=")
        slot = slot.strip().lower()
        value = value.strip()
        if not sep or slot not in CUSTOM_SLOTS or not is_hex(value):
            sys.exit(f"--colour {item}: use <slot>=#hex, where slot is one of "
                     f"{', '.join(CUSTOM_SLOTS)}.")
        out[slot] = full_hex(value)
    return out


def mix(a, pct, b):
    """pct% of hex a, the rest hex b (sRGB, like CSS color-mix)."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * pct / 100 + y * (100 - pct) / 100):02x}" for x, y in zip(ca, cb))


def _srgb_lum(hex_c):
    """WCAG 2.1 relative luminance of a #rrggbb colour."""
    hex_c = full_hex(hex_c)
    rgb = []
    for i in (1, 3, 5):
        c = int(hex_c[i:i + 2], 16) / 255.0
        rgb.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def contrast_ratio(c1, c2):
    """WCAG 2.1 contrast ratio between two hex colours (1.0 .. 21.0)."""
    l1, l2 = _srgb_lum(c1), _srgb_lum(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _split_args(text):
    """Split comma-separated arguments at top-level parenthesis depth."""
    parts, buf, depth = [], [], 0
    for ch in text:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append("".join(buf).strip())
    return parts


def resolve(expr, known):
    """A colour expression as hex: a name in known, a hex colour,
    mix(a N%, b), or contrast(bg, fg1, fg2[, ...])."""
    expr = expr.strip()
    if expr in known:
        return known[expr]
    if is_hex(expr):
        return full_hex(expr)
    if expr.startswith("mix(") and expr.endswith(")"):
        args = _split_args(expr[4:-1])
        if len(args) == 2:
            m = re.fullmatch(r"(.+?)\s+(\d+)%", args[0])
            if m:
                return mix(resolve(m.group(1), known), int(m.group(2)), resolve(args[1], known))
    if expr.startswith("contrast(") and expr.endswith(")"):
        args = _split_args(expr[9:-1])
        if len(args) >= 3:
            bg = resolve(args[0], known)
            cands = [resolve(a, known) for a in args[1:]]
            return max(cands, key=lambda fg: contrast_ratio(bg, fg))
    raise ValueError(f"unknown colour {expr!r}")


def accessible_me_text(colours):
    """Choose a user-bubble text colour that meets WCAG AA (>= 4.5:1) against
    the user bubble surface mix(accent 22%, surface)."""
    me_bg = mix(colours["accent"], 22, colours["surface"])
    if contrast_ratio(colours["strong"], me_bg) >= 4.5:
        return colours["strong"]
    lifted = mix(colours["strong"], 55, colours["bright"])
    if contrast_ratio(lifted, me_bg) >= 4.5:
        return lifted
    return max((colours["bright"], colours["background"], "#ffffff", "#000000"),
               key=lambda fg: contrast_ratio(fg, me_bg))


def palette_colours(palette_id, accent=None, custom=None):
    """Every named colour of a palette, as hex, with the accent and your own
    colours applied. Returns (colours, theme name, appearance)."""
    palettes = load_palettes()
    palette_id = normalize_palette(palette_id, palettes)
    p = palettes[palette_id]
    custom = custom or {}
    out = {}
    for slot in SLOTS + HUES:
        out[slot] = resolve(custom.get(slot, p[slot]), out)
    accent = accent or custom.get("accent") or p["accent"]
    accent = normalize_accent(accent)
    if accent in HUES:
        out["accent"], label = out[accent], accent.capitalize()
    else:
        out["accent"], label = full_hex(accent), "Custom"
    dark = p["appearance"] == "dark"
    out["sidebar"] = resolve(custom.get("sidebar", p.get("sidebar", "mix(background 80%, #000000)" if dark
                                                     else "mix(background 95%, #000000)")), out)
    out["shadow"] = p.get("shadow", "rgb(0 0 0 / 0.45)" if dark else "rgb(0 0 0 / 0.12)")
    out["me-text"] = resolve(custom["me-text"], out) if "me-text" in custom else accessible_me_text(out)
    if set(custom) - {"accent"}:
        label = "Custom"                       # your own colours: "Nord Custom"
    name = f"{p['name']} {label}"
    return out, name, p["appearance"]


def auto_family_name(p1, p2):
    """Shared display stem for a paired light/dark palette, e.g. 'Solarized'."""
    w1, w2 = p1["name"].split(), p2["name"].split()
    common = []
    for a, b in zip(w1, w2):
        if a == b:
            common.append(a)
        else:
            break
    return " ".join(common) if common else p1["name"]


def role_colours(colours):
    """colours.json with every palette name filled in."""
    with open(os.path.join(THEME_DIR, "colours.json"), encoding="utf-8") as f:
        roles = json.load(f)
    out = {}
    for key, value in roles.items():
        if key.startswith("_"):
            continue
        if isinstance(value, dict):
            out[key] = {k: resolve(v, colours) for k, v in value.items()}
        elif isinstance(value, str) and key in ("canvas", "accent"):
            out[key] = resolve(value, colours)
        else:
            out[key] = value
    return out


def fill_palette(css, colours):
    """Put the palette into the CSS tokens (--palette-background: …;)."""
    for slot, value in colours.items():
        css = re.sub(rf"(--palette-{re.escape(slot)}:\s*)[^;]+;", lambda m: m.group(1) + value + ";", css, count=1)
    return css


def dark_palette_override(dark_colours):
    """A :root.dark block overriding every --palette-* token for auto light/dark themes."""
    decls = "\n".join(f"  --palette-{slot}: {dark_colours[slot]};"
                      for slot in PALETTE_TOKENS if slot in dark_colours)
    return f"\n/* Auto dark mode palette overrides */\n:root.dark {{\n{decls}\n}}\n"


def _fill_texture_once(css, colours, light=False):
    h = colours["strong"]
    rgb = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    out = css.replace("TEXTUREHEX", h[1:])
    for name, v in zip("RGB", rgb):
        out = out.replace(f"TEXTURE_{name}", f"{v:.2f}".lstrip("0"))
    if light:
        # Soften dark-on-light stroke textures slightly so light canvases stay airy.
        out = re.sub(
            r"(stroke-opacity=%27)([0-9.]+)(%27)",
            lambda m: f"{m.group(1)}{float(m.group(2)) * 0.78:.4g}{m.group(3)}",
            out,
        )
    return out


def fill_texture(css, colours, appearance="dark", pair_colours=None, pair_appearance=None):
    """Fill palette colours into a texture CSS file. In auto light/dark mode,
    emits both :root (light) and :root.dark (dark) rules."""
    if not pair_colours:
        return _fill_texture_once(css, colours, light=(appearance == "light"))
    light_c = pair_colours if pair_appearance == "light" else colours
    dark_c = colours if pair_appearance == "light" else pair_colours
    light_css = _fill_texture_once(css, light_c, light=True)
    dark_css = _fill_texture_once(css, dark_c, light=False)
    dark_css = re.sub(r":root\s*\{", ":root.dark {", dark_css, count=1)
    return light_css.rstrip() + "\n" + dark_css


def wallpaper_css(opacity=DEFAULT_WALLPAPER_OPACITY):
    """CSS that renders T3 Code's native var(--theme-background-image) under a
    palette-tinted scrim so chat text stays readable in both light and dark modes."""
    scrim_pct = max(0, min(100, round((1.0 - opacity) * 100)))
    return (
        "\n/* Custom wallpaper (T3 Code native --theme-background-image) */\n"
        ":root {\n"
        f"  --wallpaper-scrim: color-mix(in srgb, var(--palette-background) {scrim_pct}%, transparent);\n"
        "  --app-texture: linear-gradient(var(--wallpaper-scrim), var(--wallpaper-scrim)), var(--theme-background-image);\n"
        "  --app-texture-size: cover;\n"
        "  --messenger-texture: var(--app-texture);\n"
        "  --messenger-texture-size: cover;\n"
        "}\n"
        "[data-workspace-area=\"conversation\"],\n"
        "[data-settings-page-scroll],\n"
        "[data-slot=\"sidebar-inner\"] {\n"
        "  background-position: center;\n"
        "  background-repeat: no-repeat;\n"
        "}\n"
    )


# ---- Building the CSS ---------------------------------------------------------

def css_string(text):
    """Text as a CSS string, quotes included."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\a ") + '"'


def initials(name):
    """Two letters for the avatar circle: "Home Lab" -> "HL", "Notes" -> "NO"."""
    words = re.findall(r"[^\W_]+", name)
    if not words:
        return name[:2].upper()
    if len(words) == 1:
        return words[0][:2].upper()
    return (words[0][0] + words[1][0]).upper()


def hook(name, ids):
    """Selectors that match while this project's thread (or new chat) is open."""
    q = css_string(name)
    parents = "".join(f'[data-sidebar-parent*={css_string(i)}], ' for i in ids)
    return (f'[aria-current="page"]:is({parents}[aria-label$={css_string(", " + name)}]),\n'
            f'  [data-draft-project-trigger] [aria-label={q}]')


def part(css, number):
    """Start and end of a top-level part, e.g. "/* 4. Default chat ===" up to part 5."""
    start = css.index(f"/* {number}. ")
    nxt = re.search(r"^/\* \d\. ", css[start + 1:], re.M)
    return start, (start + 1 + nxt.start()) if nxt else len(css)


def _strip_marker_block(css, name):
    return re.sub(rf"[ \t]*/\* {re.escape(name)}: from here.*?/\* {re.escape(name)}: end \*/\n?", "", css, flags=re.S)


def build(projects, default_chat=True, colours=None, settings=None, sidebar_hover=False,
          hover_actions=True, pair_colours=None, pair_appearance=None, keep_all_optional=False):
    """The base theme's CSS. projects: list of (name, [ids])."""
    with open(os.path.join(THEME_DIR, "theme.css"), encoding="utf-8") as f:
        css = f.read()
    if not keep_all_optional:
        if not sidebar_hover:
            css = _strip_marker_block(css, "SIDEBAR ON HOVER")
        if hover_actions:
            css = _strip_marker_block(css, "HIDE ACTIONS")
        else:
            css = _strip_marker_block(css, "HOVER ACTIONS")
    if colours:
        if pair_colours:
            light_c = pair_colours if pair_appearance == "light" else colours
            dark_c = colours if pair_appearance == "light" else pair_colours
            css = fill_palette(css, light_c)
            p2_start, _ = part(css, 2)
            css = css[:p2_start] + dark_palette_override(dark_c) + "\n" + css[p2_start:]
        else:
            css = fill_palette(css, colours)
    if projects:
        hooks = "\n  " + ",\n  ".join(hook(n, ids) for n, ids in projects) + "\n"
        # Only the selectors: the comments name the placeholders too.
        css = css.replace(":has(MESSENGER_PROJECTS)", f":has({hooks})")
        names = "\n".join(
            f":root:has(\n  {hook(n, ids)}\n) {{\n"
            f"  --messenger-name: {css_string(n)};\n"
            f"  --messenger-initials: {css_string(initials(n))};\n}}"
            for n, ids in projects)
        css = css.replace("\nMESSENGER_NAMES\n", f"\n{names}\n")
    else:
        s, _ = part(css, 5)
        css = css[:s].rstrip() + "\n"
        css = css.replace(":root:not(:has(MESSENGER_PROJECTS)) {", ":root {")
    if not default_chat:
        s, e = part(css, 4)
        css = css[:s] + css[e:]
    return SETTINGS_TAG + json.dumps(settings or {}) + " */\n" + css


# Strings and comments, in the order they start, so a "/*" inside a string
# (or a url("…")) is never taken for a comment.
_STRING_OR_COMMENT = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|/\*.*?\*/', re.S)


def compact(css):
    """The CSS as installed: no comments, indentation or blank lines (a third
    smaller; T3 Code allows 100,000 characters per theme). The first line, the
    saved settings, stays. Line breaks stay too, so it's still readable in
    T3 Code's theme editor."""
    tag = ""
    if css.startswith(SETTINGS_TAG):
        end = css.index(" */\n") + 4
        tag, css = css[:end], css[end:]
    css = _STRING_OR_COMMENT.sub(lambda m: "" if m.group(0).startswith("/*") else m.group(0), css)
    lines = (ln.strip() for ln in css.split("\n"))
    return tag + "\n".join(ln for ln in lines if ln) + "\n"


# ---- T3 Code's data -----------------------------------------------------------

def project_list(userdata):
    """{name: [ids]} of this computer's projects, or None if unreadable."""
    path = os.path.join(userdata, "statev2.sqlite")
    try:
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        rows = db.execute("select title, project_id from projection_projects "
                          "where deleted_at is null and archived_at is null order by title").fetchall()
        db.close()
    except sqlite3.Error:
        return None
    found = {}
    for title, pid in rows:
        found.setdefault(title, []).append(pid)
    return found


def saved_settings(userdata, theme_id):
    try:
        with open(os.path.join(userdata, "themes", f"{theme_id}.json"), encoding="utf-8") as f:
            css = json.load(f)["css"]
    except (OSError, ValueError, KeyError):
        return {}
    if css.startswith(SETTINGS_TAG):
        try:
            return json.loads(css[len(SETTINGS_TAG):css.index(" */")])
        except ValueError:
            pass
    return {}


def ask(prompt):
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        sys.exit("\nCancelled. Nothing was installed.")


def ask_projects(known, current):
    names = sorted(known) if known else []
    print("Which projects get the messenger look? Every other project gets the default chat style.")
    for i, n in enumerate(names, 1):
        print(f"  {i:2}. {n}")
    if not names:
        print("  (Couldn't read the project list; type the names.)")
    hint = ", ".join(current) if current else "none"
    answer = ask(f"Numbers or names, comma-separated. Enter keeps: {hint}. '-' for none: ")
    if not answer:
        return current
    if answer == "-":
        return []
    chosen = []
    for item in (a.strip() for a in answer.split(",")):
        if item.isdigit() and names and 1 <= int(item) <= len(names):
            chosen.append(names[int(item) - 1])
        elif item:
            chosen.append(item)
    return chosen


def ask_palette(current):
    palettes = load_palettes()
    ids = list(palettes)
    print("\nColours:")
    for i, pid in enumerate(ids, 1):
        p = palettes[pid]
        pair_note = ", auto-pair" if p.get("pair") else ""
        print(f"  {i:2}. {p['name']:18} ({p['appearance']}, accent {p['accent']}{pair_note})")
    while True:
        answer = ask(f"Number or name. Enter keeps: {palettes[current]['name']}: ")
        if not answer:
            return current
        if answer.isdigit() and 1 <= int(answer) <= len(ids):
            return ids[int(answer) - 1]
        folded = _fold(answer)
        match = [pid for pid in ids if folded in (_fold(pid), _fold(palettes[pid]["name"]))]
        if match:
            return match[0]
        print("  Not one of the palettes above.")


def ask_accent(palette_id, current):
    p = load_palettes()[palette_id]
    hint = current or f"{p['accent']} (the palette's own)"
    print(f"Accent (your bubbles, links, buttons): {', '.join(HUES)}, or a hex colour like #ff6f91.")
    while True:
        answer = ask(f"Enter keeps: {hint}: ").lower()
        if not answer:
            return current
        if answer in HUES or is_hex(answer):
            return full_hex(answer) if is_hex(answer) else answer
        print("  Use one of the names above, or # and 6 hex digits.")


def ask_yes_no(prompt, current):
    hint = "Y/n" if current else "y/N"
    while True:
        answer = ask(f"{prompt} [{hint}]: ").lower()
        if not answer:
            return current
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("  Please answer y or n.")


# ---- Files, backups & wallpaper -------------------------------------------------

def prune_backups(backups_dir, theme_id, keep=BACKUP_KEEP):
    """Keep only the newest `keep` backups for a given theme id."""
    if not os.path.isdir(backups_dir) or keep < 0:
        return
    prefix = f"{theme_id}-"
    matches = sorted(
        fn for fn in os.listdir(backups_dir)
        if fn.startswith(prefix) and fn.endswith(".json")
    )
    for old in matches[:-keep] if keep > 0 else matches:
        try:
            os.remove(os.path.join(backups_dir, old))
        except OSError:
            pass


def backup_theme(target, backups_dir, tid, stamp):
    if os.path.exists(target):
        os.makedirs(backups_dir, exist_ok=True)
        shutil.copy2(target, os.path.join(backups_dir, f"{tid}-{stamp}.json"))
        prune_backups(backups_dir, tid)


def validate_wallpaper(path):
    """Verify a custom wallpaper path exists, has an allowed extension, and fits T3's 16 MB cap."""
    full = os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(full):
        sys.exit(f"--wallpaper: file not found: {full}")
    ext = os.path.splitext(full)[1].lower()
    if ext not in WALLPAPER_EXTS:
        sys.exit(f"--wallpaper: unsupported image type {ext!r}. Use {', '.join(WALLPAPER_EXTS)}.")
    size = os.path.getsize(full)
    if size > MAX_WALLPAPER_BYTES:
        sys.exit(f"--wallpaper: {full} is {size / (1024 * 1024):.1f} MB; T3 Code allows up to 16 MB.")
    return full, ext


def validate_wallpaper_opacity(value):
    if value is None:
        return None
    if not (0.0 <= value <= 1.0):
        sys.exit("--wallpaper-opacity must be between 0.0 and 1.0.")
    return value


def remove_wallpaper_images(themes_dir, tid, keep_ext=None, dry_run=False):
    removed = []
    if not os.path.isdir(themes_dir):
        return removed
    for ext in WALLPAPER_EXTS:
        if ext == keep_ext:
            continue
        p = os.path.join(themes_dir, f"{tid}{ext}")
        if os.path.exists(p):
            if not dry_run:
                os.remove(p)
            removed.append(p)
    return removed


def copy_wallpaper_atomic(src, themes_dir, tid, ext):
    os.makedirs(themes_dir, exist_ok=True)
    remove_wallpaper_images(themes_dir, tid, keep_ext=ext, dry_run=False)
    dest = os.path.join(themes_dir, f"{tid}{ext}")
    tmp = dest + ".tmp"
    shutil.copy2(src, tmp)
    os.replace(tmp, dest)
    return dest


# ---- Uninstall ------------------------------------------------------------------

def uninstall(args):
    userdata = os.path.expanduser(args.userdata)
    themes_dir = os.path.join(userdata, "themes")
    if not os.path.isdir(themes_dir):
        print(f"Nothing to remove: {themes_dir} does not exist.")
        return
    backups = os.path.join(userdata, "theme-backups")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    prefix = args.theme_id

    # Match <theme_id>.json, <theme_id>-wallpaper.json, known texture variants,
    # or any <theme_id>-*.json created by install.py (tagged with SETTINGS_TAG).
    tex_dir = os.path.join(THEME_DIR, "textures")
    known_ids = {prefix, f"{prefix}-wallpaper"}
    if os.path.isdir(tex_dir):
        for fn in os.listdir(tex_dir):
            if fn.endswith(".css") and not fn.startswith("._"):
                known_ids.add(f"{prefix}-{fn[:-4]}")

    removed_any = False
    for fn in sorted(os.listdir(themes_dir)):
        if not fn.endswith(".json"):
            continue
        tid = fn[:-5]
        if tid != prefix and not tid.startswith(prefix + "-"):
            continue
        path = os.path.join(themes_dir, fn)
        is_ours = tid in known_ids
        if not is_ours:
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                is_ours = isinstance(data.get("css"), str) and data["css"].startswith(SETTINGS_TAG)
            except (OSError, ValueError):
                is_ours = False
        if not is_ours:
            continue
        removed_any = True
        if args.dry_run:
            print(f"Would remove {path}")
        else:
            backup_theme(path, backups, tid, stamp)
            os.remove(path)
            print(f"Removed {path}")
        for img in remove_wallpaper_images(themes_dir, tid, dry_run=args.dry_run):
            print(f"{'Would remove' if args.dry_run else 'Removed'} {img}")

    if not removed_any:
        print(f"No installed themes found for --theme-id {prefix!r} in {themes_dir}.")
    elif not args.dry_run:
        print(f"Backups of removed themes are in {backups}.")


# ---- Install ------------------------------------------------------------------

def install(args):
    userdata = os.path.expanduser(args.userdata)
    if not os.path.isdir(userdata):
        sys.exit(f"No T3 Code data at {userdata}. Start T3 Code once first, or pass --userdata.")
    known = project_list(userdata)
    saved = saved_settings(userdata, args.theme_id)
    palettes = load_palettes()

    # Start from the saved choices; options change them; with no options in
    # a terminal, ask.
    names = saved.get("projects", [])
    palette_id = saved.get("palette", DEFAULT_PALETTE)
    accent = saved.get("accent")
    custom = {} if args.reset_colours else dict(saved.get("colours", {}))
    default_chat = saved.get("default_chat", True)
    sidebar_hover = saved.get("sidebar_hover", False)
    hover_actions = saved.get("hover_actions", True)
    auto_mode = saved.get("auto", False)
    wallpaper = saved.get("wallpaper")
    wallpaper_opacity = saved.get("wallpaper_opacity", DEFAULT_WALLPAPER_OPACITY)
    if palette_id not in palettes:
        palette_id = DEFAULT_PALETTE

    given = any([
        args.project, args.no_projects, args.palette, args.accent, args.colour,
        args.reset_colours, args.no_default_chat, args.default_chat,
        args.sidebar_on_hover, args.no_sidebar_on_hover,
        args.hover_actions, args.no_hover_actions,
        args.auto, args.no_auto,
        args.wallpaper, args.no_wallpaper, args.wallpaper_opacity is not None,
    ])
    if args.no_projects:
        names = []
    elif args.project:
        names = [p.strip() for p in args.project if p.strip()]
    if args.palette:
        new_pid = normalize_palette(args.palette, palettes)
        if new_pid != palette_id:
            accent = None                      # a new palette starts with its own accent
        palette_id = new_pid
    if args.reset_colours:
        accent = None
    if args.accent:
        accent = normalize_accent(args.accent)
    custom.update(parse_colours(args.colour))
    if args.no_default_chat:
        default_chat = False
    if args.default_chat:
        default_chat = True
    if args.sidebar_on_hover:
        sidebar_hover = True
    if args.no_sidebar_on_hover:
        sidebar_hover = False
    if args.hover_actions:
        hover_actions = True
    if args.no_hover_actions:
        hover_actions = False
    if args.auto:
        auto_mode = True
    if args.no_auto:
        auto_mode = False
    if args.no_wallpaper:
        wallpaper = None
    if args.wallpaper:
        wallpaper, _ = validate_wallpaper(args.wallpaper)
    if args.wallpaper_opacity is not None:
        wallpaper_opacity = validate_wallpaper_opacity(args.wallpaper_opacity)

    if not given and sys.stdin.isatty():
        names = ask_projects(known, names)
        new_palette = ask_palette(palette_id)
        if new_palette != palette_id:
            accent = None
        palette_id = new_palette
        if palettes[palette_id].get("pair"):
            auto_mode = ask_yes_no("Auto-switch light & dark with system appearance?", auto_mode)
        else:
            auto_mode = False
        accent = ask_accent(palette_id, accent)
        print()

    # Validate auto pairing
    pair_id = palettes[palette_id].get("pair")
    if auto_mode and not pair_id:
        if args.auto:
            paired = [pid for pid, p in palettes.items() if p.get("pair")]
            sys.exit(f"--auto: {palettes[palette_id]['name']} has no light/dark pair. "
                     f"Paired palettes: {', '.join(paired)}.")
        print(f"Note: {palettes[palette_id]['name']} has no light/dark pair; switching off --auto.")
        auto_mode = False

    colours, theme_name, appearance = palette_colours(palette_id, accent, custom)
    pair_colours = pair_appearance = None
    if auto_mode and pair_id:
        pair_colours, _, pair_appearance = palette_colours(pair_id, accent)
        label = theme_name.rsplit(" ", 1)[-1]
        theme_name = f"{auto_family_name(palettes[palette_id], palettes[pair_id])} {label}"

    mode_desc = f" (auto light/dark: {palettes[palette_id]['name']} + {palettes[pair_id]['name']})" if auto_mode else ""
    print(f"Colours: {theme_name}{mode_desc}" +
          (f" ({', '.join(f'{k} {v}' for k, v in custom.items())})" if custom else ""))

    projects = []
    for n in names:
        ids = (known or {}).get(n, [])
        if known is not None and not ids:
            print(f"{n}: no project with this exact name here yet. It's matched by name once it exists.")
        else:
            print(f"{n}: messenger look" + (f" ({len(ids)} projects with this name)" if len(ids) > 1 else ""))
        projects.append((n, ids))
    if not projects:
        print("No messenger projects: the default chat style applies everywhere." if default_chat
              else "No messenger projects and no default chat: only colours and textures change.")
    elif not default_chat:
        print("Other projects keep T3 Code's own chat style.")
    if sidebar_hover:
        print("Sidebar on hover: while it's open, it hides until you point at the window's left edge.")
    if projects and not hover_actions:
        print("Messenger hover actions: hidden.")

    # Validate saved wallpaper still exists before writing
    wallpaper_info = None
    if wallpaper:
        if os.path.isfile(wallpaper):
            wallpaper_info = validate_wallpaper(wallpaper)
        elif args.wallpaper:
            wallpaper_info = validate_wallpaper(wallpaper)
        else:
            print(f"Note: saved wallpaper not found ({wallpaper}); skipping wallpaper theme.")
            wallpaper = None

    settings = {
        "projects": names, "palette": palette_id, "accent": accent, "colours": custom,
        "default_chat": default_chat, "sidebar_hover": sidebar_hover,
        "hover_actions": hover_actions, "auto": auto_mode,
        "wallpaper": wallpaper, "wallpaper_opacity": wallpaper_opacity,
    }
    css = build(projects, default_chat, colours, settings, sidebar_hover,
                hover_actions=hover_actions, pair_colours=pair_colours,
                pair_appearance=pair_appearance)
    theme_name = f"Parley · {theme_name}"      # so the themes sort together in the settings
    base = dict(role_colours(colours), name=theme_name[:48], appearance=appearance)
    if pair_colours and pair_appearance:
        base["variants"] = {pair_appearance: role_colours(pair_colours)["colors"]}

    themes = [(args.theme_id, theme_name[:48], css)]
    tex_dir = os.path.join(THEME_DIR, "textures")
    for fn in sorted(os.listdir(tex_dir)):
        if fn.endswith(".css") and not fn.startswith("._"):
            with open(os.path.join(tex_dir, fn), encoding="utf-8") as f:
                tex = f.read()
            m = re.search(r"/\* name: (.+)", tex)
            label = m.group(1).strip() if m else fn[:-4]
            tex_filled = fill_texture(tex, colours, appearance, pair_colours, pair_appearance)
            themes.append((f"{args.theme_id}-{fn[:-4]}", f"{theme_name} · {label}"[:48],   # T3 Code's limit
                           css + f"\n\n/* Texture (textures/{fn}) */\n" + tex_filled))

    wallpaper_tid = f"{args.theme_id}-wallpaper"
    if wallpaper_info:
        themes.append((wallpaper_tid, f"{theme_name} · Wallpaper"[:48],
                       css + "\n" + wallpaper_css(wallpaper_opacity)))

    themes_dir = os.path.join(userdata, "themes")
    backups = os.path.join(userdata, "theme-backups")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for tid, name, tcss in themes:
        tcss = compact(tcss)
        if len(tcss) > CSS_LIMIT:
            sys.exit(f"{tid}: the CSS is {len(tcss):,} characters; T3 Code allows {CSS_LIMIT:,}.")
        target = os.path.join(themes_dir, f"{tid}.json")
        if args.dry_run:
            print(f"Would write {target} (\"{name}\", {len(tcss):,} characters of CSS)")
            continue
        os.makedirs(themes_dir, exist_ok=True)
        backup_theme(target, backups, tid, stamp)
        tmp = target + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dict(base, name=name, css=tcss), f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, target)
        print(f"Installed \"{name}\"")

    if wallpaper_info:
        wp_src, wp_ext = wallpaper_info
        if args.dry_run:
            print(f"Would copy wallpaper {wp_src} -> {os.path.join(themes_dir, wallpaper_tid + wp_ext)} "
                  f"(opacity {wallpaper_opacity:.2f})")
        else:
            dest = copy_wallpaper_atomic(wp_src, themes_dir, wallpaper_tid, wp_ext)
            print(f"Copied wallpaper to {dest} (opacity {wallpaper_opacity:.2f})")
    elif args.no_wallpaper:
        wp_json = os.path.join(themes_dir, f"{wallpaper_tid}.json")
        if os.path.exists(wp_json):
            if args.dry_run:
                print(f"Would remove {wp_json}")
            else:
                backup_theme(wp_json, backups, wallpaper_tid, stamp)
                os.remove(wp_json)
                print(f"Removed {wp_json}")
        for img in remove_wallpaper_images(themes_dir, wallpaper_tid, dry_run=args.dry_run):
            print(f"{'Would remove' if args.dry_run else 'Removed'} {img}")

    if not args.dry_run:
        print(f"Old versions, if any, are in {backups} (latest {BACKUP_KEEP} kept per theme).\n"
              "Pick a theme in T3 Code's settings. If it was already picked, switch to another and back.")
        if not auto_mode:
            mode_label = "Dark" if appearance == "dark" else "Light"
            auto_hint = " (or re-run with --auto for both)" if pair_id else ""
            print(f"Note: this is a {appearance} theme — set T3 Code's Appearance mode to {mode_label}{auto_hint}.")
    print()
    check(args)       # warns only


# ---- Check against the installed app -------------------------------------------

def _asar_package_version(asar):
    """Fallback version lookup from package.json inside app.asar (Windows/Linux)."""
    try:
        with open(asar, "rb") as f:
            _, header_size, _, json_size = struct.unpack("<4I", f.read(16))
            header = json.loads(f.read(json_size).decode("utf-8"))
            base = 8 + header_size
            pkg = header.get("files", {}).get("package.json")
            if pkg and not pkg.get("unpacked"):
                f.seek(base + int(pkg["offset"]))
                return json.loads(f.read(pkg["size"]).decode("utf-8", "replace")).get("version", "?")
    except (OSError, ValueError, struct.error, KeyError):
        pass
    return "?"


def find_asar(app):
    candidates = [app] if app else app_candidates()
    for c in candidates:
        c = os.path.expanduser(c)
        if c.endswith(".asar") and os.path.isfile(c):
            return c, _asar_package_version(c)
        # macOS .app bundle
        mac_asar = os.path.join(c, "Contents", "Resources", "app.asar")
        if os.path.isfile(mac_asar):
            try:
                with open(os.path.join(c, "Contents", "Info.plist"), "rb") as pf:
                    version = plistlib.load(pf).get("CFBundleShortVersionString", "?")
            except OSError:
                version = _asar_package_version(mac_asar)
            return mac_asar, version
        # Windows / Linux Electron directory
        elec_asar = os.path.join(c, "resources", "app.asar")
        if os.path.isfile(elec_asar):
            return elec_asar, _asar_package_version(elec_asar)
    return None, None


def read_bundle(asar):
    """The app's web files (.js, .css), read straight from app.asar."""
    with open(asar, "rb") as f:
        _, header_size, _, json_size = struct.unpack("<4I", f.read(16))
        header = json.loads(f.read(json_size).decode("utf-8"))
        base = 8 + header_size

        def walk(node, path=""):
            for name, entry in node.get("files", {}).items():
                p = f"{path}/{name}"
                if "files" in entry:
                    yield from walk(entry, p)
                else:
                    yield p, entry

        chunks = []
        for p, entry in walk(header):
            if "/client/assets/" in p and p.endswith((".js", ".css")) and not entry.get("unpacked"):
                f.seek(base + int(entry["offset"]))
                chunks.append(f.read(entry["size"]).decode("utf-8", "replace"))
    return "\n".join(chunks)


def needed_names(css, sample_names=None):
    """{(kind, name): {sections}} for every attribute, value, class, class
    substring, aria literal, and app variable the CSS relies on."""
    sample_names = set(sample_names or ())
    lines = css.split("\n")
    section_at, top, letter = [], "", ""
    for ln in lines:
        m = re.match(r"^/\* \d\. (\w[\w ]*?) =", ln)
        if m:
            top, letter = m.group(1), ""
        m = re.match(r"^\s+/\* ([A-Z])\. ([^:.,(;*]+)", ln)
        if m:
            letter = f"{m.group(1)}. {m.group(2).strip()}"
        section_at.append(f"{top} {letter}".strip() or "top of the file")

    def blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))
    code = re.sub(r"/\*.*?\*/", blank, css, flags=re.S)
    code = re.sub(r'url\("[^"]*"\)', blank, code)

    needs = {}

    def need(kind, name, pos):
        needs.setdefault((kind, name), set()).add(section_at[code.count("\n", 0, pos)])

    start = 0
    for m in re.finditer(r"[{};]", code):
        if m.group(0) == "{":
            sel = code[start:m.start()]
            if not sel.strip().startswith("@"):
                pos = start + len(sel) - len(sel.lstrip())
                for a in re.finditer(r'\[\s*([a-zA-Z][\w-]*)\s*(?:([~|^$*]?=)\s*"([^"]*)"\s*)?\]', sel):
                    attr, op, value = a.groups()
                    if attr == "class" and op in ("=", "~=", "*=") and value:
                        need("class-match", value, pos)
                        continue
                    if attr.startswith("aria-"):
                        if op == "=" and value not in {"", "true", "false"} and value not in sample_names:
                            need("value", f'{attr}="{value}"', pos)
                        continue
                    if attr in {"role", "hidden", "dir", "type", "title", "open", "style", "class", "id"}:
                        continue
                    need("attribute", attr, pos)
                    if op == "=" and value not in {"", "true", "false"} and attr.startswith("data-"):
                        need("value", f'{attr}="{value}"', pos)
                no_attrs = re.sub(r"\[[^\]]*\]", lambda x: " " * len(x.group(0)), sel)
                for c in re.finditer(r"(?<![\d\\])\.(-?[a-zA-Z_](?:[\w-]|\\.)*)", no_attrs):
                    need("class", c.group(1).replace("\\", ""), pos)
        start = m.end()

    # Parley's own variables are defined inside Part 1 (or carry our own prefixes).
    # Any non-Parley CSS variable either read via var(...) OR overridden via --var:
    # outside Part 1 is an app variable we rely on.
    try:
        p1_s, p1_e = part(css, 1)
    except ValueError:
        p1_s, p1_e = 0, 0
    own_defined = set(re.findall(r"(--[\w-]+)\s*:", code[p1_s:p1_e]))

    for m in re.finditer(r"var\(\s*(--[\w-]+)", code):
        v = m.group(1)
        if v not in own_defined and not v.startswith(OWN_VAR_PREFIXES):
            need("variable", v, m.start())

    for m in re.finditer(r"(--[\w-]+)\s*:", code):
        v = m.group(1)
        if m.start() >= p1_e and v not in own_defined and not v.startswith(OWN_VAR_PREFIXES):
            need("variable", v, m.start())

    return needs


def check(args):
    asar, version = find_asar(args.app)
    if not asar:
        print("Check skipped: T3 Code not found. Pass --app <path to the app or app.asar>.")
        return 2
    try:
        bundle = read_bundle(asar)
    except (OSError, ValueError, struct.error) as e:
        print(f"Check skipped: couldn't read {asar}: {e}")
        return 2
    if not bundle:
        print(f"Check skipped: no web files in {asar}; the app's layout has changed.")
        return 2

    def found(kind, name):
        if kind == "value":
            value = name.split('="', 1)[1][:-1]
            return any(q + value + q in bundle for q in "`\"'")
        if kind == "class":
            return name in bundle and re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", bundle) is not None
        if kind == "class-match":
            return name in bundle
        return name in bundle

    sample_name = "Example"
    sample = [(sample_name, ["00000000-0000-0000-0000-000000000000"])]
    full_css = build(sample, sidebar_hover=True, keep_all_optional=True) + "\n" + wallpaper_css()
    needs = needed_names(full_css, sample_names={sample_name, f", {sample_name}"})
    missing = [(k, n, s) for (k, n), s in sorted(needs.items()) if not found(k, n)]
    kinds = [k for k, _ in needs]
    n_classes = kinds.count("class") + kinds.count("class-match")
    print(f"T3 Code {version}: checked {len(needs)} names the theme relies on "
          f"({kinds.count('attribute')} attributes, {kinds.count('value')} values, "
          f"{n_classes} classes, {kinds.count('variable')} variables).")
    if not missing:
        print("All found. The theme matches this version of the app.")
        return 0
    print(f"{len(missing)} no longer in the app. These parts of the theme may have stopped working:")
    for kind, name, sections in missing:
        print(f"  {kind:11} {name:45} used in: {', '.join(sorted(sections))}")
    return 1


# ---- Command line ---------------------------------------------------------------

def list_palettes():
    palettes = load_palettes()
    for pid, p in palettes.items():
        pair = f"  pair {p['pair']}" if p.get("pair") else ""
        print(f"{pid:18} {p['name']:18} {p['appearance']:5}  accent {p['accent']:8} "
              f"background {p['background']}{pair}")
    print(f"\nAccents: {', '.join(HUES)}, or any hex colour.")
    print(f"Slots for --colour: {', '.join(CUSTOM_SLOTS)}.")
    print("Pass --auto with any paired palette to follow system light/dark appearance.")


def main():
    p = argparse.ArgumentParser(description="Install Parley, chat themes for T3 Code.")
    p.add_argument("--project", action="append", metavar="NAME",
                   help="a project that gets the messenger look (repeat for more)")
    p.add_argument("--no-projects", action="store_true", help="no messenger projects")
    p.add_argument("--palette", metavar="NAME", help="colour palette, e.g. nord (see --list-palettes)")
    p.add_argument("--auto", action="store_true",
                   help="pair with the palette's light/dark counterpart for automatic system appearance")
    p.add_argument("--no-auto", action="store_true", help="single light or dark theme again")
    p.add_argument("--accent", metavar="HUE|#HEX", help="accent colour: a hue of the palette or a hex colour")
    p.add_argument("--colour", "--color", action="append", metavar="SLOT=#HEX",
                   help="your own colour for a palette slot, e.g. background=#1b1d23 (repeat for more)")
    p.add_argument("--reset-colours", "--reset-colors", action="store_true",
                   help="drop your own colours and accent")
    p.add_argument("--list-palettes", action="store_true", help="list the palettes and slots")
    p.add_argument("--no-default-chat", action="store_true",
                   help="other projects keep T3 Code's own chat style")
    p.add_argument("--default-chat", action="store_true",
                   help="turn the default chat style back on after --no-default-chat")
    p.add_argument("--sidebar-on-hover", action="store_true",
                   help="while the sidebar is open, hide it until you point at the window's left edge")
    p.add_argument("--no-sidebar-on-hover", action="store_true",
                   help="the sidebar stays put again after --sidebar-on-hover")
    p.add_argument("--hover-actions", action="store_true",
                   help="reveal copy/edit/fork/reply buttons on bubble hover in messenger (default)")
    p.add_argument("--no-hover-actions", action="store_true",
                   help="hide all message action buttons in messenger")
    p.add_argument("--wallpaper", metavar="PATH",
                   help="add a wallpaper theme from a local .webp, .png, .jpg or .jpeg image (<= 16 MB)")
    p.add_argument("--wallpaper-opacity", type=float, metavar="0..1",
                   help=f"wallpaper visibility through the palette scrim (default: {DEFAULT_WALLPAPER_OPACITY})")
    p.add_argument("--no-wallpaper", action="store_true",
                   help="remove the custom wallpaper theme")
    p.add_argument("--uninstall", action="store_true",
                   help="back up and remove installed Parley themes")
    p.add_argument("--dry-run", action="store_true", help="show what would be written or removed")
    p.add_argument("--check", action="store_true", help="only check the theme against the installed app")
    p.add_argument("--build", action="store_true", help="print the base theme's CSS")
    p.add_argument("--theme-id", default="parley",
                   help="id of the base theme; texture themes add -grain and so on (default: %(default)s)")
    p.add_argument("--userdata", default=default_userdata(),
                   help="T3 Code's data folder (default: %(default)s)")
    p.add_argument("--app", help="the T3 Code app directory or its app.asar, for the check")
    args = p.parse_args()

    if args.list_palettes:
        list_palettes()
        return
    if args.check:
        sys.exit(check(args))
    if args.uninstall:
        uninstall(args)
        return
    if args.build:
        palettes = load_palettes()
        pid = normalize_palette(args.palette or DEFAULT_PALETTE, palettes)
        accent = normalize_accent(args.accent) if args.accent else None
        custom = parse_colours(args.colour)
        colours, _, _ = palette_colours(pid, accent, custom)
        pair_colours = pair_appearance = None
        if args.auto:
            pair_id = palettes[pid].get("pair")
            if not pair_id:
                sys.exit(f"--auto: {palettes[pid]['name']} has no light/dark pair.")
            pair_colours, _, pair_appearance = palette_colours(pair_id, accent)
        hover_actions = False if args.no_hover_actions else True
        out = build(
            [(n.strip(), []) for n in (args.project or []) if n.strip()],
            not args.no_default_chat, colours,
            sidebar_hover=args.sidebar_on_hover,
            hover_actions=hover_actions,
            pair_colours=pair_colours,
            pair_appearance=pair_appearance,
        )
        if args.wallpaper:
            validate_wallpaper(args.wallpaper)
            op = validate_wallpaper_opacity(args.wallpaper_opacity)
            out += "\n" + wallpaper_css(DEFAULT_WALLPAPER_OPACITY if op is None else op)
        sys.stdout.write(out)
        return
    install(args)


if __name__ == "__main__":
    main()
