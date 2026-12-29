"""Keeps one Discord message in #projects updated with every app and its newest version."""
import json
import os
import sys
import urllib.error
import urllib.request

from stats import COMPONENTS_V2, SF_USER, UA, app_name, fetch

INTRO = "# 🪁 Kite Software — Projects\nFast, portable Windows tools built in Rust. No installers, low RAM, verified updates."
OUTRO = "Every release ships with SHA256SUMS.txt · Updates come straight from SourceForge"
GITHUB = "https://github.com/"


def newest_version(repo):
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest", headers={"User-Agent": UA})
    if token := os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["tag_name"]


def build_payload(projects, version=newest_version):
    """`projects` are SourceForge projects. Name, text, icon and links all come from there, so a new app needs no change here."""
    cards = []
    for p in sorted(projects, key=lambda p: p["creation_date"]):
        slug, home = p["shortname"], (p["external_homepage"] or "").rstrip("/")
        repo = home.removeprefix(GITHUB) if home.startswith(GITHUB) else None
        name = repo.split("/")[-1] if repo else app_name(slug, p["name"])
        about = "\n".join((p["short_description"] or p["summary"] or "").replace("\r", "").split("\n\n")[:2])
        links = [("Download", f"https://sourceforge.net/projects/{slug}/files/latest/download")]
        if repo:
            links.append(("GitHub", home))
        cards.append({"type": 17, "accent_color": 0x4F46E5, "components": [
            {"type": 9, "components": [{"type": 10, "content": f"### {name} {version(repo) if repo else ''}".strip() + f"\n{about[:800]}"}],
             "accessory": {"type": 11, "media": {"url": f"https://sourceforge.net/p/{slug}/icon?w=128"}, "description": f"{name} icon"}},
            {"type": 1, "components": [{"type": 2, "style": 5, "label": label, "url": url} for label, url in links]},
        ]})
    return {
        "flags": COMPONENTS_V2,
        "components": [{"type": 10, "content": INTRO}, *cards, {"type": 10, "content": f"-# {OUTRO}"}],
        "allowed_mentions": {"parse": []},
    }


def main():
    found = json.loads(fetch(f"https://sourceforge.net/rest/u/{SF_USER}/profile"))["projects"]
    projects = [json.loads(fetch("https://sourceforge.net/rest/p/" + p["url"].strip("/").split("/")[-1])) for p in found]
    if not projects:
        sys.exit("SourceForge returned no projects")  # keep the last good message
    payload = build_payload(projects)
    if "--preview" in sys.argv:
        print(json.dumps(payload, indent=1, ensure_ascii=False))
        return
    hook, message = os.environ["DISCORD_PROJECTS_WEBHOOK"].strip(), os.environ.get("PROJECTS_MESSAGE_ID", "").strip()
    try:
        if message:
            fetch(f"{hook}/messages/{message}?with_components=true", "PATCH", json.dumps(payload).encode())
        else:
            sent = fetch(f"{hook}?wait=true&with_components=true", "POST", json.dumps(payload).encode())
            print("PROJECTS_MESSAGE_ID=" + json.loads(sent)["id"])
    except urllib.error.HTTPError as e:
        # Never print the URL: it contains the webhook token.
        sys.exit(f"Discord returned HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")


if __name__ == "__main__":
    main()
