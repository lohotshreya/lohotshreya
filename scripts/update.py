#!/usr/bin/env python3
"""Rebuilds assets/*.svg and the auto-generated sections of README.md.
Pure standard library. Uses GITHUB_TOKEN if present (higher rate limit)."""
import hashlib, html, json, math, os, re, urllib.request
from datetime import datetime, timezone
from pathlib import Path

USER = os.environ.get("GH_USER", "lohotshreya")
TOKEN = os.environ.get("GITHUB_TOKEN")
ROOT = Path(__file__).resolve().parent.parent

BG, TEAL, TEXT, MUTED = "#0a192f", "#64ffda", "#ccd6f6", "#8892b0"
PALETTE = ["#64ffda", "#57cbff", "#c792ea", "#ffcb6b", "#f78c6c", "#89ddff", "#addb67"]
esc = html.escape


def api(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-bot"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(f"https://api.github.com{path}", headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def color_for(key):
    return PALETTE[int(hashlib.md5(key.encode()).hexdigest(), 16) % len(PALETTE)]


# ---------- data ----------
def collect():
    user = api(f"/users/{USER}")
    repos = [r for r in api(f"/users/{USER}/repos?per_page=100&sort=pushed")
             if not r["fork"] and not r["archived"] and r["name"].lower() != USER.lower()]
    langs = {}
    for r in repos[:25]:
        try:
            for k, v in api(f"/repos/{USER}/{r['name']}/languages").items():
                langs[k] = langs.get(k, 0) + v
        except Exception:
            if r.get("language"):
                langs[r["language"]] = langs.get(r["language"], 0) + 1
    try:
        events = api(f"/users/{USER}/events/public?per_page=50")
    except Exception:
        events = []
    return user, repos, langs, events


# ---------- SVGs ----------
def network_svg(repos):
    W, H = 900, 280
    cx, cy = W / 2, H / 2
    shown = repos[:12]
    n = len(shown)
    pts = []
    for i, r in enumerate(shown):
        a = 2 * math.pi * i / max(n, 1) - math.pi / 2
        h = int(hashlib.md5(r["name"].encode()).hexdigest()[:6], 16)
        x = cx + 330 * math.cos(a) + (h % 40) - 20
        y = cy + 95 * math.sin(a) + ((h >> 6) % 30) - 15
        pts.append((x, y, r))
    edges = []
    for x, y, _ in pts:
        edges.append((cx, cy, x, y))
    for i in range(n):
        for j in range(i + 1, n):
            li, lj = pts[i][2].get("language"), pts[j][2].get("language")
            if li and li == lj:
                edges.append((pts[i][0], pts[i][1], pts[j][0], pts[j][1]))
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
         "<style>"
         ".e{stroke:#64ffda;stroke-opacity:.28;stroke-width:1;stroke-dasharray:4 6;animation:flow 6s linear infinite}"
         "@keyframes flow{to{stroke-dashoffset:-100}}"
         ".n{transform-box:fill-box;transform-origin:center;animation:pulse 3s ease-in-out infinite}"
         "@keyframes pulse{50%{transform:scale(1.4)}}"
         ".c{transform-box:fill-box;transform-origin:center;animation:pulse 2s ease-in-out infinite}"
         "text{font-family:'Fira Code',Consolas,monospace}"
         "</style>",
         f'<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>']
    for x1, y1, x2, y2 in edges:
        o.append(f'<line class="e" x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}"/>')
    for i, (x, y, r) in enumerate(pts):
        col = color_for(r.get("language") or "none")
        rad = 5 + min(r["stargazers_count"], 10)
        o.append(f'<circle class="n" style="animation-delay:{i*0.25:.2f}s" cx="{x:.0f}" cy="{y:.0f}" r="{rad}" fill="{col}"/>')
        o.append(f'<text x="{x:.0f}" y="{y + rad + 14:.0f}" text-anchor="middle" font-size="11" fill="{MUTED}">{esc(r["name"][:18])}</text>')
    o.append(f'<circle class="c" cx="{cx}" cy="{cy}" r="26" fill="none" stroke="{TEAL}" stroke-width="2"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="18" fill="{TEAL}"/>')
    o.append(f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" font-size="10" font-weight="700" fill="{BG}">shreya</text>')
    o.append(f'<text x="20" y="{H - 14}" font-size="11" fill="{MUTED}">my repos as a graph · linked by shared language · size = stars</text>')
    o.append("</svg>")
    return "\n".join(o)


def stats_svg(user, repos):
    stars = sum(r["stargazers_count"] for r in repos)
    forks = sum(r["forks_count"] for r in repos)
    tiles = [("repos", user["public_repos"]), ("stars", stars),
             ("followers", user["followers"]), ("forks", forks)]
    W, H = 900, 110
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
         "<style>text{font-family:'Fira Code',Consolas,monospace}"
         ".t{animation:in .8s ease-out both}@keyframes in{from{opacity:0;transform:translateY(8px)}}</style>",
         f'<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>']
    w = W / len(tiles)
    for i, (label, val) in enumerate(tiles):
        x = w * i + w / 2
        o.append(f'<g class="t" style="animation-delay:{i*0.15}s">'
                 f'<text x="{x}" y="58" text-anchor="middle" font-size="34" font-weight="700" fill="{TEAL}">{val}</text>'
                 f'<text x="{x}" y="84" text-anchor="middle" font-size="13" fill="{MUTED}">{label}</text></g>')
    o.append("</svg>")
    return "\n".join(o)


def langs_svg(langs):
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:6]
    total = sum(v for _, v in top) or 1
    W, row = 900, 34
    H = 30 + row * max(len(top), 1)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
         "<style>text{font-family:'Fira Code',Consolas,monospace}</style>",
         f'<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>']
    for i, (name, val) in enumerate(top):
        y = 24 + i * row
        pct = val / total
        bw = 560 * pct
        col = color_for(name)
        o.append(f'<text x="24" y="{y + 12}" font-size="13" fill="{TEXT}">{esc(name)}</text>')
        o.append(f'<rect x="180" y="{y}" width="560" height="14" rx="7" fill="#112240"/>')
        o.append(f'<rect x="180" y="{y}" width="0" height="14" rx="7" fill="{col}">'
                 f'<animate attributeName="width" from="0" to="{bw:.1f}" dur="1.2s" begin="{i*0.12:.2f}s" fill="freeze"/></rect>')
        o.append(f'<text x="760" y="{y + 12}" font-size="13" fill="{MUTED}">{pct*100:.1f}%</text>')
    o.append("</svg>")
    return "\n".join(o)


# ---------- README sections ----------
ICON = {"PushEvent": "🔨", "PullRequestEvent": "🔀", "CreateEvent": "🌱",
        "IssuesEvent": "🐞", "WatchEvent": "⭐", "ForkEvent": "🍴", "ReleaseEvent": "🚀"}


def recent_md(events):
    out = []
    for e in events:
        t, repo = e["type"], e["repo"]["name"]
        url = f"https://github.com/{repo}"
        p = e.get("payload", {})
        if t == "PushEvent" and p.get("commits"):
            msg = p["commits"][-1]["message"].splitlines()[0][:70]
            out.append(f"- {ICON[t]} Pushed to [{repo}]({url}) — `{msg}`")
        elif t == "PullRequestEvent":
            out.append(f"- {ICON[t]} {p.get('action','updated').capitalize()} a PR in [{repo}]({url})")
        elif t == "CreateEvent" and p.get("ref_type") == "repository":
            out.append(f"- {ICON[t]} Created [{repo}]({url})")
        elif t in ("WatchEvent", "ForkEvent", "ReleaseEvent", "IssuesEvent"):
            out.append(f"- {ICON[t]} {t.replace('Event','')} · [{repo}]({url})")
        if len(out) >= 6:
            break
    return "\n".join(out) or "_Quiet lately — building something new._"


def repos_md(repos):
    ranked = sorted(repos, key=lambda r: (-r["stargazers_count"], r["pushed_at"]), reverse=False)
    ranked = sorted(repos, key=lambda r: (r["stargazers_count"], r["pushed_at"]), reverse=True)[:6]
    rows = ["| Project | What it is | Stack | ⭐ |", "|---|---|---|---|"]
    for r in ranked:
        desc = (r["description"] or "—").replace("|", "/")[:80]
        rows.append(f"| [{r['name']}]({r['html_url']}) | {desc} | {r.get('language') or '—'} | {r['stargazers_count']} |")
    return "\n".join(rows)


def swap(text, tag, body):
    pat = re.compile(rf"(<!--START_{tag}-->).*?(<!--END_{tag}-->)", re.S)
    return pat.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(2)}", text)


def main():
    user, repos, langs, events = collect()
    (ROOT / "assets").mkdir(exist_ok=True)
    (ROOT / "assets/network.svg").write_text(network_svg(repos))
    (ROOT / "assets/stats.svg").write_text(stats_svg(user, repos))
    (ROOT / "assets/languages.svg").write_text(langs_svg(langs))
    readme = (ROOT / "README.md").read_text()
    readme = swap(readme, "REPOS", repos_md(repos))
    readme = swap(readme, "ACTIVITY", recent_md(events))
    stamp = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    readme = swap(readme, "UPDATED", f"<sub>🤖 auto-refreshed {stamp} by GitHub Actions</sub>")
    (ROOT / "README.md").write_text(readme)
    print(f"ok: {len(repos)} repos, {len(langs)} languages, {len(events)} events")


if __name__ == "__main__":
    main()
