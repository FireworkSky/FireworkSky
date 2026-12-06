"""Render the profile's cards from public GitHub repository and calendar data."""
import json
import re
import subprocess
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from html.parser import HTMLParser
from pathlib import Path

USER = "FireworkSky"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
TODAY = datetime.now(timezone.utc).date()
START = TODAY - timedelta(days=364)
COLORS = ["#377ddc", "#e38448", "#8a6bd1", "#239e91", "#c05b83", "#9b9668"]


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path], encoding="utf8"))


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.counts = {}
        self.tip = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "data-date" in attrs and attrs.get("id"):
            self.cells[attrs["id"]] = date.fromisoformat(attrs["data-date"])
        if tag == "tool-tip":
            self.tip = attrs.get("for")

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tip = None

    def handle_data(self, data):
        match = re.match(r"\s*(No|[\d,]+) contributions? on ", data)
        if self.tip in self.cells and match:
            value = match[1].replace(",", "")
            self.counts[self.cells[self.tip]] = 0 if value == "No" else int(value)


def public_days():
    counts = {}
    for year in range(START.year, TODAY.year + 1):
        url = f"https://github.com/users/{USER}/contributions?from={year}-01-01&to={min(TODAY,date(year,12,31))}"
        parser = Calendar()
        page = subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--location",
                                        "--retry", "3", "--retry-all-errors", "--max-time", "30",
                                        "-H", "Accept-Language: en-US", url])
        parser.feed(page.decode("utf8"))
        counts.update(parser.counts)
    return [counts[START + timedelta(days=i)] for i in range(365)]


def label(x, y, value, style="body", anchor="start"):
    return f'<text x="{x}" y="{y}" class="{style}" text-anchor="{anchor}">{escape(str(value))}</text>'


def card(name, width, height, title, elements):
    content = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">
<title>{escape(title)}</title><style>
text{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;fill:#263547}}
.panel{{fill:#fff;stroke:#d8dee6}} .heading{{font-size:18px;font-weight:650;fill:#2463ad}} .body{{font-size:14px}}
.value{{font-size:27px;font-weight:650}} .note{{font-size:12px;fill:#586778}} .line{{stroke:#d8dee6}}
@media(prefers-color-scheme:dark){{text{{fill:#e6edf3}} .panel{{fill:#101720;stroke:#323e4b}} .heading{{fill:#86b6f4}} .note{{fill:#a8b6c6}} .line{{stroke:#323e4b}}}}
</style><rect x=".5" y=".5" width="{width-1}" height="{height-1}" rx="12" class="panel"/>
{''.join(elements)}</svg>'''
    (ASSETS / f"{name}.svg").write_text(content, encoding="utf8")


def main():
    repos = []
    for page in range(1, 1000):
        batch = api(f"users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos.extend(batch)
        if len(batch) < 100:
            break
    own = [r for r in repos if not r["fork"] and not r["private"]]
    stats = [("公开仓库", len(repos)), ("非 Fork 仓库", len(own)),
             ("获得 Stars", sum(r["stargazers_count"] for r in own)),
             ("被 Fork 次数", sum(r["forks_count"] for r in own))]
    elements = [label(22,33,"GitHub Stats","heading")]
    for i,(key,val) in enumerate(stats):
        y = 68 + 29*i
        elements.extend([label(23,y,key),label(330,y,f"{val:,}","body","end")])
    card("github-stats",354,185,"公开仓库统计",elements)

    langs = Counter()
    for r in own:
        langs.update(api(f"repos/{r['full_name']}/languages"))
    total = langs.total()
    top = langs.most_common(5)
    if total > sum(n for _,n in top):
        top.append(("其他",total-sum(n for _,n in top)))
    elements = [label(22,33,"Most Used Languages","heading")]
    x = 22
    for i,(lang,n) in enumerate(top):
        w = 310*n/total
        elements.append(f'<rect x="{x:.3f}" y="54" width="{w:.3f}" height="11" fill="{COLORS[i]}"/>')
        x += w
        lx,ly = 24+(i%2)*158,93+(i//2)*26
        elements += [f'<circle cx="{lx}" cy="{ly-4}" r="4" fill="{COLORS[i]}"/>',
                     label(lx+10,ly,f"{lang}  {100*n/total:.1f}%","note")]
    elements.append(label(22,170,"非 Fork 公开仓库 · 按代码字节数","note"))
    card("languages",354,185,"仓库语言分布",elements)

    days = public_days()
    run = longest = 0
    for count in days:
        run = run+1 if count else 0
        longest = max(longest,run)
    current = 0
    for count in reversed(days if days[-1] else days[:-1]):
        if not count:
            break
        current += 1
    elements = [label(22,32,"Contribution Streak","heading"),label(696,31,"近 365 天","note","end")]
    for i,(v,k) in enumerate([(sum(days),"总贡献"),(current,"当前连续天数"),(longest,"最长连续天数")]):
        cx=120+240*i
        elements += [label(cx,80,f"{v:,}","value","middle"),label(cx,106,k,"note","middle")]
        if i: elements.append(f'<path d="M{cx-120} 53v55" class="line"/>')
    card("streak",720,130,"近一年贡献与连续记录",elements)

    weekly = [sum(days[i:i+7]) for i in range(1,365,7)]
    peak = max(max(weekly),1)
    pts = " ".join(f"{24+i*672/51:.1f},{115-63*n/peak:.1f}" for i,n in enumerate(weekly))
    elements = [label(22,32,"Contribution Graph","heading"),label(696,31,"每周贡献 · 近 52 周","note","end"),
                '<path d="M24 115h672" class="line"/>',
                f'<polygon points="24,115 {pts} 696,115" fill="#458ce2" opacity=".14"/>',
                f'<polyline points="{pts}" fill="none" stroke="#518fe0" stroke-width="2.5" stroke-linejoin="round"/>',
                label(24,139,START+timedelta(days=1),"note"),label(696,139,TODAY,"note","end")]
    card("contributions",720,156,"每周贡献趋势",elements)


if __name__ == "__main__":
    main()
