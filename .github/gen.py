"""Builds the CP-Eric profile: a status page run by cats.

  python .github/gen.py            uses data/calendar.json
  python .github/gen.py --fetch    refreshes it first (GH_TOKEN; the Actions token is enough)

Only the public contribution calendar is used. No repo names, no commit messages.
Every cat here is original pixel art, drawn in this file. Needs Pillow (avatar).
"""
import base64
import collections
import io
import datetime as dt
import html
import json
import os
import sys
import urllib.request
from pathlib import Path

USER = os.environ.get("PROFILE_USER", "CP-Eric")
ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / "data", ROOT / "assets"
TZ = dt.timezone(dt.timedelta(hours=8))
SANS = "-apple-system,BlinkMacSystemFont,&quot;Segoe UI&quot;,&quot;Noto Sans&quot;,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

THEME = {
    "dark": dict(bg="#0d1117", panel="#151b23", line="#2a313c", fg="#f0f6fc", mut="#9198a1",
                 acc="#f0883e", pink="#ff9bce", green="#3fb950", gold="#d29922", red="#f85149",
                 blue="#4493f8", quiet="#262c36", outline="#e6b38a",
                 ramp=["#262c36", "#5c3317", "#9a521f", "#d2732c", "#ffa657"]),
    "light": dict(bg="#ffffff", panel="#f6f8fa", line="#d1d9e0", fg="#1f2328", mut="#59636e",
                  acc="#bc4c00", pink="#bf3989", green="#1a7f37", gold="#9a6700", red="#cf222e",
                  blue="#0969da", quiet="#e3e8ee", outline="#1f2328",
                  ramp=["#e3e8ee", "#ffd8b5", "#ffb77c", "#e8833a", "#bc4c00"]),
}


def esc(s):
    return html.escape(str(s), quote=True)


def n(x):
    return f"{x:,}"


# ---------------------------------------------------------------- data
def fetch():
    q = ('query($u:String!){user(login:$u){contributionsCollection{contributionCalendar'
         '{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}}}')
    req = urllib.request.Request("https://api.github.com/graphql",
                                 data=json.dumps({"query": q, "variables": {"u": USER}}).encode(),
                                 headers={"Authorization": f"bearer {os.environ['GH_TOKEN']}"})
    with urllib.request.urlopen(req) as r:
        cal = json.load(r)
    if not cal.get("data", {}).get("user"):
        raise SystemExit(f"GitHub API: {cal}")
    DATA.mkdir(exist_ok=True)
    (DATA / "calendar.json").write_text(json.dumps(cal))


def load():
    cal = json.loads((DATA / "calendar.json").read_text())["data"]["user"]
    c = cal["contributionsCollection"]["contributionCalendar"]
    lv = dict(NONE=0, FIRST_QUARTILE=1, SECOND_QUARTILE=2, THIRD_QUARTILE=3, FOURTH_QUARTILE=4)
    days = [dict(date=d["date"], level=lv[d["contributionLevel"]], count=d["contributionCount"])
            for w in c["weeks"] for d in w["contributionDays"]]
    return c["totalContributions"], days


def stats(total, days):
    s = dict(total=total)
    run = best = 0
    for d in days:
        run = run + 1 if d["count"] else 0
        best = max(best, run)
    s["streak"] = best
    s["naps"] = sum(1 for d in days if not d["count"])
    s["best_day"] = max(days, key=lambda d: d["count"])
    wd = collections.Counter()
    for d in days:
        wd[dt.date.fromisoformat(d["date"]).weekday()] += d["count"]
    s["weekday"] = [wd.get(i, 0) for i in range(7)]
    s["active"] = sum(1 for d in days if d["count"])
    return s


# ---------------------------------------------------------------- svg helpers
def svg(w, h, body, style=""):
    out = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
           f'font-family="{SANS}"><style>{style}'
           f'.k{{animation:k 3.2s steps(1) infinite}}@keyframes k{{0%,92%{{opacity:0}}93%,100%{{opacity:1}}}}'
           f'.o{{animation:o 3.2s steps(1) infinite}}@keyframes o{{0%,92%{{opacity:1}}93%,100%{{opacity:0}}}}'
           f'.wag{{animation:wag 1.4s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:0% 100%}}'
           f'@keyframes wag{{from{{transform:rotate(-8deg)}}to{{transform:rotate(10deg)}}}}'
           f'.pulse{{animation:pu 2s ease-out infinite;transform-box:fill-box;transform-origin:center}}'
           f'@keyframes pu{{0%{{opacity:.7;transform:scale(1)}}100%{{opacity:0;transform:scale(2.6)}}}}'
           f'@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}.k{{opacity:0}}}}</style>{body}</svg>')
    if os.environ.get("PREVIEW"):
        out = out.replace("animation:", "x:").replace("</style>", ".k{opacity:0}</style>")
    return out


def text(x, y, s, fill, size=14, weight=400, anchor="start", mono=False, extra=""):
    ff = f' font-family="{MONO}"' if mono else ""
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}"{ff}{extra}>{esc(s)}</text>')


def card(w, h, p, title, right=""):
    pad = 16 if w < 500 else 24
    return (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="{p["panel"]}" stroke="{p["line"]}"/>'
            + text(pad, 34, title, p["fg"], 17, 700)
            + (text(w - pad, 34, right, p["mut"], 12 if w < 500 else 13, 400, "end") if right else ""))


def pixels(grid, p, x0, y0, cell, extra_cols=None):
    col = dict(k=p["outline"], o=p["acc"], d="#a3501c", w="#f4efe6", p=p["pink"], g="#3fb950",
               G="#1a7f37", y=p["gold"], m=p["mut"], f=p["fg"], s="#6e7681", **(extra_cols or {}))
    out = []
    for ry, row in enumerate(grid):
        for cx, ch in enumerate(row):
            if ch in ". ":
                continue
            out.append(f'<rect x="{x0 + cx * cell:.1f}" y="{y0 + ry * cell:.1f}" width="{cell + .05:.2f}" '
                       f'height="{cell + .05:.2f}" fill="{col[ch]}"/>')
    return "".join(out)


# ---------------------------------------------------------------- original pixel cats
# k outline, o orange fur, d dark stripe, w white, p pink, g eye, G pupil
CAT_FACE = [
    "....kk..............kk....",
    "...kok..............kok...",
    "...kopk............kpok...",
    "...koppk..........kppok...",
    "...kooppkkkkkkkkkkppook...",
    "..kooooodddoooodddooooook.",
    "..koooooooddoodooooooook..",
    ".kooooooooooooooooooooook..",
    ".kooooooooooooooooooooook..",
    ".koookkkkooooooookkkkoook..",
    ".koooggGgkoooooookgGggook..",
    ".kooooooooooooooooooooook..",
    "kkooooooowwwppwwwoooooookk.",
    ".kooooowwwwwppwwwwwoooook..",
    "kkoooowwwwkwwkwwwwwooooookk",
    ".kooooowwwwkkwkwwwwoooook..",
    "..koooowwwwwwwwwwwwooook...",
    "...kkooowwwwwwwwwwoookk....",
    ".....kkkkkkkkkkkkkkkk......",
]
CAT_FACE_BLINK = {9: ".koookkkkooooooookkkkoook..", 10: ".kooooooooooooooooooooook.."}

def longcat(p, w):
    """A very long cat. Head left, body forever, tail right."""
    cell = 4
    cols = int((w - 40) / cell)
    head = [
        ".kk......kk..",
        "kook....kook.",
        "kopokkkkopok.",
        "koooooooooook",
        "kooGooooGoook",
        "koooowpwooook",
        "kwwwwwwwwwwok",
        ".kkwwwwwwwkk.",
    ]
    rows = 11
    grid = [[" "] * cols for _ in range(rows)]
    for r, line in enumerate(head):
        for c, ch in enumerate(line):
            grid[r + 1][c] = ch
    body_start, body_end = 12, cols - 14
    for c in range(body_start, body_end):
        grid[3][c] = "k"
        grid[9][c] = "k"
        for r in range(4, 9):
            grid[r][c] = "w" if r >= 7 else "o"
        if (c // 9) % 2 == 0 and c % 9 < 3:
            grid[4][c] = grid[5][c] = "d"
    for c in (body_start + 4, body_start + 10, body_end - 10, body_end - 4):
        grid[10][c] = grid[10][c + 1] = "k"
    tail = ["kook", "kook", "kodk", "kook", "kok.", "kk.."]
    tx = body_end
    for r, line in enumerate(tail):
        for c, ch in enumerate(line):
            if ch != ".":
                grid[r + 3][tx + c] = ch
    g = ["".join(r) for r in grid]
    h = rows * cell + 34
    b = pixels(g, p, 20, 10, cell)
    b += text(w - 20, h - 8, "longcat.exe · stretching across the whole README", p["mut"], 11.5, 400, "end")
    return svg(w, h, b)


# ---------------------------------------------------------------- hero
PEEK = [  # a cat peeking over the edge of the card
    ".kk......kk.",
    "kook....kook",
    "kopokkkkopok",
    "koooooooooook",
    "kooGgooogGook",
    "koooowpwooook",
]


def avatar_uri():
    from PIL import Image
    im = Image.open(ROOT / "assets" / "anya.png").convert("RGB").resize((240, 240), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def hero(p, s, phone=False):
    w = 420 if phone else 846
    h = 380 if phone else 280
    top = 44
    b = f'<rect x=".5" y="{top + .5}" width="{w - 1}" height="{h - top - 1}" rx="12" fill="{p["panel"]}" stroke="{p["line"]}"/>'
    # pixel cat peeking over the top edge, paws on the border
    cell = 6.5
    px = w - 150 if not phone else w - 110
    b += pixels(PEEK, p, px, top - 6 * cell + 2, cell)
    for pxx in (px - 3, px + 10 * cell):
        b += (f'<rect x="{pxx:.1f}" y="{top - 4}" width="{3.4 * cell:.1f}" height="{1.8 * cell:.1f}" rx="4" '
              f'fill="{p["acc"]}" stroke="{p["outline"]}" stroke-width="1.5"/>')
    av = 112 if phone else 132
    ax, ay = (w / 2, top + 76) if phone else (92, top + 92)
    r = av / 2
    b += (f'<clipPath id="av"><circle cx="{ax}" cy="{ay}" r="{r}"/></clipPath>'
          f'<circle cx="{ax}" cy="{ay}" r="{r + 4}" fill="none" stroke="{p["acc"]}" stroke-width="2.5"/>'
          f'<image href="{avatar_uri()}" x="{ax - r}" y="{ay - r}" width="{av}" height="{av}" clip-path="url(#av)"/>')
    dx, dy = ax + r * .72, ay + r * .72
    b += (f'<circle class="pulse" cx="{dx}" cy="{dy}" r="9" fill="{p["green"]}"/>'
          f'<circle cx="{dx}" cy="{dy}" r="10" fill="{p["green"]}" stroke="{p["panel"]}" stroke-width="4"/>')
    if phone:
        tx, anc, y0 = w / 2, "middle", top + 168
    else:
        tx, anc, y0 = 190, "start", top + 62
    b += text(tx, y0, "Riku", p["fg"], 34, 700, anc)
    b += text(tx, y0 + 30, "Software Engineer III", p["acc"], 19, 600, anc)
    b += text(tx, y0 + 56, "Code Resolverist · DevSecOps · professional keyboard cat", p["mut"], 13.5 if phone else 14.5, 400, anc)
    b += text(tx, y0 + 78, "Philippines · UTC+8 · i can has deploy?", p["mut"], 13.5 if phone else 14.5, 400, anc)
    if not phone:
        rows = [("uptime", "99.9%"), ("lives", "9/9"), ("on-call", "me + cat")]
        for i, (k, v) in enumerate(rows):
            yy = top + 56 + i * 30
            b += text(w - 160, yy, k, p["mut"], 13) + text(w - 24, yy, v, p["fg"], 13.5, 600, "end", True)
    by, bh = h - 56, 40
    b += (f'<rect x="16" y="{by}" width="{w - 32}" height="{bh}" rx="8" fill="{p["green"]}"/>'
          f'<circle cx="38" cy="{by + bh / 2}" r="5" fill="#fff"/>')
    b += text(54, by + 26, "All systems purring", "#fff", 15.5, 700)
    b += text(w - 30, by + 26, "*except sleep" if phone else "*except sleep and the 3 AM zoomies", "#ffffffcc", 13.5, 500, "end")
    return svg(w, h, b)


# ---------------------------------------------------------------- metrics
def metrics(p, s, phone=False):
    w = 420 if phone else 846
    bd = s["best_day"]
    tiles = [(n(s["total"]), "contributions", "past 12 months, all paws"),
             (f"{s['streak']}d", "longest streak", "no naps taken"),
             (str(s["naps"]), "nap days", "zero commits, max loaf"),
             (str(bd["count"]), "zoomies record", f"{dt.date.fromisoformat(bd['date']):%b %d}, 3 AM energy")]
    cols = 2 if phone else 4
    gap, th = 10, 104
    tw = (w - gap * (cols - 1)) / cols
    rows = (len(tiles) + cols - 1) // cols
    h = rows * th + (rows - 1) * gap
    b = ""
    for i, (big, label, sub) in enumerate(tiles):
        x, y = (i % cols) * (tw + gap), (i // cols) * (th + gap)
        b += f'<rect x="{x + .5:.1f}" y="{y + .5}" width="{tw - 1:.1f}" height="{th - 1}" rx="10" fill="{p["panel"]}" stroke="{p["line"]}"/>'
        b += text(x + 18, y + 30, label.upper(), p["mut"], 11, 600, extra=' letter-spacing="1"')
        b += text(x + 18, y + 66, big, p["fg"], 30, 700)
        b += text(x + 18, y + 88, sub, p["mut"], 12.5)
    return svg(w, int(h), b)


# ---------------------------------------------------------------- paw print calendar
def paw(x, y, s, fill):
    r = s / 2
    return (f'<g fill="{fill}"><ellipse cx="{x + r:.1f}" cy="{y + s * .66:.1f}" rx="{s * .28:.1f}" ry="{s * .22:.1f}"/>'
            f'<circle cx="{x + s * .2:.1f}" cy="{y + s * .36:.1f}" r="{s * .11:.1f}"/>'
            f'<circle cx="{x + s * .4:.1f}" cy="{y + s * .2:.1f}" r="{s * .11:.1f}"/>'
            f'<circle cx="{x + s * .6:.1f}" cy="{y + s * .2:.1f}" r="{s * .11:.1f}"/>'
            f'<circle cx="{x + s * .8:.1f}" cy="{y + s * .36:.1f}" r="{s * .11:.1f}"/></g>')


def pawprints(p, s, days, phone=False):
    w = 420 if phone else 846
    pad = 16 if phone else 24
    weeks = [days[i:i + 7] for i in range(0, len(days), 7)]
    M = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    parts = [weeks[: (len(weeks) + 1) // 2], weeks[(len(weeks) + 1) // 2:]] if phone else [weeks]
    step = (w - 2 * pad) / max(len(pt) for pt in parts)
    b, y = "", 76
    for part in parts:
        last = -9
        for c, wk in enumerate(part):
            x = pad + c * step
            first = next((d for d in wk if d["date"].endswith("-01")), None)
            if first and c - last > 2:
                b += text(x, y - 10, M[int(first["date"][5:7]) - 1], p["mut"], 11.5)
                last = c
            for r, d in enumerate(wk):
                b += paw(x, y + r * step, step * .92, p["ramp"][d["level"]])
        y += 7 * step + 34
    y -= 10
    leg = [(p["ramp"][0], "nap"), (p["ramp"][2], "a few paws"), (p["ramp"][4], "cat on keyboard")]
    x = pad
    for c, t in leg:
        b += paw(x, y - 12, 14, c) + text(x + 20, y, t, p["mut"], 12)
        x += 20 + len(t) * 6.6 + 20
    if not phone:
        b += text(w - pad, y, f"active {s['active']} of {len(days)} days", p["mut"], 12, 400, "end")
    h = int(y + 18)
    return svg(w, h, card(w, h, p, "Paw prints on the keyboard", "past 12 months") + b)


# ---------------------------------------------------------------- weekday chart
def weekdays(p, s, phone=False):
    w = 420 if phone else 846
    pad = 16 if phone else 24
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    jokes = ["case of the Mondays", "knocks mug off desk", "hairball in prod", "loaf mode", "zoomies",
             "sits on laptop", "sunbeam nap"]
    vals = s["weekday"]
    total = sum(vals) or 1
    top, plot_h = 66, 150 if phone else 160
    h = top + plot_h + (64 if phone else 50)
    b = card(w, h, p, "When I knock things off the table", "" if phone else "contributions by weekday")
    cw = (w - 2 * pad) / 7
    base = top + plot_h
    vmax = max(vals) or 1
    peak = max(range(7), key=lambda i: vals[i])
    for i, v in enumerate(vals):
        bh = max(2, (plot_h - 34) * v / vmax)
        bw = cw * .62
        x = pad + i * cw + (cw - bw) / 2
        y = base - bh
        r = 5
        b += (f'<path d="M{x:.1f} {base}V{y + r:.1f}Q{x:.1f} {y:.1f} {x + r:.1f} {y:.1f}H{x + bw - r:.1f}'
              f'Q{x + bw:.1f} {y:.1f} {x + bw:.1f} {y + r:.1f}V{base}Z" fill="{p["acc"]}" '
              f'opacity="{1 if i == peak else .7}"><title>{names[i]}: {v}</title></path>')
        b += text(x + bw / 2, y - 8, f"{round(100 * v / total)}%", p["fg"] if i == peak else p["mut"], 12, 600 if i == peak else 400, "middle")
        b += text(pad + i * cw + cw / 2, base + 20, names[i], p["fg"], 12.5, 600, "middle")
        if not phone:
            b += text(pad + i * cw + cw / 2, base + 38, jokes[i], p["mut"], 11, 400, "middle")
    b += f'<path d="M{pad} {base + .5}H{w - pad}" stroke="{p["line"]}"/>'
    if phone:
        b += text(pad, h - 14, f"peak: {names[peak]} ({jokes[peak]})", p["mut"], 12)
    return svg(w, h, b)


# ---------------------------------------------------------------- incident log
INCIDENTS = [
    ("CRITICAL", "red", "Cat walked across keyboard, force-pushed to main", "reverted"),
    ("HIGH", "orange", "Coffee mug knocked off desk during standup", "mopped"),
    ("MEDIUM", "gold", "Laptop occupied. It was warm. Cat refuses to move.", "won't fix"),
    ("LOW", "blue", "3 AM zoomies paged the on-call engineer", "accepted"),
    ("INFO", "mut", "If it fits, it sits. It fit in the server rack.", "by design"),
]


def incidents(p, phone=False):
    w = 420 if phone else 846
    pad = 16 if phone else 24
    rh = 62 if phone else 46
    top = 60
    h = top + rh * len(INCIDENTS) + 48
    orange = "#db6d28" if p["bg"] == "#0d1117" else "#bc4c00"
    col = dict(red=p["red"], orange=orange, gold=p["gold"], blue=p["blue"], mut=p["mut"])
    b = card(w, h, p, "Incident log", "postmortems are blameless. except the cat.")
    if phone:
        b = card(w, h, p, "Incident log", "blame: the cat")
    for i, (sev, c, msg, st) in enumerate(INCIDENTS):
        y = top + i * rh
        b += f'<path d="M1 {y + .5}H{w - 1}" stroke="{p["line"]}"/>'
        cc = col[c]
        pw = len(sev) * 8.2 + 28
        py = y + (12 if phone else 13)
        b += (f'<rect x="{pad}" y="{py}" width="{pw:.1f}" height="21" rx="10.5" fill="{cc}" fill-opacity=".16" stroke="{cc}" stroke-opacity=".6"/>'
              f'<circle cx="{pad + 10}" cy="{py + 10.5}" r="3" fill="{cc}"/>')
        b += text(pad + 18, py + 15, sev, cc, 11, 700, extra=' letter-spacing=".6"')
        good = st in ("reverted", "mopped")
        b += text(w - pad, py + 15, ("✓ " if good else "– ") + st, p["green"] if good else p["mut"], 13, 600, "end")
        if phone:
            b += text(pad, y + 52, msg if len(msg) <= 50 else msg[:47] + "...", p["fg"], 12.5, 400, mono=True)
        else:
            b += text(pad + 112, py + 15, msg, p["fg"], 13.5, 400, mono=True)
    b += text(pad, h - 18, "MTTR: 1 treat · root cause: always the cat", p["mut"], 12)
    return svg(w, h, b)


# ---------------------------------------------------------------- security posture
FINDINGS = [
    ("CRITICAL", "red", "Admin panel at /admin, login admin:admin", "fixed"),
    ("HIGH", "orange", "JWT signed with the secret 'secret'", "fixed"),
    ("MEDIUM", "gold", "Access-Control-Allow-Origin: * (we trust everyone)", "fixed"),
    ("LOW", "blue", "Stack trace leaks my sleep schedule", "won't fix"),
    ("INFO", "mut", "Port 22 open. So is my calendar.", "accepted"),
]


def security(p, phone=False):
    w = 420 if phone else 846
    pad = 16 if phone else 24
    rh = 62 if phone else 46
    top = 60
    h = top + rh * len(FINDINGS) + 48
    orange = "#db6d28" if p["bg"] == "#0d1117" else "#bc4c00"
    col = dict(red=p["red"], orange=orange, gold=p["gold"], blue=p["blue"], mut=p["mut"])
    b = card(w, h, p, "Security posture", "authorized test · my own app")
    for i, (sev, c, msg, st) in enumerate(FINDINGS):
        y = top + i * rh
        b += f'<path d="M1 {y + .5}H{w - 1}" stroke="{p["line"]}"/>'
        cc = col[c]
        pw = len(sev) * 8.2 + 28
        py = y + (12 if phone else 13)
        b += (f'<rect x="{pad}" y="{py}" width="{pw:.1f}" height="21" rx="10.5" fill="{cc}" fill-opacity=".16" stroke="{cc}" stroke-opacity=".6"/>'
              f'<circle cx="{pad + 10}" cy="{py + 10.5}" r="3" fill="{cc}"/>')
        b += text(pad + 18, py + 15, sev, cc, 11, 700, extra=' letter-spacing=".6"')
        ok = st == "fixed"
        b += text(w - pad, py + 15, ("✓ " if ok else "– ") + st, p["green"] if ok else p["mut"], 13, 600, "end")
        if phone:
            b += text(pad, y + 52, msg if len(msg) <= 50 else msg[:47] + "...", p["fg"], 12.5, 400, mono=True)
        else:
            b += text(pad + 112, py + 15, msg, p["fg"], 13.5, 400, mono=True)
    b += text(pad, h - 18, "3/5 fixed · 0 open criticals · scope signed before every scan", p["mut"], 11.5 if phone else 12.5)
    return svg(w, h, b)


# ---------------------------------------------------------------- dependencies
DEPS = [
    ("languages", [("Python", "^3.12"), ("TypeScript", "^5"), ("Dart", "^3"), ("Rust", "^1"), ("SQL", "*")]),
    ("backend", [("FastAPI", "*"), ("Celery", "*"), ("PostgreSQL", "^17"), ("Redis", "^8")]),
    ("frontend", [("React", "^19"), ("Vue", "^3"), ("Vite", "*"), ("Tailwind", "^4")]),
    ("infra", [("Docker", "*"), ("GitHub Actions", "*"), ("nginx", "*"), ("n8n", "*"), ("Linux", "*")]),
    ("auth", [("OIDC", "*"), ("ZITADEL", "*"), ("TLS", "1.3")]),
]


def name_w(t):
    return sum(9.0 if c.isupper() else 4.0 if c in " il.|" else 7.2 for c in t)


def chip(p, x, y, name, ver, stroke=None, dashed=False, strike=False, vcol=None):
    nw, vw = name_w(name), len(ver) * 7.3
    w = nw + vw + 30
    dash = ' stroke-dasharray="4 3"' if dashed else ""
    out = (f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="28" rx="7" fill="{p["bg"]}" '
           f'stroke="{stroke or p["line"]}"{dash}/>')
    out += text(x + 11, y + 19, name, p["mut"] if strike else p["fg"], 13, 600)
    if strike:
        out += f'<path d="M{x + 9:.1f} {y + 14.5}H{x + 13 + nw:.1f}" stroke="{p["mut"]}" stroke-width="1.3"/>'
    out += f'<path d="M{x + nw + 17:.1f} {y + 7}V{y + 21}" stroke="{p["line"]}"/>'
    out += text(x + nw + 23, y + 19, ver, vcol or p["mut"], 12, 500, mono=True)
    return out, w


def dependencies(p, phone=False):
    w = 420 if phone else 846
    pad = 16 if phone else 24
    lab_w = 0 if phone else 100
    b, y = "", 66
    groups = DEPS + [("treats", None)]
    for cat, items in groups:
        x0 = pad + lab_w
        if phone:
            b += text(pad, y + 4, cat.upper(), p["mut"], 10.5, 700, extra=' letter-spacing="1"')
            y += 12
        else:
            b += text(pad, y + 19, cat, p["mut"], 13, 600)
        x = x0
        if items is None:
            if cat == "treats":
                b += f'<path d="M{pad} {y - 9.5}H{w - pad}" stroke="{p["line"]}" stroke-dasharray="3 4"/>' if False else ""
                c0, cw0 = chip(p, x, y, "coffee", "critical", stroke=p["red"], vcol=p["red"])
                b += c0
                x += cw0 + 8
                c1, cw1 = chip(p, x, y, "catnip", "also critical", stroke=p["red"], vcol=p["red"])
                b += c1
                x += cw1 + 8
                if phone:
                    x, y = x0, y + 36
                c2, cw2 = chip(p, x, y, "sleep", "16h, cat only", dashed=True, strike=True)
                b += c2
                x += cw2 + 8
                if phone:
                    x, y = x0, y + 36
                c3, _ = chip(p, x, y, "cheezburger", "i can has", stroke=p["acc"], vcol=p["acc"])
                b += c3
            y += 44 if not phone else 46
            continue
        for name, ver in items:
            nw = name_w(name) + len(ver) * 7.3 + 30
            if x + nw > w - pad:
                x, y = x0, y + 36
            c, cw = chip(p, x, y, name, ver)
            b += c
            x += cw + 8
        y += 44 if not phone else 46
    h = int(y + 6)
    return svg(w, h, card(w, h, p, "Dependencies", "riku@3.0.0 · 0 vulnerabilities · 1 cat") + b)


# ---------------------------------------------------------------- README
def readme(s):
    today = dt.datetime.now(TZ)
    v = "?v=" + today.strftime("%y%m%d%H")

    def pic(name, alt, phone=True):
        ph = f'<source media="(max-width: 600px)" srcset="./assets/{name}-dark-phone.svg{v}">' if phone else ""
        return (f'<picture>{ph}<source media="(prefers-color-scheme: dark)" srcset="./assets/{name}-dark.svg{v}">'
                f'<img src="./assets/{name}-light.svg{v}" width="846" alt="{esc(alt)}"></picture>')

    return f"""{pic("hero", "Riku, Software Engineer III and Code Resolverist, with an Anya avatar and a pixel cat peeking over the card. Status: all systems purring, except the 3 AM zoomies.")}

{pic("metrics", f"{n(s['total'])} contributions in the past year. Longest streak {s['streak']} days. {s['naps']} nap days. Record: {s['best_day']['count']} contributions in one day.")}

> [!NOTE]
> **Do not disturb:** a cat is asleep on the keyboard. Any commit titled `;;;;;;;;;;;;;;;;` was not me.

{pic("pawprints", "Contribution calendar for the past year, drawn as paw prints: darker orange means more contributions.")}

{pic("longcat", "A very long pixel cat stretching across the page.", phone=False)}

{pic("weekdays", "Contributions by weekday, with a cat excuse for each day.")}

{pic("incidents", "Incident log. Critical: cat walked across keyboard and force-pushed to main, reverted. High: coffee mug knocked off desk, mopped. Medium: laptop occupied by cat, won't fix. Low: 3 AM zoomies paged on-call, accepted. Info: if it fits it sits, it fit in the server rack.")}

{pic("security", "Security posture from an authorized test of my own app. Critical: admin panel with admin:admin, fixed. High: JWT signed with secret, fixed. Medium: CORS star, fixed. Low: stack trace leaks my sleep schedule, won't fix. Info: port 22 open, accepted.")}

> [!IMPORTANT]
> Every scan runs with written authorization and a signed scope. Pentesting without permission is just a crime with extra steps. (Same rule for the cat.)

{pic("deps", "Dependencies: Python, TypeScript, Dart, Rust, SQL, FastAPI, Celery, PostgreSQL, Redis, React, Vue, Vite, Tailwind, Docker, GitHub Actions, nginx, n8n, Linux, OIDC, ZITADEL, TLS. Treats: coffee (critical), catnip (also critical), sleep (16 hours, cat only), cheezburger (i can has).")}

```diff
+ added    one (1) cat to the on-call rotation
+ added    i can has code review
+ promoted Software Engineer III (the cat was not consulted)
- removed  the mug from the table (gravity test passed)
- removed  sleep schedule (the cat has mine)
```

<sub>Paws by <a href=".github/gen.py">.github/gen.py</a> · refreshed {today:%b %d, %Y} · every cat on this page is hand-placed pixel art · no cats were deployed to production (on purpose)</sub>
"""


# ---------------------------------------------------------------- main
def main():
    if "--fetch" in sys.argv:
        fetch()
    total, days = load()
    s = stats(total, days)
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    for mode, p in THEME.items():
        for phone in (False, True):
            sfx = f"{mode}{'-phone' if phone else ''}"
            (OUT / f"hero-{sfx}.svg").write_text(hero(p, s, phone), encoding="utf8")
            (OUT / f"metrics-{sfx}.svg").write_text(metrics(p, s, phone), encoding="utf8")
            (OUT / f"pawprints-{sfx}.svg").write_text(pawprints(p, s, days, phone), encoding="utf8")
            (OUT / f"weekdays-{sfx}.svg").write_text(weekdays(p, s, phone), encoding="utf8")
            (OUT / f"incidents-{sfx}.svg").write_text(incidents(p, phone), encoding="utf8")
            (OUT / f"security-{sfx}.svg").write_text(security(p, phone), encoding="utf8")
            (OUT / f"deps-{sfx}.svg").write_text(dependencies(p, phone), encoding="utf8")
        (OUT / f"longcat-{mode}.svg").write_text(longcat(p, 846), encoding="utf8")
    (ROOT / "README.md").write_text(readme(s), encoding="utf8")
    print({k: v for k, v in s.items() if k != "best_day"})


if __name__ == "__main__":
    main()
