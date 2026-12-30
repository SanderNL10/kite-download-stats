"""Renders one app's download card as a PNG with headless Chrome."""
import base64
import html
import os
import pathlib
import shutil
import subprocess
import tempfile

# Discord shows a picture at most 550x350, so this shape fills that. Text under 25px is unreadable there.
WIDTH, HEIGHT = 1400, 890
CSS = """
*{box-sizing:border-box;margin:0}
body{width:1400px;height:890px;background:#1b1b1f;color:#fff;font-family:Inter,'Segoe UI','Liberation Sans',sans-serif;padding:48px 52px;overflow:hidden}
.top{display:flex;align-items:center;gap:28px;height:112px}
.icon{width:112px;height:112px;border-radius:26px;flex:none;background:#2a2a30;display:grid;place-items:center;font-size:56px;font-weight:700}
.name{flex:1;min-width:0}
.name *,.land p{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.name h2{font-size:60px;line-height:1.15;font-weight:700;letter-spacing:-1.4px}
.name p{font-size:28px;line-height:1.3;color:#c9c9cf}
.total{text-align:right}
.total b{display:block;font-size:92px;line-height:.9;font-weight:700;letter-spacing:-3px}
.total span{font-size:28px;color:#c9c9cf;display:block;margin-top:12px}
.title{display:flex;justify-content:space-between;align-items:baseline;font-size:28px;color:#c9c9cf}
.title h3{font-size:32px;font-weight:600;color:#fff}
.title .week{margin-left:auto}
.title b{color:#fff;font-weight:600}
.chart{display:flex;height:360px;margin-top:16px}
.chart.many b{font-size:21px;letter-spacing:-.8px}
.key::before{content:"";display:inline-block;width:20px;height:20px;border-radius:5px;margin:0 10px 0 28px;background:#3b3852;vertical-align:-2px}
.key.new::before{background:#8f84ff}
.day{flex:1;min-width:0;display:flex;flex-direction:column;align-items:center}
.plot{flex:1;width:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center}
.plot b{font-size:26px;line-height:34px;font-weight:700;letter-spacing:-.5px;white-space:nowrap}
.plot i,.plot u{width:76%;flex:none}
.plot i{background:#8f84ff}.plot u{background:#3b3852}
.plot b+*,.plot :only-child{border-radius:6px 6px 0 0}
.day span{font-size:25px;line-height:36px;margin-top:4px;color:#c9c9cf;letter-spacing:-.5px}
.day.on span{color:#fff;font-weight:600}
.months{display:flex}
.months span{min-width:0;padding-left:8px;font-size:27px;line-height:34px;color:#c9c9cf;white-space:nowrap;overflow:hidden}
.middle{margin-top:42px}.lands{margin-top:34px}
.list{display:flex;gap:28px;margin-top:16px}
.land{flex:1;min-width:0;max-width:237px}
.land p{font-size:28px;line-height:1.3}
.land div{font-size:28px;color:#c9c9cf;line-height:1.3}.land b{color:#fff;font-weight:700;margin-right:10px}
.land em{display:block;height:8px;border-radius:4px;background:#3b3852;margin-top:10px;overflow:hidden}
.land em i{display:block;height:100%;border-radius:4px;background:#8f84ff}
"""
TOP_COUNTRIES = 5
BAR = 286  # what is left in the chart for a bar under its number


def short(n):
    """Fits above a bar: 999, 1.2k, 12k."""
    return str(n) if n < 1000 else f"{n / 1000:.1f}k" if n < 9950 else f"{n / 1000:.0f}k"


def chart_html(days, total):
    """The full height is every download the app has. A bar is the total up to that day, the bright part is that day."""
    recent = sum(n for _, n in days)
    scale = BAR / max(total, recent, 1)
    so_far = max(total - recent, 0)
    bars = ""
    for d, n in days:
        new = f"<b>{short(n)}</b><i style=height:{max(n * scale, 4):.1f}px></i>" if n else ""
        old = f"<u style=height:{so_far * scale:.1f}px></u>" if so_far else ""
        bars += f'<div class="day{" on" if n else ""}"><div class="plot">{new}{old}</div><span>{d.day}</span></div>'
        so_far += n
    months = {}
    for d, _ in days:
        months.setdefault((d.year, d.month), []).append(d)
    # A month with a few days has no room for its full name.
    names = "".join(f'<span style="flex:{len(m)}">{m[0]:{"%B %Y" if len(m) > 6 else "%b"}}</span>' if len(m) > 1
                    else '<span style="flex:1"></span>' for m in months.values())
    # Three digits are wider than a bar.
    many = " many" if max(n for _, n in days) > 99 else ""
    return f'<div class="chart{many}">{bars}</div><div class="months">{names}</div>'


def countries_html(countries):
    total = sum(n for _, n in countries)
    if not total:
        return '<div class="lands title"><h3>No downloads yet</h3></div>'
    top = "".join(f'<div class="land"><p>{html.escape(name)}</p><div><b>{n:,}</b>{100 * n / total:.0f}%</div>'
                  f"<em><i style=width:{100 * n / total:.1f}%></i></em></div>" for name, n in countries[:TOP_COUNTRIES])
    count = "1 country" if len(countries) == 1 else f"{len(countries)} countries"
    return f'<div class="lands"><div class="title"><h3>Top countries</h3><span>{count} in total</span></div><div class="list">{top}</div></div>'


def card_html(r):
    icon = f'<img class="icon" src="{r["icon"]}">' if r["icon"] else f'<div class="icon">{html.escape(r["name"][0])}</div>'
    return f"""<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src data:">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400..800&display=block">
<style>{CSS}</style><div class="top">{icon}
<div class="name"><h2>{html.escape(r["name"])}</h2><p>{html.escape(r["summary"])}</p></div>
<div class="total"><b>{r["total"]:,}</b><span>download{"" if r["total"] == 1 else "s"}</span></div></div>
<div class="middle"><div class="title"><h3>Last 30 days</h3><span class="key new">New that day</span><span class="key">Total so far</span><span class="week"><b>{r["week"]:,}</b> in the last 7 days</span></div>
{chart_html(r["days"], r["total"])}</div>{countries_html(r["countries"])}"""


def data_uri(png):
    return "data:image/png;base64," + base64.b64encode(png).decode()


def render(row):
    chrome = next(filter(None, map(shutil.which, ("google-chrome", "chrome", "chromium"))), None)
    if not chrome:
        chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page, out = pathlib.Path(tmp, "card.html"), pathlib.Path(tmp, "card.png")
        page.write_text(card_html(row), encoding="utf-8")
        subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/profile",
             f"--window-size={WIDTH},{HEIGHT}", "--virtual-time-budget=8000", f"--screenshot={out}", page.as_uri()],
            check=True, timeout=90, capture_output=True,
            # The browser has no use for the webhook secret.
            env={k: v for k, v in os.environ.items() if k != "DISCORD_WEBHOOK"},
        )
        return out.read_bytes()
