# DeMark Combo + Sequential joint buy signal — tech sector, 2008 → Nov 2026

**Verdict: the joint Combo-13 + Sequential-13 buy signal shows no edge.** Tested on
point-in-time S&P 500 Information Technology members, it did slightly *worse* than
buying a random tech stock on the same day. Details in `results/report.txt`.

## Rules tested

| Item | Rule |
|---|---|
| Universe | S&P 500 members classified Information Technology **on the signal date** (membership history from `fja05680/sp500`; sector history hand-built in `data/tech_sector_map.csv`, including the 2018 and 2023 GICS reshuffles) |
| Buy setup | 9 consecutive closes below the close 4 bars earlier |
| Sequential 13 | from setup bar 9: 13 closes ≤ low two bars earlier; bar 13 also needs low ≤ close of bar 8 |
| Combo 13 (strict) | from setup bar 1: close ≤ low[-2], low ≤ low[-1], close < close[-1], close < previous count-bar close |
| Cancel / recycle | sell setup completes, or low above the setup's true high; new setup restarts the count if its range is 1–1.618× the old one |
| **Joint signal** | the second 13 prints within 10 bars of the first (one waits for the other), no sell setup in between |
| Entry | next day's open after the signal close |
| Costs | 10 bps per side |

Safeguards: signals are computed bar by bar (test in `src/test_demark.py` proves a
truncated history gives identical signals); signals use split-adjusted prices only,
returns use dividend-adjusted prices; the window of 10 bars was fixed before looking
at results and the 0/5/20 variants are all reported.

## Results

Joint signal, 246 events in 85 distinct months. "Excess" is versus the average
return of all tech members entered on the same day.

| Hold (days) | Mean return | Excess | t-stat (month-clustered) | Win rate |
|---|---|---|---|---|
| 5 | 0.32% | −0.19% | −0.5 | 55% |
| 10 | 0.26% | −0.62% | −1.3 | 53% |
| 20 | 0.93% | −0.21% | −0.3 | 55% |
| 40 | 1.91% | −0.78% | −0.8 | 52% |
| 60 | 3.46% | −1.77% | −1.7 | 59% |

- Excess is negative at every horizon, in both halves (2008–2016, 2017–2026), and under all three recycle rules.
- Same-bar joint signals (39 events) and 5- and 20-bar windows are no better.
- Sequential 13 alone *lags* peers by 1.55% over 60 days (t = −2.8): weak names kept lagging.
- As a portfolio (10 slots, idle cash earns nothing) the best joint variant made 2.6% a year against 15.8% for XLK buy-and-hold, because it is invested only 5–23% of the time and earns nothing extra while invested.
- Plain setup 9 and an RSI<30 control made more money simply by being invested more often; neither beats peers per trade.

## Study 2 — ideas from the earlier "joint 13" handoff (`src/study2.py`, `results/report2.txt`)

The handoff reported +4.15% per 21-day trade on S&P 500 longs (+6.66% when the market is
below its 200-day average). It used **today's** index members back to 2008 and data ending
10 Oct 2023. Re-tested here on point-in-time members through Nov 2026.

**Joint 13 buys, all sectors, 21-day hold**

| Group | Trades | Avg | Hit | Excess vs same-day peers (t) |
|---|---|---|---|---|
| Point-in-time members, all | 1,867 | +2.70% | 59% | +0.26% (0.6) |
| — market below 200-day | 927 | +5.33% | 65% | +1.06% (1.5) |
| — market above 200-day | 940 | +0.10% | 53% | −0.52% (−1.5) |
| — after 10 Oct 2023 (out of sample) | 356 | +2.38% | 58% | +0.05% (0.1) |
| Today's members (handoff's method), all | 1,948 | +3.45% | 61% | +0.68% (1.8) |
| Tech only, point-in-time | 245 | +1.02% | 54% | −0.29% (−0.4) |

- The regime effect is real and survives out of sample, but it is market timing: the signal does not pick better stocks than its peers.
- Using today's members adds about 0.75 points per trade and turns an insignificant excess into a "significant" one.
- Tech stocks remain the weak spot (the handoff also ranked Info Tech second-worst).

**Breadth trigger → buy XLK** (share of members with a joint buy 13 in the last 5 days; 21-day cooldown)

| Trigger | Events | XLK next 21d | Hit | XLK next 63d | Random-date 21d / 63d |
|---|---|---|---|---|---|
| ≥2% of all S&P members | 38 | +2.4% | 61% | +6.3% | +1.4% / +4.6% |
| ≥4% of all S&P members | 13 | +5.2% | 85% | +9.6% | same |
| ≥4% of tech members | 26 | +4.1% | 77% | +7.5% | same |
| ≥2% of all members, after Oct 2023 | 6 | +7.1% | 67% | +14.7% | +2.3% / +7.2% |

- The 4% triggers beat random dates in about 99% of resamples, but the events fall in roughly eight sell-off episodes, and three thresholds were tried.
- It failed in 2008: the worst 21-day result was −20% and the worst 63-day result −34% (2% trigger).
- Run as a stand-alone book (XLK for 21 days after a trigger, T-bills otherwise) it makes 4–6% a year against 15.8% for XLK buy-and-hold, because it is invested only 7–42% of the time. It is a timing overlay for adding exposure, not a replacement for holding.
- The ATR 2×/3× exit halves holding time and per-trade return and leaves Sharpe about unchanged; it did not materially cut drawdown here (−44% vs −47%).

## Limits

- **Survivorship gap.** 40 of 143 historical members (19% of member-days) have no free price history — nearly all acquired companies (Xilinx, EMC, Citrix, Red Hat…), one bankruptcy (SunEdison). Benchmarks use the same data, so the *excess* figures are comparable, but absolute returns are not exact.
- Sector history is reconstructed by hand; a few dates are approximate (Harris, Roper).
- The "DeMark" exit (stop below the 30-bar low, exit on sell setup 9) stops out 81% of trades — the stop sits too close to entry. It is reported, not tuned.
- Daily bars only; no sell side yet.

## Reproduce

```bash
pip install yfinance pandas numpy
python3 src/download.py
python3 src/test_demark.py
python3 src/backtest.py
python3 src/download_all.py
python3 src/download_etf.py   # study 6 also needs XLF XLE XLV XLI XLY XLP XLU XLB VNQ VOX and data/sector_map_all.csv
python3 src/study2.py
```

## Study 3 — every single tech signal as a trigger, buy and sell (`src/study3.py`, `results/report3.txt`)

Each joint 13 in a tech stock is traded three ways (stock, XLK, or the pair), for buy and for
sell signals. Risk statistics are in `results/s3_risk_stats.csv`; the chart is `results/s3_pnl.png`.
Buying XLK on a buy signal was the best of the six (3.0% a year, −23% drawdown), and every
variant of the sell signal lost money or made nothing. None came close to XLK buy-and-hold (15.8%).

## Study 4 — buy XLK when two of the 30 biggest tech stocks fire (`src/study4.py`, `results/report4.txt`)

Activation: a top-30 tech stock prints a joint buy 13 and a different top-30 stock did so on the
same day or within the previous 10 trading days. "Top 30" is ranked each day by trailing 250-day
dollar volume among that day's index members. Buy XLK at the next open, hold 21 days (restarted
by new activations), T-bills otherwise. 67 activation days form 19 episodes since 2008:
15 of 19 trades won (average +4.4%), but the Sep–Dec 2008 trade lost 28%. The book made 5.2% a
year invested 14% of the time, against 15.8% for XLK buy-and-hold. Dates are in
`results/s4_activations.csv`, risk statistics in `results/s4_risk_stats.csv`.

## Study 5 — trigger size, stop-loss, ban and 100-day filter (`src/study5.py`, `results/report5.txt`)

90 combinations of the study-4 XLK trigger: 1, 2 or 3 stocks; stop none/5%/8%/10%; ban after a
stop-out 0/21/63 days; XLK above/below its 100-day average or no filter. Full grid in
`results/s5_grid.csv`. Main findings: activations with XLK above its 100-day average lose money;
a 5% stop is too tight; an 8–10% stop only helps when paired with a ban, and then it roughly
halves the worst drawdown for about 1 point of yearly return. Each cell has only 13–35 trades and
the drawdown improvement comes almost entirely from 2008.

## Study 6 — every sector, combined into one book (`src/study6.py`, `results/report6.txt`)

The study-4/5 trigger is run on each of the 11 sectors (30 biggest point-in-time members,
sector ETF bought on activation) and the sleeves are combined. The plain two-stock trigger
with 1/11 of capital per sector made 4.4% a year with a −20% worst drawdown and 12% average
exposure; SPY made 10.9% with −52%. The stop, ban and 100-day filter that helped in tech made
most other sectors worse. Per-sector results: `results/s6_per_sector.csv`; joint risk
statistics: `results/s6_joint_risk.csv`; chart: `results/s6_joint_pnl.png`.
Sector labels for former members come from Yahoo's current profile and today's labels are
applied to the whole history (except tech, which uses the dated map).

## Study 7 — 2x leverage and an SPY short leg (`src/study7.py`, `results/report7.txt`)

The all-sector book (study 6, version A, 1/11 per sector) with the sector ETFs at 2x and an
unleveraged SPY short opened and closed with each sector position. 2x long alone: 6.8% a year,
−37% drawdown. Adding the SPY short brings it back to 4.3% and −22%, the same as the unleveraged
book: SPY rose as much as the sector ETFs after a trigger (3.4% a year each), so a 1x long / 1x
short version earns only the T-bill rate. The rebate on the short proceeds (T-bill less an assumed
0.25% borrow fee) averaged 1.39% a year, weighted by short size. Risk statistics:
`results/s7_risk_stats.csv`; implied repo by year: `results/s7_implied_repo.csv`.

## Study 8 — trade with the move at countdown bar 4/5, fade via XLK at the joint 13 (`src/study8.py`, `results/report8.txt`)

Tech stocks: short at bar 4 or 5 of a Sequential buy countdown (buy at bar 4 or 5 of a sell
countdown); at the joint 13, add the opposite XLK position for 21 days, then close both.
The short leg lost about 11% a year (stocks rose 3% on average while the short was open); the
long leg made 5–7% a year but trailed XLK over the same days. Only 13–27% of positions reached a
joint 13; most were closed when the countdown was cancelled, which locks in a loss by construction.
Risk statistics: `results/s8_risk_stats.csv`.

## Study 9 — the all-sector book with calls instead of ETFs (`src/study9.py`, `results/report9.txt`)

Calls on the sector ETFs are priced with Black-Scholes (vol = VIX or VIX3M scaled by the sector's
realised-vol ratio to SPY), because free option price history does not exist. At-the-money calls
(30 or 60 days) roughly break even on premium and the book earns about the T-bill rate
(1.4–1.7% a year against 4.4% for the ETF version); 20-delta calls lose 23–32% of premium on
average. Implied vol at purchase averaged about 30%: the trigger fires in sell-offs, when options
are most expensive. Risk statistics: `results/s9_risk_stats.csv`.

## Study 10 — selling puts and put spreads at activation (`src/study10.py`, `results/report10.txt`)

Same model pricing as study 9. Selling a cash-secured at-the-money 30-day put on the sector ETF
at each activation made 3.2% a year with a −14% drawdown (ETF book: 4.4%, −20%); out-of-the-money
puts and spreads made 1.6–2.2% with −4% to −8% drawdowns. Measured above T-bills and per unit of
volatility, put selling is about equal to the ETF book and the spreads are worse: the structures
scale the same exposure down rather than add an edge. Risk statistics: `results/s10_risk_stats.csv`.

## Study 11 — SPY instead of sector ETFs, and ETF + put-spread books combined (`src/study11.py`, `results/report11.txt`)

Putting each active sector's 1/11 slice into SPY instead of its own ETF made 3.9% a year (ETF
book 4.4%) with the same −20% drawdown. Going all-in on SPY whenever any sector is active is much
worse (3.0% a year, −46% drawdown, invested half the time); requiring three active sectors gives
5.3% and −42%. The put-spread book moves almost exactly with the ETF book (daily correlation
0.95), so running both adds size rather than diversification: 4.8% a year, −26% drawdown.
Risk statistics: `results/s11_risk_stats.csv`.

## Study 12 — XLK only: ETF book, put-spread book, 50/50 mix, with recovery times (`src/study12.py`, `results/report12.txt`)

Full capital on the two-of-top-30 tech trigger, idle money in a money-market account. ETF book
5.2% a year, −39% drawdown, 2.8 years to regain the 2008 high; put-spread book (modelled prices)
2.0%, −17%, 8.3 years; 50/50 mix 3.7%, −28%, 2.8 years. Outside 2008 every drawdown of the mix
recovered within five months. Risk statistics: `results/s12_risk_stats.csv`; chart:
`results/s12_pnl.png`; drawdown lists: `results/s12_drawdowns_*.csv`.

## Study 13 — all-sector ETF book + the same strategy as put spreads, with recovery times (`src/study13.py`, `results/report13.txt`)

ETF book 4.4% a year, −20% drawdown, 2008 loss recovered in 126 days from the low; put-spread
book (modelled prices) 2.0%, −7%, 952 days; 50/50 mix 3.2%, −13%, 134 days. Risk statistics:
`results/s13_risk_stats.csv`; chart: `results/s13_pnl.png`; drawdown lists: `results/s13_drawdowns_*.csv`.

## Study 14 — trade-by-trade log (`src/study14.py`)

Every trade of the all-sector book with the matching put spreads: `results/s14_trades_all.csv`
(231 trades, 2008 – Nov 2026) and `results/s14_trades_2008_2009.csv` (33 trades).


## Sector Exhaustion Breadth (published 8 Dec 2026, then withdrawn the same day)

Withdrawn from the site with `src/undeploy_site.py` because the result is not good enough: it trails buy-and-hold
unlevered and nearly wipes out at 9x. The code and the rendered pages stay in this repository for reference.

Study 6, configuration A, packaged as a strategy and published on the ZembiHF site in the TradFI slot that
InsideSPX Momentum had.

- Rule: per sector, when two of the 30 biggest point-in-time S&P 500 members print a joint Sequential + Combo
  buy 13 within 10 trading days, buy the sector ETF at the next open with 1/11 of the book for 21 trading days
  (a new activation restarts the clock); T-bills otherwise; no stop; 10 bps per side.
- Unlevered, to 7 Dec 2026: 4.35% a year, -19.6% max drawdown, Sharpe 0.58, 233 trades, 66% winners, 12.5% average exposure.
- Published at 9x leverage (`LEV = 9` in `src/strategy.py`: each active sector gets 9/11 of the book, rebalanced daily,
  borrowing at T-bill + 1%): 3.6% a year, -94.5% max drawdown, worst day -55.7%, 6 losing years of 19, end value 1.97.
  Leverage table 1x-11x is in the report; about 5x was the most the history rewarded (9.6% a year, -74% drawdown).
  Close-to-close returns only, so intraday margin liquidation is not modelled.
- The equity curve matches study 6 "A equal 1/11" to 5e-7 on the common dates.

Files: `src/strategy.py` (backtest, trade log, open positions, watch list -> `results/site/data.json`,
`results/seb_trades.csv`, `results/seb_equity.csv`), `src/site_report.py` (full report and "what is on now" pages
under `results/site/Strategies/SectorExhaustionBreadth/`), `src/deploy_site.py` (patches the live site; backs up
every file it overwrites; needs AWS_Key / AWS_Pass and boto3).

Daily refresh:

```
python3 src/download_etf.py && python3 src/download.py && python3 src/download_all.py
python3 src/strategy.py && python3 src/site_report.py
python3 src/deploy_site.py --dry-run   # then without --dry-run
```

Only completed sessions are used (today's bar is dropped until 21:30 UTC). The index membership file ends in
September 2026. `demark.py` now also returns the running countdown counts (`seq_run`, `combo_run`).
