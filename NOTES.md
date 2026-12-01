# NOTES — btc-race-4h-20261201-1000

## Design
- Core: trailing 30-bar return, hysteresis long > 0 bps / flat < −60 bps.
- Slices: $100/bar toward target (10 slices = full $1,000 position). Slicing
  costs the same fee/slippage per dollar and far less impact than one big order.
- Trims: up to 4 × $100 slices out when EMA(8) < EMA(21), bought back on
  recovery; ≥ 6 bars between trim actions; effective target is net of trims.
- Pace: until 24 filled trades are banked, trims also fire on mild 5-bar
  return conditions, so the bot clears the ≥ 20-trade race guardrail even in
  a steady trend. After 24 trades it trades on signal only.
- max_slippage_bps 100 on every order; flat bars skipped; warmup bars skipped.
- Stdlib only; deterministic (float EMAs, no randomness/clock/env).

## Dev-window recon (kit data, 1,440 bars)
BTC +290 bps over 24h; mean |1m return| 4.84 bps; 134 flat bars; max 1m move
±52 bps. Offline sim (cost model later confirmed against the grader within
~$1 on the ema-cross baseline): fast full-size momentum loses money
(EMA 8/21 cross: −$74), buy-and-hold ≈ +$25, slow sliced trend ≈ +$15–22.

## Practice scores (grade-local, dev window, --driver process --worktree)
| ver | design | net PnL | trades | max DD | 2x-fees PnL | result_sha256 |
|-----|--------|--------:|-------:|-------:|------------:|---------------|
| v1 | ret30 core + $100 slices + momentum trims (EMA8<EMA21), pace 24 | +$3.32 | 202 | 2.87% | −$5.11 | d7ba6e88… |
| v2 | reversion trims (sell r5>+35, rebuy r5<−5), pace 24 | +$10.11 | 135 | 3.32% | +$4.28 | 38f99d12… |
| v3 | v2 + pace 30 (identical action log to v2 on dev; more headroom on race-proxy blocks) | +$10.11 | 135 | 3.32% | +$4.28 | 90f47d46… (final worktree; graded twice, identical) |
| v4 | v3 + trim cooldown 6→3 bars | +$9.42 | 147 | 3.30% | +$3.13 | 1477c790… |

Final: v3 (best dev PnL; v4's extra trades cost $0.69 for margin not needed —
race-proxy worst 240-bar block is 27 trades for v3, vs the 20-trade bar).
House baselines for comparison (grade-local): ema-cross −$74.32, 56 trades.
Offline sim note: an early sim overstated PnL by ~$17 because it sold $100
of BTC on exits even when the remaining position was worth less, then
clamped negative qty to zero (phantom proceeds). The corrected sim
(capped sells, like the bot's _sell_qty) reproduces the grader to ~$0.03.
Determinism: every grade's L1 regrade reproduced byte for byte; final v3
graded twice with identical result_sha256 (see report).
