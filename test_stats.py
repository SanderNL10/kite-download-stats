import datetime as dt

from card import card_html
from stats import app_name, build_payload, summarize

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
assert app_name("loft", "File Manager - Loft") == "Loft"
assert app_name("relay", "Relay - Auto Clicker & Macro Recorder") == "Relay"

# A new project without files answers with a web page. The other apps must stay on the card.
import json
import stats

answers = {"profile": json.dumps({"projects": [{"url": "/p/new/", "name": "New", "summary": ""}, {"url": "/p/relay/", "name": "Relay - x", "summary": ""}]}),
           "/new/files": "<html>", "/relay/files": json.dumps({"total": 3, "downloads": []}), "icon": "x"}
stats.fetch = lambda url, *_: next(v for k, v in answers.items() if k in url).encode()
assert [r["name"] for r in stats.collect(today)] == ["Relay"]
print("ok")

from announce import build

post = build("Loft", "1.0.0", "One\\nTwo", "loft", "SanderNL10/Loft")
assert post["embeds"][0]["description"] == "One\nTwo"
assert [b["url"] for b in post["components"][0]["components"]] == [
    "https://sourceforge.net/projects/loft/", "https://github.com/SanderNL10/Loft/releases/tag/v1.0.0"]

import projects

base = {"summary": "Short", "short_description": "One.\r\n\r\nTwo.\r\n\r\nThree.", "external_homepage": None}
p = projects.build_payload([
    {**base, "shortname": "b", "name": "B App - x", "creation_date": "2026-02-01", "short_description": ""},
    {**base, "shortname": "a-win", "name": "A Long Title", "creation_date": "2026-01-01", "external_homepage": "https://github.com/me/A"},
], lambda repo: "v9.9" if repo == "me/A" else 1 / 0)
cards = p["components"][1:-1]
assert [c["components"][0]["components"][0]["content"] for c in cards] == ["### A v9.9\nOne.\nTwo.", "### B App\nShort"]
assert [len(c["components"][1]["components"]) for c in cards] == [2, 1]
