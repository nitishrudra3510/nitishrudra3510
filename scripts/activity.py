"""Draws the contribution city, calendar, recent work and timeline panels from live GitHub data.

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
          repository{name isPrivate} contributions(first:1,orderBy:{field:OCCURRED_AT,direction:DESC}){totalCount nodes{occurredAt}}}
        repositoryContributions(first:20,orderBy:{direction:DESC}){nodes{occurredAt repository{name isPrivate primaryLanguage{name}}}}
        pullRequestContributions(first:100,orderBy:{direction:DESC}){nodes{occurredAt pullRequest{merged repository{name isPrivate}}}}}}}"""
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
        "events": events(recent),
    }


def events(recent):
    """Newest public work first: [date, kind, repository, detail]."""
    def shown(repo):
        return not repo["isPrivate"] and repo["name"] not in SKIP

    found, merged = [], {}
    for r in recent["commitContributionsByRepository"]:
        if shown(r["repository"]) and r["contributions"]["nodes"]:
            found.append([r["contributions"]["nodes"][0]["occurredAt"], "push", r["repository"]["name"], r["contributions"]["totalCount"]])
    for n in recent["repositoryContributions"]["nodes"]:
        if shown(n["repository"]):
            found.append([n["occurredAt"], "new", n["repository"]["name"], (n["repository"]["primaryLanguage"] or {}).get("name", "")])
    for n in recent["pullRequestContributions"]["nodes"]:
        pull = n["pullRequest"]
        if pull["merged"] and shown(pull["repository"]):
            latest, count = merged.get(pull["repository"]["name"], ("", 0))
            merged[pull["repository"]["name"]] = (max(latest, n["occurredAt"]), count + 1)
    found += [[when, "pr", repo, count] for repo, (when, count) in merged.items()]
    return [[when[:10], *rest] for when, *rest in sorted(found, key=lambda e: e[0], reverse=True)]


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


def tint(color, k):
    """Mixes a colour into the background: 0 is background, 1 is the full colour."""
    return "#" + "".join(f"{int(int(BG[i:i + 2], 16) * (1 - k) + int(color[i:i + 2], 16) * k):02x}" for i in (1, 3, 5))


def calendar(name, w, h, days, cell, x0, y0, phone):
    """Year calendar with glowing busy days, a moving wave of light and a line of monthly totals."""
    first = dt.date.fromisoformat(days[0][0])
    offset = (first.weekday() + 1) % 7
    peak = max((n for _, n in days), default=0) or 1
    size, body, glow, months = cell * .82, "", "", {}
    columns, labels, seen = {}, "", None
    for i, (day, n) in enumerate(days):
        date, (week, row) = dt.date.fromisoformat(day), divmod(i + offset, 7)
        x, y = x0 + week * cell, y0 + row * cell
        months[(date.year, date.month)] = months.get((date.year, date.month), 0) + n
        if date.day <= 7 and row == 0 and date.month != seen:
            labels += text(f"{date:%b}", x, y0 - 18, 24, 700, SOFT)
            seen = date.month
        level = 0 if not n else 1 if n <= 2 else 2 if n <= 5 else 3 if n / peak < .6 else 4
        fill = ["#1c272d", tint(PERI, .55), PERI, MINT, LIME][level]
        if level >= 3:
            c = cell * 2.6
            glow += f'<circle class="k" style="animation-delay:{-(i % 9) * .4:.1f}s" cx="{x + size / 2:.1f}" cy="{y + size / 2:.1f}" r="{c / 2:.1f}" fill="url(#{"l" if level == 4 else "m"})"/>'
        columns.setdefault(week, []).append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="{size * .28:.1f}" fill="{fill}"/>')
    last = max(columns)
    grid = "".join(f'<g class="c" style="animation-delay:{week * 3.2 / (last + 1):.2f}s">{"".join(cells)}</g>' for week, cells in columns.items())
    defs = "".join(f'<radialGradient id="{i}"><stop offset="0" stop-color="{c}" stop-opacity=".75"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>' for i, c in (("l", LIME), ("m", MINT)))
    wide = (last + 1) * cell
    streak = best = 0
    for _, n in days:
        streak = streak + 1 if n else 0
        best = max(best, streak)
    (year, month), top = max(months.items(), key=lambda m: m[1])
    active = sum(1 for _, n in days if n) or 1
    stats = [(str(top), f"in {dt.date(year, month, 1):%B}, my best month", LIME), (str(best), "days, my longest streak", MINT),
             (f"{sum(n for _, n in days) / active:.1f}", "per active day", PERI)]
    title = "My last 6 months" if phone else "My year in code"
    left = 48 if phone else 56
    body = f'<defs>{defs}</defs>' + text(title, left, 86, 46, 800) + labels + glow + grid
    base = y0 + 7 * cell + 34
    if phone:
        for i, (n, label, color) in enumerate(stats):
            y = base + 50 + i * 62
            body += text(n, left + 92, y, 46, 800, color, "end") + text(label, left + 112, y, 27, 500, SOFT)
    else:
        gap = (w - 2 * left) / 3
        for i, (n, label, color) in enumerate(stats):
            x = left + i * gap
            body += (f'<rect x="{x:.0f}" y="{base}" width="{gap - 20:.0f}" height="132" rx="20" fill="{color}" fill-opacity=".09" stroke="{color}" stroke-opacity=".4" stroke-width="2"/>'
                     + text(n, x + 26, base + 66, 54, 800, color) + text(fit(label, 23, 500, gap - 68), x + 26, base + 106, 23, 500, SOFT))
    css = (".c{animation:c 6.5s ease-in-out infinite}@keyframes c{0%,14%,100%{opacity:1}7%{opacity:.35}}"
           ".k{animation:k 3.6s ease-in-out infinite alternate}@keyframes k{from{opacity:.35}to{opacity:1}}")
    label = f"{title}. " + ". ".join(f"{n} {t}" for n, t, _ in stats)
    save(name, w, h, label, css, body)


ICONS = {
    "push": '<circle r="7"/><path d="M-20 0H-7M7 0H20"/>',
    "new": '<path d="M-11 -15H13V9H-7A5 5 0 0 0 -7 17H13M-11 -15V12"/>',
    "pr": '<circle cx="-9" cy="-12" r="5"/><circle cx="-9" cy="12" r="5"/><circle cx="11" cy="12" r="5"/><path d="M-9 -7V7M11 7V-4Q11 -12 2 -12"/>',
}


def timeline(name, w, data, phone):
    """Latest public work as cards on a line with a light running down it."""
    rows = data["events"][:5 if phone else 6]
    left, line, step = (48, 80, 142) if phone else (56, 262, 112)
    top = 142
    h = top + max(len(rows), 1) * step + 30
    body = text("Latest work", left, 86, 46, 800)
    end = top + (len(rows) - 1) * step + step / 2 - 9
    body += f'<path d="M{line} {top + 20}V{end:.0f}" stroke="{LINE}" stroke-width="4" stroke-linecap="round"/>'
    if len(rows) > 1:
        body += f'<path class="r" d="M{line} {top + 20}V{end:.0f}" pathLength="100" stroke="{MINT}" stroke-width="4" stroke-linecap="round" stroke-dasharray="14 200"/>'
    if not rows:
        body += text("New work coming soon", left, top + 50, 30, 500, SOFT)
    colors = {"push": MINT, "new": LIME, "pr": PERI}
    for i, (when, kind, repo, detail) in enumerate(rows):
        date, color, y = dt.date.fromisoformat(when), colors[kind], top + i * step
        mid, x = y + (step - 18) / 2, line + (52 if phone else 58)
        s = "" if detail == 1 else "s"
        said = {"push": f"{detail} commit{s}, most recent {date.day} {date:%b}" if phone else f"{detail} commit{s} in the last 90 days",
                "new": "New project" + (f" in {detail}" if detail else ""),
                "pr": f"{detail} pull request{s} merged"}[kind]
        if phone and kind != "push":
            said += f", {date.day} {date:%b}"
        room = w - left - x - (28 if phone else 40)
        body += (f'<g class="e" style="animation-delay:{i * .7:.1f}s"><rect x="{x}" y="{y}" width="{w - left - x}" height="{step - 18}" rx="20" fill="{color}" fill-opacity=".08" stroke="{color}" stroke-opacity=".38" stroke-width="2"/>'
                 + text(fit(repo.strip("-_ "), 30, 700, room), x + (24 if phone else 30), mid - 6, 30, 700)
                 + text(fit(said, 25, 500, room), x + (24 if phone else 30), mid + 30, 25, 500, SOFT) + "</g>")
        if not phone:
            body += text(f"{date.day} {date:%b}", line - 52, mid + 10, 30, 700, color, "end")
        body += f'<circle cx="{line}" cy="{mid:.0f}" r="32" fill="{BG}" stroke="{color}" stroke-width="3"/><g transform="translate({line} {mid:.0f})" fill="none" stroke="{color}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round">{ICONS[kind]}</g>'
    css = (".r{animation:r 5s linear infinite}@keyframes r{from{stroke-dashoffset:14}to{stroke-dashoffset:-100}}"
           ".e{animation:e 6s ease-in-out infinite}@keyframes e{0%,18%,100%{transform:none}9%{transform:translateX(9px)}}")
    save(name, w, h, "Latest work: " + ", ".join(f"{r} on {d}" for d, _, r, _ in rows), css, body)


def main():
    data = json.loads(pathlib.Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else fetch()
    days = sorted(data["days"])
    city("contributions", 1280, 600, days, 19.4, 6.3, 62, 500, 120, False)
    recent = [d for d in days if dt.date.fromisoformat(d[0]) > dt.date.fromisoformat(days[-1][0]) - dt.timedelta(days=182)]
    city("contributions-mobile", 720, 720, recent, 19.4, 8.6, 48, 548, 150, True)
    calendar("calendar", 1280, 512, days, 1168 / 54, 56, 146, False)
    half = days[-(26 * 7 + (dt.date.fromisoformat(days[-1][0]).weekday() + 1) % 7 - 6):]
    calendar("calendar-mobile", 720, 592, half, 624 / 27, 48, 146, True)
    timeline("timeline", 1280, data, False)
    timeline("timeline-mobile", 720, data, True)
    work("recent-work", 1280, data, False)
    work("recent-work-mobile", 720, data, True)


if __name__ == "__main__":
    main()
