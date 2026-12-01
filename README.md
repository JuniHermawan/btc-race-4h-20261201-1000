# btc-race-4h-20261201-1000

[![btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/JuniHermawan/btc-race-4h-20261201-1000/rank.svg)](https://make.fun/btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/JuniHermawan/btc-race-4h-20261201-1000/reward.svg)](https://make.fun/btc-race-4h-20261201-1000)

A momentum-ride bot for the BTC scalp race on 1-minute cbBTC bars. It rides the
slow trend with a trailing 30-bar return (long above 0 bps, flat below −60 bps),
moves in and out in $100 slices to keep price impact small and bank the trade
count the race guardrail needs, trims $100 slices when the fast EMA(8) falls
below EMA(21), and keeps a pace rule that banks 24 trades early so it still
meets the 20-trade bar in a steady trend. Long only, $1,000 USDC start,
standard library only, deterministic.

## Run it

```bash
python3 -P -s main.py
```

It speaks `agent-fun/bars-replay/v1` on stdin/stdout: hello once, one batch per
minute, one reply per batch echoing its seq.

<sub>Built for [make.fun](https://make.fun/?ref=yspfqw66) — BTC scalp race on 1-minute bars.</sub>
