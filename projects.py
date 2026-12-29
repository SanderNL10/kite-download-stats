"""Keeps one Discord message in #projects updated with every app and its newest version."""
import json
import os
import sys
import urllib.error
import urllib.request

from stats import COMPONENTS_V2, SF_USER, UA, app_name, fetch

INTRO = "# 🪁 Kite Software — Projects\nFast, portable Windows tools built in Rust. No installers, low RAM, verified updates."
OUTRO = "Every release ships with SHA256SUMS.txt · Updates come straight from SourceForge"
# Text per SourceForge short name, in the order of the message. An app that is not listed shows its SourceForge summary.
APPS = {
    "relay": {
        "emoji": "⚡", "repo": "SanderNL10/Relay",
        "about": "Fast portable auto clicker & macro recorder for Windows 10/11 (x64 · ARM64).",
        "points": [
            "Uncapped click speed, auto-scroll & background window mode",
            "Macro recorder & editor with safe .relay backups",
            "Optional plugins built in (open the Plugins tab to turn on what you want)",
            "29 languages & SHA-256 verified updates",
        ],
    },
    "passgen-win": {
        "emoji": "🔐", "repo": "SanderNL10/PassGen", "name": "PassGen",
        "about": "Offline password generator & strength checker for Windows.",
        "points": ["Instant offline generation & strength check", "Single portable .exe, zero telemetry"],
    },
    "loft": {
        "emoji": "📁", "repo": "SanderNL10/Loft",
        "about": "Disk space analyzer for Windows 10/11 (x64 · ARM64). See what takes up space and what can go.",
        "points": [
            "Folders by size, a zoomable map, largest files and search",
            "Fast scan for NTFS, and support for FAT32, exFAT, ReFS, USB and network drives",
            "Finds duplicates and large leftovers, and shows which folders grew",
            "Single portable .exe that asks before it removes anything",
        ],
    },
}


def newest_version(repo):
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest", headers={"User-Agent": UA})
    if token := os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["tag_name"]


def build_payload(projects, version=newest_version):
    """`projects` are (slug, title, summary) from SourceForge."""
    order = list(APPS)
    cards = []
    for slug, title, summary in sorted(projects, key=lambda p: order.index(p[0]) if p[0] in APPS else len(order)):
        app = APPS.get(slug, {})
        name = app.get("name") or app_name(slug, title)
        heading = " ".join(filter(None, [app.get("emoji"), name, app.get("repo") and version(app["repo"])]))
        text = "\n".join([f"### {heading}", app.get("about") or summary, *(f"• {p}" for p in app.get("points", []))])
        links = [("Download", f"https://sourceforge.net/projects/{slug}/files/latest/download")]
        if "repo" in app:
            links.append(("GitHub", f"https://github.com/{app['repo']}"))
        cards.append({"type": 17, "accent_color": 0x4F46E5, "components": [
            {"type": 9, "components": [{"type": 10, "content": text[:1000]}],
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
    projects = [(p["url"].strip("/").split("/")[-1], p["name"], p["summary"] or "") for p in found]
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
