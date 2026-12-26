"""Build the profile's self-contained activity card using authenticated gh."""
import json
import os
import subprocess
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

QUERY = """
query($login:String!, $start:DateTime!, $end:DateTime!, $after:String) {
  user(login:$login) {
    contributionsCollection(from:$start,to:$end) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
    repositories(first:50,after:$after,privacy:PUBLIC,ownerAffiliations:[OWNER],isFork:false) {
      pageInfo { hasNextPage endCursor }
      nodes { languages(first:100) { edges { size node { name } } } }
    }
  }
}
"""


def collect(months, now):
    args = ["gh", "api", "graphql", "-f", "query=" + QUERY, "-f",
            "login=" + os.getenv("GH_USERNAME", "Arbaz-hai"),
            "-f", "start=" + months[0].isoformat() + "T00:00:00Z",
            "-f", "end=" + now.strftime("%Y-%m-%dT%H:%M:%SZ")]
    totals, languages = Counter(), Counter()
    cursor = None
    while True:
        page = args + (["-f", "after=" + cursor] if cursor else [])
        result = json.loads(subprocess.check_output(page))
        if result.get("errors"):
            raise RuntimeError(result["errors"])
        user = result["data"]["user"]
        if not cursor:
            calendar = user["contributionsCollection"]["contributionCalendar"]
            for week in calendar["weeks"]:
                for day in week["contributionDays"]:
                    d = date.fromisoformat(day["date"])
                    if months[0] <= d <= now.date():
                        totals[d.replace(day=1)] += day["contributionCount"]
        repos = user["repositories"]
        for repo in repos["nodes"]:
            for edge in repo["languages"]["edges"]:
                languages[edge["node"]["name"]] += edge["size"]
        if not repos["pageInfo"]["hasNextPage"]:
            return totals, languages
        cursor = repos["pageInfo"]["endCursor"]


def render(months, now, counts, languages):
    if not languages:
        raise ValueError("No language data returned")
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="392" viewBox="0 0 1200 392" role="img">',
           '<title>Monthly GitHub contributions and language usage</title>',
           '<rect width="1200" height="392" rx="20" fill="#101c2c"/>',
           '<path d="M736 32V360" stroke="#334b61"/>',
           '<g font-family="Arial, sans-serif">']

    def label(x, y, value, size=16, color="#b9cfdf", weight=400, anchor="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')

    label(36, 50, "Monthly contributions", 25, "#eef7ff", 700)
    label(36, 99, f"{sum(counts.values()):,}", 41, "#7ee5ed", 700)
    label(694, 94, f"{months[0]:%b %Y} - {now:%d %b %Y}", 17, anchor="end")
    peak = max(1, max(counts.values(), default=0))
    for i, month in enumerate(months):
        x = 60 + 55 * i
        value = counts[month]
        height = round(143 * value / peak)
        color = "#82ecc2" if i == 11 else "#64c6de"
        out.append(f'<rect x="{x-16}" y="{293-height}" width="32" height="{height}" rx="5" fill="{color}"/>')
        label(x, 281-height, value, 16, "#e3f2fa", 600, "middle")
        label(x, 320, month.strftime("%b"), 16, anchor="middle")
    label(36, 363, "The last bar shows the current month to date.", 16)
    label(769, 50, "Languages by file size", 25, "#eef7ff", 700)
    label(769, 81, "Public repositories, excluding forks", 16)
    palette = ["#7ee5ed", "#b79cff", "#82ecc2", "#ffc987", "#ff94a2", "#83afff"]
    total = sum(languages.values())
    for i, (name, size) in enumerate(languages.most_common(6)):
        y = 125 + i * 44
        ratio = size / total
        label(769, y, name, 17, "#eff6ff", 600)
        label(1162, y, f"{ratio:.1%}", 17, anchor="end")
        for width, color in [(393, "#283c51"), (round(393 * ratio, 2), palette[i])]:
            out.append(f'<rect x="769" y="{y+9}" width="{width}" height="6" rx="3" fill="{color}"/>')
    return "\n".join(out + ["</g></svg>"])


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    index = now.year * 12 + now.month - 1
    months = [date(n // 12, n % 12 + 1, 1) for n in range(index - 11, index + 1)]
    chart = render(months, now, *collect(months, now))
    Path("assets/github-activity.svg").write_text(chart + "\n", encoding="utf-8")
