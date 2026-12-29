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
APPS = {"relay", "passgen-win", "loft"}
UA = "KiteStats/1.0"
COMPONENTS_V2 = 1 << 15
# SourceForge titles that do not start with the app name.
NAMES = {"loft": "Loft"}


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
    return {"total": stats["total"], "week": sum(n for _, n in days[-7:]), "days": days}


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


def build_payload(rows, now):
    alt = "; ".join(f"{r['name']}: {r['total']:,} total, {r['week']:,} in the last 7 days" for r in rows)
    buttons = [{"type": 2, "style": 5, "label": f"Download {r['name']}"[:80], "url": r["url"]} for r in rows]
    # Discord allows five buttons per row.
    button_rows = [{"type": 1, "components": buttons[i:i + 5]} for i in range(0, len(buttons), 5)]
    return {
        "flags": COMPONENTS_V2,
        "components": [
            {"type": 12, "items": [{"media": {"url": "attachment://stats.png"}, "description": alt[:1024]}]},
            *button_rows,
            {"type": 10, "content": f"Updated <t:{int(now.timestamp())}:R>"},
        ],
        "attachments": [{"id": 0, "filename": "stats.png"}],
        "allowed_mentions": {"parse": []},
    }


def multipart(payload, png):
    b = uuid.uuid4().hex
    body = (
        f'--{b}\r\nContent-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json\r\n\r\n'
        f"{json.dumps(payload)}\r\n"
        f'--{b}\r\nContent-Disposition: form-data; name="files[0]"; filename="stats.png"\r\nContent-Type: image/png\r\n\r\n'
    ).encode() + png + f"\r\n--{b}--\r\n".encode()
    return body, f"multipart/form-data; boundary={b}"


def main():
    now = dt.datetime.now(dt.timezone.utc)
    rows = collect(now.date())
    png = render(rows)
    if "--preview" in sys.argv:
        pathlib.Path("preview.png").write_bytes(png)
        return
    hook, message = webhook("DISCORD_WEBHOOK"), message_id()
    payload = build_payload(rows, now)
    if message:
        payload["embeds"] = None  # Discord rejects components while the old embed is still there
    body, ctype = multipart(payload, png)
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
