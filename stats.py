"""Keeps one Discord message updated with SourceForge download counts."""
import datetime as dt
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
import uuid

from card import data_uri, render

SF_USER = "sandernl10"
# SourceForge lets anyone add this user to their project, so only these are ever posted. Add new apps here.
APPS = {"relay", "passgen-win", "loft", "squashly"}
UA = "KiteStats/1.0"
COMPONENTS_V2 = 1 << 15
# SourceForge titles that are not just the app name.
NAMES = {"loft": "Loft", "passgen-win": "PassGen", "squashly": "Squashly"}


def fetch(url, method="GET", body=None, content_type="application/json"):
    req = urllib.request.Request(url, body, {"User-Agent": UA, "Content-Type": content_type}, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def webhook(name):
    url = os.environ.get(name, "").strip().rstrip("/")
    # urllib errors for a malformed URL print the token to the public log, so stop before the request.
    if not re.fullmatch(r"https://((canary|ptb)\.)?discord(app)?\.com/api(/v\d+)?/webhooks/\d+/[\w-]+", url, re.ASCII):
        sys.exit(f"{name} is not a Discord webhook URL")
    return url


def message_id():
    message = os.environ.get("MESSAGE_ID", "").strip()
    if message and not re.fullmatch(r"\d+", message, re.ASCII):
        sys.exit("MESSAGE_ID is not a Discord message id")
    return message


def own_projects():
    found = json.loads(fetch(f"https://sourceforge.net/rest/u/{SF_USER}/profile"))["projects"]
    return [(slug, p) for p in found if (slug := p["url"].strip("/").split("/")[-1]) in APPS]


def summarize(stats, today):
    counts = {d[:10]: n for d, n in stats["downloads"]}
    dates = [today - dt.timedelta(days=i) for i in range(29, -1, -1)]
    days = [(d, counts.get(str(d), 0)) for d in dates]
    return {"total": stats["total"], "week": sum(n for _, n in days[-7:]), "days": days,
            "countries": sorted(((c, n) for c, n in stats.get("countries") or [] if n > 0), key=lambda c: -c[1])}


def app_name(slug, title):
    return NAMES.get(slug) or title.split(" - ")[0]


def collect(today):
    rows = []
    for slug, p in own_projects():
        raw = fetch(f"https://sourceforge.net/projects/{slug}/files/stats/json?start_date=2026-01-01&end_date={today}")
        try:
            stats = json.loads(raw)
        except ValueError:
            print(f"{slug} has no statistics yet, skipped")  # a new project without files answers with a web page
            continue
        try:
            icon = data_uri(fetch(f"https://sourceforge.net/p/{slug}/icon?w=128"))
        except urllib.error.HTTPError:
            icon = None  # project without an icon: the card shows its first letter
        rows.append({
            "name": app_name(slug, p["name"]),
            "summary": p["summary"] or "",
            "url": f"https://sourceforge.net/projects/{slug}/",
            "icon": icon,
            **summarize(stats, today),
        })
    if not rows:
        sys.exit("SourceForge returned no statistics")  # keep the last good card
    return sorted(rows, key=lambda r: -r["total"])


def file_name(i):
    return f"stats-{i}.png"


def build_payload(rows, now):
    cards = []
    # shortcut: 10 apps, the most files one Discord message can have. Split over a second message when there are more.
    for i, r in enumerate(rows):
        places = ", ".join(f"{name} {n:,}" for name, n in r["countries"][:5]) or "none yet"
        alt = f"{r['name']}: {r['total']:,} total, {r['week']:,} in the last 7 days. Top countries: {places}"
        cards += [
            {"type": 12, "items": [{"media": {"url": f"attachment://{file_name(i)}"}, "description": alt[:1024]}]},
            {"type": 1, "components": [{"type": 2, "style": 5, "label": f"Download {r['name']}"[:80], "url": r["url"]}]},
        ]
    total, week = sum(r["total"] for r in rows), sum(r["week"] for r in rows)
    return {
        "flags": COMPONENTS_V2,
        "components": [
            {"type": 10, "content": f"# {total:,} downloads\nKite Software on SourceForge, {week:,} in the last 7 days"},
            *cards,
            {"type": 10, "content": f"Updated <t:{int(now.timestamp())}:R>"},
        ],
        "attachments": [{"id": i, "filename": file_name(i)} for i in range(len(rows))],
        "allowed_mentions": {"parse": []},
    }


def multipart(payload, pngs):
    b = uuid.uuid4().hex
    body = (
        f'--{b}\r\nContent-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json\r\n\r\n'
        f"{json.dumps(payload)}\r\n"
    ).encode()
    for i, png in enumerate(pngs):
        head = f'--{b}\r\nContent-Disposition: form-data; name="files[{i}]"; filename="{file_name(i)}"\r\nContent-Type: image/png\r\n\r\n'
        body += head.encode() + png + b"\r\n"
    body += f"--{b}--\r\n".encode()
    return body, f"multipart/form-data; boundary={b}"


def main():
    now = dt.datetime.now(dt.timezone.utc)
    rows = collect(now.date())
    pngs = [render(r) for r in rows]
    if "--preview" in sys.argv:
        for i, png in enumerate(pngs):
            pathlib.Path(f"preview-{i}.png").write_bytes(png)
        return
    hook, message = webhook("DISCORD_WEBHOOK"), message_id()
    payload = build_payload(rows, now)
    if message:
        payload["embeds"] = None  # Discord rejects components while the old embed is still there
    body, ctype = multipart(payload, pngs)
    try:
        if message:
            fetch(f"{hook}/messages/{message}?with_components=true", "PATCH", body, ctype)
        else:
            sent = fetch(f"{hook}?wait=true&with_components=true", "POST", body, ctype)
            print("MESSAGE_ID=" + json.loads(sent)["id"])
    except urllib.error.HTTPError as e:
        # Never print the URL: it contains the webhook token.
        sys.exit(f"Discord returned HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")


if __name__ == "__main__":
    main()
