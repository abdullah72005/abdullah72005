#!/usr/bin/env python3
"""Draw every issue I filed on Sanatry as one square, and put the snail on the oldest open one.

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

# o shell, x shell spiral, b body, e eyes
SNAIL = [
    "..........e.e",
    "...oooo...e.e",
    "..ooxxoo..b.b",
    ".ooxooxoo.bbb",
    ".ooxoxxoo.bbb",
    ".oooxoooobbb.",
    "..oooooobbbb.",
    "bbbbbbbbbbb..",
]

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


def draw(issues, counts, oldest, theme, *, width, cell, pixel, today):
    c = THEMES[theme]
    name, floor, columns, pitch, across, stacks = layout(issues, width, cell, today)
    tall = [-(-len(stacks[day]) // across) * cell for day in columns]
    perch = columns.index(floor(oldest)) if oldest else None

    # The key sits top left. Push the plot down if a column would run into it.
    under_key = [h + (len(SNAIL) * pixel if i == perch else 0)
                 for i, h in enumerate(tall) if i * pitch < KEY_WIDTH]
    base = max(max(tall) + 22, max(under_key) + 82)
    height = base + 24
    body = []

    snail = ""
    if oldest:
        span = len(SNAIL[0]) * pixel
        left = min(max(perch * pitch + across * cell // 2 - span // 2, 0), width - span)
        roof = base - tall[perch] - 1 - len(SNAIL) * pixel
        parts = defaultdict(list)
        for r, row in enumerate(SNAIL):
            for col, ch in enumerate(row):
                parts[ch].append((left + col * pixel, roof + r * pixel))
        snail = "".join(f'<path class="{cls}" d="{squares(parts[ch], pixel)}"/>'
                        for ch, cls in (("e", "body eyes"), ("b", "body"), ("o", "open"), ("x", "shade")))

    for i, day in enumerate(columns):
        marks = defaultdict(list)
        for n, kind in enumerate(stacks[day]):
            marks[kind].append((i * pitch + n % across * cell, base - (n // across + 1) * cell))
        paths = "".join(f'<path class="{k}" d="{squares(p, cell - 1)}"/>' for k, p in marks.items())
        if paths:
            rider = snail if i == perch else ""
            body.append(f'<g class="col" style="animation-delay:{i * 1100 // len(columns)}ms">{paths}{rider}</g>')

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

    style = f"""
text{{font:12px {FONT};fill:{c['text']}}}
.num{{font-weight:600}}
.muted{{fill:{c['muted']}}}
.line{{stroke:{c['line']};fill:none}}
.resolved{{fill:{c['resolved']}}}.open{{fill:{c['open']}}}.dropped{{fill:{c['dropped']}}}
.body{{fill:{c['body']}}}.shade{{fill:{c['shade']}}}
@media (prefers-reduced-motion:no-preference){{
.col{{animation:rise .7s cubic-bezier(.16,1,.3,1) backwards}}
.eyes{{animation:duck 4s steps(1) 2.5s 3}}
@keyframes rise{{from{{opacity:0;transform:translateY(14px)}}}}
@keyframes duck{{0%{{transform:translateY({2 * pixel}px)}}9%{{transform:none}}}}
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
           f"{counts['dropped']:,} closed without a change. A pixel snail sits on the oldest open one.")
    snail = " The snail is on the oldest one that was still open when I drew this." if oldest else ""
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
