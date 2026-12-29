"""Keeps one Discord message with every app current: `lists.py projects` or `lists.py downloads`.

Names, texts, icons, versions and links come from SourceForge and GitHub, so a new app needs no change here.
"""
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

from card import data_uri
from stats import COMPONENTS_V2, SF_USER, UA, app_name, fetch

INTRO = {
    "projects": "# 🪁 Kite Software — Projects\nFast, portable Windows tools built in Rust. No installers, low RAM, verified updates.",
    "downloads": "# 📥 Downloads\nThe newest version of every app. Portable, no installer.",
}
OUTRO = "Every release ships with SHA256SUMS.txt · Updates come straight from SourceForge"
GITHUB = "https://github.com/"


def newest_release(repo):
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest", headers={"User-Agent": UA})
    if token := os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def build_payload(kind, projects, release=newest_release):
    cards = []
    for p in sorted(projects, key=lambda p: p["creation_date"]):
        slug, home = p["shortname"], (p["external_homepage"] or "").rstrip("/")
        repo = home.removeprefix(GITHUB) if home.startswith(GITHUB) else None
        latest = release(repo) if repo else {"tag_name": "", "assets": []}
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
        cards.append({"type": 17, "accent_color": 0x4F46E5, "components": [
            {"type": 9, "components": [{"type": 10, "content": f"### {name} {latest['tag_name']}".strip() + f"\n{about[:800]}"}],
             "accessory": {"type": 11, "media": {"url": f"https://sourceforge.net/p/{slug}/icon?w=128"}, "description": f"{name} icon"}},
            {"type": 1, "components": [{"type": 2, "style": 5, "label": label, "url": url} for label, url in links]},
        ]})
    return {
        "flags": COMPONENTS_V2,
        "components": [{"type": 10, "content": INTRO[kind]}, *cards, {"type": 10, "content": f"-# {OUTRO}"}],
        "allowed_mentions": {"parse": []},
    }


def main():
    kind = sys.argv[1]
    found = json.loads(fetch(f"https://sourceforge.net/rest/u/{SF_USER}/profile"))["projects"]
    projects = [json.loads(fetch("https://sourceforge.net/rest/p/" + p["url"].strip("/").split("/")[-1])) for p in found]
    if not projects:
        sys.exit("SourceForge returned no projects")  # keep the last good message
    payload = build_payload(kind, projects)
    if "--preview" in sys.argv:
        print(json.dumps(payload, indent=1, ensure_ascii=False))
        return
    hook, message = os.environ["WEBHOOK"].strip(), os.environ.get("MESSAGE_ID", "").strip()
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
