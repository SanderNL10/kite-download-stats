"""Renders the stats card as a PNG with headless Chrome."""
import base64
import html
import os
import pathlib
import shutil
import subprocess
import tempfile

WIDTH = 1200
CSS = """
*{box-sizing:border-box;margin:0}
body{width:1200px;background:#111113;color:#fff;font-family:Inter,'Segoe UI','Liberation Sans',sans-serif;padding:56px}
.head{display:flex;justify-content:space-between;align-items:flex-end;padding-bottom:44px}
.head h1{font-size:46px;font-weight:700;letter-spacing:-1px}
.head p{font-size:28px;color:#c9c9cf;margin-top:10px}
.sum{text-align:right}.sum b{display:block;font-size:112px;line-height:.9;font-weight:800;letter-spacing:-5px}
.sum span{font-size:28px;color:#c9c9cf;display:block;margin-top:18px}
.row{height:400px;padding:36px 40px;background:#1b1b1f;border-radius:28px;margin-top:24px}
.top{display:flex;align-items:center;gap:26px;height:118px}
.icon{width:92px;height:92px;border-radius:20px;flex:none;background:#2a2a30;display:grid;place-items:center;font-size:44px;font-weight:700}
.name{flex:1;min-width:0}
.name h2{font-size:40px;font-weight:700;letter-spacing:-.8px}
.name p{font-size:25px;color:#c9c9cf;margin-top:6px}
.name h2{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.name p{line-height:1.25;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.nums{display:flex;gap:40px;text-align:right}
.nums b{display:block;font-size:54px;line-height:1;font-weight:700;letter-spacing:-1.5px}
.nums span{font-size:24px;color:#c9c9cf;display:block;margin-top:10px}
.chart{display:flex;align-items:flex-end;gap:6px;height:130px;margin-top:32px;border-bottom:2px solid #3a3a42}
.chart i{flex:1;background:#8478ff;border-radius:4px 4px 0 0}
.axis{display:flex;justify-content:space-between;font-size:24px;color:#c9c9cf;margin-top:14px}
"""


def row_html(r, peak):
    icon = f'<img class="icon" src="{r["icon"]}">' if r["icon"] else f'<div class="icon">{html.escape(r["name"][0])}</div>'
    # Every project shares one scale, so bar heights compare across rows.
    bars = "".join(f'<i style="height:{100 * n / peak:.1f}%"></i>' for _, n in r["days"])
    first, last = r["days"][0][0], r["days"][-1][0]
    best = max(n for _, n in r["days"])
    return f"""<div class="row"><div class="top">{icon}
<div class="name"><h2>{html.escape(r["name"])}</h2><p>{html.escape(r["summary"])}</p></div>
<div class="nums"><div><b>{r["total"]:,}</b><span>total</span></div><div><b>{r["week"]:,}</b><span>last 7 days</span></div></div></div>
<div class="chart">{bars}</div>
<div class="axis"><span>{first:%b} {first.day}</span><span>Daily downloads, best day {best:,}</span><span>{last:%b} {last.day}</span></div></div>"""


def card_html(rows):
    peak = max([n for r in rows for _, n in r["days"]] + [1])
    total = sum(r["total"] for r in rows)
    return f"""<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src data:">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400..800&display=block">
<style>{CSS}</style><div class="head"><div><h1>Kite Software</h1><p>Downloads on SourceForge</p></div>
<div class="sum"><b>{total:,}</b><span>total downloads</span></div></div>{"".join(row_html(r, peak) for r in rows)}"""


def data_uri(png):
    return "data:image/png;base64," + base64.b64encode(png).decode()


def render(rows):
    chrome = next(filter(None, map(shutil.which, ("google-chrome", "chrome", "chromium"))), None)
    if not chrome:
        chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    # Top padding and header 253, 424 per row, bottom padding 56, matching the CSS above.
    height = 309 + 424 * len(rows)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page, out = pathlib.Path(tmp, "card.html"), pathlib.Path(tmp, "card.png")
        page.write_text(card_html(rows), encoding="utf-8")
        subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/profile",
             f"--window-size={WIDTH},{height}", "--virtual-time-budget=8000", f"--screenshot={out}", page.as_uri()],
            check=True, timeout=90, capture_output=True,
            # The browser has no use for the webhook secret.
            env={k: v for k, v in os.environ.items() if k != "DISCORD_WEBHOOK"},
        )
        return out.read_bytes()
