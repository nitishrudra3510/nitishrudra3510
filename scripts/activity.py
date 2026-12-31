"""Draws the contribution city and recent work panels from live GitHub data.

Runs daily in GitHub Actions. Only public activity is shown.
Usage: python scripts/activity.py [preview.json]
"""
import datetime as dt
import json
import os
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
GLYPHS = json.loads((ROOT / "scripts/glyphs.json").read_text())
USER = "nitishrudra3510"
SKIP = {USER, "smartsupport-ai"}  # repos to leave out of the recent work panel
BG, LINE, INK, SOFT = "#080b0e", "#26323a", "#f2f6f5", "#c3cfd2"
MINT, LIME, PERI, CORAL = "#9df3d1", "#aef56a", "#8f9cff", "#ff8f7a"
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def fetch():
    now = dt.datetime.now(dt.timezone.utc)
    query = """query($u:String!,$from:DateTime!){user(login:$u){
      year:contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}
      recent:contributionsCollection(from:$from){
        totalCommitContributions totalPullRequestContributions totalRepositoryContributions
        commitContributionsByRepository(maxRepositories:20){
          repository{name isPrivate} contributions{totalCount}}}}}"""
    variables = {"u": USER, "from": (now - dt.timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")}
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": variables}).encode(),
        {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json"},
    )
    reply = json.load(urllib.request.urlopen(request, timeout=30))
    if reply.get("errors"):
        raise SystemExit(reply["errors"])
    user, recent = reply["data"]["user"], reply["data"]["user"]["recent"]
    weeks = user["year"]["contributionCalendar"]["weeks"]
    return {
        "days": [[d["date"], d["contributionCount"]] for w in weeks for d in w["contributionDays"]],
        "commits": recent["totalCommitContributions"],
        "pulls": recent["totalPullRequestContributions"],
        "repos": recent["totalRepositoryContributions"],
        "work": [[r["repository"]["name"].strip("-_ "), r["contributions"]["totalCount"]]
                 for r in recent["commitContributionsByRepository"]
                 if not r["repository"]["isPrivate"] and r["repository"]["name"] not in SKIP],
    }


def width(s, size, weight):
    return sum(GLYPHS[str(weight)].get(c, GLYPHS[str(weight)]["?"])[1] for c in s) * size / 100


def text(s, x, y, size, weight=500, fill=INK, anchor="start"):
    if anchor == "end":
        x -= width(s, size, weight)
    out, pos = "", 0
    for c in s:
        path, advance = GLYPHS[str(weight)].get(c, GLYPHS[str(weight)]["?"])
        if path:
            out += f'<path transform="translate({pos:.1f} 0)" d="{path}"/>'
        pos += advance
    return f'<g fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({size / 100})">{out}</g>'


def fit(s, size, weight, limit):
    if width(s, size, weight) <= limit:
        return s
    while s and width(s + "...", size, weight) > limit:
        s = s[:-1]
    return s.rstrip("-_ ") + "..."


def save(name, w, h, label, css, body):
    frame = (
        f'<defs><radialGradient id="a"><stop offset="0" stop-color="{MINT}" stop-opacity=".24"/><stop offset="1" stop-color="{MINT}" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="b"><stop offset="0" stop-color="{PERI}" stop-opacity=".32"/><stop offset="1" stop-color="{PERI}" stop-opacity="0"/></radialGradient>'
        f'<clipPath id="c"><rect width="{w}" height="{h}" rx="32"/></clipPath></defs><g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="{BG}"/>'
        f'<ellipse class="g1" cx="{w * .15:.0f}" cy="{h * .1:.0f}" rx="{w * .5:.0f}" ry="{h * .7:.0f}" fill="url(#a)"/><ellipse class="g2" cx="{w * .85:.0f}" cy="{h * .9:.0f}" rx="{w * .5:.0f}" ry="{h * .7:.0f}" fill="url(#b)"/>{body}</g>'
        f'<rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="31" fill="none" stroke="{MINT}" stroke-opacity=".3" stroke-width="2"/>'
    )
    css += (f".g1{{animation:g1 14s ease-in-out infinite alternate}}.g2{{animation:g2 17s ease-in-out infinite alternate}}"
            f"@keyframes g1{{to{{transform:translateX({w * .35:.0f}px)}}}}@keyframes g2{{to{{transform:translateX({-w * .35:.0f}px)}}}}")
    (ROOT / "assets" / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}"><title>{label}</title><style>{css}{STILL}</style>{frame}</svg>\n')


def shade(color, k):
    return "#" + "".join(f"{int(int(color[i:i + 2], 16) * k):02x}" for i in (1, 3, 5))


def city(name, w, h, days, cx, cy, x0, y0, tall, phone):
    """Isometric city: one tile a day, taller buildings for busier days."""
    first = dt.date.fromisoformat(days[0][0])
    offset = (first.weekday() + 1) % 7
    cells = [((i + offset) // 7, (i + offset) % 7, n) for i, (_, n) in enumerate(days)]
    peak = max((n for *_, n in cells), default=0) or 1
    groups = {}
    for week, day, n in cells:
        x, y = x0 + (week + day) * cx, y0 + (day - week) * cy
        a, b = cx * .88, cy * .88
        rise = 0 if not n else 12 + (tall - 12) * (n / peak) ** .7
        color = "#22313a" if not n else LIME if n / peak > .6 else MINT if n / peak > .2 else PERI
        top = f"M{x - a:.1f} {y - rise:.1f}L{x:.1f} {y - b - rise:.1f}L{x + a:.1f} {y - rise:.1f}L{x:.1f} {y + b - rise:.1f}Z"
        art = f'<path d="{top}" fill="{color}"/>'
        if n:
            art = (f'<path d="M{x - a:.1f} {y - rise:.1f}L{x:.1f} {y + b - rise:.1f}V{y + b:.1f}L{x - a:.1f} {y:.1f}Z" fill="{shade(color, .62)}"/>'
                   f'<path d="M{x + a:.1f} {y - rise:.1f}L{x:.1f} {y + b - rise:.1f}V{y + b:.1f}L{x + a:.1f} {y:.1f}Z" fill="{shade(color, .38)}"/>') + art
        groups.setdefault(week, []).append((day, art))
    last = max(groups)
    body = ""
    for week in sorted(groups, reverse=True):
        art = "".join(a for _, a in sorted(groups[week]))
        body += f'<g class="w" style="animation-delay:{week * 4.5 / (last + 1):.2f}s">{art}</g>'
    total, active = sum(n for _, n in days), sum(1 for _, n in days if n)
    best = max(days, key=lambda d: d[1])
    when = dt.date.fromisoformat(best[0])
    period = "last 6 months" if phone else "last year"
    big = 96 if phone else 104
    left = 48 if phone else 56
    body += text(str(total), left, 122, big, 800, MINT)
    body += text("contributions", left + 3, 168, 34, 700) + text(f"in the {period}", left + 3, 206, 28, 500, SOFT)
    stats = [(str(active), "active days", PERI), (str(best[1]), f"on {when.day} {when:%b}, my best day", LIME)]
    if phone:
        for i, (n, label, color) in enumerate(stats):
            y = h - 86 + i * 46
            body += text(n, w - 48 - width(" " + label, 28, 500), y, 34, 800, color, "end") + text(label, w - 48, y, 28, 500, SOFT, "end")
    else:
        for i, (n, label, color) in enumerate(stats):
            y = h - 92 + i * 50
            body += text(n, w - 56 - width(" " + label, 28, 500), y, 40, 800, color, "end") + text(label, w - 56, y, 28, 500, SOFT, "end")
    css = ".w{animation:w 6s ease-in-out infinite}@keyframes w{0%,16%,100%{transform:none}8%{transform:translateY(-13px)}}"
    save(name, w, h, f"{total} contributions in the {period}, {active} active days, best day {best[1]} on {when.day} {when:%B}", css, body)


def work(name, w, data, phone):
    rows = sorted(data["work"], key=lambda r: -r[1])[:5]
    peak = max((n for _, n in rows), default=1)
    colors = [LIME, MINT, PERI, CORAL, INK]
    stats = [(data["commits"], "commits", MINT), (data["pulls"], "pull requests", PERI), (data["repos"], "new repos", LIME)]
    left, step = (48, 92) if phone else (56, 62)
    body = text("Last 90 days", left, 84, 46, 800)
    if phone:
        for i, (n, label, color) in enumerate(stats):
            x = left + i * 212
            body += text(str(n), x, 178, 64, 800, color) + text(label, x, 216, 26, 500, SOFT)
        top, bx, bar = 296, left, w - 2 * left - 90
    else:
        for i, (n, label, color) in enumerate(stats):
            y = 176 + i * 92
            body += text(str(n), left, y, 62, 800, color) + text(label, left + width(str(n), 62, 800) + 16, y, 28, 500, SOFT)
        top, bx, bar = 122, 470, w - 470 - 130
    if not rows:
        body += text("New work coming soon", bx, top + 60, 32, 500, SOFT)
    for i, (repo, n) in enumerate(rows):
        y, size = top + i * step, max(26, bar * n / peak)
        body += text(fit(repo, 30 if phone else 27, 700, bar), bx, y, 30 if phone else 27, 700)
        body += (f'<rect x="{bx}" y="{y + 14}" width="{bar}" height="14" rx="7" fill="#1a242a"/>'
                 f'<g class="b" style="animation-delay:{i * .25}s"><rect x="{bx}" y="{y + 14}" width="{size:.0f}" height="14" rx="7" fill="{colors[i]}"/></g>'
                 f'<circle class="d" style="animation-delay:{i * .5}s" cx="{bx + size - 7:.0f}" cy="{y + 21}" r="7" fill="#fff"/>')
        body += text(str(n), w - left, y + 28, 30, 800, colors[i], "end")
    h = top + max(len(rows), 1) * step + (6 if phone else 0)
    h = max(h, 420)
    css = (".b{transform-box:fill-box;transform-origin:left;animation:b 8s cubic-bezier(.2,.9,.3,1) infinite backwards}@keyframes b{0%{transform:scaleX(.03)}16%,94%{transform:none}100%{transform:scaleX(.03)}}"
           ".d{animation:d 2s ease-in-out infinite alternate}@keyframes d{from{opacity:0}to{opacity:.95}}")
    label = f"Last 90 days: {stats[0][0]} commits, {stats[1][0]} pull requests, {stats[2][0]} new repositories. " + ", ".join(f"{r} {n} commits" for r, n in rows)
    save(name, w, h, label, css, body)


def main():
    data = json.loads(pathlib.Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else fetch()
    days = sorted(data["days"])
    city("contributions", 1280, 600, days, 19.4, 6.3, 62, 500, 120, False)
    recent = [d for d in days if dt.date.fromisoformat(d[0]) > dt.date.fromisoformat(days[-1][0]) - dt.timedelta(days=182)]
    city("contributions-mobile", 720, 720, recent, 19.4, 8.6, 48, 548, 150, True)
    work("recent-work", 1280, data, False)
    work("recent-work-mobile", 720, data, True)


if __name__ == "__main__":
    main()
