"""Keeps one Discord message updated with SourceForge download counts."""
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request

SF_USER = "sandernl10"
UA = "KiteStats/1.0"


def request(url, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url, data, {"User-Agent": UA, "Content-Type": "application/json"}, method=method
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def summarize(stats, today):
    days = {d[:10]: n for d, n in stats["downloads"]}
    week = {str(today - dt.timedelta(days=i)) for i in range(7)}
    return {
        "total": stats["total"],
        "week": sum(n for d, n in days.items() if d in week),
        "today": days.get(str(today), 0),
    }


def build_embed(rows, now):
    fields = [
        {
            "name": f"📦・{r['name']}",
            "value": f"**{r['total']:,}** total\n{r['week']:,} last 7 days\n{r['today']:,} today\n[Download]({r['url']})",
            "inline": True,
        }
        for r in rows
    ]
    return {
        "title": "📊・SourceForge downloads",
        "description": f"**{sum(r['total'] for r in rows):,}** downloads across all projects\nUpdated <t:{int(now.timestamp())}:R>",
        "color": 0x5046E5,
        "fields": fields[:25],  # Discord allows at most 25 fields
    }


def collect(today):
    rows = []
    for p in request(f"https://sourceforge.net/rest/u/{SF_USER}/profile")["projects"]:
        slug = p["url"].strip("/").split("/")[-1]
        stats = request(
            f"https://sourceforge.net/projects/{slug}/files/stats/json?start_date=2026-01-01&end_date={today}"
        )
        rows.append(
            {"name": p["name"], "url": f"https://sourceforge.net/projects/{slug}/", **summarize(stats, today)}
        )
    return sorted(rows, key=lambda r: -r["total"])


def main():
    now = dt.datetime.now(dt.timezone.utc)
    payload = {"embeds": [build_embed(collect(now.date()), now)]}
    if "--dry-run" in sys.argv:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return
    hook, message = os.environ["DISCORD_WEBHOOK"].strip(), os.environ.get("MESSAGE_ID", "").strip()
    try:
        if message:
            request(f"{hook}/messages/{message}", "PATCH", payload)
        else:
            print("MESSAGE_ID=" + request(f"{hook}?wait=true", "POST", payload)["id"])
    except urllib.error.HTTPError as e:
        # Never print the URL: it contains the webhook token.
        sys.exit(f"Discord returned HTTP {e.code}")


if __name__ == "__main__":
    main()
