"""GitHub profil kartlarını (SVG) assets/ klasörüne üretir. Ek kütüphane gerekmez."""
import datetime as dt
import json
import os
import urllib.request
from html import escape

USER = os.environ.get("GH_USER", "Mehmet-343")
BG, TITLE, TEXT, LINE = "#0F172A", "#38BDF8", "#E2E8F0", "#0EA5E9"


def gql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    return body["data"]["user"]


def fetch():
    user = gql("""query($u:String!){user(login:$u){createdAt followers{totalCount}
      pullRequests{totalCount} issues{totalCount}}}""", u=USER)

    repos, cursor = [], None
    while True:
        page = gql("""query($u:String!,$c:String){user(login:$u){
          repositories(first:100,after:$c,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
          pageInfo{hasNextPage endCursor} nodes{stargazerCount
          languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}""",
                   u=USER, c=cursor)["repositories"]
        repos += page["nodes"]
        cursor = page["pageInfo"]["endCursor"]
        if not page["pageInfo"]["hasNextPage"]:
            break

    days = {}
    today = dt.datetime.now(dt.timezone.utc)
    for year in range(int(user["createdAt"][:4]), today.year + 1):
        end = min(today, dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc))
        cal = gql("""query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){
          contributionsCollection(from:$f,to:$t){contributionCalendar{
          weeks{contributionDays{date contributionCount}}}}}}""",
                  u=USER, f=f"{year}-01-01T00:00:00Z", t=end.strftime("%Y-%m-%dT%H:%M:%SZ"))
        for week in cal["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in week["contributionDays"]:
                if d["date"] <= today.date().isoformat():
                    days[d["date"]] = d["contributionCount"]
    return user, repos, sorted(days.items())


def streaks(days):
    longest = run = 0
    for _, n in days:
        run = run + 1 if n else 0
        longest = max(longest, run)
    # Bugün henüz katkı yoksa seri bozulmuş sayılmaz
    rest = days[:-1] if days and days[-1][1] == 0 else days
    current = 0
    for _, n in reversed(rest):
        if not n:
            break
        current += 1
    return current, longest


def card(width, height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" font-family="Segoe UI,Ubuntu,sans-serif">'
            f'<rect width="{width}" height="{height}" rx="12" fill="{BG}"/>'
            f'<text x="24" y="34" fill="{TITLE}" font-size="18" font-weight="700">{title}</text>'
            f'{body}</svg>')


def stats_card(user, repos, days):
    rows = [
        ("Toplam katkı", sum(n for _, n in days)),
        ("Açık repo", len(repos)),
        ("Toplam yıldız", sum(r["stargazerCount"] for r in repos)),
        ("Takipçi", user["followers"]["totalCount"]),
        ("Pull request", user["pullRequests"]["totalCount"]),
        ("Issue", user["issues"]["totalCount"]),
    ]
    body = "".join(
        f'<text x="24" y="{66 + i * 22}" fill="{TEXT}" font-size="14">{k}</text>'
        f'<text x="396" y="{66 + i * 22}" fill="{TITLE}" font-size="14" font-weight="700" text-anchor="end">{v}</text>'
        for i, (k, v) in enumerate(rows))
    return card(420, 200, "📊 GitHub Özeti", body)


def langs_card(repos):
    sizes, colors = {}, {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
            colors[name] = edge["node"]["color"] or LINE
    total = sum(sizes.values()) or 1
    top = sorted(sizes.items(), key=lambda x: -x[1])[:6]
    body = ""
    for i, (name, size) in enumerate(top):
        y, pct = 52 + i * 23, size / total * 100
        body += (f'<text x="24" y="{y + 10}" fill="{TEXT}" font-size="13">{escape(name)}</text>'
                 f'<rect x="150" y="{y}" width="190" height="10" rx="5" fill="#1E293B"/>'
                 f'<rect x="150" y="{y}" width="{max(pct * 1.9, 4):.1f}" height="10" rx="5" fill="{colors[name]}"/>'
                 f'<text x="396" y="{y + 10}" fill="{TEXT}" font-size="12" text-anchor="end">%{pct:.1f}</text>')
    if not top:
        body = f'<text x="24" y="100" fill="{TEXT}" font-size="14">Henüz dil verisi yok</text>'
    return card(420, 200, "💻 En Çok Kullandığım Diller", body)


def streak_card(days):
    current, longest = streaks(days)
    items = [(current, "Güncel seri (gün)"), (longest, "En uzun seri (gün)"),
             (sum(1 for _, n in days if n), "Aktif gün")]
    body = "".join(
        f'<text x="{143 + i * 283}" y="88" fill="{TEXT}" font-size="36" font-weight="700" text-anchor="middle">{v}</text>'
        f'<text x="{143 + i * 283}" y="114" fill="{TITLE}" font-size="13" text-anchor="middle">{k}</text>'
        for i, (v, k) in enumerate(items))
    return card(850, 135, "🔥 Katkı Serisi", body)


def activity_card(days):
    last = days[-31:]
    peak = max([n for _, n in last] + [4])
    step = 770 / max(len(last) - 1, 1)
    pts = [(50 + i * step, 210 - n / peak * 150) for i, (_, n) in enumerate(last)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    body = ""
    for k in range(5):
        y = 210 - k * 37.5
        body += (f'<line x1="50" y1="{y}" x2="820" y2="{y}" stroke="#1E293B"/>'
                 f'<text x="40" y="{y + 4}" fill="{TEXT}" font-size="10" text-anchor="end">{round(peak * k / 4)}</text>')
    body += (f'<polygon points="50,210 {line} {pts[-1][0]:.1f},210" fill="#0284C7" opacity="0.3"/>'
             f'<polyline points="{line}" fill="none" stroke="{LINE}" stroke-width="2.5"/>')
    for (x, y), (date, _) in zip(pts, last):
        body += (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="#FFFFFF"/>'
                 f'<text x="{x:.1f}" y="228" fill="{TEXT}" font-size="9" text-anchor="middle">{date[8:]}</text>')
    return card(850, 245, "📈 Son 31 Günün Katkı Grafiği", body)


def main():
    user, repos, days = fetch()
    os.makedirs("assets", exist_ok=True)
    files = {
        "stats.svg": stats_card(user, repos, days),
        "diller.svg": langs_card(repos),
        "seri.svg": streak_card(days),
        "aktivite.svg": activity_card(days),
    }
    for name, svg in files.items():
        with open(f"assets/{name}", "w", encoding="utf-8") as f:
            f.write(svg)


if __name__ == "__main__":
    main()
