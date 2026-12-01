"""BTC scalp race bot: slow-trend core + sliced entries/exits + fast trims.

Protocol: agent-fun/bars-replay/v1, via the vendored kit shim (vendor/makefun_bars.py).
Standard library only. Deterministic: no randomness, no wall clock, no env, no
files outside /bot. One symbol (CBBTC), long only, $1,000 USDC start.

Design (calibrated on the published 24h dev window: 1,440 bars, BTC +290 bps,
mean |1m return| 4.84 bps, max 1m move ~52 bps; a full-size round trip costs
~26-40 bps in fee + slippage + impact, so fast full-size momentum trading
loses money and the only profitable shape is: stay long through the trend,
trade in small slices, and exit on a clear reversal):

- Core trend: trailing 30-bar return with hysteresis. Long when the 30-bar
  return is above 0 bps; flat when it falls below -60 bps. Between the two
  thresholds the previous stance holds, so chop does not whipsaw the core.
- Sliced moves: the position moves toward its target one $100 slice per bar.
  Slicing a $1,000 entry into ten $100 buys costs the same fee/slippage per
  dollar and much less price impact (impact grows with size squared), and it
  is what banks the trade count the race guardrail needs (>= 20 trades).
- Fast trims: while at target, up to 4 x $100 slices are sold when the
  5-bar return runs hot (above +35 bps, taking profit into strength) and
  bought back when it cools (below -5 bps, buying the dip). At most one trim
  action per 6 bars. The effective target is net of trimmed slices, so a
  trim never fights the core target. (An earlier momentum version trimmed
  on EMA(8) < EMA(21) and lost ~$8 on the dev window; selling strength and
  buying weakness scores better and also trades more often in a steady
  trend, which is what the race guardrail needs.)
- Pace rule: until 24 filled trades are banked, trim actions also fire on
  milder 5-bar returns (sell above +10 bps, buy back below +5 bps), so the
  bot reaches the race guardrail (>= 20 trades per 240 bars) even in a
  steady trend where the core alone would sit still. Once 24 trades are
  banked the pace rule goes quiet and the bot trades on signal only.
- Flat bars (close unchanged) produce no new signal and no order.
- Every order caps max_slippage_bps at 100 (1% past the latest close).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
SLICE = 100_000_000  # $100 in micro-USDC (quote units)
MAX_SLIPPAGE_BPS = 100
RET_LOOKBACK = 30
RET_ENTER_BPS = 0
RET_EXIT_BPS = -60
TRIM_MAX = 4
TRIM_COOLDOWN_BARS = 6
TRIM_SELL_R5_BPS = 35.0   # sell a slice into 5-bar strength above this
TRIM_BUY_R5_BPS = -5.0    # buy a slice back on a 5-bar dip below this
PACE_SELL_R5_BPS = 10.0   # pace rule: milder sell threshold while <24 trades banked
PACE_BUY_R5_BPS = 5.0     # pace rule: milder rebuy threshold while <24 trades banked
PACE_TRADES = 24

closes = []          # float USD closes, oldest first
base_target = 0.0    # 0.0 flat / 1.0 long, from the 30-bar return hysteresis
trim_out = 0         # $100 slices currently trimmed out of the core position
last_act_seq = -10**9
trades_filled = 0


def _sell_qty(state, symbol, value_units):
    """Qty units that sell ~value_units worth at the latest close (int math).

    Starts from the proportional qty, then bumps it in small steps until the
    sale is worth at least value_units at the latest close, so integer
    truncation can never push a $100 slice below the minimum notional and
    get it rejected; capped at the held qty (selling the whole position is
    exempt from the minimum anyway).
    """
    held = state.positions.get(symbol)
    if held is None or held.qty <= 0:
        return 0
    pos_val = state.value(symbol, held.qty)
    if pos_val <= 0:
        return 0
    if value_units >= pos_val:
        return held.qty
    qty = held.qty * value_units // pos_val + 1
    while qty < held.qty and state.value(symbol, qty) < value_units:
        qty += 1000
    return qty if qty < held.qty else held.qty


def on_batch(state, batch):
    global base_target, trim_out, last_act_seq, trades_filled
    for fill in batch.get("fills", []):
        if fill.get("status") == "filled":
            trades_filled += 1
    if state.warming_up:
        return []
    bar = None
    for b in batch.get("bars", []):
        if b.get("symbol") == SYMBOL:
            bar = b
            break
    if bar is None:
        return []
    close = int(bar["c"])
    price_scale = state.hello["symbols"][0]["price_scale"]
    close_usd = close / (10 ** price_scale)
    if closes and close_usd == closes[-1]:
        return []  # flat bar: no new signal, no order
    closes.append(close_usd)

    held = state.positions.get(SYMBOL)
    if held is None or held.qty <= 0:
        trim_out = 0
    pos_val = state.value(SYMBOL, held.qty) if held is not None else 0

    if len(closes) > RET_LOOKBACK:
        ret30 = (closes[-1] / closes[-1 - RET_LOOKBACK] - 1.0) * 10000.0
        if ret30 > RET_ENTER_BPS:
            base_target = 1.0
        elif ret30 < RET_EXIT_BPS:
            base_target = 0.0

    equity = state.equity
    want = int(base_target * equity) - trim_out * SLICE
    diff = want - pos_val
    orders = []
    if diff >= SLICE:
        amt = min(state.cash, diff, SLICE)
        if amt >= SLICE:
            orders.append({"side": "buy", "symbol": SYMBOL,
                           "notional_quote_units": amt,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
            last_act_seq = state.seq
    elif diff <= -SLICE and held is not None and held.qty > 0:
        qval = min(-diff, SLICE)
        qty = _sell_qty(state, SYMBOL, qval)
        # Sell only if it is worth >= $100 at the latest close, or it empties
        # the position (exempt from the minimum notional).
        if qty > 0 and (state.value(SYMBOL, qty) >= SLICE or qty == held.qty):
            orders.append({"side": "sell", "symbol": SYMBOL, "qty": qty,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
            last_act_seq = state.seq
    elif pos_val > 0 and state.seq - last_act_seq >= TRIM_COOLDOWN_BARS:
        r5 = 0.0
        if len(closes) > 5:
            r5 = (closes[-1] / closes[-6] - 1.0) * 10000.0
        pace = trades_filled < PACE_TRADES
        sell_sig = r5 > TRIM_SELL_R5_BPS or (pace and r5 > PACE_SELL_R5_BPS)
        buy_sig = r5 < TRIM_BUY_R5_BPS or (pace and r5 < PACE_BUY_R5_BPS)
        if trim_out < TRIM_MAX and pos_val > 3 * SLICE and sell_sig:
            qty = _sell_qty(state, SYMBOL, SLICE)
            if qty > 0:
                orders.append({"side": "sell", "symbol": SYMBOL, "qty": qty,
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})
                trim_out += 1
                last_act_seq = state.seq
        elif trim_out > 0 and buy_sig:
            amt = min(state.cash, SLICE)
            if amt >= SLICE:
                orders.append({"side": "buy", "symbol": SYMBOL,
                               "notional_quote_units": amt,
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})
                trim_out -= 1
                last_act_seq = state.seq
    return orders


makefun_bars.run(on_batch)
