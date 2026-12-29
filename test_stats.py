import datetime as dt

from card import card_html
from stats import build_payload, summarize

today = dt.date(2026, 12, 29)
s = summarize({"total": 16, "downloads": [["2026-12-22 00:00:00", 9], ["2026-12-23 00:00:00", 5], ["2026-12-29 00:00:00", 2]]}, today)
assert (s["total"], s["week"], len(s["days"])) == (16, 7, 30)
rows = [{"name": f"App <{i}>", "summary": "", "url": "https://x", "icon": None, **s} for i in range(6)]
p = build_payload(rows, dt.datetime(2026, 12, 29, tzinfo=dt.timezone.utc))
assert [len(c["components"]) for c in p["components"] if c["type"] == 1] == [5, 1]
page = card_html(rows)
assert "App &lt;0&gt;" in page and ">96<" in page
empty = {"total": 0, "downloads": []}
assert "height:0.0%" in card_html([{**rows[0], **summarize(empty, today)}])
print("ok")
