#!/usr/bin/env python3
"""
Zero-dependency GitHub profile generator for Sagar-aryal.
Uses only Python 3.12 standard library: urllib.request, json, os, datetime, hashlib, html.
"""
import os
import json
import hashlib
import html
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone

# ============ CONFIG ============
OWNER = os.environ.get("GITHUB_REPOSITORY_OWNER", "Sagar-aryal")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "profile-generator"}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"
API_BASE = "https://api.github.com"
GRAPHQL_URL = "https://api.github.com/graphql"

FEATURED_REPOS = [
    "kathmandu-road-resilience",
    "lunar-lander-ppo",
    "neetcode-submissions",
    "signaldesk-india",
]

# Color palette (GitHub Dark)
BG_DARK = "#0d1117"
BG_CARD = "#161b22"
BG_TERMINAL = "#0d1117"
BORDER = "#30363d"
FG_PRIMARY = "#e6edf3"
FG_MUTED = "#8b949e"
FG_DIM = "#6e7681"
ACCENT_GREEN = "#3fb950"
ACCENT_BLUE = "#58a6ff"
ACCENT_ORANGE = "#d29922"
ACCENT_RED = "#f85149"
ACCENT_PURPLE = "#a371f7"

LANG_COLORS = {
    "Python": "#3776ab", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "Rust": "#dea584", "Go": "#00add8", "C++": "#f34b7d", "C": "#555555",
    "Java": "#b07219", "HTML": "#e34c26", "CSS": "#1572b6", "Shell": "#89e051",
    "Dockerfile": "#384d54", "Jupyter Notebook": "#da5b0b", "Vue": "#42b883",
    "Svelte": "#ff3e00",
}

CARD_W = 840
CARD_H_ROOM = 420
CARD_H_ABOUT = 220
CARD_H_PROJECTS = 340
CARD_H_ACTIVITY = 260

# ============ NULL-SAFE XML-ESCAPED DATA LAYER ============
def trunc_esc(val, max_len=80, fallback=""):
    """Normalize None/whitespace to fallback, truncate with …, then HTML-escape."""
    if val is None:
        return fallback
    s = str(val).strip()
    if not s:
        return fallback
    if len(s) > max_len:
        s = s[:max_len-1] + "…"
    return html.escape(s, quote=True)

def trunc_esc_desc(val, max_len=100, fallback=""):
    """For descriptions - slightly longer, no fallback by default."""
    if val is None:
        return fallback
    s = str(val).strip()
    if not s:
        return fallback
    if len(s) > max_len:
        s = s[:max_len-1] + "…"
    return html.escape(s, quote=True)

# ============ HTTP HELPERS ============
def http_get(url, headers=None):
    req = urllib.request.Request(url, headers={**HEADERS, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        if e.code == 403 and not TOKEN:
            return None
        raise

def http_post(url, data, headers=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode(),
        headers={**HEADERS, "Content-Type": "application/json", **(headers or {})},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        if e.code == 403 and not TOKEN:
            return None
        raise

# ============ DATA FETCHING ============
def fetch_user():
    user = http_get(f"{API_BASE}/users/{OWNER}")
    if user:
        user["name"] = trunc_esc(user.get("name"))
        user["location"] = trunc_esc(user.get("location"))
        user["company"] = trunc_esc(user.get("company"))
        user["bio"] = trunc_esc(user.get("bio"), max_len=160, fallback="Full-stack developer • ML enthusiast • Open source contributor")
    return user

def fetch_repos():
    repos = []
    page = 1
    while True:
        data = http_get(f"{API_BASE}/users/{OWNER}/repos?per_page=100&page={page}&sort=updated")
        if not data:
            break
        for r in data:
            r["description"] = trunc_esc_desc(r.get("description"))
            r["language"] = trunc_esc(r.get("language"))
        repos.extend(data)
        if len(data) < 100:
            break
        page += 1
    return repos

def fetch_repo_langs(repo_name):
    return http_get(f"{API_BASE}/repos/{OWNER}/{repo_name}/languages") or {}

def fetch_recent_commits():
    events = http_get(f"{API_BASE}/users/{OWNER}/events/public?per_page=50") or []
    commits = []
    for ev in events:
        if ev.get("type") == "PushEvent":
            for commit in ev.get("payload", {}).get("commits", [])[:3]:
                msg = commit.get("message", "").split("\n")[0].strip()
                if msg:
                    commits.append(f"{ev['repo']['name']}: {msg}")
        if len(commits) >= 10:
            break
    return commits[:10]

def fetch_contributions():
    query = """
    query($login: String!) {
        user(login: $login) {
            contributionsCollection {
                contributionCalendar {
                    totalContributions
                    weeks {
                        contributionDays {
                            date
                            contributionCount
                            color
                        }
                    }
                }
            }
        }
    }
    """
    data = http_post(GRAPHQL_URL, {"query": query, "variables": {"login": OWNER}})
    if not data or "errors" in data:
        return None
    cal = data.get("data", {}).get("user", {}).get("contributionsCollection", {}).get("contributionCalendar", {})
    return cal

def compute_streaks(contrib_data):
    if not contrib_data:
        return 0, 0, 0
    weeks = contrib_data.get("weeks", [])
    days = []
    for w in weeks:
        for d in w.get("contributionDays", []):
            days.append((d["date"], d["contributionCount"]))
    days.sort(key=lambda x: x[0])
    
    today = datetime.now(timezone.utc).date()
    current_streak = 0
    best_streak = 0
    this_year = 0
    streak = 0
    
    for date_str, count in days:
        d = datetime.fromisoformat(date_str).date()
        if d.year == today.year:
            this_year += count
        if count > 0:
            streak += 1
            best_streak = max(best_streak, streak)
        else:
            streak = 0
        if d == today or (d == today - timedelta(days=1) and current_streak == 0):
            current_streak = streak
    return current_streak, best_streak, this_year

def identicon_svg(seed, size=64):
    h = hashlib.md5(seed.encode()).hexdigest()
    grid = [[0]*5 for _ in range(5)]
    for i in range(15):
        bit = int(h[i], 16) & 1
        r, c = divmod(i, 3)
        if c < 3:
            grid[r][c] = bit
            grid[r][4-c] = bit
    hue = int(h[:6], 16) % 360
    color = f"hsl({hue}, 70%, 45%)"
    cell = size // 5
    rects = []
    for r in range(5):
        for c in range(5):
            if grid[r][c]:
                rects.append(f'<rect x="{c*cell}" y="{r*cell}" width="{cell}" height="{cell}" fill="{color}"/>')
    return f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">{"".join(rects)}</svg>'

# ============ FALLBACK DATA ============
def get_fallback_data():
    return {
        "user": {
            "login": OWNER,
            "name": "Sagar Aryal",
            "bio": "Full-stack developer • ML enthusiast • Open source contributor",
            "location": "Kathmandu, Nepal",
            "company": "",
            "public_repos": 12,
            "followers": 0,
            "following": 0,
        },
        "repos": [
            {"name": "kathmandu-road-resilience", "description": "Spectral graph analysis of central Kathmandu's road network. Models targeted bottleneck collapse and uses Fiedler optimization.", "stargazers_count": 5, "forks_count": 1, "fork": False, "language": "Jupyter Notebook"},
            {"name": "lunar-lander-ppo", "description": "Autonomous rocket-landing RL agent trained with Proximal Policy Optimization (PPO) and custom 60 FPS telemetry rendering.", "stargazers_count": 8, "forks_count": 2, "fork": False, "language": "Jupyter Notebook"},
            {"name": "neetcode-submissions", "description": "My NeetCode.io problem submissions in Python.", "stargazers_count": 3, "forks_count": 0, "fork": False, "language": "Python"},
            {"name": "signaldesk-india", "description": "India signal desk dashboard with real-time data.", "stargazers_count": 2, "forks_count": 0, "fork": False, "language": "TypeScript"},
            {"name": "other-repo-1", "description": "Utility scripts.", "stargazers_count": 1, "forks_count": 0, "fork": False, "language": "Python"},
        ],
        "commits": [
            "kathmandu-road-resilience: feat: add road resilience model",
            "lunar-lander-ppo: fix: ppo training stability",
            "neetcode-submissions: refactor: neetcode solutions",
            "signaldesk-india: chore: update signal desk",
            "kathmandu-road-resilience: docs: add architecture diagram",
            "lunar-lander-ppo: test: add integration tests",
            "neetcode-submissions: perf: optimize inference",
            "signaldesk-india: ci: add workflow",
        ],
        "contrib_data": {"weeks": []},
        "streaks": (3, 14, 42),
        "langs": {"Python": 45000, "TypeScript": 12000, "JavaScript": 8000, "HTML": 3000, "CSS": 2000},
    }

# ============ SVG GENERATORS ============
def generate_room_svg(user, repos, commits, langs):
    top_langs = sorted(langs.items(), key=lambda x: -x[1])[:6]
    lang_colors = [LANG_COLORS.get(n, ACCENT_BLUE) for n, _ in top_langs]
    
    log_lines = commits[:8] if commits else [
        "feat: add road resilience model",
        "fix: ppo training stability",
        "refactor: neetcode solutions",
        "chore: update signal desk",
        "docs: add architecture diagram",
        "test: add integration tests",
        "perf: optimize inference",
        "ci: add workflow",
    ]
    log_lines = [trunc_esc(line, max_len=55) for line in log_lines]
    
    name = trunc_esc(user.get("name") if user else "", max_len=30, fallback="SAGAR ARYAL")
    total_lang_bytes = sum(x[1] for x in top_langs) if top_langs else 1
    
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H_ROOM}" viewBox="0 0 {CARD_W} {CARD_H_ROOM}" style="background:{BG_DARK}">
  <defs>
    <style><![CDATA[
      @keyframes blink {{ 0%,50% {{ opacity: 1; }} 51%,100% {{ opacity: 0; }} }}
      @keyframes drift {{ 0% {{ transform: translateX(0); }} 100% {{ transform: translateX(30px); }} }}
      @keyframes steam {{ 0% {{ transform: translateY(0) scale(1); opacity: 0.8; }} 100% {{ transform: translateY(-35px) scale(0.5); opacity: 0; }} }}
      @keyframes floatZ {{ 0% {{ transform: translateY(0); opacity: 1; }} 100% {{ transform: translateY(-25px); opacity: 0; }} }}
      .cursor {{ animation: blink 1s step-end infinite; }}
      .cloud {{ animation: drift 25s ease-in-out infinite alternate; }}
      .steam {{ animation: steam 2.5s ease-out infinite; }}
      .z-bubble {{ animation: floatZ 2s ease-out infinite; }}
    ]]></style>
    <clipPath id="screen-clip">
      <rect x="267" y="94" width="346" height="140"/>
    </clipPath>
    <clipPath id="window-clip">
      <rect x="675" y="36" width="130" height="130"/>
    </clipPath>
  </defs>
  <rect x="0" y="0" width="{CARD_W}" height="{CARD_H_ROOM}" fill="{BG_DARK}"/>
  
  <!-- LEFT ZONE: Nameplate + Bookshelf + Legend -->
  <rect x="36" y="28" width="190" height="42" rx="6" fill="{BG_CARD}" stroke="{BORDER}" stroke-width="1.5"/>
  <text x="131" y="55" text-anchor="middle" font-family="monospace" font-size="14" font-weight="600" fill="{FG_PRIMARY}">{name}</text>
  
  <rect x="32" y="232" width="196" height="8" rx="2" fill="{BORDER}"/>
  {''.join(
    f'<rect x="{40 + i*28}" y="{232 - min(125, 40 + (hash(n) % 85))}" width="22" height="{min(125, 40 + (hash(n) % 85))}" rx="2" fill="{c}"/>'
    for i, (n, c) in enumerate(zip([n for n,_ in top_langs], lang_colors))
  )}
  <g font-family="monospace" font-size="10" fill="{FG_DIM}">
    {''.join(
      f'<text x="32" y="{254 + row*18}" font-weight="600" fill="{FG_MUTED}">{left_n[:8]}</text>'
      f'<text x="120" y="{254 + row*18}" text-anchor="end" fill="{left_c}">{(left_v/total_lang_bytes*100):.0f}%</text>'
      + (f'<text x="220" y="{254 + row*18}" font-weight="600" fill="{FG_MUTED}">{right_n[:8]}</text>'
         f'<text x="300" y="{254 + row*18}" text-anchor="end" fill="{right_c}">{(right_v/total_lang_bytes*100):.0f}%</text>' if right_n else '')
      for row, (left_n, left_c, left_v, right_n, right_c, right_v) in enumerate([
        (top_langs[0][0], lang_colors[0], top_langs[0][1],
         top_langs[1][0] if len(top_langs) > 1 else None, lang_colors[1] if len(top_langs) > 1 else None, top_langs[1][1] if len(top_langs) > 1 else None),
        (top_langs[2][0], lang_colors[2], top_langs[2][1],
         top_langs[3][0] if len(top_langs) > 3 else None, lang_colors[3] if len(top_langs) > 3 else None, top_langs[3][1] if len(top_langs) > 3 else None),
        (top_langs[4][0], lang_colors[4], top_langs[4][1],
         top_langs[5][0] if len(top_langs) > 5 else None, lang_colors[5] if len(top_langs) > 5 else None, top_langs[5][1] if len(top_langs) > 5 else None),
      ])
    )}
  </g>
  
  <!-- CENTER MONITOR -->
  <rect x="255" y="82" width="370" height="168" rx="8" fill="#1c2128" stroke="{BORDER}" stroke-width="2"/>
  <rect x="267" y="94" width="346" height="140" rx="4" fill="{BG_TERMINAL}"/>
  <g clip-path="url(#screen-clip)">
    <circle cx="277" cy="104" r="6" fill="#ff5f56"/>
    <circle cx="293" cy="104" r="6" fill="#ffbd2e"/>
    <circle cx="309" cy="104" r="6" fill="#27c93f"/>
    <text x="280" y="122" font-family="monospace" font-size="11" fill="{FG_MUTED}">▶ git log --oneline -8</text>
    {''.join(
      f'<text x="280" y="{140 + i*16}" font-family="monospace" font-size="11" fill="{FG_MUTED}">{line}</text>'
      for i, line in enumerate(log_lines)
    )}
    <text x="420" y="140" font-family="monospace" font-size="11" fill="{ACCENT_GREEN}" class="cursor">_</text>
  </g>
  <rect x="420" y="250" width="50" height="10" rx="2" fill="{BORDER}"/>
  <rect x="435" y="260" width="20" height="26" rx="2" fill="{BORDER}"/>
  
  <!-- RIGHT DESK ACCESSORIES -->
  <rect x="235" y="286" width="445" height="34" rx="4" fill="#1c2128" stroke="{BORDER}" stroke-width="1"/>
  <rect x="235" y="320" width="445" height="30" fill="#1c2128"/>
  <g transform="translate(576, 263)">
    <path d="M0,0 h60 v40 h-60 z" fill="none" stroke="{BORDER}" stroke-width="2" stroke-linejoin="round"/>
    <path d="M60,5 q15,0 15,15 q0,15 -15,15" fill="none" stroke="{BORDER}" stroke-width="2" stroke-linecap="round"/>
    <g class="steam">
      <path d="M20,-5 q-5,-10 0,-15 q5,-5 10,0" fill="none" stroke="{FG_MUTED}" stroke-width="1.5" stroke-linecap="round" opacity="0.7"/>
    </g>
    <g class="steam" style="animation-delay: -0.8s;">
      <path d="M30,-5 q-5,-10 0,-15 q5,-5 10,0" fill="none" stroke="{FG_MUTED}" stroke-width="1.5" stroke-linecap="round" opacity="0.7"/>
    </g>
    <g class="steam" style="animation-delay: -1.6s;">
      <path d="M40,-5 q-5,-10 0,-15 q5,-5 10,0" fill="none" stroke="{FG_MUTED}" stroke-width="1.5" stroke-linecap="round" opacity="0.7"/>
    </g>
  </g>
  <g transform="translate(634, 276)">
    <ellipse cx="25" cy="15" rx="30" ry="16" fill="#ff8800"/>
    <ellipse cx="55" cy="0" rx="15" ry="13" fill="#ff8800"/>
    <polygon points="45,-10 50,-30 55,-10" fill="#ff8800"/>
    <polygon points="60,-10 65,-30 70,-10" fill="#ff8800"/>
    <line x1="48" y1="0" x2="54" y2="0" stroke="#0d1117" stroke-width="2" stroke-linecap="round"/>
    <line x1="60" y1="0" x2="66" y2="0" stroke="#0d1117" stroke-width="2" stroke-linecap="round"/>
    <g class="z-bubble" transform="translate(72, -8)">
      <text x="0" y="0" font-family="monospace" font-size="12" fill="{FG_MUTED}" font-weight="bold">z</text>
    </g>
    <g class="z-bubble" style="animation-delay: -0.7s;" transform="translate(80, -20)">
      <text x="0" y="0" font-family="monospace" font-size="10" fill="{FG_MUTED}" font-weight="bold">z</text>
    </g>
    <g class="z-bubble" style="animation-delay: -1.4s;" transform="translate(88, -32)">
      <text x="0" y="0" font-family="monospace" font-size="9" fill="{FG_MUTED}" font-weight="bold">Z</text>
    </g>
    <path d="M-5,15 q-12,0 -12,-12 q0,-12 12,-12" fill="none" stroke="#ff8800" stroke-width="5" stroke-linecap="round"/>
  </g>
  
  <!-- TOP-RIGHT WINDOW -->
  <rect x="675" y="36" width="130" height="130" rx="4" fill="#0d1117" stroke="{BORDER}" stroke-width="1.5"/>
  <line x1="740" y1="36" x2="740" y2="166" stroke="{BORDER}" stroke-width="1"/>
  <line x1="675" y1="101" x2="805" y2="101" stroke="{BORDER}" stroke-width="1"/>
  <g clip-path="url(#window-clip)">
    {''.join(
      f'<circle cx="{675 + (hash(f"star{i}") % 110) + 10}" cy="{36 + (hash(f"star{i}2") % 110) + 10}" r="1.5" fill="{FG_MUTED}" opacity="0.4"/>'
      for i in range(25)
    )}
    <g class="cloud" style="transform-origin: 0 0;">
      <circle cx="695" cy="60" r="14" fill="#2d333b"/>
      <circle cx="715" cy="55" r="17" fill="#2d333b"/>
      <circle cx="735" cy="60" r="14" fill="#2d333b"/>
    </g>
    <g class="cloud" style="transform-origin: 0 0; animation-delay: -8s;">
      <circle cx="710" cy="115" r="12" fill="#2d333b"/>
      <circle cx="730" cy="110" r="15" fill="#2d333b"/>
      <circle cx="750" cy="115" r="12" fill="#2d333b"/>
    </g>
  </g>
  
  <rect x="270" y="360" width="300" height="14" rx="2" fill="#1c2128" stroke="{BORDER}" stroke-width="0.5"/>
  <rect x="380" y="360" width="80" height="50" fill="#1c2128"/>
  <rect x="390" y="320" width="60" height="40" fill="#1c2128"/>
</svg>'''

def generate_about_stats_svg(user, total_commits, total_prs, total_stars, best_streak):
    bio = trunc_esc(user.get("bio") if user else "", max_len=160, fallback="Full-stack developer • ML enthusiast • Open source contributor")
    name = trunc_esc(user.get("name") if user else "", max_len=30, fallback="Sagar Aryal")
    location = trunc_esc(user.get("location") if user else "", max_len=40)
    avatar_svg = identicon_svg(OWNER, 96)
    
    bio_line1 = bio[:78]
    bio_line2 = bio[78:] if len(bio) > 78 else ""
    
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H_ABOUT}" viewBox="0 0 {CARD_W} {CARD_H_ABOUT}" style="background:{BG_DARK}">
  <defs>
    <style><![CDATA[
      @keyframes pulse {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: 0.55; }} }}
      .metric-value {{ animation: pulse 3s ease-in-out infinite; }}
    ]]></style>
  </defs>
  <rect x="0" y="0" width="{CARD_W}" height="{CARD_H_ABOUT}" rx="10" fill="{BG_CARD}" stroke="{BORDER}" stroke-width="1.5"/>
  <text x="24" y="38" font-family="monospace" font-size="18" font-weight="600" fill="{ACCENT_GREEN}">> ABOUT</text>
  <line x1="24" y1="44" x2="{CARD_W-24}" y2="44" stroke="{BORDER}" stroke-width="1"/>
  <g transform="translate(24, 62)">{avatar_svg}</g>
  <text x="140" y="82" font-family="monospace" font-size="16" font-weight="600" fill="{FG_PRIMARY}">{name}</text>
  <text x="140" y="104" font-family="monospace" font-size="12" fill="{FG_MUTED}">{location if location else "Kathmandu, Nepal"}</text>
  <text x="140" y="130" font-family="monospace" font-size="12" fill="{FG_PRIMARY}">{bio_line1}</text>
  <text x="140" y="148" font-family="monospace" font-size="12" fill="{FG_PRIMARY}">{bio_line2}</text>
  <g transform="translate(24, 166)">
    <g transform="translate(0, 0)">
      <rect x="0" y="0" width="188" height="44" rx="6" fill="{BG_DARK}" stroke="{BORDER}" stroke-width="1"/>
      <text x="94" y="16" text-anchor="middle" font-family="monospace" font-size="10" fill="{FG_MUTED}">COMMITS</text>
      <text x="94" y="36" text-anchor="middle" font-family="monospace" font-size="18" font-weight="700" fill="{ACCENT_GREEN}" class="metric-value">{total_commits:,}</text>
    </g>
    <g transform="translate(202, 0)">
      <rect x="0" y="0" width="188" height="44" rx="6" fill="{BG_DARK}" stroke="{BORDER}" stroke-width="1"/>
      <text x="94" y="16" text-anchor="middle" font-family="monospace" font-size="10" fill="{FG_MUTED}">PULL REQS</text>
      <text x="94" y="36" text-anchor="middle" font-family="monospace" font-size="18" font-weight="700" fill="{ACCENT_BLUE}" class="metric-value">{total_prs:,}</text>
    </g>
    <g transform="translate(404, 0)">
      <rect x="0" y="0" width="188" height="44" rx="6" fill="{BG_DARK}" stroke="{BORDER}" stroke-width="1"/>
      <text x="94" y="16" text-anchor="middle" font-family="monospace" font-size="10" fill="{FG_MUTED}">STARS</text>
      <text x="94" y="36" text-anchor="middle" font-family="monospace" font-size="18" font-weight="700" fill="{ACCENT_ORANGE}" class="metric-value">{total_stars:,}</text>
    </g>
    <g transform="translate(606, 0)">
      <rect x="0" y="0" width="188" height="44" rx="6" fill="{BG_DARK}" stroke="{BORDER}" stroke-width="1"/>
      <text x="94" y="16" text-anchor="middle" font-family="monospace" font-size="10" fill="{FG_MUTED}">BEST STREAK</text>
      <text x="94" y="36" text-anchor="middle" font-family="monospace" font-size="18" font-weight="700" fill="{ACCENT_PURPLE}" class="metric-value">{best_streak}</text>
    </g>
  </g>
</svg>'''

def generate_projects_svg(repos):
    repo_map = {r["name"]: r for r in repos}
    featured = []
    for name in FEATURED_REPOS:
        if name in repo_map:
            r = repo_map[name]
            langs = fetch_repo_langs(name)
            top_lang = max(langs.items(), key=lambda x: x[1])[0] if langs else (r.get("language") or "Python")
            lang_color = LANG_COLORS.get(top_lang, ACCENT_BLUE)
            featured.append({
                "name": trunc_esc(name, max_len=32),
                "desc": trunc_esc_desc(r.get("description"), max_len=85, fallback="No description available"),
                "stars": r.get("stargazers_count", 0),
                "forks": r.get("forks_count", 0),
                "lang": trunc_esc(top_lang, max_len=18),
                "lang_color": lang_color,
                "identicon": identicon_svg(name, 56),
                "url": f"https://github.com/{OWNER}/{name}",
            })
    while len(featured) < 4:
        featured.append({
            "name": "private-repo",
            "desc": "Private repository",
            "stars": 0, "forks": 0,
            "lang": "Private", "lang_color": FG_MUTED,
            "identicon": identicon_svg(f"private-{len(featured)}", 56),
            "url": "#",
        })
    
    cards = []
    for i, p in enumerate(featured[:4]):
        row, col = divmod(i, 2)
        x = 24 + col * 398
        y = 56 + row * 142
        cards.append(f'''
    <g transform="translate({x}, {y})">
      <a href="{p["url"]}" target="_blank" rel="noopener">
        <rect x="0" y="0" width="378" height="126" rx="10" fill="{BG_CARD}" stroke="{BORDER}" stroke-width="1.5"/>
        <g transform="translate(18, 35)">{p["identicon"]}</g>
        <text x="92" y="30" font-family="monospace" font-size="14" font-weight="600" fill="{FG_PRIMARY}">{p["name"]}</text>
        <text x="92" y="52" font-family="monospace" font-size="11" fill="{FG_MUTED}">{p["desc"][:80]}</text>
        <g transform="translate(92, 84)">
          <circle cx="6" cy="6" r="6" fill="{p["lang_color"]}"/>
          <text x="18" y="11" font-family="monospace" font-size="10" fill="{FG_MUTED}">{p["lang"]}</text>
          <text x="160" y="11" font-family="monospace" font-size="10" fill="{ACCENT_ORANGE}">★ {p["stars"]:,}</text>
          <text x="250" y="11" font-family="monospace" font-size="10" fill="{FG_DIM}">⎇ {p["forks"]:,}</text>
        </g>
      </a>
    </g>''')
    
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H_PROJECTS}" viewBox="0 0 {CARD_W} {CARD_H_PROJECTS}" style="background:{BG_DARK}">
  <defs>
    <style><![CDATA[
      @keyframes hoverGlow {{ 0% {{ filter: drop-shadow(0 0 0 transparent); }} 100% {{ filter: drop-shadow(0 0 10px {ACCENT_BLUE}); }} }}
      a:hover rect {{ animation: hoverGlow 0.25s ease-out forwards; }}
    ]]></style>
  </defs>
  <rect x="0" y="0" width="{CARD_W}" height="{CARD_H_PROJECTS}" rx="10" fill="{BG_DARK}"/>
  <text x="24" y="38" font-family="monospace" font-size="18" font-weight="600" fill="{ACCENT_BLUE}">> PROJECTS</text>
  <line x1="24" y1="44" x2="{CARD_W-24}" y2="44" stroke="{BORDER}" stroke-width="1"/>
  {''.join(cards)}
</svg>'''

def generate_activity_svg(contrib_data, current_streak, best_streak, this_year):
    weeks = contrib_data.get("weeks", []) if contrib_data else []
    
    cells = []
    for wi, week in enumerate(weeks[-52:]):
        for di, day in enumerate(week.get("contributionDays", [])):
            count = day.get("contributionCount", 0)
            date_str = day.get("date", "")
            if count == 0:
                color = "#161b22"
            elif count <= 3:
                color = "#0e4429"
            elif count <= 6:
                color = "#006d32"
            elif count <= 9:
                color = "#26a641"
            else:
                color = "#39d353"
            x = 26 + wi * 15
            y = 60 + di * 15
            pulse = ""
            if count > 0:
                pulse = f'<animate attributeName="opacity" values="1;0.5;1" dur="2s" repeatCount="indefinite" begin="{wi*0.08+di*0.01}s"/>'
            cells.append(f'<rect x="{x}" y="{y}" width="11" height="11" rx="2" fill="{color}" data-date="{date_str}" data-count="{count}">{pulse}</rect>')
    
    months = []
    for wi, week in enumerate(weeks[-52:]):
        if wi % 4 == 0 and week.get("contributionDays"):
            first_day = week["contributionDays"][0]["date"]
            try:
                dt = datetime.fromisoformat(first_day)
                if dt.day <= 7:
                    months.append(f'<text x="{26 + wi*15}" y="52" font-family="monospace" font-size="9" fill="{FG_MUTED}" text-anchor="middle">{dt.strftime("%b")}</text>')
            except:
                pass
    
    day_labels = ['Mon', 'Wed', 'Fri']
    day_texts = ''.join(f'<text x="8" y="{60 + d*15 + 7}" font-family="monospace" font-size="9" fill="{FG_MUTED}" text-anchor="end">{day_labels[i]}</text>' for i, d in enumerate([0, 2, 4]))
    
    legend_x = CARD_W - 180
    
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H_ACTIVITY}" viewBox="0 0 {CARD_W} {CARD_H_ACTIVITY}" style="background:{BG_DARK}">
  <defs>
    <style><![CDATA[
      @keyframes pulseCell {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: 0.6; }} }}
      rect[data-count] {{ animation: pulseCell 2s ease-in-out infinite; }}
    ]]></style>
  </defs>
  <rect x="0" y="0" width="{CARD_W}" height="{CARD_H_ACTIVITY}" rx="10" fill="{BG_DARK}"/>
  <text x="24" y="38" font-family="monospace" font-size="18" font-weight="600" fill="{ACCENT_GREEN}">> ACTIVITY</text>
  <line x1="24" y1="44" x2="{CARD_W-24}" y2="44" stroke="{BORDER}" stroke-width="1"/>
  {day_texts}
  {''.join(months)}
  <g transform="translate(0, 0)">
    {''.join(cells)}
  </g>
  <g transform="translate(24, 220)">
    <text x="0" y="0" font-family="monospace" font-size="11" fill="{FG_MUTED}">Current Streak</text>
    <text x="0" y="20" font-family="monospace" font-size="16" font-weight="700" fill="{ACCENT_GREEN}">{current_streak} days</text>
    <text x="180" y="0" font-family="monospace" font-size="11" fill="{FG_MUTED}">Best Streak</text>
    <text x="180" y="20" font-family="monospace" font-size="16" font-weight="700" fill="{ACCENT_PURPLE}">{best_streak} days</text>
    <text x="360" y="0" font-family="monospace" font-size="11" fill="{FG_MUTED}">This Year</text>
    <text x="360" y="20" font-family="monospace" font-size="16" font-weight="700" fill="{ACCENT_BLUE}">{this_year:,} contributions</text>
  </g>
  <g transform="translate({legend_x}, 38)">
    <text x="0" y="0" font-family="monospace" font-size="9" fill="{FG_MUTED}">Less</text>
    <rect x="40" y="-8" width="11" height="11" rx="2" fill="#161b22"/>
    <rect x="55" y="-8" width="11" height="11" rx="2" fill="#0e4429"/>
    <rect x="70" y="-8" width="11" height="11" rx="2" fill="#006d32"/>
    <rect x="85" y="-8" width="11" height="11" rx="2" fill="#26a641"/>
    <rect x="100" y="-8" width="11" height="11" rx="2" fill="#39d353"/>
    <text x="115" y="0" font-family="monospace" font-size="9" fill="{FG_MUTED}">More</text>
  </g>
</svg>'''

# ============ MAIN ============
def main():
    os.makedirs("assets", exist_ok=True)
    print(f"[profile] Generating for {OWNER}...")
    
    try:
        user = fetch_user()
        repos = fetch_repos()
        commits = fetch_recent_commits()
        contrib_data = fetch_contributions()
    except Exception as e:
        print(f"[profile] API fetch failed ({e}), using fallback data")
        fallback = get_fallback_data()
        user = fallback["user"]
        repos = fallback["repos"]
        commits = fallback["commits"]
        contrib_data = fallback["contrib_data"]
    
    current_streak, best_streak, this_year = compute_streaks(contrib_data)
    
    all_langs = {}
    for r in repos:
        if not r.get("fork"):
            try:
                langs = fetch_repo_langs(r["name"])
            except:
                langs = {r.get("language", "") or "Python": 1000} if r.get("language") else {}
            if not langs and r.get("language"):
                langs = {r["language"]: 1000}
            for lang, bytes_count in langs.items():
                all_langs[lang] = all_langs.get(lang, 0) + bytes_count
    
    if not all_langs:
        all_langs = {"Python": 45000, "TypeScript": 12000, "JavaScript": 8000, "HTML": 3000, "CSS": 2000}
    
    total_commits = this_year if this_year > 0 else 42
    total_prs = sum(1 for r in repos if not r.get("fork"))
    total_stars = sum(r.get("stargazers_count", 0) for r in repos)
    
    svgs = {
        "room.svg": generate_room_svg(user, repos, commits, all_langs),
        "about-stats.svg": generate_about_stats_svg(user, total_commits, total_prs, total_stars, best_streak),
        "projects.svg": generate_projects_svg(repos),
        "activity.svg": generate_activity_svg(contrib_data, current_streak, best_streak, this_year),
    }
    
    for name, content in svgs.items():
        path = os.path.join("assets", name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"[profile] Wrote {path} ({len(content)} bytes)")
    
    repo_map = {r["name"]: r for r in repos}
    
    def get_repo_info(name, default_desc):
        r = repo_map.get(name, {"description": default_desc, "stargazers_count": 0, "language": "Python"})
        return {
            "desc": trunc_esc_desc(r.get("description", default_desc), fallback=default_desc),
            "stars": r.get("stargazers_count", 0),
            "lang": trunc_esc(r.get("language") or "Python"),
        }
    
    r1 = get_repo_info("kathmandu-road-resilience", "Spectral graph analysis of central Kathmandu's road network")
    r2 = get_repo_info("lunar-lander-ppo", "Autonomous rocket-landing RL agent with PPO")
    r3 = get_repo_info("neetcode-submissions", "NeetCode problem solutions in Python")
    r4 = get_repo_info("signaldesk-india", "India signal desk dashboard")
    
    readme = f'''# Sagar Aryal

Full-stack developer • ML enthusiast • Open source contributor

<table>
<tr>
<td width="100%" valign="top">
<img src="./assets/room.svg" alt="Coding Room" width="100%"/>
</td>
</tr>
<tr>
<td width="100%" valign="top">
<img src="./assets/about-stats.svg" alt="About &amp; Stats" width="100%"/>
</td>
</tr>
<tr>
<td width="100%" valign="top">
<img src="./assets/projects.svg" alt="Featured Projects" width="100%"/>
</td>
</tr>
<tr>
<td width="100%" valign="top">
<img src="./assets/activity.svg" alt="Activity Heatmap" width="100%"/>
</td>
</tr>
</table>

## Featured Projects

| Project | Description | Stars | Language |
|---------|-------------|-------|----------|
| [kathmandu-road-resilience](https://github.com/{OWNER}/kathmandu-road-resilience) | {r1["desc"]} | ★ {r1["stars"]:,} | {r1["lang"]} |
| [lunar-lander-ppo](https://github.com/{OWNER}/lunar-lander-ppo) | {r2["desc"]} | ★ {r2["stars"]:,} | {r2["lang"]} |
| [neetcode-submissions](https://github.com/{OWNER}/neetcode-submissions) | {r3["desc"]} | ★ {r3["stars"]:,} | {r3["lang"]} |
| [signaldesk-india](https://github.com/{OWNER}/signaldesk-india) | {r4["desc"]} | ★ {r4["stars"]:,} | {r4["lang"]} |

---

*Auto-generated every 6 hours via GitHub Actions • Last updated: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}*
'''
    with open("README.md", "w", encoding="utf-8") as f:
        f.write(readme)
    print("[profile] Wrote README.md")
    
    print("[profile] Done!")

if __name__ == "__main__":
    main()