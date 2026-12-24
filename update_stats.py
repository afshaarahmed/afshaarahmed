"""Refresh the contribution line in README.md and redraw stats.svg.

Run by .github/workflows/update-stats.yml every day. Needs GH_TOKEN and LOGIN.
With the default Actions token GitHub only gives a private/public split.
With a token of the account's own (secret PROFILE_TOKEN) it gives commits and pull requests too.
"""
import json, math, os, re, urllib.request

LOGIN = os.environ.get("LOGIN", "afshaarahmed")
HERE = os.path.dirname(os.path.abspath(__file__))
QUERY = """query($l:String!){ user(login:$l){ contributionsCollection {
  contributionCalendar{totalContributions} restrictedContributionsCount
  totalCommitContributions totalPullRequestContributions } } }"""
SURFACE, INK, MUTED = "#1a1b27", "#e6e9f5", "#9aa3c7"
BLUE, ORANGE, AQUA = "#338ced", "#e76624", "#00a888"   # validated together on SURFACE


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"l": LOGIN}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body, {
        "Authorization": "bearer " + os.environ["GH_TOKEN"], "User-Agent": "profile-stats"})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    if data.get("errors") or not (data.get("data") or {}).get("user"):
        raise SystemExit("GitHub answered without data: %s" % data.get("errors"))
    return data["data"]["user"]["contributionsCollection"]


def parts(c):
    """-> (total, [(label, value, color)], sentence tail)"""
    total = c["contributionCalendar"]["totalContributions"]
    private = c["restrictedContributionsCount"]
    commits, prs = c["totalCommitContributions"], c["totalPullRequestContributions"]
    if private == 0 and commits + prs > 0:          # own token: full breakdown
        rows = [("Commits", commits, BLUE), ("Pull requests", prs, ORANGE),
                ("Other", max(total - commits - prs, 0), AQUA)]
        tail = " (%s commits, %s pull requests), most of them in private client and company repositories." % (
            f"{commits:,}", f"{prs:,}")
    else:
        rows = [("Private and company repos", private, BLUE), ("Public repos", max(total - private, 0), AQUA)]
        tail = ", %s of them in private client and company repositories." % f"{private:,}"
    return total, [r for r in rows if r[1] > 0], tail


def svg(total, rows):
    cx, cy, r, w = 92, 84, 50, 18
    circ = 2 * math.pi * r
    gap = 2 if len(rows) > 1 else 0
    s = sum(v for _, v, _ in rows) or 1
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="495" height="165" viewBox="0 0 495 165" role="img" '
           'aria-label="Contributions in the last year: %s">' % ", ".join("%s %s" % (l, f"{v:,}") for l, v, _ in rows),
           '<rect width="495" height="165" rx="6" fill="%s"/>' % SURFACE,
           '<g font-family="Segoe UI, Ubuntu, Helvetica, Arial, sans-serif">']
    lens = [max(v / s * circ, 6) for _, v, _ in rows]          # keep small slices visible
    scale = circ / sum(lens)
    start = 0.0
    for (label, v, color), ln in zip(rows, lens):
        ln *= scale
        out.append('<circle cx="%d" cy="%d" r="%d" fill="none" stroke="%s" stroke-width="%d" '
                   'stroke-dasharray="%.2f %.2f" stroke-dashoffset="%.2f" transform="rotate(-90 %d %d)"/>'
                   % (cx, cy, r, color, w, max(ln - gap, 1), circ - max(ln - gap, 1), -start, cx, cy))
        start += ln
    out.append('<text x="%d" y="%d" text-anchor="middle" font-size="22" font-weight="600" fill="%s">%s</text>'
               % (cx, cy + 3, INK, f"{total:,}"))
    out.append('<text x="%d" y="%d" text-anchor="middle" font-size="10" fill="%s">last year</text>' % (cx, cy + 18, MUTED))
    out.append('<text x="190" y="38" font-size="14" font-weight="600" fill="%s">Contributions, last 12 months</text>' % INK)
    y = 68
    for label, v, color in rows:
        out.append('<rect x="190" y="%d" width="10" height="10" rx="2" fill="%s"/>' % (y - 9, color))
        out.append('<text x="208" y="%d" font-size="13" fill="%s">%s</text>' % (y, INK, label))
        out.append('<text x="470" y="%d" font-size="13" text-anchor="end" fill="%s">%s'
                   '<tspan fill="%s">  %d%%</tspan></text>' % (y, INK, f"{v:,}", MUTED, round(v * 100 / s)))
        y += 26
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


def main():
    total, rows, tail = parts(fetch())
    if total <= 0:
        raise SystemExit("no contributions returned; leaving files as they are")
    line = "**%s contributions in the last year**%s" % (f"{total:,}", tail)
    path = os.path.join(HERE, "README.md")
    text = open(path, encoding="utf-8").read()
    new, n = re.subn(r"(<!--stats:start-->).*?(<!--stats:end-->)", lambda m: m.group(1) + line + m.group(2), text, flags=re.S)
    if n != 1:
        raise SystemExit("stats markers not found in README.md")
    open(path, "w", encoding="utf-8", newline="\n").write(new)
    open(os.path.join(HERE, "stats.svg"), "w", encoding="utf-8", newline="\n").write(svg(total, rows))
    print(line)


if __name__ == "__main__":
    main()
