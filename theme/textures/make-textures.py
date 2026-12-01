"""Write the texture files for the texture themes (Grain,
Topographic, Plus marks) into this folder.

    python3 theme/textures/make-textures.py

Each texture is an SVG in a data: URL (theme CSS can't load files). Its
strength is baked into the SVG as opacity, so changing STRENGTH below and
re-running is how you make a texture lighter or stronger. Then run
install.py again. Colour: the palette's "strong" colour, which install.py
puts in place of TEXTUREHEX (and TEXTURE_R, _G, _B for the grain).
"""
import math, os, random, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
C = "#TEXTUREHEX"

# Opacity of each texture. "Subtle" = 0.6 x the medium value from the mockup.
STRENGTH = {"grain": 0.06, "topographic": 0.054, "plus": 0.06}


# Contour lines are simplified before they're written: points that move a
# line by less than TOLERANCE are dropped, and the rest are written as short
# relative steps. This keeps the topographic texture small (the theme CSS
# limit is 100,000 characters) without changing how it looks. It's in SVG
# units, which topographic() scales up 4x, so .22 is under a screen pixel.
TOLERANCE = 0.22


def uri(svg):
    return 'url("data:image/svg+xml,' + urllib.parse.quote(svg, safe=" =:/,-.()") + '")'


def grain(a):
    # fractal noise; the alpha row of the matrix sets how much shows
    T = 180
    m = f"0 0 0 0 TEXTURE_R 0 0 0 0 TEXTURE_G 0 0 0 0 TEXTURE_B 0 0 0 {1.6*a:.4f} {-.55*a:.4f}"
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='{T}' height='{T}'><filter id='n' x='0' y='0'>"
           f"<feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/>"
           f"<feColorMatrix values='{m}'/></filter><rect width='100%' height='100%' filter='url(#n)'/></svg>")
    return uri(svg), f"{T}px {T}px"


def plus(a):
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='28' height='28'><path d='M14 10v8M10 14h8' "
           f"stroke='{C}' stroke-opacity='{a}' stroke-width='1.2' stroke-linecap='round'/></svg>")
    return uri(svg), "28px 28px"


def simplify(line, tol):
    # Ramer-Douglas-Peucker: keep the point farthest from the straight line
    # between the ends if it's off by more than tol, and repeat on both halves
    if len(line) < 3:
        return line
    (x1, y1), (x2, y2) = line[0], line[-1]
    dx, dy = x2 - x1, y2 - y1
    norm = math.hypot(dx, dy)
    best, idx = -1.0, 0
    for k in range(1, len(line) - 1):
        px, py = line[k]
        d = abs(dy * (px - x1) - dx * (py - y1)) / norm if norm else math.hypot(px - x1, py - y1)
        if d > best:
            best, idx = d, k
    if best <= tol:
        return [line[0], line[-1]]
    return simplify(line[:idx + 1], tol)[:-1] + simplify(line[idx:], tol)


def num(v):
    # shortest form: 0.5 -> .5, -0.5 -> -.5, 3.0 -> 3, -0.0 -> 0
    v = round(v, 1) or 0.0
    t = f"{v:g}"
    return t.replace("0.", ".", 1) if t.startswith(("0.", "-0.")) else t


def path_d(line, closed=False):
    # absolute start, then relative steps; a minus sign or a leading dot
    # separates numbers by itself, so no space is needed before those.
    # Track the rounded SVG pen position so cumulative rounding doesn't drift.
    px, py = round(line[0][0], 1) or 0.0, round(line[0][1], 1) or 0.0
    out = "M" + num(px) + " " + num(py) + "l"
    first = True
    pts = line[1:-1] if closed and len(line) >= 3 else line[1:]
    for x, y in pts:
        dx, dy = round(x - px, 1) or 0.0, round(y - py, 1) or 0.0
        for v in (num(dx), num(dy)):
            if not first and not v.startswith(("-", ".")):
                out += " "
            elif not first and v.startswith(".") and "." in prev:
                pass                                     # ".5.5" reads as .5 then .5
            elif not first and v.startswith(".") and "." not in prev:
                out += " "
            out += v
            prev = v
            first = False
        px += dx
        py += dy
    if closed and len(line) >= 3:
        out += "z"
    return out


def topographic(a, W=2048, H=1280, SC=4, STEP=5, mix=0.9, seed=21, budget=24000):
    # Contour lines of a smooth height field, found with marching squares.
    #
    # The tile is W x H displayed pixels: bigger than a chat pane, and the
    # pane doesn't scroll its background, so the pattern doesn't visibly
    # repeat. The SVG is drawn SC times smaller and scaled up by
    # background-size (stroke .25 x 4 = 1px), which keeps the numbers short.
    #
    # The field mixes two kinds of terrain, both wrapping at the tile edges
    # so the tile joins up seamlessly in a pane bigger than it:
    #   hills: scattered round hills and hollows (wrapped gaussian bumps)
    #   waves: sine waves at many scales, weaker as they get smaller
    # mix is the share of hills (0.9 = mostly hills, a little wave texture).
    # Contour levels go from 14 down until the texture fits in budget
    # characters of CSS.
    rnd = random.Random(seed)
    nx, ny = W // STEP, H // STEP
    xs = [i * STEP for i in range(nx + 1)]
    ys = [j * STEP for j in range(ny + 1)]

    hills = [[0.0] * (nx + 1) for _ in ys]
    for _ in range(60):
        hx, hy, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(50, 190)
        h = (1 if rnd.random() < .75 else -.7) * rnd.uniform(.5, 1.4)
        reach = 3.5 * r                                  # beyond this a bump adds ~nothing
        ex = [math.exp(-(((x - hx + W / 2) % W - W / 2) ** 2) / (2 * r * r)) for x in xs]
        for j, y in enumerate(ys):
            dy = (y - hy + H / 2) % H - H / 2
            if abs(dy) > reach: continue
            ey = h * math.exp(-dy * dy / (2 * r * r))
            row = hills[j]
            for i in range(nx + 1):
                row[i] += ey * ex[i]

    waves = [[0.0] * (nx + 1) for _ in ys]
    for _ in range(70):
        kx, ky = rnd.randint(-12, 12), rnd.randint(-7, 7)
        if (kx, ky) == (0, 0): continue
        amp = rnd.uniform(.6, 1) / (math.hypot(kx / W, ky / H) * 640) ** 1.8
        ph = rnd.uniform(0, 2 * math.pi)
        # sin(u + v) = sin u cos v + cos u sin v, so each wave costs two
        # short tables instead of a sine per grid point
        su = [math.sin(2 * math.pi * kx * x / W + ph) for x in xs]
        cu = [math.cos(2 * math.pi * kx * x / W + ph) for x in xs]
        for j, y in enumerate(ys):
            v = 2 * math.pi * ky * y / H
            cv, sv = amp * math.cos(v), amp * math.sin(v)
            row = waves[j]
            for i in range(nx + 1):
                row[i] += su[i] * cv + cu[i] * sv

    def normalised(g):
        flat = [v for row in g for v in row]
        mean = sum(flat) / len(flat)
        sd = math.sqrt(sum((v - mean) ** 2 for v in flat) / len(flat))
        return [[(v - mean) / sd for v in row] for row in g]
    hills, waves = normalised(hills), normalised(waves)
    g = [[mix * h + (1 - mix) * w for h, w in zip(hr, wr)] for hr, wr in zip(hills, waves)]
    lo = min(map(min, g)); hi = max(map(max, g))

    def lines(levels):
        segs = []
        for L in range(1, levels + 1):
            v = lo + (hi - lo) * L / (levels + 1)
            for j in range(ny):
                r0, r1 = g[j], g[j + 1]
                for i in range(nx):
                    c = (r0[i], r0[i + 1], r1[i + 1], r1[i])
                    if (min(c) >= v) or (max(c) < v): continue
                    corners = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                    pts = []
                    for k in range(4):
                        (x1, y1), v1 = corners[k], c[k]
                        (x2, y2), v2 = corners[(k + 1) % 4], c[(k + 1) % 4]
                        if (v1 < v) != (v2 < v):
                            t = (v - v1) / (v2 - v1)
                            pts.append((round((x1 + t * (x2 - x1)) * STEP / SC, 2),
                                        round((y1 + t * (y2 - y1)) * STEP / SC, 2)))
                    if len(pts) == 2: segs.append(tuple(pts))
                    elif len(pts) == 4: segs += [(pts[0], pts[1]), (pts[2], pts[3])]
        ends = {}
        for n, (p, q) in enumerate(segs):
            ends.setdefault(p, []).append(n); ends.setdefault(q, []).append(n)
        used = [False] * len(segs); paths = []
        for n in range(len(segs)):
            if used[n]: continue
            used[n] = True; line = list(segs[n])
            for forward in (True, False):
                while True:
                    tip = line[-1] if forward else line[0]
                    nxt = next((k for k in ends.get(tip, []) if not used[k]), None)
                    if nxt is None: break
                    used[nxt] = True
                    p, q = segs[nxt]; other = q if p == tip else p
                    line.append(other) if forward else line.insert(0, other)
            length = sum(math.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(line, line[1:]))
            if len(line) >= 8 and length >= 12:          # drop tiny peak/valley specks
                closed = line[0] == line[-1]
                simple = simplify(line, TOLERANCE)
                if not (closed and len(simple) <= 6):
                    paths.append(path_d(simple, closed))
        return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{W // SC}' height='{H // SC}'>"
                f"<path d='{''.join(paths)}' fill='none' stroke='{C}' stroke-opacity='{a}' "
                f"stroke-width='.25' stroke-linecap='round' stroke-linejoin='round'/></svg>")

    for levels in range(14, 5, -1):
        image = uri(lines(levels))
        if len(image) <= budget: break
    return image, f"{W}px {H}px"


THEMES = [
    ("grain", "Grain", "soft film noise", grain(STRENGTH["grain"])),
    ("topographic", "Topographic", "contour lines, like a map", topographic(STRENGTH["topographic"])),
    ("plus", "Plus marks", "small plus marks on a grid", plus(STRENGTH["plus"])),
]

for theme_id, name, what, (image, size) in THEMES:
    css = f"""/* name: {name}
   Texture theme: the base theme plus this file; install.py names it
   after the palette, e.g. "Parley · Solarized Dark Cyan · Grain".
   Texture: {what}, behind every chat, the new chat screen and settings,
   in every project. Generated by make-textures.py; edit that and
   re-run rather than editing this file. */
:root {{
  --app-texture:      {image};
  --app-texture-size: {size};
  --messenger-texture:      var(--app-texture);   /* messenger projects get it too, instead of their dots */
  --messenger-texture-size: var(--app-texture-size);
}}
"""
    path = os.path.join(HERE, f"{theme_id}.css")
    open(path, "w", encoding="utf-8").write(css)
    print(f"{path}: {len(css)} characters")
