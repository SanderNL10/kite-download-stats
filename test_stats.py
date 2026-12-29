import datetime as dt

from card import card_html
from stats import build_payload, live_description, mark_new, summarize

today = dt.date(2026, 12, 29)
s = summarize({"total": 16, "downloads": [["2026-12-22 00:00:00", 9], ["2026-12-23 00:00:00", 5], ["2026-12-29 00:00:00", 2]]}, today)
assert (s["total"], s["week"], len(s["days"])) == (16, 7, 30)
rows = [{"name": f"App <{i}>", "summary": "", "url": "https://x", "icon": None, **s} for i in range(6)]
p = build_payload(rows, dt.datetime(2026, 12, 29, tzinfo=dt.timezone.utc), "stats.png")
# The totals written into one message are read back by the next run.
rows[1]["total"] += 1200
mark_new(rows, live_description(p))
assert [r["new"] for r in rows] == [0, 1200, 0, 0, 0, 0]
assert card_html(rows).count(" new</span>") == 1 and 'class="row lit"' in card_html(rows, lit=True)
mark_new(rows, "")
assert not any(r["new"] for r in rows)
rows[1]["total"] -= 1200
assert [len(c["components"]) for c in p["components"] if c["type"] == 1] == [5, 1]
page = card_html(rows)
assert "App &lt;0&gt;" in page and ">96<" in page
empty = {"total": 0, "downloads": []}
assert "height:0.0%" in card_html([{**rows[0], **summarize(empty, today)}])
print("ok")
