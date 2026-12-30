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
body{width:1400px;height:890px;background:#1b1b1f;color:#fff;font-family:Inter,'Segoe UI','Liberation Sans',sans-serif;padding:44px 48px;overflow:hidden}
.top{display:flex;align-items:center;gap:28px;height:124px}
.icon{width:116px;height:116px;border-radius:26px;flex:none;background:#2a2a30;display:grid;place-items:center;font-size:56px;font-weight:700}
.name{flex:1;min-width:0}
.name h2{font-size:58px;font-weight:700;letter-spacing:-1.4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.name p{font-size:28px;line-height:1.25;color:#c9c9cf;margin-top:4px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.nums{display:flex;gap:44px;text-align:right}
.nums b{display:block;font-size:76px;line-height:1;font-weight:700;letter-spacing:-2.5px}
.nums span{font-size:28px;color:#c9c9cf;display:block;margin-top:10px}
.chart{display:flex;height:416px;margin-top:34px}
.day{flex:1;min-width:0;display:flex;flex-direction:column;align-items:center}
.plot{flex:1;width:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;border-bottom:3px solid #4a4a54}
.plot b{font-size:26px;line-height:34px;font-weight:700;letter-spacing:-.5px;white-space:nowrap}
.plot i{width:74%;min-height:5px;background:#8478ff;border-radius:7px 7px 0 0}
.day span{font-size:25px;line-height:36px;color:#dcdce1;letter-spacing:-.5px}
.months{display:flex;margin-top:2px}
.months span{min-width:0;border-left:3px solid #4a4a54;padding-left:12px;font-size:27px;line-height:32px;font-weight:600;color:#dcdce1;white-space:nowrap;overflow:hidden}
.lands{margin-top:28px;padding-top:24px;border-top:2px solid #34343b}
.lands h3{font-size:28px;font-weight:600;color:#c9c9cf}
.list{display:flex;gap:30px;margin-top:14px}
.land{flex:1;min-width:0;max-width:237px}
.land p{font-size:27px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.land b{font-size:36px;font-weight:700}.land span{font-size:27px;color:#c9c9cf;margin-left:10px}
"""
TOP_COUNTRIES = 5


def short(n):
    """Fits above a bar: 999, 1.2k, 12k."""
    return str(n) if n < 1000 else f"{n / 1000:.1f}k" if n < 9950 else f"{n / 1000:.0f}k"


def chart_html(days):
    peak = max([n for _, n in days] + [1])
    # 316px is what is left for the bar under its number.
    bars = "".join(
        f'<div class="day"><div class="plot">{f"<b>{short(n)}</b><i style=height:{316 * n / peak:.0f}px></i>" if n else ""}</div>'
        f"<span>{d.day}</span></div>" for d, n in days)
    months = {}
    for d, _ in days:
        months[(d.year, d.month)] = months.get((d.year, d.month), 0) + 1
    first = {(d.year, d.month): d for d, _ in reversed(days)}
    # A month with a few days has no room for its full name.
    names = "".join(f'<span style="flex:{n}">{first[m]:{"%B %Y" if n > 6 else "%b" if n > 1 else ""}}</span>' if n > 1
                    else f'<span style="flex:{n}"></span>' for m, n in months.items())
    return f'<div class="chart">{bars}</div><div class="months">{names}</div>'


def countries_html(countries):
    total = sum(n for _, n in countries)
    if not total:
        return '<div class="lands"><h3>No downloads yet</h3></div>'
    top = "".join(f'<div class="land"><p>{html.escape(name)}</p><b>{n:,}</b><span>{100 * n / total:.0f}%</span></div>'
                  for name, n in countries[:TOP_COUNTRIES])
    of = f" of {len(countries)}" if len(countries) > TOP_COUNTRIES else ""
    return f'<div class="lands"><h3>Top countries{of}, all time</h3><div class="list">{top}</div></div>'


def card_html(r):
    icon = f'<img class="icon" src="{r["icon"]}">' if r["icon"] else f'<div class="icon">{html.escape(r["name"][0])}</div>'
    return f"""<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src data:">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400..800&display=block">
<style>{CSS}</style><div class="top">{icon}
<div class="name"><h2>{html.escape(r["name"])}</h2><p>{html.escape(r["summary"])}</p></div>
<div class="nums"><div><b>{r["total"]:,}</b><span>total</span></div><div><b>{r["week"]:,}</b><span>last 7 days</span></div></div></div>
{chart_html(r["days"])}{countries_html(r["countries"])}"""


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
