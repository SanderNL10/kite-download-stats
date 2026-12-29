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
UA = "KiteStats/1.0"
COMPONENTS_V2 = 1 << 15


def fetch(url, method="GET", body=None, content_type="application/json"):
    req = urllib.request.Request(url, body, {"User-Agent": UA, "Content-Type": content_type}, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def summarize(stats, today):
    counts = {d[:10]: n for d, n in stats["downloads"]}
    dates = [today - dt.timedelta(days=i) for i in range(29, -1, -1)]
    days = [(d, counts.get(str(d), 0)) for d in dates]
    return {"total": stats["total"], "week": sum(n for _, n in days[-7:]), "days": days}


def collect(today):
    rows = []
    for p in json.loads(fetch(f"https://sourceforge.net/rest/u/{SF_USER}/profile"))["projects"]:
        slug = p["url"].strip("/").split("/")[-1]
        stats = json.loads(fetch(
            f"https://sourceforge.net/projects/{slug}/files/stats/json?start_date=2026-01-01&end_date={today}"
        ))
        try:
            icon = data_uri(fetch(f"https://sourceforge.net/p/{slug}/icon?w=128"))
        except urllib.error.HTTPError:
            icon = None  # project without an icon: the card shows its first letter
        rows.append({
            "name": p["name"].split(" - ")[0],
            "summary": p["summary"] or "",
            "url": f"https://sourceforge.net/projects/{slug}/",
            "icon": icon,
            **summarize(stats, today),
        })
    return sorted(rows, key=lambda r: -r["total"])


def mark_new(rows, old_message):
    """Compares with the totals in the image description of the message that is live now."""
    old = {n: int(t.replace(",", "")) for n, t in re.findall(r"(?:^|; )([^;]+?): ([\d,]+) total", old_message)}
    for r in rows:
        r["new"] = max(0, r["total"] - old.get(r["name"], r["total"]))


def live_description(message):
    return next((i["description"] or "" for c in message.get("components", []) for i in c.get("items", [])), "")


def build_payload(rows, now, filename):
    alt = "; ".join(f"{r['name']}: {r['total']:,} total, {r['week']:,} in the last 7 days" for r in rows)
    buttons = [{"type": 2, "style": 5, "label": f"Download {r['name']}"[:80], "url": r["url"]} for r in rows]
    # Discord allows five buttons per row.
    button_rows = [{"type": 1, "components": buttons[i:i + 5]} for i in range(0, len(buttons), 5)]
    return {
        "flags": COMPONENTS_V2,
        "components": [
            {"type": 12, "items": [{"media": {"url": f"attachment://{filename}"}, "description": alt[:1024]}]},
            *button_rows,
            {"type": 10, "content": f"Updated <t:{int(now.timestamp())}:R>"},
        ],
        "attachments": [{"id": 0, "filename": filename}],
    }


def multipart(payload, image):
    b = uuid.uuid4().hex
    body = (
        f'--{b}\r\nContent-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json\r\n\r\n'
        f"{json.dumps(payload)}\r\n"
        f'--{b}\r\nContent-Disposition: form-data; name="files[0]"; filename="{payload["attachments"][0]["filename"]}"\r\nContent-Type: application/octet-stream\r\n\r\n'
    ).encode() + image + f"\r\n--{b}--\r\n".encode()
    return body, f"multipart/form-data; boundary={b}"


def main():
    now = dt.datetime.now(dt.timezone.utc)
    rows = collect(now.date())
    if "--preview" in sys.argv:
        mark_new(rows, f"{rows[0]['name']}: {rows[0]['total'] - 3} total")
        name, image = render(rows)
        pathlib.Path("preview" + pathlib.Path(name).suffix).write_bytes(image)
        return
    hook, message = os.environ["DISCORD_WEBHOOK"].strip(), os.environ.get("MESSAGE_ID", "").strip()
    try:
        live = json.loads(fetch(f"{hook}/messages/{message}")) if message else {}
        mark_new(rows, live_description(live))
        name, image = render(rows)
        body, ctype = multipart(build_payload(rows, now, name), image)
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
