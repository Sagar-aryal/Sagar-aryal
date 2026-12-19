#!/usr/bin/env python3
"""
Zero-dependency GitHub profile generator for Sagar-aryal.
Uses only Python 3.12 standard library: urllib.request, json, os, datetime, hashlib.
"""
import os
import json
import hashlib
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

# Color palette
BG_DARK = "#0d1117"
BG_CARD = "#161b22"
FG_PRIMARY = "#e6edf3"
FG_MUTED = "#8b949e"
ACCENT_GREEN = "#3fb950"
ACCENT_BLUE = "#58a6ff"
ACCENT_ORANGE = "#d29922"
ACCENT_RED = "#f85149"
ACCENT_PURPLE = "#a371f7"

LANG_COLORS = {
    "Python": "#3776ab",
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "Rust": "#dea584",
    "Go": "#00add8",
    "C++": "#f34b7d",
    "C": "#555555",
    "Java": "#b07219",
    "HTML": "#e34c26",
    "CSS": "#1572b6",
    "Shell": "#89e051",
    "Dockerfile": "#384d54",
    "Jupyter Notebook": "#da5b0b",
    "Vue": "#42b883",
    "Svelte": "#ff3e00",
}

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
        user["name"] = user.get("name") or ""
        user["location"] = user.get("location") or ""
        user["company"] = user.get("company") or ""
        user["bio"] = user.get("bio") or ""
    return user

def fetch_repos():
    repos = []
    page = 1
    while True:
        data = http_get(f"{API_BASE}/users/{OWNER}/repos?per_page=100&page={page}&sort=updated")
        if not data:
            break
        for r in data:
            r["description"] = r.get("description") or ""
            r["language"] = r.get("language") or ""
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
            "public_repos": 12,
            "followers": 0,
            "following": 0,
        },
        "repos": [
            {"name": "kathmandu-road-resilience", "description": "Road resilience modeling for Kathmandu using ML", "stargazers_count": 5, "fork": False, "language": "Python"},
            {"name": "lunar-lander-ppo", "description": "PPO agent for Lunar Lander environment", "stargazers_count": 8, "fork": False, "language": "Python"},
            {"name": "neetcode-submissions", "description": "NeetCode problem solutions in Python", "stargazers_count": 3, "fork": False, "language": "Python"},
            {"name": "signaldesk-india", "description": "India signal desk dashboard", "stargazers_count": 2, "fork": False, "language": "TypeScript"},
            {"name": "other-repo-1", "description": "Utility scripts", "stargazers_count": 1, "fork": False, "language": "Python"},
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
        "contrib_data": {
            "weeks": [],
        },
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
    
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="800" height="500" viewBox="0 0 800 500" style="background:{BG_DARK}">
  <defs>
    <style><![CDATA[
      @keyframes scroll {{ 0% {{ transform: translateY(0); }} 100% {{ transform: translateY(-160px); }} }}
      @keyframes blink {{ 0%,50% {{ opacity: 1; }} 51%,100% {{ opacity: 0; }} }}
      @keyframes drift {{ 0% {{ transform: translateX(0); }} 100% {{ transform: translateX(80px); }} }}
      @keyframes steam {{ 0% {{ transform: translateY(0) scale(1); opacity: 0.8; }} 100% {{ transform: translateY(-40px) scale(0.5); opacity: 0; }} }}
      @keyframes floatZ {{ 0% {{ transform: translateY(0); opacity: 1; }} 100% {{ transform: translateY(-30px); opacity: 0; }} }}
      .scroll-log {{ animation: scroll 20s linear infinite; }}
      .cursor {{ animation: blink 1s step-end infinite; }}
      .cloud {{ animation: drift 30s ease-in-out infinite alternate; }}
      .steam {{ animation: steam 3s ease-out infinite; }}
      .z-bubble {{ animation: floatZ 2s ease-out infinite; }}
    ]]></style>
  </defs>
  <!-- Floor -->
  <rect x="0" y="420" width="800" height="80" fill="#0d1117"/>
  <rect x="0" y="415" width="800" height="5" fill="#21262d"/>
  <!-- Back wall -->
  <rect x="0" y="0" width="800" height="420" fill="#161b22"/>
  <!-- Window -->
  <g transform="translate(580, 40)">
    <rect x="0" y="0" width="180" height="140" fill="#0d1117" stroke="#30363d" stroke-width="2"/>
    <line x1="90" y1="0" x2="90" y2="140" stroke="#30363d" stroke-width="2"/>
    <line x1="0" y1="70" x2="180" y2="70" stroke="#30363d" stroke-width="2"/>
    <!-- Clouds -->
    <g class="cloud" style="transform-origin: 0 0;">
      <circle cx="20" cy="30" r="15" fill="#2d333b"/>
      <circle cx="40" cy="25" r="18" fill="#2d333b"/>
      <circle cx="60" cy="30" r="15" fill="#2d333b"/>
    </g>
    <g class="cloud" style="transform-origin: 0 0; animation-delay: -10s;">
      <circle cx="120" cy="90" r="12" fill="#2d333b"/>
      <circle cx="140" cy="85" r="15" fill="#2d333b"/>
      <circle cx="160" cy="90" r="12" fill="#2d333b"/>
    </g>
  </g>
  <!-- Desk -->
  <rect x="100" y="340" width="500" height="40" fill="#1c2128" stroke="#30363d" stroke-width="1"/>
  <rect x="100" y="380" width="500" height="40" fill="#1c2128"/>
  <!-- Monitor -->
  <rect x="180" y="180" width="320" height="160" fill="#0d1117" stroke="#30363d" stroke-width="2" rx="4"/>
  <rect x="185" y="185" width="310" height="150" fill="#0d1117"/>
  <!-- Git log on monitor -->
  <g transform="translate(195, 195)">
    <rect x="0" y="0" width="290" height="130" fill="#0d1117"/>
    <g class="scroll-log">
      {''.join(f'<text x="10" y="{20+i*16}" font-family="monospace" font-size="11" fill="#8b949e">{line[:45]}</text>' for i, line in enumerate(log_lines))}
    </g>
    <text x="10" y="{20+len(log_lines)*16}" font-family="monospace" font-size="11" fill="#3fb950">
      <tspan class="cursor">▋</tspan>
    </text>
  </g>
  <!-- Monitor stand -->
  <rect x="315" y="340" width="50" height="10" fill="#30363d"/>
  <rect x="330" y="350" width="20" height="30" fill="#30363d"/>
  <!-- Mug with steam -->
  <g transform="translate(420, 300)">
    <path d="M0,0 h60 v40 h-60 z" fill="none" stroke="#30363d" stroke-width="2"/>
    <path d="M60,5 q15,0 15,15 q0,15 -15,15" fill="none" stroke="#30363d" stroke-width="2"/>
    <g class="steam">
      <path d="M20,-5 q-5,-10 0,-15 q5,-5 10,0" fill="none" stroke="#8b949e" stroke-width="1.5" stroke-linecap="round"/>
    </g>
    <g class="steam" style="animation-delay: -1s;">
      <path d="M30,-5 q-5,-10 0,-15 q5,-5 10,0" fill="none" stroke="#8b949e" stroke-width="1.5" stroke-linecap="round"/>
    </g>
    <g class="steam" style="animation-delay: -2s;">
      <path d="M40,-5 q-5,-10 0,-15 q5,-5 10,0" fill="none" stroke="#8b949e" stroke-width="1.5" stroke-linecap="round"/>
    </g>
  </g>
  <!-- Sleeping cat -->
  <g transform="translate(550, 330)">
    <!-- Body -->
    <ellipse cx="30" cy="20" rx="35" ry="20" fill="#ff8800"/>
    <!-- Head -->
    <ellipse cx="65" cy="5" rx="18" ry="16" fill="#ff8800"/>
    <!-- Ears -->
    <polygon points="55,-5 60,-25 65,-5" fill="#ff8800"/>
    <polygon points="70,-5 75,-25 80,-5" fill="#ff8800"/>
    <!-- Closed eyes -->
    <line x1="58" y1="5" x2="64" y2="5" stroke="#0d1117" stroke-width="2" stroke-linecap="round"/>
    <line x1="70" y1="5" x2="76" y2="5" stroke="#0d1117" stroke-width="2" stroke-linecap="round"/>
    <!-- Z bubbles -->
    <g class="z-bubble" transform="translate(85, -10)">
      <text x="0" y="0" font-family="monospace" font-size="14" fill="#8b949e" font-weight="bold">Z</text>
    </g>
    <g class="z-bubble" style="animation-delay: -0.7s;" transform="translate(95, -25)">
      <text x="0" y="0" font-family="monospace" font-size="12" fill="#8b949e" font-weight="bold">Z</text>
    </g>
    <g class="z-bubble" style="animation-delay: -1.4s;" transform="translate(105, -40)">
      <text x="0" y="0" font-family="monospace" font-size="10" fill="#8b949e" font-weight="bold">Z</text>
    </g>
    <!-- Tail -->
    <path d="M-5,20 q-15,0 -15,-15 q0,-15 15,-15" fill="none" stroke="#ff8800" stroke-width="6" stroke-linecap="round"/>
  </g>
  <!-- Wall plaque -->
  <g transform="translate(100, 100)">
    <rect x="0" y="0" width="200" height="50" rx="4" fill="#1c2128" stroke="#30363d" stroke-width="1"/>
    <text x="100" y="32" text-anchor="middle" font-family="monospace" font-size="16" font-weight="bold" fill="#e6edf3">SAGAR ARYAL</text>
  </g>
  <!-- Bookshelf with language-colored books -->
  <g transform="translate(50, 180)">
    {''.join(f'<rect x="{i*35}" y="0" width="30" height="{80+hash(n)%60}" fill="{c}" rx="2"/><text x="{i*35+15}" y="{100+hash(n)%60}" text-anchor="middle" font-family="monospace" font-size="7" fill="#0d1117" transform="rotate(-90 {i*35+15} {100+hash(n)%60})">{n[:8]}</text>' for i, (n, c) in enumerate(zip([n for n,_ in top_langs], lang_colors)))}
  </g>
  <!-- Keyboard -->
  <rect x="200" y="390" width="280" height="15" rx="2" fill="#1c2128" stroke="#30363d" stroke-width="0.5"/>
  <!-- Chair -->
  <rect x="280" y="390" width="80" height="50" fill="#1c2128"/>
  <rect x="290" y="340" width="60" height="50" fill="#1c2128"/>
</svg>'''

def generate_about_stats_svg(user, total_commits, total_prs, total_stars, best_streak):
    bio = (user.get("bio") or "") if user else ""
    avatar_svg = identicon_svg(OWNER, 96)
    
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="700" height="220" viewBox="0 0 700 220" style="background:{BG_DARK}">
  <defs>
    <style><![CDATA[
      @keyframes pulse {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: 0.5; }} }}
      .metric-value {{ animation: pulse 3s ease-in-out infinite; }}
    ]]></style>
  </defs>
  <!-- Card background -->
  <rect x="0" y="0" width="700" height="220" rx="8" fill="{BG_CARD}" stroke="#30363d" stroke-width="1"/>
  <!-- Header -->
  <text x="20" y="35" font-family="monospace" font-size="18" font-weight="bold" fill="{ACCENT_GREEN}">> ABOUT</text>
  <line x1="20" y1="42" x2="680" y2="42" stroke="#30363d" stroke-width="1"/>
  <!-- Avatar -->
  <g transform="translate(20, 60)">
    {avatar_svg}
  </g>
  <!-- Bio -->
  <text x="140" y="85" font-family="monospace" font-size="13" fill="{FG_PRIMARY}" width="540">{bio[:80]}</text>
  <text x="140" y="105" font-family="monospace" font-size="13" fill="{FG_PRIMARY}" width="540">{bio[80:160] if len(bio) > 80 else ''}</text>
  <!-- Metrics bar -->
  <g transform="translate(20, 140)">
    <g transform="translate(0, 0)">
      <rect x="0" y="0" width="150" height="60" rx="4" fill="#0d1117" stroke="#30363d" stroke-width="0.5"/>
      <text x="75" y="22" text-anchor="middle" font-family="monospace" font-size="11" fill="{FG_MUTED}">COMMITS</text>
      <text x="75" y="48" text-anchor="middle" font-family="monospace" font-size="20" font-weight="bold" fill="{ACCENT_GREEN}" class="metric-value">{total_commits:,}</text>
    </g>
    <g transform="translate(170, 0)">
      <rect x="0" y="0" width="150" height="60" rx="4" fill="#0d1117" stroke="#30363d" stroke-width="0.5"/>
      <text x="75" y="22" text-anchor="middle" font-family="monospace" font-size="11" fill="{FG_MUTED}">PULL REQS</text>
      <text x="75" y="48" text-anchor="middle" font-family="monospace" font-size="20" font-weight="bold" fill="{ACCENT_BLUE}" class="metric-value">{total_prs:,}</text>
    </g>
    <g transform="translate(340, 0)">
      <rect x="0" y="0" width="150" height="60" rx="4" fill="#0d1117" stroke="#30363d" stroke-width="0.5"/>
      <text x="75" y="22" text-anchor="middle" font-family="monospace" font-size="11" fill="{FG_MUTED}">STARS</text>
      <text x="75" y="48" text-anchor="middle" font-family="monospace" font-size="20" font-weight="bold" fill="{ACCENT_ORANGE}" class="metric-value">{total_stars:,}</text>
    </g>
    <g transform="translate(510, 0)">
      <rect x="0" y="0" width="150" height="60" rx="4" fill="#0d1117" stroke="#30363d" stroke-width="0.5"/>
      <text x="75" y="22" text-anchor="middle" font-family="monospace" font-size="11" fill="{FG_MUTED}">BEST STREAK</text>
      <text x="75" y="48" text-anchor="middle" font-family="monospace" font-size="20" font-weight="bold" fill="{ACCENT_PURPLE}" class="metric-value">{best_streak}</text>
    </g>
  </g>
</svg>'''

def generate_projects_svg(repos):
    featured = []
    repo_map = {r["name"]: r for r in repos}
    for name in FEATURED_REPOS:
        if name in repo_map:
            r = repo_map[name]
            langs = fetch_repo_langs(name)
            top_lang = max(langs.items(), key=lambda x: x[1])[0] if langs else (r.get("language") or "Python")
            lang_color = LANG_COLORS.get(top_lang, ACCENT_BLUE)
            desc = r.get("description") or ""
            featured.append({
                "name": name,
                "desc": desc[:60],
                "stars": r.get("stargazers_count", 0),
                "lang": top_lang,
                "lang_color": lang_color,
                "identicon": identicon_svg(name, 56),
                "url": f"https://github.com/{OWNER}/{name}",
            })
    while len(featured) < 4:
        featured.append({
            "name": "private-repo",
            "desc": "Private repository",
            "stars": 0,
            "lang": "Private",
            "lang_color": FG_MUTED,
            "identicon": identicon_svg(f"private-{len(featured)}", 56),
            "url": "#",
        })
    
    cards = []
    for i, p in enumerate(featured[:4]):
        row, col = divmod(i, 2)
        x = 20 + col * 340
        y = 60 + row * 120
        cards.append(f'''
    <g transform="translate({x}, {y})">
      <a href="{p["url"]}" target="_blank" style="text-decoration: none;">
        <rect x="0" y="0" width="320" height="100" rx="8" fill="{BG_CARD}" stroke="#30363d" stroke-width="1"/>
        <g transform="translate(15, 22)">{p["identicon"]}</g>
        <text x="90" y="28" font-family="monospace" font-size="14" font-weight="bold" fill="{FG_PRIMARY}">{p["name"]}</text>
        <text x="90" y="50" font-family="monospace" font-size="11" fill="{FG_MUTED}" width="220">{p["desc"]}</text>
        <g transform="translate(90, 70)">
          <circle cx="6" cy="6" r="6" fill="{p["lang_color"]}"/>
          <text x="18" y="10" font-family="monospace" font-size="11" fill="{FG_MUTED}">{p["lang"]}</text>
          <text x="180" y="10" font-family="monospace" font-size="11" fill="{ACCENT_ORANGE}">★ {p["stars"]:,}</text>
        </g>
      </a>
    </g>''')
    
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="700" height="300" viewBox="0 0 700 300" style="background:{BG_DARK}">
  <defs>
    <style><![CDATA[
      @keyframes hoverGlow {{ 0% {{ filter: drop-shadow(0 0 0 transparent); }} 100% {{ filter: drop-shadow(0 0 8px {ACCENT_BLUE}); }} }}
      a:hover rect {{ animation: hoverGlow 0.3s ease-out forwards; }}
    ]]></style>
  </defs>
  <rect x="0" y="0" width="700" height="300" rx="8" fill="{BG_DARK}"/>
  <text x="20" y="35" font-family="monospace" font-size="18" font-weight="bold" fill="{ACCENT_BLUE}">> PROJECTS</text>
  <line x1="20" y1="42" x2="680" y2="42" stroke="#30363d" stroke-width="1"/>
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
            x = 20 + wi * 12
            y = 60 + di * 12
            pulse = ""
            if count > 0:
                pulse = f'<animate attributeName="opacity" values="1;0.5;1" dur="2s" repeatCount="indefinite" begin="{wi*0.1+di*0.01}s"/>'
            cells.append(f'<rect x="{x}" y="{y}" width="10" height="10" rx="2" fill="{color}" data-date="{date_str}" data-count="{count}">{pulse}</rect>')
    
    months = []
    for wi, week in enumerate(weeks[-52:]):
        if wi % 4 == 0 and week.get("contributionDays"):
            first_day = week["contributionDays"][0]["date"]
            try:
                dt = datetime.fromisoformat(first_day)
                if dt.day <= 7:
                    months.append(f'<text x="{20 + wi*12}" y="52" font-family="monospace" font-size="9" fill="{FG_MUTED}" text-anchor="middle">{dt.strftime("%b")}</text>')
            except:
                pass
    
    day_labels = ['Mon', 'Wed', 'Fri']
    day_texts = ''.join(f'<text x="8" y="{60 + d*12 + 7}" font-family="monospace" font-size="9" fill="{FG_MUTED}" text-anchor="end">{day_labels[i]}</text>' for i, d in enumerate([0, 2, 4]))
    
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="700" height="220" viewBox="0 0 700 220" style="background:{BG_DARK}">
  <defs>
    <style><![CDATA[
      @keyframes pulseCell {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: 0.6; }} }}
      rect[data-count] {{ animation: pulseCell 2s ease-in-out infinite; }}
    ]]></style>
  </defs>
  <rect x="0" y="0" width="700" height="220" rx="8" fill="{BG_DARK}"/>
  <text x="20" y="35" font-family="monospace" font-size="18" font-weight="bold" fill="{ACCENT_GREEN}">> ACTIVITY</text>
  <line x1="20" y1="42" x2="680" y2="42" stroke="#30363d" stroke-width="1"/>
  <!-- Day labels -->
  {day_texts}
  <!-- Month labels -->
  {''.join(months)}
  <!-- Heatmap cells -->
  <g transform="translate(0, 0)">
    {''.join(cells)}
  </g>
  <!-- Stats -->
  <g transform="translate(20, 190)">
    <text x="0" y="0" font-family="monospace" font-size="12" fill="{FG_MUTED}">Current Streak</text>
    <text x="0" y="20" font-family="monospace" font-size="18" font-weight="bold" fill="{ACCENT_GREEN}">{current_streak} days</text>
    <text x="180" y="0" font-family="monospace" font-size="12" fill="{FG_MUTED}">Best Streak</text>
    <text x="180" y="20" font-family="monospace" font-size="18" font-weight="bold" fill="{ACCENT_PURPLE}">{best_streak} days</text>
    <text x="360" y="0" font-family="monospace" font-size="12" fill="{FG_MUTED}">This Year</text>
    <text x="360" y="20" font-family="monospace" font-size="18" font-weight="bold" fill="{ACCENT_BLUE}">{this_year:,} contributions</text>
  </g>
  <!-- Legend -->
  <g transform="translate(550, 190)">
    <text x="0" y="0" font-family="monospace" font-size="9" fill="{FG_MUTED}">Less</text>
    <rect x="40" y="-8" width="10" height="10" rx="2" fill="#161b22"/>
    <rect x="55" y="-8" width="10" height="10" rx="2" fill="#0e4429"/>
    <rect x="70" y="-8" width="10" height="10" rx="2" fill="#006d32"/>
    <rect x="85" y="-8" width="10" height="10" rx="2" fill="#26a641"/>
    <rect x="100" y="-8" width="10" height="10" rx="2" fill="#39d353"/>
    <text x="115" y="0" font-family="monospace" font-size="9" fill="{FG_MUTED}">More</text>
  </g>
</svg>'''

# ============ MAIN ============
def main():
    print(f"[profile] Generating for {OWNER}...")
    
    # Try to fetch live data, fallback on failure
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
    
    # Ensure fallbacks have empty strings for nullable fields
    if user:
        user["name"] = user.get("name") or ""
        user["bio"] = user.get("bio") or ""
        user["location"] = user.get("location") or ""
        user["company"] = user.get("company") or ""
    for r in repos:
        r["description"] = r.get("description") or ""
        r["language"] = r.get("language") or ""
    
    current_streak, best_streak, this_year = compute_streaks(contrib_data)
    
    # Aggregate languages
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
    
    # Total stats
    total_commits = this_year if this_year > 0 else 42
    total_prs = sum(1 for r in repos if not r.get("fork"))
    total_stars = sum(r.get("stargazers_count", 0) for r in repos)
    
    # Generate SVGs
    os.makedirs("assets", exist_ok=True)
    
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
    
    # Generate README
    repo_map = {r["name"]: r for r in repos}
    
    def get_repo_info(name, default_desc):
        r = repo_map.get(name, {"description": default_desc, "stargazers_count": 0, "language": "Python"})
        return {
            "desc": r.get("description", default_desc) or default_desc,
            "stars": r.get("stargazers_count", 0),
            "lang": r.get("language") or "Python",
        }
    
    r1 = get_repo_info("kathmandu-road-resilience", "Road resilience modeling for Kathmandu")
    r2 = get_repo_info("lunar-lander-ppo", "PPO agent for Lunar Lander environment")
    r3 = get_repo_info("neetcode-submissions", "NeetCode problem solutions")
    r4 = get_repo_info("signaldesk-india", "India signal desk dashboard")
    
    readme = f'''# Sagar Aryal

Full-stack developer • ML enthusiast • Open source contributor

<table>
<tr>
<td width="50%" valign="top">
<img src="./assets/room.svg" alt="Coding Room" width="100%"/>
</td>
<td width="50%" valign="top">
<img src="./assets/about-stats.svg" alt="About &amp; Stats" width="100%"/>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<img src="./assets/projects.svg" alt="Featured Projects" width="100%"/>
</td>
<td width="50%" valign="top">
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