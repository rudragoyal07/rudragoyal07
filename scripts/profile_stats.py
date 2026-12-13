"""Render the two profile cards from public GitHub data. Python 3.10+, no packages."""

import json
import os
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET

LOGIN = "rudragoyal07"
ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(os.environ.get("PROFILE_OUTPUT", ROOT / "assets"))
QUERY = """
query ProfileStats($login: String!, $cursor: String, $prs: String!, $merged: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 50, after: $cursor, ownerAffiliations: [OWNER], privacy: PUBLIC) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name isFork
        languages(first: 100) {
          pageInfo { hasNextPage }
          edges { size node { name } }
        }
      }
    }
  }
  prs: search(type: ISSUE, query: $prs, first: 1) { issueCount }
  merged: search(type: ISSUE, query: $merged, first: 1) { issueCount }
}
"""


def fetch(cursor):
    search = f"author:{LOGIN} is:public is:pr"
    variables = dict(login=LOGIN, cursor=cursor, prs=search, merged=search + " is:merged")
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(dict(query=QUERY, variables=variables)).encode(),
        headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                 "Content-Type": "application/json", "User-Agent": "profile-statistics"},
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                result = json.load(response)
            if result.get("errors"):
                raise RuntimeError([e["message"] for e in result["errors"]])
            return result["data"]
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def calendar_stats(calendar):
    # Use the calendar total as returned by GitHub. Anonymized contributions
    # visible on the profile are already included and must not be added twice.
    days = set()
    for week in calendar["weeks"]:
        for day in week["contributionDays"]:
            count = day["contributionCount"]
            if type(count) is not int or count < 0:
                raise ValueError("Invalid daily contribution count")
            if count:
                days.add(date.fromisoformat(day["date"]).toordinal())
    longest = streak = 0
    previous = None
    for day in sorted(days):
        streak = streak + 1 if previous == day - 1 else 1
        longest = max(longest, streak)
        previous = day
    return calendar["totalContributions"], len(days), longest


def collect(get_page=fetch):
    cursor = None
    repos = {}
    while True:
        data = get_page(cursor)
        page = data["user"]["repositories"]
        for repo in page["nodes"]:
            repos[repo["name"]] = repo
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    if LOGIN not in repos:
        raise RuntimeError("Incomplete repository list. Keeping the previous cards.")
    forks = sum(repo["isFork"] for repo in repos.values())
    totals = Counter()
    sources = 0
    for name, repo in repos.items():
        if repo["isFork"] or name == LOGIN:
            continue
        languages = repo["languages"]
        if languages["pageInfo"]["hasNextPage"]:
            raise RuntimeError("Partial language data. Keeping the previous cards.")
        if languages["edges"]:
            sources += 1
        for edge in languages["edges"]:
            totals[edge["node"]["name"]] += edge["size"]
    calendar = data["user"]["contributionsCollection"]["contributionCalendar"]
    annual, active, longest = calendar_stats(calendar)
    counts = [annual, len(repos) - forks, forks, data["prs"]["issueCount"],
              data["merged"]["issueCount"], active, longest]
    if any(type(v) is not int or v < 0 for v in counts) or counts[4] > counts[3]:
        raise ValueError("Invalid GitHub statistics")
    return counts, sources, totals


def text(value, x, y, size, color="#f7f9ff", weight=500, align="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
            f'font-weight="{weight}" text-anchor="{align}">{escape(str(value))}</text>')


def card(title, subtitle, description, contents):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 404 204" width="404" height="204"
  role="img" aria-labelledby="title desc" font-family="Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Arial,sans-serif">
<title id="title">{escape(title)}</title>
<desc id="desc">{escape(description)}</desc>
<defs>
  <linearGradient id="panel" x2="1" y2="1">
    <stop stop-color="#111a34"/><stop offset="1" stop-color="#080c19"/>
  </linearGradient>
  <linearGradient id="ring" x2="1" y2=".9">
    <stop stop-color="#63efdb"/><stop offset=".55" stop-color="#738bff"/><stop offset="1" stop-color="#ba85ff"/>
  </linearGradient>
  <clipPath id="bar"><rect x="22" y="73" width="360" height="12" rx="6"/></clipPath>
</defs>
<rect x=".5" y=".5" width="403" height="203" rx="12" fill="url(#panel)" stroke="#313959"/>
{text(title, 22, 33, 19, "#bfabff", 700)}
{text(subtitle, 22, 54, 12.5, "#b5c4de", 400)}
{contents}
</svg>
"""


ICONS = [
    'M3 13V4a2 2 0 0 1 2-2h9v12H5a2 2 0 0 0 0 4h9v-4M3 13v3m4-11v5',
    'M5 5v2q0 3 5 3t5-3V5m-5 5v4 M3 3a2 2 0 1 1 4 0a2 2 0 1 1-4 0 M13 3a2 2 0 1 1 4 0a2 2 0 1 1-4 0 M8 16a2 2 0 1 1 4 0a2 2 0 1 1-4 0',
    'M4 6v8m-2-10a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M2 16a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M13 16a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M15 14V7a3 3 0 0 0-3-3H9m3-3L9 4l3 3',
    'M4 6v8m-2-10a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M2 16a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M13 12a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M4 6q2 6 9 6',
]


def activity(counts):
    annual, original, forks, prs, merged, active, longest = counts
    labels = ["Non-fork repos", "Forks", "Public PRs", "Merged PRs"]
    active_label = f"{active} active " + ("day" if active == 1 else "days")
    duration = f"{longest} " + ("day" if longest == 1 else "days")
    desc = (f"{annual} contributions across {active_label} in the past year. "
            f"The longest streak was {duration}. {original} public non-fork "
            f"repositories, {forks} forks and {prs} public pull requests, {merged} merged.")
    size = min(34, 129 / len(str(annual)))
    lines = [
        '<rect x="212" y="18" width="170" height="31" rx="9" fill="#132c3d" stroke="#285060"/>',
        '<path d="M234 25l-9 10h6l-2 7 9-11h-6z" fill="#65e7da"/>',
        text("Best streak", 244, 38, 12, "#c8d9e8"),
        text(duration, 372, 38, 12, "#75f0da", 700, "end"),
        '<circle cx="77" cy="128" r="53" fill="none" stroke="url(#ring)" stroke-width="4.5"/>',
        '<circle cx="77" cy="128" r="46.6" fill="none" stroke="#6277a8" stroke-dasharray="1.2 4.9"/>',
        text(annual, 77, 133, size, weight=700, align="middle"),
        text("contributions", 77, 150, 11.3, "#b5c4de", align="middle"),
    ]
    for i, (label, count, icon) in enumerate(zip(labels, counts[1:5], ICONS)):
        y = 86 + 30 * i
        lines.extend([
            f'<path transform="translate(159 {y-13}) scale(.86)" d="{icon}" fill="none" '
            'stroke="#65e7da" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
            text(label, 185, y, 14.2, "#e2e9f8"),
            text(count, 379, y, 16, weight=700, align="end"),
        ])
    return card("GitHub activity", f"Past year · {active_label}", desc, "\n".join(lines))


def languages(sources, totals):
    colors = ["#fbce5e", "#a88afa", "#60e4d6", "#80baff"]
    total = sum(totals.values())
    ordered = sorted(totals.items(), key=lambda pair: (-pair[1], pair[0]))
    if len(ordered) > 4:
        ordered = ordered[:3] + [("Other", sum(n for _, n in ordered[3:]))]
    subtitle = f"{sources} " + ("repository" if sources == 1 else "repositories") + " · by file size · forks excluded"
    if not total:
        return card("Languages", subtitle, "No language data", text("No language data yet", 22, 124, 15))
    # Distribute tenths of a percent so the displayed shares add up to exactly 100.
    tenths = [1000 * size // total for _, size in ordered]
    by_remainder = sorted(range(len(ordered)), key=lambda i: -(1000 * ordered[i][1] % total))
    for i in by_remainder[:1000 - sum(tenths)]:
        tenths[i] += 1
    bars, legend, labels = [], [], []
    x = 22.0
    for i, ((name, size), units) in enumerate(zip(ordered, tenths)):
        color = colors[i]
        value = f"{units / 10:.1f}%" if units else "<0.1%"
        width = 360 * size / total
        gap = min(2, width / 5) if i < len(ordered) - 1 else 0
        bars.append(f'<rect x="{x:.3f}" y="73" width="{width-gap:.3f}" height="12" fill="{color}"/>')
        x += width
        y = (108 + 25*i) if len(ordered) == 4 else (115 + 30*i)
        labels.append(f"{name} {value}")
        legend.extend([
            f'<circle cx="28" cy="{y-5}" r="5" fill="{color}"/>',
            text(name if len(name) <= 30 else name[:29] + "…", 45, y, 14.5),
            text(value, 381, y, 15, weight=650, align="end"),
        ])
    body = ["<g clip-path=\"url(#bar)\">", *bars, "</g>", *legend]
    desc = "Public source bytes excluding forks and the profile repository. " + ", ".join(labels)
    return card("Languages", subtitle, desc, "\n".join(body))


def render(counts, sources, totals):
    # Keep output deterministic. The stats branch only needs a commit when
    # GitHub returns different values, including a change of one contribution.
    cards = {"activity.svg": activity(counts), "languages.svg": languages(sources, totals)}
    for svg in cards.values():
        ET.fromstring(svg)
    ASSETS.mkdir(parents=True, exist_ok=True)
    for name, svg in cards.items():
        (ASSETS / name).write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    counts, sources, totals = collect()
    render(counts, sources, totals)
    print(f"Public calendar total: {counts[0]} contributions.")
