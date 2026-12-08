"""Render the two site pages from results/site/data.json (written by strategy.py):
  results/site/Strategies/SectorExhaustionBreadth/index.html          full report
  results/site/Strategies/SectorExhaustionBreadth/status/index.html   what is on now
plus desk_card.json / desk_entry.json used by deploy_site.py for the front page.
"""
import json, pathlib, html
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE = ROOT / "results/site"
BASE = "/Strategies/SectorExhaustionBreadth/"
SUB = "DeMark exhaustion breadth · 11 sector ETFs · 9× leverage"
M = "−"

CSS = """
:root{color-scheme:light;--bg:#ffffff;--panel:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--line:rgba(11,11,11,0.12);--accent:#257de0;--a:#257de0;--b:#f47230;--c:#00a37a;--cash:#8a94a0;--pos:#008a17;--neg:#ec4647;--warn:#d28e05;--font:'IBM Plex Sans',system-ui,sans-serif;--head:'IBM Plex Sans',system-ui,sans-serif;--mono:'IBM Plex Mono',monospace}
body{background:var(--bg);color:var(--ink);font-family:var(--font);line-height:1.5;margin:0}
.wrap{max-width:1080px;margin:0 auto;padding-block:28px 48px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}
h1,h2,h3{font-family:var(--head);text-wrap:balance;line-height:1.15;margin:0}
h1{font-size:30px;font-weight:700;letter-spacing:-0.01em}h2{font-size:1.35rem;margin-top:2.4rem;margin-bottom:.8rem}h3{font-size:1.05rem;margin:1.2rem 0 .5rem}
p,li{max-width:72ch}
.eyebrow{font-size:.75rem;letter-spacing:.08em;text-transform:uppercase;color:var(--ink2);margin-bottom:.4rem}
.lede{font-size:1.05rem;color:var(--ink2);max-width:72ch}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.tile{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:12px 14px;min-width:0}
.tile .k{font-size:.72rem;letter-spacing:.06em;text-transform:uppercase;color:var(--ink2)}.tile .v{font-family:var(--head);font-size:1.5rem;font-weight:700;font-variant-numeric:tabular-nums}.tile .s{font-size:.78rem;color:var(--ink2)}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:14px 16px;margin:12px 0;min-width:0}
.chart{position:relative;height:340px;max-width:100%}.chart.sm{height:200px}
table{border-collapse:collapse;width:100%;font-size:.86rem;font-variant-numeric:tabular-nums}th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}th:first-child,td:first-child{text-align:left}th{color:var(--ink2);font-weight:600;font-size:.75rem;text-transform:uppercase;letter-spacing:.04em;position:sticky;top:0;background:var(--panel)}
td.l,th.l{text-align:left}td.w{white-space:normal;min-width:180px}
.tscroll{overflow-x:auto;max-width:100%}.tall{max-height:520px;overflow-y:auto}
.pos{color:var(--pos)}.neg{color:var(--neg)}.mut{color:var(--ink2)}
.heat td.c{min-width:44px}
.pill{display:inline-block;padding:2px 9px;border-radius:999px;font-size:.75rem;font-weight:600;letter-spacing:.03em;border:1px solid var(--line)}
.on{background:color-mix(in srgb,var(--pos) 14%,transparent);color:var(--pos);border-color:var(--pos)}.off{background:color-mix(in srgb,var(--cash) 14%,transparent);color:var(--ink2)}.watch{background:color-mix(in srgb,var(--warn) 14%,transparent);color:var(--warn);border-color:var(--warn)}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:.8rem;color:var(--ink2);margin-top:6px}.legend span::before{content:"";display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:-1px;background:var(--k)}
.note{font-size:.82rem;color:var(--ink2)}
ul,ol{padding-left:1.2rem}
.two{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}.two .panel{margin:0}.two h3{margin-top:0}
.bar{display:inline-block;height:8px;border-radius:4px;background:var(--line);width:78px;position:relative;vertical-align:middle;margin-left:6px}.bar i{position:absolute;left:0;top:0;bottom:0;border-radius:4px;background:var(--accent)}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0 4px}.tabs a{font-size:.8rem;padding:4px 11px;border-radius:999px;border:1px solid var(--line);color:var(--ink2);text-decoration:none}.tabs a.cur{background:var(--ink);color:#fff;border-color:var(--ink)}
a{color:var(--accent)}
@media (prefers-reduced-motion: reduce){*{animation:none!important;transition:none!important}}
"""


def pc(x, d=1, sign=True):
    if x is None or x != x:
        return "–"
    return ("+" if x >= 0 and sign else M if x < 0 else "") + f"{abs(x):.{d}f}%"


def cl(x):
    return "" if x is None or x != x or abs(x) < 1e-9 else "pos" if x > 0 else "neg"


def td(x, d=1, color=True, sign=True):
    return f'<td class="{cl(x) if color else ""}">{pc(x, d, sign)}</td>'


def num(x, d=2):
    return "–" if x is None or x != x else (M if x < 0 else "") + f"{abs(x):,.{d}f}"


def tile(k, v, s=""):
    return f'<div class="tile"><div class="k">{k}</div><div class="v">{v}</div><div class="s">{s}</div></div>'


def page(title, desc, cur, body, script=""):
    tabs = "".join(f'<a href="{BASE}{p}"{" class=cur" if cur == i else ""}>{n}</a>' for i, (p, n) in enumerate([("", "Full report"), ("status/", "What is on now")]))
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{title} — ZembiHF</title><meta name="description" content="{html.escape(desc)}">'
            '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap">'
            '<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>'
            f'<style>{CSS}</style></head><body><div class="wrap"><div class="eyebrow"><a href="/">ZembiHF</a> · <a href="/strategies/">Strategies</a> · TradFI · Sector Exhaustion Breadth</div>'
            f'<div class="tabs">{tabs}</div>{body}<script>{script}</script></div><script src="/strategy-desk.js" defer></script></body></html>')


JS_HEAD = """const css=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();
Chart.defaults.font.family="'IBM Plex Sans',system-ui,sans-serif";Chart.defaults.color=css('--ink2');
const line='rgba(11,11,11,0.08)';
const L=(label,data,c,w)=>({label,data,borderColor:css(c),backgroundColor:css(c),borderWidth:w,pointRadius:0,pointHoverRadius:3,tension:0});
const opt=(fmt,xcb,extra)=>({responsive:true,maintainAspectRatio:false,interaction:{mode:'index',intersect:false},plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>c.dataset.label+': '+fmt(c.parsed.y)}}},
 scales:{x:{grid:{display:false},ticks:{maxTicksLimit:10,callback:xcb}},y:Object.assign({grid:{color:line},ticks:{callback:fmt}},extra||{})}});
"""


def sector_short(s):
    return {"Information Technology": "Technology", "Consumer Discretionary": "Cons. Discretionary", "Consumer Staples": "Cons. Staples",
            "Communication Services": "Communication"}.get(s, s)


def trades_table(T, with_stocks=True):
    h = "<tr><th>ETF</th><th class=l>Sector</th><th>Entry</th><th>Exit</th><th>Days</th><th>Activations</th><th>Entry price</th><th>Exit price</th><th>Return</th><th>Book pts</th><th>VIX at entry</th>" + ("<th class=l>Stocks that fired</th>" if with_stocks else "") + "</tr>"
    r = "".join(f'<tr><td>{t["etf"]}</td><td class=l>{sector_short(t["sector"])}</td><td>{t["entry"]}</td><td>{t["exit"]}</td><td>{t["days"]}</td><td>{t["activations"]}</td>'
                f'<td>{num(t["entry_px"])}</td><td>{num(t["exit_px"])}</td>{td(t["ret"])}{td(t["contrib"], 2)}<td>{t["vix"]:.0f}</td>'
                + (f'<td class="l w">{t["stocks"]}</td>' if with_stocks else "") + "</tr>" for t in T)
    return f'<div class="tscroll tall"><table><thead>{h}</thead><tbody>{r}</tbody></table></div>'


def report(D):
    s, u, spy, ew, tb = (D["stats"][k] for k in ("Strategy", "Unlevered", "SPY buy & hold", "11 sector ETFs, equal weight", "T-bills only"))
    ts, cov, LV = D["trade_summary"], D["coverage"], D["lev"]
    best = max(D["lev_table"], key=lambda r: r["cagr"])
    wd = D["worst_days"]
    b = f'<h1>Sector Exhaustion Breadth · {LV}× leverage</h1><p class="lede">Buy a sector ETF for about a month when at least two of the sector\'s 30 biggest stocks print a completed DeMark exhaustion signal within ten days of each other. ' \
        f'Each active sector gets {LV}/11 of the book, so the book is {LV} times the unlevered version. T-bills when idle. Backtest {D["start"][:4]} to {D["asof"]}, 11 sectors, {ts["n"]} trades, trading and borrowing costs included. ' \
        f'<a href="{BASE}status/">What is on now →</a></p>'
    b += '<div class="grid">' + tile("Return a year", pc(s["CAGR %"]), f'unlevered {pc(u["CAGR %"])} · SPY {pc(spy["CAGR %"])}') \
        + tile("Largest drawdown", f'<span class="neg">{pc(s["Max DD %"])}</span>', f'unlevered {pc(u["Max DD %"])} · SPY {pc(spy["Max DD %"])}') \
        + tile("Worst day", f'<span class="neg">{pc(s["Worst day %"])}</span>', f'{wd[0]["date"]} · {wd[0]["active"]} sectors held') \
        + tile("Exposure", pc(s["Avg exposure %"], 0, False), f'of the book on average · peak {pc(s["Peak exposure %"], 0, False)}') \
        + tile("Sharpe ratio", num(s["Sharpe"]), f'unlevered {num(u["Sharpe"])} · SPY {num(spy["Sharpe"])}') \
        + tile("Losing years", f'{int(s["Losing years"])} of {len(D["yearly"])}', f'worst {pc(s["Worst year %"])} · best {pc(s["Best year %"])}') + "</div>"
    b += f"""<h2>The verdict first</h2><div class="panel"><ul>
<li><b>At {LV}× the book nearly wiped out twice.</b> It lost {pc(abs(s["Max DD %"]), 0, False)} in 2008 and {pc(abs(D["drawdowns"][1]["depth"]), 0, False)} in March 2020. One dollar became {num(s["End value of 1"])} over {len(D["yearly"])} years, which is {pc(s["CAGR %"])} a year: less than the unlevered book ({pc(u["CAGR %"])}) and far less than SPY ({pc(spy["CAGR %"])}).</li>
<li><b>Leverage multiplied the average daily gain but not the compound return.</b> The average return above T-bills is {pc(s["Return above T-bills %/yr"], 0)} a year, but with {pc(s["Vol %"], 0, False)} volatility the losses compound faster than the gains.</li>
<li><b>Single days decide it.</b> The worst close-to-close days were {pc(wd[0]["ret"], 0)} ({wd[0]["date"]}) and {pc(wd[1]["ret"], 0)} ({wd[1]["date"]}). A real account would have been liquidated by its broker during days like these, so the backtest is, if anything, kind to the leveraged book.</li>
<li><b>The most leverage the history supported is about {best["lev"]}×:</b> {pc(best["cagr"])} a year with a {pc(best["maxdd"], 0)} drawdown. Above that, more leverage lowers the return. The full table is below.</li>
<li><b>Since {D["oos"]} the {LV}× book made {pc(s["CAGR since Oct23 %"], 0)} a year</b> ({ts["n_oos"]} trades, {pc(ts["hit_oos"], 0, False)} winners). That period had no crash; it shows what leverage does in a calm market, not that it is safe.</li>
</ul></div>
<h2>Leverage from 1× to 11×</h2><div class="panel"><div class="tscroll"><table><thead><tr><th>Leverage</th><th>Return a year</th><th>Volatility</th><th>Sharpe</th><th>Largest drawdown</th><th>Worst day</th><th>Worst year</th><th>Best year</th><th>Losing years</th><th>End value of 1</th><th>Average exposure</th><th>Peak exposure</th></tr></thead><tbody>""" \
        + "".join(f'<tr{" style=\'font-weight:700\'" if r["lev"] == LV else ""}><td>{r["lev"]}×{" (this page)" if r["lev"] == LV else ""}</td>{td(r["cagr"])}<td>{pc(r["vol"], 0, False)}</td><td>{num(r["sharpe"])}</td><td class="neg">{pc(r["maxdd"])}</td><td class="neg">{pc(r["worst_day"])}</td>{td(r["worst_year"])}{td(r["best_year"])}<td>{r["losing"]}</td><td>{num(r["end"])}</td><td>{pc(r["avg_expo"], 0, False)}</td><td>{pc(r["peak_expo"], 0, False)}</td></tr>' for r in D["lev_table"]) \
        + f"""</tbody></table></div><p class="note">Same signals and trades at every level; only position size changes. Leverage L gives each active sector L/11 of the book, rebalanced daily. Exposure above 100% of the book is borrowed at the T-bill rate plus {D["fin"] * 100:.0f}% a year. Exposure peaks when 9 of the 11 sectors are held at once.</p></div>
<h3>The five worst days at {LV}×</h3><div class="panel"><div class="tscroll"><table><thead><tr><th>Date</th><th>Book return</th><th>Sectors held</th><th>Exposure that day</th></tr></thead><tbody>""" \
        + "".join(f'<tr><td>{r["date"]}</td><td class="neg">{pc(r["ret"])}</td><td>{r["active"]} of 11</td><td>{pc(r["active"] * LV / 11 * 100, 0, False)}</td></tr>' for r in wd) + "</tbody></table></div></div>"
    b += f"""<h2>How it works</h2><div class="two"><div class="panel"><h3>The signal on one stock</h3><ol>
<li><b>Setup:</b> nine closes in a row, each below the close four days earlier.</li>
<li><b>Sequential countdown:</b> from setup day 9, count days whose close is at or below the low two days earlier. Day 13 must also have a low at or below the close of day 8.</li>
<li><b>Combo countdown:</b> counted from setup day 1 with the strict rules (close at or below the low two days earlier, lower low, lower close, and a close below the previous counted close).</li>
<li><b>Joint signal:</b> both counts reach 13 within 10 trading days of each other, with no opposite (sell) setup in between. The signal is dated to the second 13.</li>
<li>A countdown is cancelled by a sell setup or by a low above the setup's highest high.</li></ol></div>
<div class="panel"><h3>The trade on the sector</h3><ol>
<li><b>Universe:</b> stocks that are S&amp;P 500 members on that day, grouped into the 11 sectors.</li>
<li><b>Top 30:</b> in each sector, the 30 with the highest average dollar volume over the previous 250 days.</li>
<li><b>Activation:</b> a top-30 stock gives a joint signal, and a different top-30 stock of the same sector gave one on the same day or in the previous 10 trading days.</li>
<li><b>Entry:</b> buy the sector ETF at the next day's open with {LV}/11 of the book ({LV / 11 * 100:.0f}% of capital per active sector).</li>
<li><b>Exit:</b> sell at the close of the 21st trading day. A new activation while holding restarts the 21 days.</li>
<li>No stop-loss, no trend filter. Idle money earns the 13-week T-bill rate. Costs 0.10% per side. Borrowed money costs the T-bill rate plus {D["fin"] * 100:.0f}%.</li>
<li>Positions are resized daily to stay at {LV}/11 of the current book.</li></ol></div></div>
<p class="note">ETFs: XLK, XLF, XLV, XLI, XLY, XLP, XLE, XLU, XLB, and VNQ and VOX for real estate and communication services (the SPDR funds for those two started in 2015 and 2018). Since 2008 the top-30 lists produced {cov["signals"]:,} stock signals and {cov["activations"]} activation days.</p>
<h3>What keeps the test honest</h3><div class="panel"><ul>
<li>The signal is known at the close; the trade is made at the next open.</li>
<li>Index membership and the top-30 ranking use only what was known on the day.</li>
<li>Signals are computed on split-adjusted prices, profit on dividend-adjusted prices.</li>
<li>The signal code was tested by cutting the data off at many dates and checking that earlier signals never change.</li>
<li>The configuration (2 stocks, 10 days, 21-day hold, no stop) was fixed in an earlier study and is not re-tuned here. The {LV}× leverage is a chosen setting, not an optimised one.</li></ul></div>"""
    b += f"""<h2>Growth of 1</h2><div class="panel"><div class="chart"><canvas id="eq"></canvas></div><div class="legend"><span style="--k:var(--a)">Strategy {LV}×</span><span style="--k:var(--c)">Unlevered 1×</span><span style="--k:var(--b)">SPY buy &amp; hold</span><span style="--k:var(--cash)">T-bills only</span></div>
<p class="note">Log scale, weekly points, dividends included, costs included. The {LV}× book ends at {num(s["End value of 1"])}, unlevered at {num(u["End value of 1"])}, SPY at {num(spy["End value of 1"])}, T-bills at {num(tb["End value of 1"])}. Its weekly low was about {num(min(D["chart"]["strategy"]))}.</p></div>
<h2>Drawdown</h2><div class="panel"><div class="chart sm"><canvas id="dd"></canvas></div><p class="note">Fall from the previous high of the {LV}× book, %.</p></div>
<h2>Sectors held at the same time</h2><div class="panel"><div class="chart sm"><canvas id="ac"></canvas></div><p class="note">Number of the 11 sector sleeves invested. Each is {LV}/11 of the book, so 9 sectors held means {LV * 9 / 11 * 100:.0f}% exposure.</p></div>"""
    rows = [("Return a year", "CAGR %", 2, True), ("Volatility a year", "Vol %", 1, False), ("Sharpe ratio", "Sharpe", None, None), ("Return above T-bills a year", "Return above T-bills %/yr", 2, True),
            ("Sharpe above T-bills", "Sharpe above T-bills", None, None), ("Largest drawdown", "Max DD %", 1, True), ("Return / drawdown", "Calmar", None, None),
            ("Worst year", "Worst year %", 1, True), ("Best year", "Best year %", 1, True), ("Losing years", "Losing years", 0, None), ("Worst day", "Worst day %", 1, True), ("Average exposure", "Avg exposure %", 0, False), ("Peak exposure", "Peak exposure %", 0, False),
            (f"Return a year, 2008 to {D['oos']}", "CAGR 2008-Oct23 %", 2, True), (f"Return a year since {D['oos']}", "CAGR since Oct23 %", 2, True),
            ("Share of days below a previous high", "Time below a previous high %", 0, False), ("Longest time below a high, years", "Longest spell below the high, years", None, None),
            ("Longest recovery from a low, days", "Longest recovery, trough to new high, days", 0, None), ("Now below the high by", "Currently below the high by %", 1, True), ("End value of 1", "End value of 1", None, None)]
    def cell(d, k, dec, sg):
        v = d.get(k)
        return f"<td>{pc(v, dec, sg)}</td>" if sg is not None else f"<td>{num(v, 2 if dec is None else dec)}</td>"
    b += f'<h2>Risk statistics</h2><div class="panel"><div class="tscroll"><table><thead><tr><th>Measure</th><th>Strategy {LV}×</th><th>Unlevered 1×</th><th>SPY buy &amp; hold</th><th>11 sector ETFs, equal weight</th><th>T-bills only</th></tr></thead><tbody>' \
        + "".join(f"<tr><td>{n}</td>" + "".join(cell(d, k, dec, sg) for d in (s, u, spy, ew, tb)) + "</tr>" for n, k, dec, sg in rows) + "</tbody></table></div></div>"
    b += '<h2>Year by year</h2><div class="panel"><div class="tscroll"><table><thead><tr><th>Year</th><th>Strategy 9×</th><th>Unlevered 1×</th><th>SPY</th><th>T-bills</th><th>Trades opened</th><th>Average exposure</th></tr></thead><tbody>' \
        + "".join(f'<tr><td>{y["year"]}</td>{td(y["strategy"])}{td(y["unlevered"])}{td(y["spy"])}{td(y["tbills"], 1, False)}<td>{y["trades"]}</td><td>{pc(y["exposure"], 0, False)}</td></tr>' for y in D["yearly"]) \
        + f'</tbody></table></div><p class="note">{D["asof"][:4]} is the year to {D["asof"]}.</p></div>'
    mn = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    def heat(v):
        if v is None:
            return '<td class="c"></td>'
        a = min(abs(v) / 30, 1) * 0.45
        return f'<td class="c" style="background:rgba({"0,138,23" if v >= 0 else "236,70,71"},{a:.2f})">{("" if v >= 0 else M)}{abs(v):.1f}</td>'
    b += '<h2>Month by month, %</h2><div class="panel"><div class="tscroll"><table class="heat"><thead><tr><th>Year</th>' + "".join(f"<th>{m}</th>" for m in mn) + "<th>Year</th></tr></thead><tbody>" \
        + "".join(f"<tr><td>{y}</td>" + "".join(heat(v) for v in D["monthly"][y]) + td(next(r["strategy"] for r in D["yearly"] if str(r["year"]) == str(y))) + "</tr>" for y in D["monthly"]) + "</tbody></table></div></div>"
    b += '<h2>Sector by sector</h2><div class="panel"><div class="tscroll"><table><thead><tr><th>Sector</th><th>ETF</th><th>Trades</th><th>Winners</th><th>Average trade</th><th>Best</th><th>Worst</th><th>Time invested</th><th>Sleeve return a year</th><th>Sleeve drawdown</th><th>ETF buy &amp; hold a year</th><th>ETF drawdown</th></tr></thead><tbody>' \
        + "".join(f'<tr><td>{sector_short(r["sector"])}</td><td>{r["etf"]}</td><td>{r["trades"]}</td><td>{pc(r["hit"], 0, False)}</td>{td(r["avg"])}{td(r["best"])}{td(r["worst"])}<td>{pc(r["in_mkt"], 0, False)}</td>{td(r["cagr"])}<td>{pc(r["maxdd"])}</td>{td(r["bh_cagr"])}<td>{pc(r["bh_maxdd"])}</td></tr>' for r in D["sectors"]) \
        + f'</tbody></table></div><p class="note">Unlevered figures. A sleeve is one sector run on its own capital: in the ETF when active, in T-bills otherwise. The book holds every sleeve at {LV}/11 of capital.</p></div>'
    b += '<h2>Deepest drawdowns and how long recovery took</h2><div class="panel"><div class="tscroll"><table><thead><tr><th>High</th><th>Low</th><th>Back at the high</th><th>Depth</th><th>Days falling</th><th>Days recovering</th><th>Days below the high</th></tr></thead><tbody>' \
        + "".join(f'<tr><td>{r["peak"]}</td><td>{r["trough"]}</td><td>{r["recovered"]}</td><td class="neg">{pc(r["depth"])}</td><td>{int(r["fall_days"])}</td><td>{"–" if r["recovery_days"] is None else int(r["recovery_days"])}</td><td>{int(r["under_water_days"])}</td></tr>' for r in D["drawdowns"]) \
        + "</tbody></table></div><p class=\"note\">Calendar days. Unlevered, the 2008 fall of 20% was recovered in four months. At 9× the same trades lost 94%, and a book that has lost 94% needs to gain about 1,700% to get back, which took until 2019.</p></div>"
    b += f"""<h2>All {ts["n"]} trades</h2><div class="grid">{tile("Average trade", pc(ts["avg"]), f'median {pc(ts["med"])}')}{tile("Average winner", pc(ts["avg_win"]), f'{pc(ts["hit"], 0, False)} of trades')}{tile("Average loser", pc(ts["avg_loss"]), f'{pc(100 - ts["hit"], 0, False)} of trades')}{tile("Best / worst", pc(ts["best"], 0), f'worst {pc(ts["worst"], 0)}')}{tile("Average holding", f'{ts["avg_days"]:.0f} days', "trading days, restarts included")}</div>
<div class="panel">{trades_table(D["trades"])}<p class="note">Return is the unlevered ETF trade after costs. Book pts is the trade's approximate effect on the {LV}× book (return × {LV} ÷ 11), before compounding and borrowing cost. Activations is the number of trigger days inside the trade; each restarts the 21-day clock. Prices are unadjusted quotes; returns include dividends.</p></div>"""
    b += """<h2>Variants that were tested</h2><div class="panel"><div class="tscroll"><table><thead><tr><th>Variant</th><th class="l">Result</th></tr></thead><tbody>
<tr><td>Buy the stock that fired instead of the ETF</td><td class="l w">No stock-picking edge: fired stocks do no better than sector peers on the same dates.</td></tr>
<tr><td>Sell signals (mirror image)</td><td class="l w">Lose money on stocks, ETFs and pairs.</td></tr>
<tr><td>1 stock or 3 stocks instead of 2</td><td class="l w">1 stock trades too often for less per trade; 3 stocks fires too rarely. 2 was the middle and was kept.</td></tr>
<tr><td>8–10% stop-loss with a re-entry ban, only below the 100-day average</td><td class="l w">Helped in technology, did not help across the other sectors. Not used.</td></tr>
<tr><td>A short SPY second leg next to the leveraged longs</td><td class="l w">Cancels most of the gain: the signal is a market-timing signal, so hedging the market removes it.</td></tr>
<tr><td>Buying SPY instead of the sector ETF</td><td class="l w">About half a point a year worse than sector ETFs.</td></tr>
<tr><td>Buying calls (at-the-money or 20-delta)</td><td class="l w">Earned roughly the T-bill rate: the bounce does not cover the premium. Modelled prices.</td></tr>
<tr><td>Selling put spreads on the same activations</td><td class="l w">About 2% a year with a 7% drawdown; a 50/50 mix with the ETF book made 3.2% with a 13% drawdown. The two are 0.95 correlated, so spreads dampen the book rather than diversify it. Modelled prices.</td></tr>
</tbody></table></div><p class="note">Variant figures are from the research studies run to November 2026 and are not refreshed on this page.</p></div>"""
    b += f"""<h2>What to keep in mind</h2><div class="panel"><ul>
<li><b>Missing delisted stocks.</b> Free data has no prices for about 260 of the 900 companies that were in the index since 2008. Their signals are missing, which most likely flatters the result, because failed companies fire often on the way down.</li>
<li><b>Sector labels.</b> Outside technology, stocks carry today's sector, not the one they had at the time.</li>
<li><b>Thin evidence where it matters.</b> A large part of the long-run return comes from a few crisis episodes (2008–09, 2011, 2020, 2022). The worst trades (XLU, XLK, XLE in autumn 2008, about −26% to −29% each) were entered before the crash when VIX was only 21–24.</li>
<li><b>No stop-loss.</b> Repeated activations can keep a losing position open for two to three months.</li>
<li><b>Leverage risks the backtest does not capture.</b> Returns are measured close to close; a broker liquidates on intraday margin. US stock accounts allow 2× (about 6× with portfolio margin), so {LV}× needs sector futures, CFDs or leveraged ETFs, each with its own costs. Daily resizing at {LV}× also trades much more than the 0.10% per side charged on entries and exits.</li>
<li><b>The largest exposure arrives at the worst time.</b> Signals cluster in crashes, so the book is at 500–700% exposure exactly when the market gaps down.</li>
<li><b>Index membership file</b> ends in September 2026; later index changes are not reflected.</li>
<li>This page shows a model book, not a traded account. It is information, not investment advice.</li></ul></div>
<h2>How to use it</h2><div class="panel"><ol>
<li>Treat an activation as a "buy the sector for a month" alert, most useful in a sell-off (high VIX, SPY under its 200-day average).</li>
<li>Do not run {LV}× on money that matters: the history contains two near-total losses. The table above shows {best["lev"]}× was the most the history rewarded, and even that lost {pc(abs(best["maxdd"]), 0, False)} at its worst.</li>
<li>If leverage is wanted, put only a small slice of capital in the {LV}× book, so the loss is capped at that slice.</li>
<li>Check the <a href="{BASE}status/">status page</a> for open positions and for the stocks that are close to firing.</li></ol></div>
<p class="note">Data: Yahoo Finance daily prices; index membership from the fja05680/sp500 dataset. Marked {D["asof"]}, generated {D["generated"]}.</p>"""
    C = D["chart"]
    js = JS_HEAD + f"const D={json.dumps(C, separators=(',', ':'))};" + """
const yr=function(v){return this.getLabelForValue(v).slice(0,4)};
const o1=opt(v=>v.toFixed(2),yr,{type:'logarithmic'});o1.scales.y.ticks={callback:v=>[0.05,0.1,0.2,0.5,1,2,5,10].includes(v)?v:''};
new Chart(eq,{type:'line',data:{labels:D.dates,datasets:[L('Strategy 9x',D.strategy,'--a',2.4),L('Unlevered 1x',D.unlev,'--c',1.5),L('SPY buy & hold',D.spy,'--b',1.5),L('T-bills only',D.tbills,'--cash',1.5)]},options:o1});
const f=L('Strategy drawdown',D.dd,'--a',1.5);f.fill=true;f.backgroundColor='rgba(37,125,224,0.15)';
new Chart(dd,{type:'line',data:{labels:D.dates,datasets:[f]},options:opt(v=>v.toFixed(0)+'%',yr)});
const g=L('Sectors invested',D.active,'--c',1.2);g.stepped=true;g.fill=true;g.backgroundColor='rgba(0,163,122,0.18)';
new Chart(ac,{type:'line',data:{labels:D.dates,datasets:[g]},options:opt(v=>v,yr,{min:0,max:11})});
"""
    return page(f"Sector Exhaustion Breadth · {LV}× leverage", SUB, 0, b, js)


def status(D):
    p, mk, year, LV = D["perf"], D["market"], D["asof"][:4], D["lev"]
    eq = pd.read_csv(ROOT / "results/seb_equity.csv", index_col=0, parse_dates=True)
    y = eq[eq.index >= f"{int(year) - 1}-12-31"] if (eq.index < f"{year}-01-01").any() else eq
    y = (y / y.iloc[0] - 1) * 100
    buys = [r for r in D["sector_now"] if r["state"] == "BUY at next open"]
    armed = [r for r in D["sector_now"] if r["state"] == "ARMED"]
    op = D["open"]
    state = f'{len(op)} of 11 sectors held' if op else "All cash"
    b = f'<h1>Sector Exhaustion Breadth — what is on now</h1><p class="lede">Model book at {LV}× leverage, marked at the close of {D["asof"]}. SPY {num(mk["spy"])}, {pc(mk["spy_vs200"])} against its 200-day average. VIX {mk["vix"]:.1f}. T-bill rate {mk["tbill"]:.2f}%.</p>'
    b += '<div class="grid">' + tile("Book", f'<span class="pill {"on" if op else "off"}">{state}</span>', f'{pc(D["exposure_now"], 0, False)} exposure at {LV}×') \
        + tile("Orders for next open", f'<span class="pill {"on" if buys else "off"}">{("Buy " + " ".join(r["etf"] for r in buys)) if buys else "None"}</span>', "set at the last close") \
        + tile("Sectors armed", f'<span class="pill {"watch" if armed else "off"}">{len(armed)} of 11</span>', "one stock fired, need a second") \
        + tile("Year to date", f'<span class="{cl(p["strategy"]["ytd"])}">{pc(p["strategy"]["ytd"])}</span>', f'unlevered {pc(p["unlevered"]["ytd"])} · SPY {pc(p["spy"]["ytd"])}') \
        + tile("Quarter to date", f'<span class="{cl(p["strategy"]["qtd"])}">{pc(p["strategy"]["qtd"], 2)}</span>', f'unlevered {pc(p["unlevered"]["qtd"])} · SPY {pc(p["spy"]["qtd"])}') \
        + tile("Month to date", f'<span class="{cl(p["strategy"]["mtd"])}">{pc(p["strategy"]["mtd"], 2)}</span>', f'unlevered {pc(p["unlevered"]["mtd"])} · SPY {pc(p["spy"]["mtd"])}') + "</div>"
    b += "<h2>What the book holds</h2><div class=\"panel\">"
    if op:
        b += '<div class="tscroll"><table><thead><tr><th>ETF</th><th class="l">Sector</th><th>Entered</th><th>Entry price</th><th>Last</th><th>Open result (ETF)</th><th>Book pts at 9×</th><th>Days held</th><th>Days left</th><th>Planned exit</th><th class="l">Stocks that fired</th></tr></thead><tbody>' \
            + "".join(f'<tr><td>{o["etf"]}</td><td class="l">{sector_short(o["sector"])}</td><td>{o["entry"]}</td><td>{num(o["entry_px"])}</td><td>{num(o["last_px"])}</td>{td(o["ret"])}{td(o["ret"] * LV / 11, 2)}<td>{o["days_held"]}</td><td>{o["days_left"]}</td><td>{o["exit_est"]}</td><td class="l w">{o["stocks"]}</td></tr>' for o in op) \
            + f'</tbody></table></div><p class="note">Each position is {LV}/11 of the book ({LV / 11 * 100:.0f}% of capital), so the book is at {pc(D["exposure_now"], 0, False)} exposure; the part above 100% is borrowed. The planned exit is the close of the 21st trading day after the last activation (market holidays not counted); a new activation in that sector moves it out again.</p>'
    else:
        last = max(D["trades"], key=lambda t: t["exit"])
        b += f'<p><b>No open positions.</b> The whole book is in T-bills at {mk["tbill"]:.2f}%. The last trade was {last["etf"]}, closed {last["exit"]} at {pc(last["ret"])}.</p>'
    if buys:
        b += "<p><b>Orders for the next open:</b> " + "; ".join(f'buy {r["etf"]} ({sector_short(r["sector"])}) with {LV}/11 of the book' for r in buys) + ".</p>"
    b += "</div>"
    b += f"""<h2>Indicators we are waiting on</h2><div class="panel"><p><b>The trigger, per sector:</b> a top-30 stock completes both 13s, and a different top-30 stock of the same sector did so on the same day or in the 10 trading days before. The ETF is bought at the next open.</p>
<div class="tscroll"><table><thead><tr><th>Sector</th><th>ETF</th><th class="l">State</th><th class="l">Signals inside the 10-day window</th><th>Still needed</th><th>Countdowns running</th><th>ETF last</th><th>21-day change</th><th>vs 100-day avg</th><th>Last trade closed</th></tr></thead><tbody>"""
    for r in D["sector_now"]:
        cls = {"IN POSITION": "on", "BUY at next open": "on", "ARMED": "watch"}.get(r["state"], "off")
        fired = ", ".join(f'{f["ticker"]} ({f["ago"]}d ago, {f["left"]}d left)' for f in r["fired"]) or "none"
        need = "–" if r["state"] in ("IN POSITION", "BUY at next open") else max(2 - len(r["fired"]), 1)
        b += f'<tr><td>{sector_short(r["sector"])}</td><td>{r["etf"]}</td><td class="l"><span class="pill {cls}">{r["state"]}</span></td><td class="l w">{fired}</td><td>{need}</td><td>{r["running"]} of {r["top_n"]}</td><td>{num(r["last_px"])}</td>{td(r["d21"])}{td(r["vs100"])}<td>{r["last_trade"] or "–"}</td></tr>'
    b += '</tbody></table></div><p class="note">"Countdowns running" counts top-30 stocks with a Sequential or Combo buy countdown in progress. "Still needed" is the number of further stock signals before the sector activates; a signal drops out of the window after 10 trading days.</p></div>'
    W = D["watch"]
    b += '<h3>Stocks closest to a signal</h3><div class="panel">'
    if W:
        def bar(v):
            return "–" if v is None else f'{v}/13<span class="bar"><i style="width:{v / 13 * 100:.0f}%"></i></span>'
        b += '<div class="tscroll"><table><thead><tr><th>Stock</th><th class="l">Sector</th><th>ETF</th><th>Close</th><th>Sequential count</th><th>Combo count</th><th class="l">Already printed</th><th>Counts still needed</th></tr></thead><tbody>' \
            + "".join(f'<tr><td>{w["ticker"]}</td><td class="l">{sector_short(w["sector"])}</td><td>{w["etf"]}</td><td>{num(w["close"])}</td><td>{"13 ✓" if w["half"] == "Sequential 13" else bar(w["seq"])}</td><td>{"13 ✓" if w["half"] == "Combo 13" else bar(w["combo"])}</td>'
                      f'<td class="l">{(w["half"] + ", " + str(w["half_left"]) + "d left for the other") if w["half"] else "–"}</td><td>{w["need"]}</td></tr>' for w in W[:25]) \
            + '</tbody></table></div><p class="note">Top-30 stocks with one 13 already printed, or with both countdowns at 7 or more. A count needs a qualifying down day to advance, so "counts still needed" is the minimum number of further down days, not a forecast. A countdown that is not running shows "–".</p>'
    else:
        b += "<p>No top-30 stock has both countdowns at 7 or more. With the market not selling off, a signal is at least several weak sessions away.</p>"
    b += "</div>"
    SR = D["signals_recent"]
    b += '<h3>Stock signals in the last 63 sessions</h3><div class="panel">'
    if SR:
        b += '<div class="tscroll tall"><table><thead><tr><th>Date</th><th>Stock</th><th class="l">Sector</th><th>ETF</th><th class="l">Activated the sector?</th></tr></thead><tbody>' \
            + "".join(f'<tr><td>{r["date"]}</td><td>{r["ticker"]}</td><td class="l">{sector_short(r["sector"])}</td><td>{r["etf"]}</td><td class="l">{"yes" if r["activated"] else "no, alone in its window"}</td></tr>' for r in SR) + "</tbody></table></div>"
    else:
        b += "<p>None.</p>"
    b += "</div>"
    b += f"""<h2>Performance</h2><div class="panel"><div class="chart sm"><canvas id="ytd"></canvas></div><div class="legend"><span style="--k:var(--a)">Strategy {LV}×</span><span style="--k:var(--c)">Unlevered 1×</span><span style="--k:var(--b)">SPY</span><span style="--k:var(--cash)">T-bills</span></div>
<div class="tscroll" style="margin-top:10px"><table><thead><tr><th></th><th>Last day</th><th>Month to date</th><th>Quarter to date</th><th>Year to date</th></tr></thead><tbody>""" \
        + "".join(f'<tr><td>{n}</td>{td(p[k]["d1"], 2)}{td(p[k]["mtd"], 2)}{td(p[k]["qtd"], 2)}{td(p[k]["ytd"], 2)}</tr>' for n, k in ((f"Strategy {LV}×", "strategy"), ("Unlevered 1×", "unlevered"), ("SPY buy & hold", "spy"), ("T-bills only", "tbills"))) \
        + "</tbody></table></div></div>"
    ys = sorted(D["ytd_sector"].items(), key=lambda kv: -kv[1])
    b += f'<h3>{year} by sector sleeve, points of book return</h3><div class="panel"><div class="tscroll"><table><thead><tr>' + "".join(f"<th>{next(r['etf'] for r in D['sectors'] if r['sector'] == k)}</th>" for k, _ in ys) + "</tr></thead><tbody><tr>" \
        + "".join(td(v, 2) for _, v in ys) + f'</tr></tbody></table></div><p class="note">Sum of daily sleeve returns above T-bills, times {LV}/11. Before compounding and borrowing cost, so the columns do not add exactly to the year-to-date figure.</p></div>'
    T = [t for t in D["trades"] if t["entry"][:4] == year or t["exit"][:4] == year]
    b += f"<h2>Trades in {year}</h2><div class=\"panel\">" + (trades_table(T) if T else "<p>No closed trades this year.</p>") \
        + (f'<p class="note">{len(T)} closed trades: {sum(t["ret"] > 0 for t in T)} winners, average {pc(sum(t["ret"] for t in T) / len(T))}, about {pc(sum(t["contrib"] for t in T), 1)} points of book return at {LV}× before compounding. Open positions are in the table above.</p>' if T else "") + "</div>"
    nx = []
    if op:
        nx += [f'{o["etf"]} is sold at the close on about {o["exit_est"]} unless {sector_short(o["sector"])} activates again first.' for o in op]
    if buys:
        nx += [f'{r["etf"]} is bought at the next open.' for r in buys]
    for r in armed:
        f0 = r["fired"][0]
        nx.append(f'{sector_short(r["sector"])} ({r["etf"]}) is armed: {f0["ticker"]} fired {f0["ago"]} days ago. One more top-30 signal within {f0["left"]} trading days buys {r["etf"]}.')
    if not (op or buys or armed):
        nx.append("Nothing is armed. The book stays in T-bills until two top-30 stocks of one sector complete their signals within 10 days of each other.")
    nx.append("Signals cluster in sell-offs. With SPY " + ("above" if mk["spy_vs200"] > 0 else "below") + f' its 200-day average and VIX at {mk["vix"]:.0f}, ' + ("activations are usually scattered single-sector events." if mk["spy_vs200"] > 0 and mk["vix"] < 25 else "this is the kind of market where most past activations happened, and where the 9× book took its largest losses."))
    b += "<h2>What's next</h2><div class=\"panel\"><ul>" + "".join(f"<li>{x}</li>" for x in nx) + f'</ul><p class="note">Model book, not a traded account. Marked {D["asof"]}, generated {D["generated"]}. Rules and backtest: <a href="{BASE}">full report</a>.</p></div>'
    js = JS_HEAD + f"const D={json.dumps(dict(t=[str(d.date()) for d in y.index], s=[round(v, 3) for v in y.strategy], u=[round(v, 3) for v in y.unlevered], p=[round(v, 3) for v in y.spy], c=[round(v, 3) for v in y.tbills]), separators=(',', ':'))};" + """
new Chart(ytd,{type:'line',data:{labels:D.t,datasets:[L('Strategy 9x',D.s,'--a',2.4),L('Unlevered 1x',D.u,'--c',1.5),L('SPY',D.p,'--b',1.5),L('T-bills',D.c,'--cash',1.5)]},options:opt(v=>(v<0?'−':'+')+Math.abs(v).toFixed(1)+'%',function(v){return this.getLabelForValue(v).slice(5)})});
"""
    return page("Sector Exhaustion Breadth — what is on now", SUB, 1, b, js)


def desk(D):
    op = D["open"]
    buys = [r for r in D["sector_now"] if r["state"] == "BUY at next open"]
    armed = [r for r in D["sector_now"] if r["state"] == "ARMED"]
    parts = [f'{D["lev"]}× book', ("long " + " ".join(f'{o["etf"]} ({o["days_left"]}d left)' for o in op)) if op else "all cash in T-bills"]
    if buys:
        parts.append("buy " + " ".join(r["etf"] for r in buys) + " at next open")
    parts.append(("armed: " + ", ".join(f'{r["etf"]} ({r["fired"][0]["ticker"]} fired, {r["fired"][0]["left"]}d left)' for r in armed)) if armed else "no sector armed")
    if D["watch"]:
        w = D["watch"][0]
        parts.append(f'closest {w["ticker"]} ({w["etf"]}) ' + (f'{w["half"]} printed' if w["half"] else f'Seq {w["seq"]}/13 · Combo {w["combo"]}/13'))
    sig = " · ".join(parts)
    s, p, ts = D["stats"]["Strategy"], D["perf"]["strategy"], D["trade_summary"]
    nxt = min((o["exit_est"] for o in op), default=None)
    card = dict(ytd=p["ytd"], mtd=p["mtd"], qtd=p["qtd"], year=D["asof"][:4], marked=D["asof"], next=nxt, signal=sig, cagr=s["CAGR %"], sharpe=s["Sharpe"],
                maxdd=s["Max DD %"], exposure=s["Avg exposure %"], lev=D["lev"], worst_day=s["Worst day %"], end_value=s["End value of 1"], unlev_cagr=D["stats"]["Unlevered"]["CAGR %"], unlev_maxdd=D["stats"]["Unlevered"]["Max DD %"], hit=ts["hit"], trades=ts["n"], start=D["start"], end=D["asof"])
    (SITE / "desk_card.json").write_text(json.dumps(card, indent=1, ensure_ascii=False))
    (SITE / "desk_entry.json").write_text(json.dumps(dict(status="awaiting", signal=dict(text=sig, as_of=D["asof"] + "T21:00:00+00:00")), indent=1, ensure_ascii=False))
    return sig


def main():
    D = json.load(open(SITE / "data.json"))
    for rel, fn in (("", report), ("status/", status)):
        p = SITE / "Strategies/SectorExhaustionBreadth" / rel; p.mkdir(parents=True, exist_ok=True)
        (p / "index.html").write_text(fn(D))
        print("wrote", p / "index.html", (p / "index.html").stat().st_size, "bytes")
    print("desk signal:", desk(D))


if __name__ == "__main__":
    main()
