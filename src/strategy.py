"""Sector Exhaustion Breadth - the production version of study 6, configuration A.

Rule (fixed since study 6, nothing re-tuned here):
  * universe: point-in-time S&P 500 members, grouped into the 11 GICS sectors
  * per sector, the 30 biggest members by trailing 250-day dollar volume
  * a stock "fires" when TD Sequential buy 13 and TD Combo buy 13 both print within 10 bars
  * a sector activates on a day one of its top-30 stocks fires and a different one fired on the
    same day or in the previous 10 trading days
  * buy that sector's ETF at the next open, hold 21 trading days,
    a new activation restarts the clock; no stop; idle money in 13-week T-bills; 10 bps per side
  * leverage LEV = 9: each active sector gets 9/11 of the book (1/11 unlevered), rebalanced daily;
    whatever exposure exceeds 100% of the book is borrowed at the T-bill rate + FIN (1% a year)

Run:  python3 src/strategy.py      -> results/site/data.json (+ csv logs), read by site_report.py
Only completed sessions are used: today's bar is dropped while the US market is still open.
"""
import json, sys, pathlib
from datetime import datetime, timezone
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import backtest as bt, study5
from demark import td_buy_signals, joint_signal
from study6 import ETF, risk
from study12 import recovery_stats

ROOT = bt.ROOT
START, OOS, HOLD, WINDOW, NEED, TOP = "2008-01-01", "2023-10-11", 21, 10, 2, 30
NAME = "Sector Exhaustion Breadth"
LEV, FIN = 9, 0.01
LEV_TABLE = (1, 2, 3, 5, 7, 9, 11)
SHORT = {"Information Technology": "Technology", "Consumer Discretionary": "Cons. Discretionary",
         "Consumer Staples": "Cons. Staples", "Communication Services": "Communication"}


def last_session():
    idx = pd.read_csv(ROOT / "data/prices_etf/SPY.csv", index_col=0, parse_dates=True).index
    now = datetime.now(timezone.utc)
    if idx[-1].date() == now.date() and (now.hour, now.minute) < (21, 30):
        return idx[-2]
    return idx[-1]


CUT = last_session()


def etf_frame(tk):
    d = pd.read_csv(ROOT / f"data/prices_etf/{tk}.csv", index_col=0, parse_dates=True)
    d = d[d.index <= CUT]
    f = d["Adj Close"] / d["Close"]
    x = pd.DataFrame({"o": d["Open"] * f, "l": d["Low"] * f, "c": d["Adj Close"], "raw": d["Close"], "raw_o": d["Open"]})
    x["above"] = x.c > x.c.rolling(100).mean()
    return x


def stock_frame(d, member):
    d = d[d.index <= CUT]
    d = d[(d[["Open", "High", "Low", "Close"]] > 0).all(axis=1)]
    o, h, l, c = (d[k].values.astype(float) for k in ["Open", "High", "Low", "Close"])
    b = td_buy_signals(o, h, l, c)
    x = pd.DataFrame({"close": c, "joint": joint_signal(b["seq13"], b["combo13"], b["sell9"], WINDOW)}, index=d.index)
    for k in ("seq13", "combo13", "sell9", "seq_run", "combo_run", "bs"):
        x[k] = b[k]
    x["dv"] = (d["Close"] * d["Volume"]).rolling(250, min_periods=120).mean()
    x["member"] = member.reindex(d.index).fillna(False).values
    return x


def frames():
    """{sector: {ticker: frame}} - same membership rules as studies 5 and 6."""
    out = {s: {} for s in ETF}
    px, member, _ = bt.load()                                  # technology: dated hand-built map
    for t, d in px.items():
        if t != "GOOG":
            out["Information Technology"][t] = stock_frame(d, member[t])
    smap = pd.read_csv(ROOT / "data/sector_map_all.csv").dropna(subset=["sector"]).set_index("ticker").sector
    tech = pd.read_csv(ROOT / "data/tech_sector_map.csv").set_index("ticker")
    mem = pd.read_csv(ROOT / "data/sp500_ticker_start_end.csv", parse_dates=["start_date", "end_date"])
    for t, rows in mem.groupby("ticker"):
        f = ROOT / f"data/prices_all/{t}.csv"
        if t not in smap.index or not f.exists():
            continue
        d = pd.read_csv(f, index_col=0, parse_dates=True)
        m = pd.Series(False, index=d.index)
        for _, r in rows.iterrows():
            m[(d.index >= r.start_date) & (d.index < (r.end_date if pd.notna(r.end_date) else pd.Timestamp("2100-01-01")))] = True
        s = smap[t]
        if t in tech.index:                                    # tech stock-days belong to the tech sleeve only
            fr, to = tech.at[t, "it_from"], tech.at[t, "it_to"]
            if isinstance(to, str):
                m &= d.index >= to
            elif isinstance(fr, str):
                m &= d.index < fr
            else:
                continue
            if s == "Information Technology":
                continue
        elif s == "Information Technology":
            continue
        out[s][t] = stock_frame(d, m)
    return out


def panels(F, tc):
    """per sector: fired-and-top30 matrix, top30 matrix, count of distinct recent firers, activation series"""
    P = {}
    for s, fr in F.items():
        M = pd.DataFrame({t: x.member.astype(bool) for t, x in fr.items()}).reindex(tc).fillna(False).astype(bool)
        D = pd.DataFrame({t: x.dv for t, x in fr.items()}).reindex(tc)
        top = D.where(M).rank(axis=1, ascending=False) <= TOP
        S = pd.DataFrame({t: x.joint for t, x in fr.items()}).reindex(tc).fillna(False).astype(bool) & top
        recent = S.astype(int).rolling(WINDOW + 1, min_periods=1).max()
        act = S.any(axis=1) & (recent.sum(axis=1) >= NEED)
        P[s] = dict(S=S, top=top, recent=recent, act=act)
    return P


def pct(a, b):
    return (a / b - 1) * 100


def main():
    F = frames()
    spy = etf_frame("SPY")
    tc = spy.index[spy.index >= "2007-01-01"]
    P = panels(F, tc)
    cal = tc[tc >= START]
    irx = pd.read_csv(ROOT / "data/prices_etf/_IRX.csv", index_col=0, parse_dates=True)["Close"]
    cash = (irx.reindex(cal).ffill().fillna(0) / 100 / 252).values
    vix = pd.read_csv(ROOT / "data/prices_etf/_VIX.csv", index_col=0, parse_dates=True)["Close"].reindex(cal).ffill()
    n, last = len(cal), len(cal) - 1
    nxt = pd.bdate_range(cal[-1], periods=HOLD + 3)[1:]       # approximate future sessions (holidays ignored)

    R, I, trades, sectors, openpos = {}, {}, [], [], []
    for s, tk in ETF.items():
        x = etf_frame(tk).reindex(cal)
        act = P[s]["act"].reindex(cal).fillna(False).values
        S = P[s]["S"].reindex(cal).fillna(False)
        eq, T, inv = study5.sim(x, act, cash, 0, 0, "none")
        R[s], I[s] = eq.pct_change().fillna(eq.iloc[0] - 1), pd.Series(inv, cal)
        loc = {d: i for i, d in enumerate(cal)}
        for _, t in T.iterrows():
            a, b = loc[t.entry], loc[t.exit]
            names = sorted(S.columns[S.iloc[max(a - 1 - WINDOW, 0):b].any()])
            trades.append(dict(etf=tk, sector=s, entry=str(t.entry.date()), exit=str(t.exit.date()), days=b - a + 1,
                               activations=int(act[a - 1:b].sum()), ret=t.ret * 100, contrib=t.ret * 100 * LEV / len(ETF),
                               entry_px=float(x.raw_o.iloc[a]), exit_px=float(x.raw.iloc[b]),
                               vix=float(vix.iloc[a - 1]), stocks=" ".join(names), status="closed"))
        bh = bt.stats(x.c / x.c.iloc[0]); st = bt.stats(eq)
        sectors.append(dict(sector=s, etf=tk, trades=len(T), hit=float((T.ret > 0).mean() * 100), avg=float(T.ret.mean() * 100),
                            worst=float(T.ret.min() * 100), best=float(T.ret.max() * 100), in_mkt=float(inv.mean() * 100),
                            cagr=st["cagr"], maxdd=st["maxdd"], bh_cagr=bh["cagr"], bh_maxdd=bh["maxdd"]))
        if inv[last]:                                          # open position: rebuild entry and planned exit
            a = last
            while a > 0 and inv[a - 1]:
                a -= 1
            j = max(i for i in range(a - 1, last) if act[i])   # last activation that set the clock
            left = j + HOLD - last
            names = sorted(S.columns[S.iloc[max(a - 1 - WINDOW, 0):last + 1].any()])
            openpos.append(dict(etf=tk, sector=s, entry=str(cal[a].date()), entry_px=float(x.raw_o.iloc[a]), last_px=float(x.raw.iloc[last]),
                                ret=float(pct(x.c.iloc[last], x.o.iloc[a]) - 0.1), days_held=last - a + 1, days_left=int(left),
                                exit_est=str(nxt[left - 1].date()) if left > 0 else str(cal[last].date()),
                                activations=int(act[a - 1:last + 1].sum()), last_activation=str(cal[j].date()), stocks=" ".join(names)))
    R, I = pd.DataFrame(R), pd.DataFrame(I)
    base, expo1 = R.mean(axis=1), I.mean(axis=1)

    def lever(L):
        r = cash + L * (base - cash) - FIN / 252 * np.maximum(L * expo1 - 1, 0)
        return (1 + r).cumprod()
    eq1, eq = lever(1), lever(LEV)
    expo = expo1 * LEV
    lev_table = []
    for L in LEV_TABLE:
        e = lever(L); st_, yy = bt.stats(e), bt.yearly(e)
        lev_table.append(dict(lev=L, cagr=st_["cagr"], vol=st_["vol"], sharpe=st_["sharpe"], maxdd=st_["maxdd"], worst_day=float(e.pct_change().min() * 100),
                              worst_year=float(yy.min() * 100), best_year=float(yy.max() * 100), losing=int((yy < 0).sum()), end=st_["total"],
                              avg_expo=float(expo1.mean() * L * 100), peak_expo=float(expo1.max() * L * 100)))
    spy_eq = spy.c.reindex(cal) / spy.c.reindex(cal).iloc[0]
    mm = pd.Series(np.cumprod(1 + cash), cal)
    ew = (1 + pd.DataFrame({s: etf_frame(tk).c.reindex(cal).pct_change() for s, tk in ETF.items()}).mean(axis=1).fillna(0)).cumprod()

    def full(e, expo=None):
        d = risk(e, expo)
        x = e.pct_change().fillna(0) - cash
        d["Return above T-bills %/yr"] = x.mean() * 252 * 100
        d["Sharpe above T-bills"] = x.mean() / x.std() * np.sqrt(252) if x.std() > 1e-9 else None
        rs, D = recovery_stats(e)
        d.update(rs)
        return {k: (None if v is None or (isinstance(v, float) and not np.isfinite(v)) else float(v)) for k, v in d.items()}, D

    stats, dd_tab = {}, None
    for k, e, ex in (("Strategy", eq, expo), ("Unlevered", eq1, expo1), ("SPY buy & hold", spy_eq, None), ("11 sector ETFs, equal weight", ew, None), ("T-bills only", mm, None)):
        stats[k], D = full(e, ex)
        if k == "Strategy":
            dd_tab = D.sort_values("depth").head(6)

    def since(e, d):
        return float(pct(e.iloc[-1], e[e.index <= d].iloc[-1]))
    y0 = pd.Timestamp(cal[-1].year, 1, 1) - pd.Timedelta(days=1)
    q0 = pd.Timestamp(cal[-1].year, 3 * ((cal[-1].month - 1) // 3) + 1, 1) - pd.Timedelta(days=1)
    m0 = pd.Timestamp(cal[-1].year, cal[-1].month, 1) - pd.Timedelta(days=1)
    perf = {k: dict(ytd=since(e, y0), qtd=since(e, q0), mtd=since(e, m0), d1=float(pct(e.iloc[-1], e.iloc[-2])))
            for k, e in (("strategy", eq), ("unlevered", eq1), ("spy", spy_eq), ("tbills", mm))}
    cash_s = pd.Series(cash, cal)
    ytd_sector = {s: float((R[s] - cash_s)[R.index > y0].sum() * 100 * LEV / len(ETF)) for s in ETF}   # arithmetic points above cash

    yr = pd.DataFrame({"strategy": bt.yearly(eq) * 100, "unlevered": bt.yearly(eq1) * 100, "spy": bt.yearly(spy_eq) * 100, "tbills": bt.yearly(mm) * 100})
    yr.index = yr.index.year
    tr_year = pd.Series([int(t["entry"][:4]) for t in trades]).value_counts()
    yr["trades"] = [int(tr_year.get(y, 0)) for y in yr.index]
    yr["exposure"] = expo.groupby(cal.year).mean().values * 100
    me = eq.resample("ME").last()
    mr = pd.concat([pd.Series([1.0], index=[cal[0] - pd.Timedelta(days=1)]), me]).pct_change().dropna() * 100
    monthly = {int(y): [None if (y, m) not in zip(mr.index.year, mr.index.month) else float(mr[(mr.index.year == y) & (mr.index.month == m)].iloc[0])
                        for m in range(1, 13)] for y in sorted(set(mr.index.year))}

    # ---- what we are waiting for
    watch, sector_now = [], []
    for s, tk in ETF.items():
        top_now = P[s]["top"].iloc[-1]
        rec = P[s]["recent"].iloc[-1]
        fired = []
        for t in rec.index[rec > 0]:
            col = P[s]["S"][t]
            ago = len(col) - 1 - int(np.flatnonzero(col.values)[-1])
            fired.append(dict(ticker=t, ago=ago, left=WINDOW - ago))
        act_last = bool(P[s]["act"].iloc[-1])
        running = 0
        for t in top_now.index[top_now]:
            x = F[s][t]
            if x.index[-1] != tc[-1]:
                continue
            sq, cb = int(x.seq_run.iloc[-1]), int(x.combo_run.iloc[-1])
            tail = x.iloc[-(WINDOW + 1):]
            half, half_left = "", None
            if not tail.joint.any():
                for kind in ("seq13", "combo13"):
                    hits = np.flatnonzero(tail[kind].values)
                    if len(hits) and not tail.sell9.values[hits[-1]:].any():
                        ago = len(tail) - 1 - hits[-1]
                        if ago < WINDOW:                       # the other 13 can still arrive in time
                            half, half_left = ("Sequential 13" if kind == "seq13" else "Combo 13"), int(WINDOW - ago)
            if sq < 0 and cb < 0 and not half:
                continue
            running += 1
            sq_eff = 13 if half == "Sequential 13" else max(sq, 0)
            cb_eff = 13 if half == "Combo 13" else max(cb, 0)
            if (half and min(sq_eff, cb_eff) >= 0 and (sq >= 0 or cb >= 0)) or min(sq_eff, cb_eff) >= 7:
                watch.append(dict(sector=s, etf=tk, ticker=t, close=float(x.close.iloc[-1]), seq=sq if sq >= 0 else None,
                                  combo=cb if cb >= 0 else None, half=half, half_left=half_left,
                                  need=int((13 - sq_eff) + (13 - cb_eff)), score=int(min(sq_eff, cb_eff))))
        op = next((p for p in openpos if p["sector"] == s), None)
        state = "BUY at next open" if act_last and not op else "IN POSITION" if op else "ARMED" if fired else "waiting"
        x = etf_frame(tk)
        sector_now.append(dict(sector=s, etf=tk, state=state, fired=sorted(fired, key=lambda f: f["ago"]), running=running,
                               top_n=int(top_now.sum()), last_px=float(x.raw.iloc[-1]), vs100=float(pct(x.c.iloc[-1], x.c.rolling(100).mean().iloc[-1])),
                               d21=float(pct(x.c.iloc[-1], x.c.iloc[-22])), restart=bool(act_last and op),
                               last_trade=next((t["exit"] for t in reversed(sorted(trades, key=lambda t: t["exit"])) if t["sector"] == s), None)))
    watch.sort(key=lambda w: (w["need"], -w["score"]))
    sig_recent = []                                            # every top-30 stock signal in the last 63 sessions
    for s in ETF:
        S = P[s]["S"].iloc[-63:]
        for d, t in zip(*np.nonzero(S.values)):
            sig_recent.append(dict(date=str(S.index[d].date()), sector=s, etf=ETF[s], ticker=S.columns[t],
                                   activated=bool(P[s]["act"].loc[S.index[d]])))
    sig_recent.sort(key=lambda r: r["date"], reverse=True)

    spy200 = float(pct(spy.c.iloc[-1], spy.c.rolling(200).mean().iloc[-1]))
    trades.sort(key=lambda t: (t["entry"], t["etf"]))
    T = pd.DataFrame(trades)
    step = np.r_[np.arange(0, n - 1, 5), n - 1]                # weekly points for the chart
    dd = (eq / eq.cummax() - 1) * 100
    out = dict(
        name=NAME, lev=LEV, fin=FIN, lev_table=lev_table, worst_days=[dict(date=str(d.date()), ret=float(v * 100), active=int(I.loc[d].sum())) for d, v in eq.pct_change().nsmallest(5).items()], asof=str(cal[-1].date()), generated=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), start=START, oos=OOS,
        stats=stats, perf=perf, ytd_sector=ytd_sector, yearly=yr.reset_index(names="year").to_dict("records"), monthly=monthly,
        sectors=sectors, trades=trades, open=openpos, sector_now=sector_now, watch=watch[:40], signals_recent=sig_recent,
        drawdowns=[{k: (None if isinstance(v, float) and v != v else str(v) if k in ("peak", "trough", "recovered") else float(v)) for k, v in r.items()} for r in dd_tab.to_dict("records")],
        market=dict(spy=float(spy.raw.iloc[-1]), spy_vs200=spy200, vix=float(vix.iloc[-1]), tbill=float(irx[irx.index <= CUT].iloc[-1])),
        exposure_now=float(expo.iloc[-1] * 100), n_active_hist={int(k): int(v) for k, v in I.sum(axis=1).value_counts().sort_index().items()},
        trade_summary=dict(n=len(T), hit=float((T.ret > 0).mean() * 100), avg=float(T.ret.mean()), med=float(T.ret.median()),
                           avg_win=float(T.ret[T.ret > 0].mean()), avg_loss=float(T.ret[T.ret <= 0].mean()),
                           best=float(T.ret.max()), worst=float(T.ret.min()), avg_days=float(T.days.mean()),
                           n_oos=int((T.entry >= OOS).sum()), hit_oos=float((T.ret[T.entry >= OOS] > 0).mean() * 100),
                           avg_oos=float(T.ret[T.entry >= OOS].mean())),
        coverage=dict(stocks=int(sum(len(v) for v in F.values())),
                      signals=int(sum(int(P[s]["S"][P[s]["S"].index >= START].values.sum()) for s in ETF)),
                      activations=int(sum(int(P[s]["act"][P[s]["act"].index >= START].sum()) for s in ETF))),
        chart=dict(dates=[str(d.date()) for d in cal[step]], strategy=[round(float(v), 4) for v in eq.values[step]],
                   spy=[round(float(v), 4) for v in spy_eq.values[step]], unlev=[round(float(v), 4) for v in eq1.values[step]], tbills=[round(float(v), 4) for v in mm.values[step]],
                   dd=[round(float(dd.values[max(i - 4, 0):i + 1].min()), 2) for i in step],
                   active=[int(I.values[max(i - 4, 0):i + 1].sum(axis=1).max()) for i in step]))
    site = ROOT / "results/site"; site.mkdir(parents=True, exist_ok=True)
    (site / "data.json").write_text(json.dumps(out, indent=1, default=float))
    T.to_csv(ROOT / "results/seb_trades.csv", index=False)
    pd.DataFrame({"strategy": eq, "unlevered": eq1, "spy": spy_eq, "tbills": mm}).to_csv(ROOT / "results/seb_equity.csv")
    s = stats["Strategy"]
    print(f"as of {out['asof']}: CAGR {s['CAGR %']:.2f}%  maxDD {s['Max DD %']:.2f}%  Sharpe {s['Sharpe']:.2f}  trades {len(T)}  "
          f"YTD {perf['strategy']['ytd']:.2f}%  QTD {perf['strategy']['qtd']:.2f}%  MTD {perf['strategy']['mtd']:.2f}%")
    print("open:", [(p["etf"], p["entry"], round(p["ret"], 1), p["days_left"]) for p in openpos])
    print("sector states:", {r["etf"]: r["state"] for r in sector_now})
    print("watch top:", [(w["ticker"], w["seq"], w["combo"], w["half"]) for w in watch[:8]])


if __name__ == "__main__":
    main()
