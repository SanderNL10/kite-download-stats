import datetime as dt

from card import BAR, card_html, short
from stats import app_name, build_payload, multipart, summarize

today = dt.date(2026, 12, 29)
s = summarize({"total": 16, "downloads": [["2026-12-22 00:00:00", 9], ["2026-12-23 00:00:00", 5], ["2026-12-29 00:00:00", 2]],
               "countries": [["Chile", 0], ["A <b>", 4], *([f"Land {i}", 1] for i in range(5)), ["Netherlands", 9]]}, today)
assert (s["total"], s["week"], len(s["days"])) == (16, 7, 30)
rows = [{"name": f"App <{i}>", "summary": "", "url": "https://x", "icon": None, **s} for i in range(6)]
p = build_payload(rows, dt.datetime(2026, 12, 29, tzinfo=dt.timezone.utc))
assert [c["type"] for c in p["components"]] == [10, *[12, 1] * 6, 10]
assert "96 downloads" in p["components"][0]["content"] and "Netherlands 9, A <b> 4" in str(p)
body, _ = multipart(p, [b"PNG%d" % i for i in range(6)])
assert all(f'name="files[{i}]"; filename="stats-{i}.png"'.encode() in body and b"PNG%d" % i in body for i in range(6))
page = card_html(rows[0])
assert "App &lt;0&gt;" in page and ">16<" in page
# The numbers of the days, every date, both months, and the largest countries first.
# The full height is the total of 16: 9 new, then 9 old with 5 new, and a last bar that fills it.
unit = BAR / 16
assert f"<b>9</b><i style=height:{9 * unit:.1f}px></i></div>" in page
assert f"<b>5</b><i style=height:{5 * unit:.1f}px></i><u style=height:{9 * unit:.1f}px>" in page
assert f"<b>2</b><i style=height:{2 * unit:.1f}px></i><u style=height:{14 * unit:.1f}px>" in page
assert all(f"<span>{d}</span>" in page for d in range(1, 31)) and "December 2026" in page
assert page.index("Netherlands") < page.index("A &lt;b&gt;") and "Land 4" not in page and "Chile" not in page and "7 countries in total" in page
assert [short(n) for n in (7, 999, 1234, 9960, 25000)] == ["7", "999", "1.2k", "10k", "25k"]
empty = {"total": 0, "downloads": []}
assert "No downloads yet" in card_html({**rows[0], **summarize(empty, today)})
assert app_name("loft", "File Manager - Loft") == "Loft"
assert app_name("squashly", "Media Compressor - Squashly") == "Squashly"
assert app_name("passgen-win", "PassGen Password Generator") == "PassGen"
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
