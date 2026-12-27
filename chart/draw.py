#!/usr/bin/env python3
"""Draw every issue I filed on Sanatry as one square, and give the snail the oldest open one to live on.

    python3 chart/draw.py

Needs the GitHub CLI, signed in to an account that can read the repo. Only dates
and states are fetched. Titles stay private. Rewrites chart/*.svg and the block
between the chart markers in README.md.
"""

import json
import subprocess
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REPO = "Sanatry-com/Sanatry"
AUTHOR = "abdullah72005"
START = date(2025, 8, 1)
HERE = Path(__file__).resolve().parent
README = HERE.parent / "README.md"

THEMES = {
    "light": {
        "resolved": "#3f7fb8", "open": "#c9791f", "dropped": "#8b949e",
        "text": "#1f2328", "muted": "#59636e", "line": "#d1d9e0",
        "body": "#a8926d", "shade": "#8a5212",
    },
    "dark": {
        "resolved": "#5596cf", "open": "#cf8a35", "dropped": "#6e7681",
        "text": "#f0f6fc", "muted": "#9198a1", "line": "#3d444d",
        "body": "#d7cdc2", "shade": "#8a5a1f",
    },
    # Readable on white and on GitHub's dark background. See the note on FILES.
    "either": {
        "resolved": "#4a8bc6", "open": "#c9791f", "dropped": "#848d97",
        "text": "#747d87", "muted": "#747d87", "line": "#848d97",
        "body": "#a08a66", "shade": "#8a5212",
    },
}

# The same snail walks around the portfolio site.
# o shell, x shell spiral, b body, e eyes
SNAIL = {
    "stand": [
        "..........e.e",
        "...oooo...e.e",
        "..ooxxoo..b.b",
        ".ooxooxoo.bbb",
        ".ooxoxxoo.bbb",
        ".oooxoooobbb.",
        "..oooooobbbb.",
        "bbbbbbbbbbb..",
    ],
    "step": [
        "...oooo......",
        "..ooxxoo..e.e",
        ".ooxooxoo.e.e",
        ".ooxoxxoo.bbb",
        ".oooxoooo.bbb",
        "..oooooobbbb.",
        "..bbbbbbbbbb.",
        ".bbbbbbbbbb..",
    ],
    "look": [
        ".........e.e.",
        "...oooo..e.e.",
        "..ooxxoo..b.b",
        ".ooxooxoo.bbb",
        ".ooxoxxoo.bbb",
        ".oooxoooobbb.",
        "..oooooobbbb.",
        "bbbbbbbbbbb..",
    ],
    "peek": [
        ".............",
        "...oooo......",
        "..ooxxoo.....",
        ".ooxooxoo....",
        ".ooxoxxoo.e.e",
        ".oooxoooo.e.e",
        "..oooooo.bbb.",
        "..bbbbbbbbb..",
    ],
    "hide": [
        ".............",
        ".............",
        "...oooo......",
        "..ooxxoo.....",
        ".ooxooxoo....",
        ".ooxoxxoo....",
        ".oooxoooo....",
        "..oooooo.....",
    ],
}
ROWS, COLS = 8, 13
TICK = 0.13  # seconds per step

# GitHub replaces any media query that mentions prefers-color-scheme with "always" or
# "never", so one that also checks the width breaks. The phone gets one file for both themes.
WIDE = {"width": 846, "cell": 5, "pixel": 4}
PHONE = {"width": 308, "cell": 4, "pixel": 3}
FILES = {"light": ("light", WIDE), "dark": ("dark", WIDE), "phone": ("either", PHONE)}
KEY = [("resolved", "resolved"), ("open", "still open"), ("dropped", "closed without a change")]
KEY_WIDTH = 185
FONT = '-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans",Helvetica,Arial,sans-serif'

QUERY = """query($q: String!, $endCursor: String) {
  search(query: $q, type: ISSUE, first: 100, after: $endCursor) {
    pageInfo { hasNextPage endCursor }
    nodes { ... on Issue { createdAt state stateReason } }
  }
}"""


def fetch(today):
    """Search returns at most 1,000 results, so ask one quarter at a time."""
    issues, start = [], START
    while start <= today:
        end = start + timedelta(days=90)
        q = f"repo:{REPO} type:issue author:{AUTHOR} created:{start}..{end} sort:created-asc"
        out = subprocess.run(
            ["gh", "api", "graphql", "--paginate", "-f", f"query={QUERY}", "-f", f"q={q}",
             "--jq", ".data.search.nodes[] | [.createdAt, .state, .stateReason]"],
            check=True, capture_output=True, text=True,
        ).stdout
        for line in out.splitlines():
            created, state, reason = json.loads(line)
            kind = "open" if state == "OPEN" else "resolved" if reason == "COMPLETED" else "dropped"
            issues.append((datetime.fromisoformat(created.replace("Z", "+00:00")).date(), kind))
        start = end + timedelta(days=1)
    return sorted(issues)


# name, first day of the period a date falls in, days to jump to land in the next one
UNITS = [
    ("week", lambda d: d - timedelta(days=d.weekday()), 7),
    ("month", lambda d: d.replace(day=1), 32),
    ("quarter", lambda d: date(d.year, (d.month - 1) // 3 * 3 + 1, 1), 95),
    ("year", lambda d: date(d.year, 1, 1), 370),
]


def layout(issues, width, cell, today):
    """Use the finest unit that fits the width without the chart getting too tall."""
    for name, floor, jump in UNITS:
        columns, day = [], floor(issues[0][0])
        while day <= today:
            columns.append(day)
            day = floor(day + timedelta(days=jump))
        pitch = width // len(columns)
        across = (pitch - 1) // cell
        stacks = defaultdict(list)
        for created, kind in issues:
            stacks[floor(created)].append(kind)
        if across > 0 and max(map(len, stacks.values())) / across * cell <= 280:
            break
    return name, floor, columns, pitch, max(across, 1), stacks


def squares(points, size):
    return "".join(f"M{x} {y}h{size}v{size}h-{size}z" for x, y in points)


def stroll(tall, perch, pitch, thick, base, width, pixel):
    """His whole routine, one (x, y, facing, pose) per tick. It starts and ends on the oldest open issue."""
    home = min(max(perch * pitch + thick // 2 - COLS * pixel // 2, 0), width - COLS * pixel)

    def highest(left, right):
        return max((h for i, h in enumerate(tall) if i * pitch < right and i * pitch + thick > left), default=0)

    def ground(x):
        """The tallest column under his foot."""
        return tall[perch] if x == home else highest(x + pixel, x + (COLS - 2) * pixel)

    def route(way):
        """How far he can go before a cliff, the edge, the key or 40 steps stop him."""
        path = [home]
        while len(path) < 40:
            x = path[-1] + way * pixel
            top = base - ground(x) - ROWS * pixel
            if (not 0 <= x <= width - COLS * pixel or abs(ground(x) - ground(path[-1])) > 16 * pixel
                    or (x < KEY_WIDTH and top < 84)):
                break
            path.append(x)
        return path

    path = max(route(1), route(-1), key=len)
    out = 1 if path[-1] >= home else -1
    # He hides at the far end, so stop where his shell alone still touches the ground.
    shell = (2, 8) if out > 0 else (COLS - 8, COLS - 2)
    while len(path) > 7 and highest(*(path[-1] + col * pixel for col in shell)) != ground(path[-1]):
        path.pop()
    ticks, x, y = [], home, ground(home)

    def hold(pose, n, facing):
        ticks.extend([(x, y, facing, pose)] * n)

    def walk(stops, facing):
        nonlocal x, y
        for stop in stops:
            floor = max(ground(stop), ground(x)) if stop != home else ground(home)
            for x, goal in ((x, floor), (stop, ground(stop))):  # climb first, step, then come down
                while y != goal:
                    y += max(-2 * pixel, min(2 * pixel, goal - y))
                    ticks.append((x, y, facing, "stand"))
            ticks.append((x, y, facing, "step" if len(ticks) % 4 < 2 else "stand"))

    hold("stand", 22, 1)
    hold("look", 6, 1)
    hold("stand", 5, 1)
    if len(path) > 6:
        walk(path[1:], out)
    hold("stand", 6, out)
    hold("look", 8, out)
    hold("stand", 5, out)
    hold("hide", 12, out)  # something startled him
    hold("peek", 9, out)
    hold("stand", 5, out)
    if len(path) > 6:
        walk(path[-2::-1], -out)
    hold("stand", 14, 1)
    hold("look", 6, 1)
    hold("stand", 8, 1)
    return ticks


def snail(tall, perch, pitch, thick, base, width, pixel):
    ticks = stroll(tall, perch, pitch, thick, base, width, pixel)
    seconds = round(len(ticks) * TICK, 1)
    span = COLS * pixel

    def keyframes(name, values):
        """Only the moments something changes."""
        stops = "".join(f"{i * 100 / len(values):.2f}%{{{v}}}" for i, v in enumerate(values)
                        if i == 0 or v != values[i - 1])
        return f"@keyframes {name}{{{stops}}}"

    def place(x, y, facing, _):
        top = base - y - 1 - ROWS * pixel
        return f"translate({x if facing > 0 else x + span}px,{top}px)" + ("" if facing > 0 else " scaleX(-1)")

    css = [f".snail{{animation:stroll {seconds}s step-end 2s infinite}}",
           keyframes("stroll", [f"transform:{place(*t)}" for t in ticks])]
    art = []
    for pose, rows in SNAIL.items():
        parts = defaultdict(list)
        for r, row in enumerate(rows):
            for col, ch in enumerate(row):
                parts[ch].append((col * pixel, r * pixel))
        art.append(f'<g class="pose {pose}">' + "".join(
            f'<path class="{cls}" d="{squares(parts[ch], pixel)}"/>'
            for ch, cls in (("e", "body"), ("b", "body"), ("o", "open"), ("x", "shade")) if parts[ch]) + "</g>")
        css.append(f".{pose}{{animation:{pose} {seconds}s step-end 2s infinite}}")
        css.append(keyframes(pose, [f"visibility:{'visible' if t[3] == pose else 'hidden'}" for t in ticks]))
    return f'<g class="snail" style="transform:{place(*ticks[0])}">{"".join(art)}</g>', "\n".join(css)


def draw(issues, counts, oldest, theme, *, width, cell, pixel, today):
    c = THEMES[theme]
    name, floor, columns, pitch, across, stacks = layout(issues, width, cell, today)
    tall = [-(-len(stacks[day]) // across) * cell for day in columns]
    perch = columns.index(floor(oldest)) if oldest else None

    # The key sits top left. Push the plot down if a column would run into it.
    under_key = [h + (ROWS * pixel if i == perch else 0)
                 for i, h in enumerate(tall) if i * pitch < KEY_WIDTH]
    base = max(max(tall) + 22, max(under_key) + 82)
    height = base + 24
    body = []

    for i, day in enumerate(columns):
        marks = defaultdict(list)
        for n, kind in enumerate(stacks[day]):
            marks[kind].append((i * pitch + n % across * cell, base - (n // across + 1) * cell))
        paths = "".join(f'<path class="{k}" d="{squares(p, cell - 1)}"/>' for k, p in marks.items())
        if paths:
            body.append(f'<g class="col" style="animation-delay:{i * 1100 // len(columns)}ms">{paths}</g>')

    body.append(f'<path class="line" d="M0 {base + 1.5}H{width}"/>')

    # Name every January, then the other quarters where there is room.
    ticks, seen = [], set()
    for i, day in enumerate(columns):
        if day.month % 3 == 1 and (day.year, day.month) not in seen:
            seen.add((day.year, day.month))
            ticks.append((day.month != 1, i * pitch, f"{day:%b %Y}" if day.month == 1 else f"{day:%b}"))
    placed = []
    for _, x, text in sorted(ticks):
        end = x + len(text) * 7
        if end <= width and all(end + 10 < a or x > b + 10 for a, b in placed):
            placed.append((x, end))
            body.append(f'<text class="muted" x="{x}" y="{base + 18}">{text}</text>')

    peak = tall.index(max(tall))
    note = f"{len(stacks[columns[peak]])} in one {name}"
    if peak * pitch - len(note) * 7 > KEY_WIDTH:
        body.append(f'<text class="muted" text-anchor="end" x="{peak * pitch - 7}" '
                    f'y="{base - tall[peak] + 10}">{note}</text>')

    for n, (kind, label) in enumerate(KEY):
        y = 32 + n * 20
        body.append(f'<path class="{kind}" d="M0 {y - 9}h9v9h-9z"/>'
                    f'<text x="16" y="{y}"><tspan class="num">{counts[kind]:,}</tspan> {label}</text>')

    motion = ""
    if oldest:
        art, motion = snail(tall, perch, pitch, across * cell, base, width, pixel)
        delay = perch * 1100 // len(columns)
        body.append(f'<g class="col" style="animation-delay:{delay}ms">{art}</g>')

    style = f"""
text{{font:12px {FONT};fill:{c['text']}}}
.num{{font-weight:600}}
.muted{{fill:{c['muted']}}}
.line{{stroke:{c['line']};fill:none}}
.resolved{{fill:{c['resolved']}}}.open{{fill:{c['open']}}}.dropped{{fill:{c['dropped']}}}
.body{{fill:{c['body']}}}.shade{{fill:{c['shade']}}}
.pose{{visibility:hidden}}.stand{{visibility:visible}}
@media (prefers-reduced-motion:no-preference){{
.col{{animation:rise .7s cubic-bezier(.16,1,.3,1) backwards}}
@keyframes rise{{from{{opacity:0;transform:translateY(14px)}}}}
{motion}
}}"""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" shape-rendering="crispEdges">'
            f"<style>{style}\n</style>\n" + "\n".join(body) + "\n</svg>\n")


def main():
    today = datetime.now(timezone.utc).date()
    issues = fetch(today)
    counts = Counter(kind for _, kind in issues)
    oldest = next((day for day, kind in issues if kind == "open"), None)
    for name, (theme, size) in FILES.items():
        (HERE / f"{name}.svg").write_text(draw(issues, counts, oldest, theme, today=today, **size))

    total, since = f"{len(issues):,}", f"{issues[0][0]:%B %Y}"
    alt = (f"{total} small squares stacked over time, one for each issue I filed on Sanatry between {since} "
           f"and {today:%B %Y}: {counts['resolved']:,} resolved, {counts['open']:,} still open, "
           f"{counts['dropped']:,} closed without a change. A pixel snail lives on the oldest open one and goes for walks.")
    snail = " The snail lives on the oldest one that was still open when I drew this." if oldest else ""
    block = f"""<!-- chart:start -->
<picture>
  <source media="(max-width: 543px)" srcset="chart/phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="chart/dark.svg">
  <img src="chart/light.svg" width="846" alt="{alt}">
</picture>

<sub>One square for each of the {total} issues I filed on Sanatry between {since} and {today:%B %Y}.{snail}</sub>
<!-- chart:end -->"""
    head, rest = README.read_text().split("<!-- chart:start -->")
    README.write_text(head + block + rest.split("<!-- chart:end -->")[1])
    print(f"{total} issues, {dict(counts)}, oldest open {oldest}")


if __name__ == "__main__":
    main()
