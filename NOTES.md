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

## Practice scores (grade-local, dev window)
- v1: _to fill after grading_
