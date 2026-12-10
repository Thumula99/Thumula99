"""Generate self-hosted GitHub stats cards (SVG) for a profile README.

Uses only the Python standard library. Reads GITHUB_TOKEN if present
(higher API rate limit), otherwise falls back to unauthenticated calls.
"""
import json
import os
import urllib.request
from html import escape

USER = os.environ.get("USERNAME", "Thumula99")
TOKEN = os.environ.get("GITHUB_TOKEN")
OUT = os.environ.get("OUT_DIR", "assets")

BG, BORDER = "#1a1b27", "#2a2b3d"
TITLE, TEXT, ACCENT = "#70a5fd", "#a9b1d6", "#38bdae"
LANG_COLORS = {
    "Python": "#3572A5", "TypeScript": "#3178C6", "JavaScript": "#F1E05A",
    "Jupyter Notebook": "#DA5B0B", "HTML": "#E34C26", "CSS": "#563D7C",
    "Java": "#B07219", "C++": "#F34B7D", "C": "#555555", "Shell": "#89E051",
}
FALLBACK = ["#70a5fd", "#bb9af7", "#38bdae", "#ff9e64", "#f7768e", "#9ece6a"]


def api(path):
    req = urllib.request.Request(
        f"https://api.github.com{path}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-stats"},
    )
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def collect():
    user = api(f"/users/{USER}")
    repos, page = [], 1
    while True:
        batch = api(f"/users/{USER}/repos?per_page=100&type=owner&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"]]
    stars = sum(r["stargazers_count"] for r in own)

    langs = {}
    for r in own:
        try:
            for lang, size in api(f"/repos/{USER}/{r['name']}/languages").items():
                langs[lang] = langs.get(lang, 0) + size
        except Exception as e:  # keep going if one repo fails
            print("language fetch failed for", r["name"], e)

    def search_count(q):
        try:
            return api(f"/search/issues?q={q}&per_page=1")["total_count"]
        except Exception as e:
            print("search failed", q, e)
            return 0

    prs = search_count(f"author:{USER}+type:pr")
    return {
        "name": (user.get("name") or USER).strip(),
        "repos": user["public_repos"],
        "followers": user["followers"],
        "stars": stars,
        "prs": prs,
        "langs": sorted(langs.items(), key=lambda kv: kv[1], reverse=True),
    }


def card(width, height, title, body):
    return f"""<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(title)}">
  <style>
    .t {{ font: 600 18px 'Segoe UI', Helvetica, Arial, sans-serif; fill: {TITLE}; }}
    .l {{ font: 400 14px 'Segoe UI', Helvetica, Arial, sans-serif; fill: {TEXT}; }}
    .v {{ font: 700 15px 'Segoe UI', Helvetica, Arial, sans-serif; fill: {ACCENT}; }}
    .fade {{ animation: in .6s ease-out both; }}
    @keyframes in {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
  </style>
  <rect x="0.5" y="0.5" width="{width-1}" height="{height-1}" rx="8" fill="{BG}" stroke="{BORDER}"/>
  <text x="25" y="35" class="t">{escape(title)}</text>
{body}
</svg>
"""


def stats_card(d):
    rows = [
        ("Public Repositories", d["repos"]),
        ("Total Stars Earned", d["stars"]),
        ("Pull Requests", d["prs"]),
        ("Followers", d["followers"]),
    ]
    body = ""
    for i, (label, value) in enumerate(rows):
        y = 70 + i * 28
        body += (
            f'  <g class="fade" style="animation-delay:{i*0.15}s">'
            f'<text x="25" y="{y}" class="l">{escape(label)}</text>'
            f'<text x="300" y="{y}" class="v" text-anchor="end">{value}</text></g>\n'
        )
    return card(325, 185, "GitHub Stats", body)


def langs_card(d):
    langs = d["langs"][:6]
    total = sum(s for _, s in d["langs"]) or 1
    body = ""
    bar_w = 275
    for i, (lang, size) in enumerate(langs):
        pct = size / total * 100
        color = LANG_COLORS.get(lang, FALLBACK[i % len(FALLBACK)])
        y = 62 + i * 30
        w = max(4, bar_w * pct / 100)
        body += (
            f'  <g class="fade" style="animation-delay:{i*0.15}s">'
            f'<text x="25" y="{y}" class="l">{escape(lang)}</text>'
            f'<text x="300" y="{y}" class="v" text-anchor="end">{pct:.1f}%</text>'
            f'<rect x="25" y="{y+6}" width="{bar_w}" height="8" rx="4" fill="{BORDER}"/>'
            f'<rect x="25" y="{y+6}" width="{w:.1f}" height="8" rx="4" fill="{color}"/></g>\n'
        )
    return card(325, 62 + len(langs) * 30 + 15, "Most Used Languages", body)


if __name__ == "__main__":
    data = collect()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "stats-card.svg"), "w") as f:
        f.write(stats_card(data))
    with open(os.path.join(OUT, "top-langs.svg"), "w") as f:
        f.write(langs_card(data))
    print("OK", {k: v for k, v in data.items() if k != "langs"}, data["langs"][:6])
