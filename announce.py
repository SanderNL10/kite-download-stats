"""Posts one release message to the project updates channel. Run by the "Announce a release" workflow."""
import json
import os
import sys
import urllib.error
import urllib.request

from stats import webhook


def build(name, version, summary, slug, repo):
    links = [("Download", f"https://sourceforge.net/projects/{slug}/"), ("GitHub", f"https://github.com/{repo}/releases/tag/v{version}")]
    return {
        "embeds": [{
            "title": f"{name} {version}",
            "url": links[0][1],
            "description": summary.replace("\\n", "\n")[:2000],
            "color": 0x4F46E5,
            "thumbnail": {"url": f"https://sourceforge.net/p/{slug}/icon?w=128"},
        }],
        "components": [{"type": 1, "components": [{"type": 2, "style": 5, "label": label, "url": url} for label, url in links]}],
        "allowed_mentions": {"parse": []},
    }


def main():
    payload = build(*(os.environ[k] for k in ("NAME", "VERSION", "SUMMARY", "SLUG", "REPO")))
    hook = webhook("DISCORD_UPDATES_WEBHOOK")
    req = urllib.request.Request(
        f"{hook}?wait=true&with_components=true", json.dumps(payload).encode(),
        {"User-Agent": "KiteStats/1.0", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print("posted", json.load(r)["id"])
    except urllib.error.HTTPError as e:
        # Never print the URL: it contains the webhook token.
        sys.exit(f"Discord returned HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")


if __name__ == "__main__":
    main()
