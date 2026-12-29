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
# Anyone can add the user to their project, so a slug outside APPS must never be posted.
import json
import stats

answers = {"profile": json.dumps({"projects": [{"url": "/p/stranger/", "name": "Not mine", "summary": ""}, {"url": "/p/loft/", "name": "New", "summary": ""}, {"url": "/p/relay/", "name": "Relay - x", "summary": ""}]}),
           "/loft/files": "<html>", "/stranger/files": json.dumps({"total": 9, "downloads": []}), "/relay/files": json.dumps({"total": 3, "downloads": []}), "icon": "x"}
stats.fetch = lambda url, *_: next(v for k, v in answers.items() if k in url).encode()
assert [r["name"] for r in stats.collect(today)] == ["Relay"]
print("ok")

from announce import build

post = build("Loft", "1.0.0", "One\\nTwo", "loft", "SanderNL10/Loft")
assert post["embeds"][0]["description"] == "One\nTwo"
assert [b["url"] for b in post["components"][0]["components"]] == [
    "https://sourceforge.net/projects/loft/", "https://github.com/SanderNL10/Loft/releases/tag/v1.0.0"]

import lists

base = {"summary": "Short", "short_description": "One.\r\n\r\nTwo.\r\n\r\nThree.", "external_homepage": None}
apps = [
    {**base, "shortname": "b", "name": "B App - x", "creation_date": "2026-02-01", "short_description": ""},
    {**base, "shortname": "a-win", "name": "A Long Title", "creation_date": "2026-01-01", "external_homepage": "https://github.com/SanderNL10/A"},
]
found = {"SanderNL10/A": {"tag_name": "v9.9", "assets": [{"name": "A-arm64.exe"}]}}
text = lambda c: c["components"][0]["components"][0]["content"]
labels = lambda c: [b["label"] for b in c["components"][1]["components"]]
cards = lists.build_payload("projects", apps, found.__getitem__)["components"][1:-1]
assert [text(c) for c in cards] == ["### A v9.9\nOne.\nTwo.", "### B App\nShort"]
cards = lists.build_payload("downloads", apps, found.__getitem__)["components"][1:-1]
assert [text(c) for c in cards] == ["### A v9.9\nShort", "### B App\nShort"]
assert [labels(c) for c in cards] == [["Download", "ARM64 and older versions", "GitHub"], ["Download", "Older versions"]]

# Only the owner's repositories may be linked or asked for.
for home in ("https://github.com/stranger/malware", "https://github.com/../rate_limit#", "https://github.com/SanderNL10/..", "https://github.com/SanderNL10/A?x", "https://github.com.evil.example/SanderNL10/A"):
    card = lists.build_payload("projects", [{**apps[1], "external_homepage": home}], found.__getitem__)["components"][1]
    assert labels(card) == ["Download"], home

# A malformed webhook or message id must stop without showing its value.
import os

good = "https://discord.com/api/webhooks/123/FAKE-token_1"
os.environ["HOOK"] = f" {good}\n"
assert stats.webhook("HOOK") == good
for name, check, bad in [
    *(("HOOK", lambda: stats.webhook("HOOK"), b) for b in ("", "FAKE", good + " x", good + "\n" + good, good.replace("FAKE", "FA KE"), good.replace("discord.com", "evil.example"))),
    ("MESSAGE_ID", stats.message_id, "12 FAKE"),
]:
    os.environ[name] = bad
    try:
        check()
    except SystemExit as e:
        assert "FAKE" not in str(e)
    else:
        raise AssertionError(f"accepted {bad!r}")
assert p["allowed_mentions"] == {"parse": []}
print("security ok")

# Every number of apps up to 9 must stay inside Discord's limits, with every link kept.
def size(parts):
    return sum(1 + size(c.get("components", [])) + ("accessory" in c) for c in parts)


def texts(parts):
    return "".join(c.get("content", "") + texts(c.get("components", [])) for c in parts)


for kind in ("projects", "downloads"):
    for n in range(1, 10):
        many = [{**apps[1], "shortname": f"a-rather-long-name-{i}", "summary": "x" * 900, "short_description": "x" * 2000} for i in range(n)]
        parts = lists.build_payload(kind, many, found.__getitem__)["components"]
        assert size(parts) <= 40 and len(texts(parts)) <= 4000, (kind, n, size(parts), len(texts(parts)))
        assert len(parts) == n + 2 and all(f"a-rather-long-name-{i}/files/latest/download" in str(parts) for i in range(n))
print("limits ok")
