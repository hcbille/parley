#!/usr/bin/env python3
"""Install Parley, chat themes for T3 Code.

    python3 install.py                           ask for projects, palette and accent
    python3 install.py --project "Notes"         messenger look for Notes (repeat for more)
    python3 install.py --no-projects             no messenger projects: default chat everywhere
    python3 install.py --palette nord            colour palette (--list-palettes shows them)
    python3 install.py --accent magenta          accent: a hue of the palette, or a hex colour
    python3 install.py --colour background=#1b1d23   your own colour for any palette slot (repeat)
    python3 install.py --reset-colours           back to the palette's own colours
    python3 install.py --no-default-chat         keep T3's own chat style outside messenger projects
    python3 install.py --default-chat            turn the default chat style back on
    python3 install.py --sidebar-on-hover        open sidebar hides until you point at the left edge
    python3 install.py --no-sidebar-on-hover     the sidebar stays put again
    python3 install.py --dry-run                 show what would be written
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
     are backed up first). Pick one in T3 Code's settings.
  4. Checks that the installed app still has everything the CSS relies on.

Your choices are saved in the installed theme, so running it again (after
editing the CSS, or on a new T3 Code version) starts from the same
projects and colours. Nothing here needs a network connection.
"""
import argparse, json, os, plistlib, re, shutil, sqlite3, struct, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
THEME_DIR = os.path.join(HERE, "theme")
CSS_LIMIT = 100_000          # T3 Code's limit for a theme's CSS
SETTINGS_TAG = "/* install.py settings: "
DEFAULT_PALETTE = "solarized-dark"

SLOTS = ["background", "surface", "subtle", "muted", "text", "strong", "bright"]
HUES = ["yellow", "orange", "red", "magenta", "violet", "blue", "cyan", "green"]
EXTRA = ["accent", "sidebar", "shadow"]


# ---- Colours --------------------------------------------------------------------

def load_palettes():
    data = json.load(open(os.path.join(THEME_DIR, "palettes.json"), encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def is_hex(value):
    return re.fullmatch(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", value or "") is not None


def full_hex(value):
    v = value.lower()
    return "#" + "".join(c * 2 for c in v[1:]) if len(v) == 4 else v


def mix(a, pct, b):
    """pct% of hex a, the rest hex b (sRGB, like CSS color-mix)."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * pct / 100 + y * (100 - pct) / 100):02x}" for x, y in zip(ca, cb))


def resolve(expr, known):
    """A colour expression as hex: a name in known, a hex colour, or mix(a N%, b)."""
    expr = expr.strip()
    if expr in known:
        return known[expr]
    if is_hex(expr):
        return full_hex(expr)
    m = re.fullmatch(r"mix\(\s*([#\w-]+)\s+(\d+)%\s*,\s*([#\w-]+)\s*\)", expr)
    if m:
        return mix(resolve(m.group(1), known), int(m.group(2)), resolve(m.group(3), known))
    raise ValueError(f"unknown colour {expr!r}")


def palette_colours(palette_id, accent=None, custom=None):
    """Every named colour of a palette, as hex, with the accent and your own
    colours applied. Returns (colours, theme name, appearance)."""
    palettes = load_palettes()
    if palette_id not in palettes:
        sys.exit(f"No palette {palette_id!r}. Palettes: {', '.join(palettes)}")
    p = palettes[palette_id]
    custom = custom or {}
    out = {}
    for slot in SLOTS + HUES:
        out[slot] = resolve(custom.get(slot, p[slot]), out)
    accent = accent or custom.get("accent") or p["accent"]
    if accent in HUES:
        out["accent"], label = out[accent], accent.capitalize()
    elif is_hex(accent):
        out["accent"], label = full_hex(accent), "Custom"
    else:
        sys.exit(f"Accent {accent!r}: use one of {', '.join(HUES)}, or a hex colour like #ff6f91.")
    dark = p["appearance"] == "dark"
    out["sidebar"] = resolve(custom.get("sidebar", p.get("sidebar", "mix(background 80%, #000000)" if dark
                                                     else "mix(background 95%, #000000)")), out)
    out["shadow"] = p.get("shadow", "rgb(0 0 0 / 0.45)" if dark else "rgb(0 0 0 / 0.12)")
    if set(custom) - {"accent"}:
        label = "Custom"                       # your own colours: "Nord Custom"
    name = f"{p['name']} {label}"
    return out, name, p["appearance"]


def role_colours(colours):
    """colours.json with every palette name filled in."""
    roles = json.load(open(os.path.join(THEME_DIR, "colours.json"), encoding="utf-8"))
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
        css = re.sub(rf"(--palette-{slot}:\s*)[^;]+;", lambda m: m.group(1) + value + ";", css, count=1)
    return css


def fill_texture(css, colours):
    h = colours["strong"]
    rgb = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    css = css.replace("TEXTUREHEX", h[1:])
    for name, v in zip("RGB", rgb):
        css = css.replace(f"TEXTURE_{name}", f"{v:.2f}".lstrip("0"))
    return css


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


def build(projects, default_chat=True, colours=None, settings=None, sidebar_hover=False):
    """The base theme's CSS. projects: list of (name, [ids])."""
    css = open(os.path.join(THEME_DIR, "theme.css"), encoding="utf-8").read()
    if not sidebar_hover:
        css = re.sub(r"/\* SIDEBAR ON HOVER: from here.*?/\* SIDEBAR ON HOVER: end \*/\n", "", css, flags=re.S)
    if colours:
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
        css = json.load(open(os.path.join(userdata, "themes", f"{theme_id}.json"), encoding="utf-8"))["css"]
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
        print(f"  {i:2}. {p['name']:18} ({p['appearance']}, accent {p['accent']})")
    while True:
        answer = ask(f"Number or name. Enter keeps: {palettes[current]['name']}: ")
        if not answer:
            return current
        if answer.isdigit() and 1 <= int(answer) <= len(ids):
            return ids[int(answer) - 1]
        match = [pid for pid in ids if answer.lower() in (pid, palettes[pid]["name"].lower())]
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
            return answer
        print("  Use one of the names above, or # and 6 hex digits.")


# ---- Install ------------------------------------------------------------------

def install(args):
    userdata = os.path.expanduser(args.userdata)
    if not os.path.isdir(userdata):
        sys.exit(f"No T3 Code data at {userdata}. Start T3 Code once first, or pass --userdata.")
    known = project_list(userdata)
    saved = saved_settings(userdata, args.theme_id)

    # Start from the saved choices; options change them; with no options in
    # a terminal, ask.
    names = saved.get("projects", [])
    palette_id = saved.get("palette", DEFAULT_PALETTE)
    accent = saved.get("accent")
    custom = {} if args.reset_colours else dict(saved.get("colours", {}))
    default_chat = saved.get("default_chat", True)
    sidebar_hover = saved.get("sidebar_hover", False)
    if palette_id not in load_palettes():
        palette_id = DEFAULT_PALETTE

    given = any([args.project, args.no_projects, args.palette, args.accent, args.colour,
                 args.reset_colours, args.no_default_chat, args.default_chat,
                 args.sidebar_on_hover, args.no_sidebar_on_hover])
    if args.no_projects:
        names = []
    elif args.project:
        names = args.project
    if args.palette:
        if args.palette != palette_id:
            accent = None                      # a new palette starts with its own accent
        palette_id = args.palette
    if args.reset_colours:
        accent = None
    if args.accent:
        accent = args.accent.lower()
    for item in args.colour or []:
        slot, _, value = item.partition("=")
        slot = slot.strip().lower()
        if slot not in SLOTS + HUES + ["sidebar"] or not is_hex(value.strip()):
            sys.exit(f"--colour {item}: use <slot>=#hex, where slot is one of "
                     f"{', '.join(SLOTS + HUES + ['sidebar'])}.")
        custom[slot] = full_hex(value.strip())
    if args.no_default_chat:
        default_chat = False
    if args.default_chat:
        default_chat = True
    if args.sidebar_on_hover:
        sidebar_hover = True
    if args.no_sidebar_on_hover:
        sidebar_hover = False
    if not given and sys.stdin.isatty():
        names = ask_projects(known, names)
        new_palette = ask_palette(palette_id)
        if new_palette != palette_id:
            accent = None
        palette_id = new_palette
        accent = ask_accent(palette_id, accent)
        print()

    colours, theme_name, appearance = palette_colours(palette_id, accent, custom)
    print(f"Colours: {theme_name}" + (f" ({', '.join(f'{k} {v}' for k, v in custom.items())})" if custom else ""))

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

    settings = {"projects": names, "palette": palette_id, "accent": accent, "colours": custom,
                "default_chat": default_chat, "sidebar_hover": sidebar_hover}
    css = build(projects, default_chat, colours, settings, sidebar_hover)
    theme_name = f"Parley · {theme_name}"      # so the themes sort together in the settings
    base = dict(role_colours(colours), name=theme_name, appearance=appearance)

    themes = [(args.theme_id, theme_name, css)]
    tex_dir = os.path.join(THEME_DIR, "textures")
    for fn in sorted(os.listdir(tex_dir)):
        if fn.endswith(".css") and not fn.startswith("._"):
            tex = open(os.path.join(tex_dir, fn), encoding="utf-8").read()
            m = re.search(r"/\* name: (.+)", tex)
            label = m.group(1).strip() if m else fn[:-4]
            themes.append((f"{args.theme_id}-{fn[:-4]}", f"{theme_name} · {label}"[:48],   # T3 Code's limit
                           css + f"\n\n/* Texture (textures/{fn}) */\n" + fill_texture(tex, colours)))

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
        if os.path.exists(target):
            os.makedirs(backups, exist_ok=True)
            shutil.copy2(target, os.path.join(backups, f"{tid}-{stamp}.json"))
        tmp = target + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dict(base, name=name, css=tcss), f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, target)
        print(f"Installed \"{name}\"")
    if not args.dry_run:
        print(f"Old versions, if any, are in {backups}.\n"
              "Pick a theme in T3 Code's settings. If it was already picked, switch to another and back.")
    print()
    check(args)       # warns only


# ---- Check against the installed app -------------------------------------------

APP_CANDIDATES = [
    "/Applications/T3 Code (Nightly).app", "/Applications/T3 Code.app",
    "~/Applications/T3 Code (Nightly).app", "~/Applications/T3 Code.app",
]


def find_asar(app):
    candidates = [app] if app else APP_CANDIDATES
    for c in candidates:
        c = os.path.expanduser(c)
        if c.endswith(".asar") and os.path.isfile(c):
            return c, "?"
        asar = os.path.join(c, "Contents", "Resources", "app.asar")
        if os.path.isfile(asar):
            try:
                version = plistlib.load(open(os.path.join(c, "Contents", "Info.plist"), "rb")).get(
                    "CFBundleShortVersionString", "?")
            except OSError:
                version = "?"
            return asar, version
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


def needed_names(css):
    """{(kind, name): {sections}} for every attribute, value, class and app
    variable the CSS's selectors rely on."""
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
                    if attr.startswith("aria-") or attr in {"role", "hidden", "dir", "type", "title", "open", "style", "class", "id"}:
                        continue
                    need("attribute", attr, pos)
                    if op == "=" and value not in {"", "true", "false"} and attr.startswith("data-"):
                        need("value", f'{attr}="{value}"', pos)
                no_attrs = re.sub(r"\[[^\]]*\]", lambda x: " " * len(x.group(0)), sel)
                for c in re.finditer(r"(?<![\d\\])\.(-?[a-zA-Z_](?:[\w-]|\\.)*)", no_attrs):
                    need("class", c.group(1).replace("\\", ""), pos)
        start = m.end()

    defined = set(re.findall(r"(--[\w-]+)\s*:", code))
    for m in re.finditer(r"var\(\s*(--[\w-]+)", code):
        if m.group(1) not in defined:
            need("variable", m.group(1), m.start())
    return needs


def check(args):
    asar, version = find_asar(args.app)
    if not asar:
        print("Check skipped: T3 Code not found in /Applications. Pass --app <path to the .app or app.asar>.")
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
        return name in bundle

    sample = [("Example", ["00000000-0000-0000-0000-000000000000"])]     # every part, with a sample project
    needs = needed_names(build(sample, sidebar_hover=True))
    missing = [(k, n, s) for (k, n), s in sorted(needs.items()) if not found(k, n)]
    kinds = [k for k, _ in needs]
    print(f"T3 Code {version}: checked {len(needs)} names the theme relies on "
          f"({kinds.count('attribute')} attributes, {kinds.count('value')} values, "
          f"{kinds.count('class')} classes, {kinds.count('variable')} variables).")
    if not missing:
        print("All found. The theme matches this version of the app.")
        return 0
    print(f"{len(missing)} no longer in the app. These parts of the theme may have stopped working:")
    for kind, name, sections in missing:
        print(f"  {kind:9} {name:45} used in: {', '.join(sorted(sections))}")
    return 1


# ---- Command line ---------------------------------------------------------------

def list_palettes():
    for pid, p in load_palettes().items():
        print(f"{pid:18} {p['name']:18} {p['appearance']:5}  accent {p['accent']:8} "
              f"background {p['background']}")
    print(f"\nAccents: {', '.join(HUES)}, or any hex colour.")
    print(f"Slots for --colour: {', '.join(SLOTS + HUES + ['sidebar'])}.")


def main():
    p = argparse.ArgumentParser(description="Install Parley, chat themes for T3 Code.")
    p.add_argument("--project", action="append", metavar="NAME",
                   help="a project that gets the messenger look (repeat for more)")
    p.add_argument("--no-projects", action="store_true", help="no messenger projects")
    p.add_argument("--palette", metavar="NAME", help="colour palette, e.g. nord (see --list-palettes)")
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
    p.add_argument("--dry-run", action="store_true", help="show what would be written")
    p.add_argument("--check", action="store_true", help="only check the theme against the installed app")
    p.add_argument("--build", action="store_true", help="print the base theme's CSS")
    p.add_argument("--theme-id", default="parley",
                   help="id of the base theme; texture themes add -grain and so on (default: %(default)s)")
    p.add_argument("--userdata", default=os.environ.get("T3_USERDATA", "~/.t3/userdata"),
                   help="T3 Code's data folder (default: %(default)s)")
    p.add_argument("--app", help="the T3 Code .app or its app.asar, for the check")
    args = p.parse_args()

    if args.list_palettes:
        list_palettes()
        return
    if args.check:
        sys.exit(check(args))
    if args.build:
        custom = {}
        for item in args.colour or []:
            slot, _, value = item.partition("=")
            custom[slot.strip().lower()] = value.strip()
        colours, _, _ = palette_colours(args.palette or DEFAULT_PALETTE, args.accent, custom)
        sys.stdout.write(build([(n, []) for n in args.project or []], not args.no_default_chat, colours,
                               sidebar_hover=args.sidebar_on_hover))
        return
    install(args)


if __name__ == "__main__":
    main()
