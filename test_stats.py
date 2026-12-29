import datetime as dt

from stats import build_embed, summarize

today = dt.date(2026, 12, 29)
s = summarize({"total": 16, "downloads": [["2026-12-22 00:00:00", 9], ["2026-12-23 00:00:00", 5], ["2026-12-29 00:00:00", 2]]}, today)
assert s == {"total": 16, "week": 7, "today": 2}
e = build_embed([{"name": "Relay", "url": "https://x", **s}], dt.datetime(2026, 12, 29, tzinfo=dt.timezone.utc))
assert "**16**" in e["description"] and len(e["fields"]) == 1
print("ok")
