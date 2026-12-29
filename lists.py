"""Keeps one Discord message with every app current: `lists.py projects` or `lists.py downloads`.

Names, texts, icons, versions and links come from SourceForge and GitHub, so a new app only needs its slug in APPS in stats.py.
"""
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

from card import data_uri
from stats import COMPONENTS_V2, UA, app_name, fetch, message_id, own_projects, webhook

INTRO = {
    "projects": "# 🪁 Kite Software — Projects\nFast, portable Windows tools built in Rust. No installers, low RAM, verified updates.",
    "downloads": "# 📥 Downloads\nThe newest version of every app. Portable, no installer.",
}
OUTRO = "Every release ships with SHA256SUMS.txt · Updates come straight from SourceForge"
OWN_REPO = r"https://github\.com/(SanderNL10/[\w-][\w.-]*)"
NO_RELEASE = {"tag_name": "", "assets": []}
MAX_COMPONENTS, MAX_TEXT = 40, 4000  # Discord's limits for one message


def newest_release(repo):
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest", headers={"User-Agent": UA})
    if token := os.environ.get("GITHUB_TOKEN"):
        req.add_unredirected_header("Authorization", f"Bearer {token}")  # never sent on to a redirect target
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        return NO_RELEASE  # one app without a release must not stop the whole list


def card(app, links, about, buttons):
    slug, name, title = app
    text = f"{title}\n{about}"
    if not buttons:
        text += "\n" + " · ".join(f"[{label}]({url})" for label, url in links)
    parts = [{"type": 9, "components": [{"type": 10, "content": text}],
              "accessory": {"type": 11, "media": {"url": f"https://sourceforge.net/p/{slug}/icon?w=128"}, "description": f"{name} icon"}}]
    if buttons:
        parts.append({"type": 1, "components": [{"type": 2, "style": 5, "label": label, "url": url} for label, url in links]})
    return {"type": 17, "accent_color": 0x4F46E5, "components": parts}


def build_payload(kind, projects, release=newest_release):
    apps = []
    for p in sorted(projects, key=lambda p: p["creation_date"]):
        slug, home = p["shortname"], (p["external_homepage"] or "").rstrip("/")
        own = re.fullmatch(OWN_REPO, home, re.ASCII | re.IGNORECASE)
        repo = own and own[1]
        latest = release(repo) if repo else NO_RELEASE
        name = repo.split("/")[-1] if repo else app_name(slug, p["name"])
        about = p["summary"] or ""
        links = [("Download", f"https://sourceforge.net/projects/{slug}/files/latest/download")]
        if kind == "projects":
            about = "\n".join((p["short_description"] or about).replace("\r", "").split("\n\n")[:2])
        else:
            arm = any("arm64" in a["name"].lower() for a in latest["assets"])
            links.append(("ARM64 and older versions" if arm else "Older versions", f"https://sourceforge.net/projects/{slug}/files/"))
        if repo:
            links.append(("GitHub", home))
        apps.append(((slug, name, f"### {name} {latest['tag_name']}".strip()), links, about))
    # A card is 5 components plus its buttons. When that is too much, links in the text bring it down to 4.
    # shortcut: 9 apps per message, split over a second message when there are more.
    buttons = 2 + sum(5 + len(links) for _, links, _ in apps) <= MAX_COMPONENTS
    if not buttons and 2 + 4 * len(apps) > MAX_COMPONENTS:
        sys.exit(f"{len(apps)} apps do not fit in one Discord message")
    fixed = len(INTRO[kind]) + len(f"-# {OUTRO}") + sum(len(card(app, links, "", buttons)["components"][0]["components"][0]["content"]) for app, links, _ in apps)
    room = max(0, min(800, (MAX_TEXT - fixed) // max(1, len(apps))))
    cards = [card(app, links, about[:room], buttons) for app, links, about in apps]
    return {
        "flags": COMPONENTS_V2,
        "components": [{"type": 10, "content": INTRO[kind]}, *cards, {"type": 10, "content": f"-# {OUTRO}"}],
        "allowed_mentions": {"parse": []},
    }


def main():
    kind = sys.argv[1]
    projects = [json.loads(fetch(f"https://sourceforge.net/rest/p/{slug}")) for slug, _ in own_projects()]
    if not projects:
        sys.exit("SourceForge returned no projects")  # keep the last good message
    payload = build_payload(kind, projects)
    if "--preview" in sys.argv:
        print(json.dumps(payload, indent=1, ensure_ascii=False))
        return
    hook, message = webhook("WEBHOOK"), message_id()
    try:
        if message:
            fetch(f"{hook}/messages/{message}?with_components=true", "PATCH", json.dumps(payload).encode())
        else:
            look = {"name": "Kite Software", "avatar": data_uri(pathlib.Path("logo.png").read_bytes())}
            fetch(hook, "PATCH", json.dumps(look).encode())
            sent = fetch(f"{hook}?wait=true&with_components=true", "POST", json.dumps(payload).encode())
            print("MESSAGE_ID=" + json.loads(sent)["id"])
    except urllib.error.HTTPError as e:
        # Never print the URL: it contains the webhook token.
        sys.exit(f"Discord returned HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")


if __name__ == "__main__":
    main()
