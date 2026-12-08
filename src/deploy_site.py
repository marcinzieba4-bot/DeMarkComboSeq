"""Publish Sector Exhaustion Breadth to the ZembiHF site (S3 s3bucketmz/veerock-site/static + CloudFront),
in the slot that InsideSPX Momentum had (TradFI, right after DefensiveBook).

  python3 src/download_etf.py && python3 src/download.py && python3 src/download_all.py   # refresh prices
  python3 src/strategy.py && python3 src/site_report.py                                   # rebuild pages
  python3 src/deploy_site.py --dry-run     # write patched site files to results/site_patched/, upload nothing
  python3 src/deploy_site.py               # back up, upload, invalidate

Idempotent (a second run updates the numbers, nothing is duplicated):
  1. uploads Strategies/SectorExhaustionBreadth/index.html (full report) and .../status/index.html (what is on now)
  2. strategies/index.html: removes the InsideSPX Momentum tab button and overview card, adds ours after
     DefensiveBook, and _CONTENT["sector-exhaustion-breadth"] (iframe to the full report)
  3. index.html (Strategy Desk): removes the InsideSPX Momentum card and adds ours after DefensiveBook,
     in the server HTML and in the React payload; the card links to the status page
  4. data/strategy_desk.json: drops "insidespx-momentum", sets "sector-exhaustion-breadth"
The InsideSPX pages under /strategies/insidespx-momentum/ are left in place, just no longer linked.
Every overwritten file is first copied to veerock-site/backups/<UTC>-veerock-site-static-<path>.
Credentials: AWS_Key / AWS_Pass.
"""
import json, os, re, sys, time, pathlib
from datetime import datetime, timezone
import boto3

ROOT_DIR = pathlib.Path(__file__).resolve().parents[1]
SITE = ROOT_DIR / "results/site"
BUCKET, ROOT, DIST = "s3bucketmz", "veerock-site/static/", "E15IJW4438D21G"
ID, NAME, BASE = "sector-exhaustion-breadth", "Sector Exhaustion Breadth", "/Strategies/SectorExhaustionBreadth/"
SUB = "DeMark exhaustion breadth · 11 sector ETFs · 9× leverage"
SRC, SRC_NAME, SRC_BASE, SRC_TAB = "defensivebook", "DefensiveBook", "/Strategies/DefensiveBook/", "impliedvol-tradfi"
OLD, OLD_TAB = "insidespx-momentum", "insidespx"
M = "−"
pct = lambda x, d=1: ("+" if x >= 0 else M) + f"{abs(x):.{d}f}%"


def session():
    return boto3.session.Session(aws_access_key_id=os.environ["AWS_Key"], aws_secret_access_key=os.environ["AWS_Pass"])


def match_div(html, start):
    depth = 0
    for m in re.finditer(r'<div\b|</div>', html[start:]):
        depth += 1 if m.group(0) == '<div' else -1
        if depth == 0:
            return start + m.end()
    raise ValueError("unbalanced div")


def match_bracket(s, start):
    depth, in_str, i = 0, False, start
    while i < len(s):
        if s.startswith('\\"', i):
            in_str = not in_str; i += 2; continue
        if not in_str:
            if s[i] == '[':
                depth += 1
            elif s[i] == ']':
                depth -= 1
                if depth == 0:
                    return i + 1
        i += 1
    raise ValueError("unbalanced bracket")


# ---------------------------------------------------------------- strategies/index.html
def drop_tab(html, tab):
    html = re.sub(r'<button class="[^"]*strat-btn[^>]*data-strategy="%s"[^>]*>[^<]*</button>' % tab, "", html)
    k = html.find(f"loadStrategy('{tab}',document.querySelector")
    if k > 0:
        a = html.rfind('<div class="card-hover', 0, k)
        html = html[:a].rstrip() + html[match_div(html, a):]
    return html


def patch_strategies(html, c):
    before = html
    html = drop_tab(drop_tab(html, ID), OLD_TAB)
    html = re.sub(r'\n// SectorExhaustionBreadth-begin.*?// SectorExhaustionBreadth-end', "", html, flags=re.S)
    btn = re.search(r'<button class="[^"]*strat-btn[^>]*data-strategy="%s"[^>]*>%s</button>' % (SRC_TAB, SRC_NAME), html)
    assert btn, "DefensiveBook tab button not found"
    html = html[:btn.end()] + btn.group(0).replace(SRC_TAB, ID).replace(SRC_NAME, NAME) + html[btn.end():]
    k = html.find(f"loadStrategy('{SRC_TAB}',document.querySelector")
    assert k > 0, "DefensiveBook overview card not found"
    a = html.rfind('<div class="card-hover', 0, k); e = match_div(html, a)
    cell = lambda v, k, cls="gold": f'        <div><div class="font-serif text-xl font-bold text-vr-{cls}">{v}</div><div class="text-vr-faint text-xs">{k}</div></div>\n'
    card = (f'\n    <div class="card-hover cursor-pointer rounded-2xl border border-vr-gold bg-gradient-to-b from-vr-gold/8 to-vr-card p-7 flex flex-col" '
            f'onclick="loadStrategy(\'{ID}\',document.querySelector(\'[data-strategy={ID}]\'))">\n'
            f'      <div class="font-serif text-2xl font-bold text-vr-text mb-1">{NAME}</div>\n'
            f'      <div class="text-vr-faint text-xs uppercase tracking-wide mb-4">{SUB}</div>\n'
            f'      <div class="grid grid-cols-2 gap-3 mb-5 flex-1">\n'
            + cell(pct(c["cagr"]), f'CAGR (backtest, {c["lev"]}&#215;)') + cell(f'{c["sharpe"]:.2f}', "Sharpe")
            + cell(f'&#8722;{abs(c["maxdd"]):.1f}%', "Max Drawdown", "text") + cell(f'{c["exposure"]:.0f}%', "Avg exposure", "text")
            + '      </div>\n      <span class="text-vr-gold text-xs font-semibold">View Strategy &#8594;</span>\n    </div>')
    html = html[:e] + card + html[e:]
    anchor = '_CONTENT["skew-momentum"] = _CONTENT["impliedvol-premia"];'
    i = html.find(anchor); assert i > 0, "content anchor not found"
    j = i + len(anchor)
    content = (f'\n// SectorExhaustionBreadth-begin: {NAME} (TradFI, replaces InsideSPX Momentum). Pages: {BASE} (+status/). Rendered by DeMarkComboSeq src/site_report.py + src/deploy_site.py.\n'
               f'_CONTENT["{ID}"] = \'<div class="mb-10"><div class="flex items-center gap-2 mb-4"><span class="w-6 h-px bg-vr-gold"></span>'
               '<span class="text-vr-gold text-xs font-semibold tracking-widest uppercase">TradFI Strategy</span></div>'
               f'<h1 class="font-serif text-4xl md:text-5xl font-bold text-vr-text mb-4">{NAME}</h1>'
               '<p class="text-vr-muted text-lg max-w-2xl leading-relaxed">Buy a sector ETF for 21 trading days when at least two of the sector&#39;s 30 biggest stocks complete a DeMark exhaustion signal '
               '(Sequential 13 and Combo 13) within ten days of each other; T-bills otherwise. '
               f'Run at {c["lev"]}&#215; leverage. Backtest {c["start"][:4]}&ndash;{c["end"][:4]}, {c["trades"]} trades, trading and borrowing costs included: {c["cagr"]:.1f}% a year, Sharpe {c["sharpe"]:.2f}, max drawdown {c["maxdd"]:.0f}%, worst day {c["worst_day"]:.0f}% '
               f'(unlevered: {c["unlev_cagr"]:.1f}% a year, max drawdown {c["unlev_maxdd"]:.0f}%). '
               f'<a href="{BASE}status/" class="text-vr-gold">What is on now &#8594;</a></p></div>'
               f'<iframe src="{BASE}index.html" title="{NAME} strategy page" style="width:100%;height:1400px;border:1px solid #e5e5ee;border-radius:12px;background:#ffffff" '
               'onload="try{var d=this.contentWindow.document;this.style.height=(d.documentElement.scrollHeight+32)+&#39;px&#39;}catch(e){}"></iframe>\';\n// SectorExhaustionBreadth-end')
    html = html[:j] + content + html[j:]
    assert html.count(f'data-strategy="{ID}"') == 1 and html.count(f'_CONTENT["{ID}"]') == 1
    assert f'data-strategy="{OLD_TAB}"' not in html and f"loadStrategy('{OLD_TAB}',document" not in html
    return html, html != before


# ---------------------------------------------------------------- index.html (Strategy Desk)
def retarget(card, c, rsc):
    card = card.replace(SRC_BASE, BASE).replace(SRC, ID)
    nxt = f' · next exit {c["next"]}' if c.get("next") else ""
    note = f'MTD {pct(c["mtd"], 2)} · QTD {pct(c["qtd"], 2)} · marked {c["marked"]}{nxt} · '
    tone = "text-vr-green" if c["ytd"] >= 0 else "text-vr-red"
    if rsc:
        card = re.sub(r'(\\"children\\":\\")' + SRC_NAME + r'(\\")', lambda m: m.group(1) + NAME + m.group(2), card, count=1)
        card = re.sub(r'(text-vr-faint text-xs uppercase tracking-wide mb-6\\",\\"children\\":\\")(.*?)(\\")', lambda m: m.group(1) + SUB + m.group(3), card, count=1)
        card = re.sub(r'(sd-sigtext-' + ID + r'\\",\\"children\\":\\")(.*?)(\\")', lambda m: m.group(1) + c["signal"] + m.group(3), card)
        card = re.sub(r'font-serif text-2xl font-bold text-vr-(green|red)(\\",\\"id\\":\\"sd-pfval-' + ID + r'\\",\\"data-sd\\":\\"1\\",\\"children\\":\\")(.*?)(\\")',
                      lambda m: "font-serif text-2xl font-bold " + tone + m.group(2) + pct(c["ytd"]) + m.group(4), card)
        card = re.sub(r'(sd-pfdelta-' + ID + r'\\",\\"children\\":\\")(.*?)(\\")', lambda m: m.group(1) + c["year"] + m.group(3), card)
        card = re.sub(r'(sd-pfnote-' + ID + r'\\",\\"children\\":\[\\")(.*?)(\\")', lambda m: m.group(1) + note + m.group(3), card)
    else:
        card = card.replace(f">{SRC_NAME}</a>", f">{NAME}</a>", 1)
        card = re.sub(r'(<div class="text-vr-faint text-xs uppercase tracking-wide mb-6">)(.*?)(</div>)', lambda m: m.group(1) + SUB + m.group(3), card, count=1)
        card = re.sub(r'(id="sd-sigtext-' + ID + r'">)(.*?)(</span>)', lambda m: m.group(1) + c["signal"] + m.group(3), card)
        card = re.sub(r'font-serif text-2xl font-bold text-vr-(green|red)(" id="sd-pfval-' + ID + r'" data-sd="1">)(.*?)(</span>)',
                      lambda m: "font-serif text-2xl font-bold " + tone + m.group(2) + pct(c["ytd"]) + m.group(4), card)
        card = re.sub(r'(id="sd-pfdelta-' + ID + r'">)(.*?)(</span>)', lambda m: m.group(1) + c["year"] + m.group(3), card)
        card = re.sub(r'(id="sd-pfnote-' + ID + r'">)(.*?)(<a )', lambda m: m.group(1) + note + m.group(3), card)
    card = card.replace(f'href="{BASE}"', f'href="{BASE}status/"').replace(f'href\\":\\"{BASE}\\"', f'href\\":\\"{BASE}status/\\"')   # title links to the status report
    for need in (NAME, SUB, c["signal"], pct(c["ytd"]), note, BASE + "status/"):
        assert need in card, f"card retarget failed: {need}"
    assert SRC not in card and SRC_NAME not in card
    return card


H_OPEN = '<div class="rounded-2xl border border-vr-border bg-vr-card p-7 flex flex-col">'
R_OPEN = '[\\"$\\",\\"div\\",null,{\\"className\\":\\"rounded-2xl border border-vr-border bg-vr-card p-7 flex flex-col\\"'


def drop_card(html, sid):
    k = html.find(f'id="sd-sigdot-{sid}"')
    if k < 0:
        return html, False
    a = html.rfind(H_OPEN, 0, k); html = html[:a] + html[match_div(html, a):]
    k = html.find(f'sd-sigdot-{sid}\\"'); a = html.rfind(R_OPEN, 0, k); e = match_bracket(html, a)
    assert html[a - 1] == ","; html = html[:a - 1] + html[e:]
    return html, True


def patch_home(html, c):
    before = html
    html, had_ours = drop_card(html, ID)
    html, had_old = drop_card(html, OLD)
    assert had_ours or had_old, "neither the InsideSPX card nor ours is on the front page - check the page by hand"
    assert f"sd-sigdot-{ID}" not in html and OLD not in html
    k = html.find(f'id="sd-sigdot-{SRC}"'); assert k > 0, "DefensiveBook card not found"
    a = html.rfind(H_OPEN, 0, k); e = match_div(html, a)
    html = html[:e] + retarget(html[a:e], c, False) + html[e:]
    k = html.find(f'sd-sigdot-{SRC}\\"'); assert k > 0
    a = html.rfind(R_OPEN, 0, k); e = match_bracket(html, a)
    html = html[:e] + "," + retarget(html[a:e], c, True) + html[e:]
    assert html.count(f"sd-pfval-{ID}") == 2 and html.count(f"sd-sigtext-{ID}") == 2 and html.count(f"sd-pfval-{SRC}") == 2
    assert before.count("sd-pfval-") == html.count("sd-pfval-"), "number of desk cards changed"
    return html, html != before


def main():
    dry = "--dry-run" in sys.argv
    s3 = session().client("s3")
    get = lambda k: s3.get_object(Bucket=BUCKET, Key=ROOT + k)["Body"].read().decode("utf-8")  # noqa: E731
    c = json.load(open(SITE / "desk_card.json"))
    changes = {}
    for k in ("Strategies/SectorExhaustionBreadth/index.html", "Strategies/SectorExhaustionBreadth/status/index.html"):
        changes[k] = (open(SITE / k).read(), "text/html")
    st, ch = patch_strategies(get("strategies/index.html"), c)
    if ch:
        changes["strategies/index.html"] = (st, "text/html")
    home, ch = patch_home(get("index.html"), c)
    if ch:
        changes["index.html"] = (home, "text/html")
    feed = json.loads(get("data/strategy_desk.json"))
    feed["strategies"].pop(OLD, None)
    feed["strategies"][ID] = json.load(open(SITE / "desk_entry.json"))
    changes["data/strategy_desk.json"] = (json.dumps(feed, indent=1, ensure_ascii=False), "application/json")
    if dry:
        for k, (body, _) in changes.items():
            p = ROOT_DIR / "results/site_patched" / k; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(body)
        print("dry run: wrote", list(changes), "to results/site_patched")
        return
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for k, (body, ctype) in changes.items():
        try:
            s3.copy_object(Bucket=BUCKET, CopySource={"Bucket": BUCKET, "Key": ROOT + k}, Key=f"veerock-site/backups/{ts}-veerock-site-static-{k.replace('/', '-')}")
            print("backed up", k)
        except s3.exceptions.ClientError:
            print("new file", k)
        s3.put_object(Bucket=BUCKET, Key=ROOT + k, Body=body.encode("utf-8"), ContentType=ctype + ("; charset=utf-8" if ctype == "text/html" else ""),
                      CacheControl="public, max-age=60, must-revalidate")
        print("uploaded", k)
    paths = ["/", "/index.html", "/strategies/*", "/Strategies/SectorExhaustionBreadth/*", "/data/strategy_desk.json"]
    inv = session().client("cloudfront").create_invalidation(DistributionId=DIST, InvalidationBatch={
        "Paths": {"Quantity": len(paths), "Items": paths}, "CallerReference": f"seb-{ts}-{time.time()}"})
    print("invalidation", inv["Invalidation"]["Id"], "| backups prefix", f"veerock-site/backups/{ts}-")


if __name__ == "__main__":
    main()
