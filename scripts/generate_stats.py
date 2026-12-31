
import os
import json
import urllib.request
from pathlib import Path
from datetime import date, timedelta
from collections import defaultdict
from html import escape

USERNAME = "Pottaprashanth"
TOKEN = os.environ["PROFILE_STATS_TOKEN"]

ASSETS = Path("assets")
ASSETS.mkdir(exist_ok=True)

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "User-Agent": USERNAME,
    "Accept": "application/vnd.github+json"
}


def request(url, data=None):
    body = json.dumps(data).encode() if data else None

    req = urllib.request.Request(
        url, data=body, headers=HEADERS
    )

    with urllib.request.urlopen(req) as response:
        return json.load(response)


# Fetch GitHub profile and contributions
query = """
query($login: String!) {
  user(login: $login) {
    name
    followers {
      totalCount
    }
    repositories(privacy: PUBLIC) {
      totalCount
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

result = request(
    "https://api.github.com/graphql",
    {
        "query": query,
        "variables": {"login": USERNAME}
    }
)

if result.get("errors"):
    raise RuntimeError(result["errors"])

user = result["data"]["user"]
collection = user["contributionsCollection"]
calendar = collection["contributionCalendar"]

weeks = calendar["weeks"]

days = {
    date.fromisoformat(day["date"]): day["contributionCount"]
    for week in weeks
    for day in week["contributionDays"]
}


# Calculate streaks
current_streak = 0
longest_streak = 0
running_streak = 0
previous = None

for day in sorted(days):
    if previous and day != previous + timedelta(days=1):
        running_streak = 0

    if days[day] > 0:
        running_streak += 1
        longest_streak = max(longest_streak, running_streak)
    else:
        running_streak = 0

    previous = day

latest = max(days)

if days.get(latest, 0) == 0:
    latest -= timedelta(days=1)

while days.get(latest, 0) > 0:
    current_streak += 1
    latest -= timedelta(days=1)


# Fetch public repositories and languages
repositories = []
page = 1

while True:
    batch = request(
        f"https://api.github.com/users/{USERNAME}/repos"
        f"?per_page=100&page={page}&type=owner"
    )

    if not batch:
        break

    repositories.extend(batch)
    page += 1

stars = sum(repo["stargazers_count"] for repo in repositories)

languages = defaultdict(int)

for repo in repositories:
    if repo["fork"]:
        continue

    data = request(repo["languages_url"])

    for language, size in data.items():
        languages[language] += size


# SVG helper functions
def text(x, y, value, size=15, color="#c0caf5"):
    return (
        f'<text x="{x}" y="{y}" fill="{color}" '
        f'font-size="{size}" font-family="Arial">'
        f'{escape(str(value))}</text>'
    )


def save_svg(filename, width, height, content):
    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg"
         width="{width}" height="{height}"
         viewBox="0 0 {width} {height}">
      <rect width="100%" height="100%"
            rx="12" fill="#1a1b27"/>
      {content}
    </svg>
    """

    (ASSETS / filename).write_text(
        svg, encoding="utf-8"
    )


# 1. GitHub statistics card
stats = [
    ("Total Stars", stars),
    ("Public Repositories", user["repositories"]["totalCount"]),
    ("Followers", user["followers"]["totalCount"]),
    ("Commits (past year)", collection["totalCommitContributions"]),
    ("Pull Requests (past year)", collection["totalPullRequestContributions"]),
    ("Issues (past year)", collection["totalIssueContributions"])
]

content = text(25, 35, "GitHub Statistics", 22, "#7aa2f7")

for i, (label, value) in enumerate(stats):
    y = 70 + i * 27
    content += text(25, y, label)
    content += text(350, y, value, 16, "#7dcfff")

save_svg("github-stats.svg", 440, 245, content)


# 2. Top languages card
colors = {
    "Java": "#b07219",
    "JavaScript": "#f1e05a",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "Python": "#3572A5",
    "TypeScript": "#3178c6",
    "Shell": "#89e051"
}

total = sum(languages.values())

top_languages = sorted(
    languages.items(),
    key=lambda item: item[1],
    reverse=True
)[:6]

content = text(25, 35, "Top Languages", 22, "#7aa2f7")

for i, (language, size) in enumerate(top_languages):
    percent = size / total * 100 if total else 0
    y = 65 + i * 29
    color = colors.get(language, "#7aa2f7")

    content += text(25, y, language, 13)
    content += text(345, y, f"{percent:.1f}%", 13)

    content += (
        f'<rect x="25" y="{y + 6}" width="390" '
        f'height="6" rx="3" fill="#34364a"/>'
    )

    content += (
        f'<rect x="25" y="{y + 6}" '
        f'width="{390 * percent / 100}" '
        f'height="6" rx="3" fill="{color}"/>'
    )

save_svg("top-languages.svg", 440, 245, content)


# 3. GitHub streak card
content = text(25, 35, "GitHub Streak", 22, "#7aa2f7")

streaks = [
    ("Contributions", calendar["totalContributions"]),
    ("Current Streak", current_streak),
    ("Longest Streak", longest_streak)
]

for i, (label, value) in enumerate(streaks):
    x = 25 + i * 175
    content += text(x, 85, value, 30, "#ff9e64")
    content += text(x, 115, label, 14)

content += text(25, 155, "Based on the past year", 12)

save_svg("streak.svg", 550, 175, content)


# 4. Contribution calendar
content = text(
    25, 35,
    "GitHub Contribution Calendar",
    22, "#7aa2f7"
)

palette = [
    "#292e42",
    "#0e4429",
    "#006d32",
    "#26a641",
    "#39d353"
]

for column, week in enumerate(weeks):
    for day in week["contributionDays"]:
        d = date.fromisoformat(day["date"])
        count = day["contributionCount"]

        row = (d.weekday() + 1) % 7
        x = 25 + column * 14
        y = 55 + row * 14

        level = min(count, 4)
        color = palette[level]

        content += (
            f'<rect x="{x}" y="{y}" width="11" '
            f'height="11" rx="2" fill="{color}">'
            f'<title>{d}: {count} contributions</title>'
            f'</rect>'
        )

content += text(
    25, 180,
    f'{calendar["totalContributions"]} contributions in the past year',
    14
)

width = max(800, len(weeks) * 14 + 50)

save_svg("contributions.svg", width, 200, content)

print("All GitHub statistics generated successfully!")
