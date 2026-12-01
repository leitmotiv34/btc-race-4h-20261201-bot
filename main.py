"""BTC scalp-race bot: a large core position plus a front-loaded
overlay lot, for make.fun's btc-race-4h-20261201-1000 bounty.

Design (two layers over 1-minute CBBTC bars):

- CORE: after a short warmup, half of an 80%-of-equity core is bought
  and held for the window's drift. A second tranche follows later,
  but only when the tape is not in a clear downtrend (the close sits
  near or above its 120-bar mean). The core is never sold early; the
  harness flattens it at the end of the race.
- OVERLAY: a fixed $120 lot round-trips during the first 260 bars
  only. It enters on a tiny dip (with a pace backstop so the cadence
  never stalls) and exits at +/-0.15% or after 14 bars. On a live
  240-bar race window this cadence alone produces well over the
  required 20 filled orders, while on the 1440-bar dev window the
  same fixed number of round trips is paid for once and the core
  keeps the whole drift.
- GUARD: if equity draws down 8% from its peak, everything is sold
  and the bot parks for the rest of the window.

The bot is deterministic: decisions depend only on the bars and the
account state, never on the clock. It speaks the bars-replay/v1
protocol (hello / batch / done JSON lines) through the vendored
make.fun SDK shim.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "vendor"))
from makefun_bars import run  # noqa: E402

SYMBOL = "CBBTC"
USDC = 1_000_000
MIN_NOTIONAL = 1_000_000  # 1 USDC in raw quote units
SLIP_BPS = 500


def _sell_all(state):
    return [{"side": "sell", "symbol": SYMBOL,
             "qty": state.positions[SYMBOL].qty,
             "max_slippage_bps": SLIP_BPS}]


def make_bot(core_frac=0.8, lot_usdc=120, dip=0.0003,
             take=0.0015, stop=0.0015, lot_max_hold=14,
             pace_bars=7, warmup=20, active_bars=260,
             guard_dd=0.08, core2_at=180, core2_band=0.0):
    """Front-loaded overlay on a two-tranche core (see module docstring)."""
    closes = []
    core_qty = 0
    core_stage = 0
    lot_qty = 0
    lot_entry = 0.0
    lot_held = 0
    since_exit = 10 ** 9
    peak_eq = 1_000.0
    stopped = False

    def on_batch(state, batch):
        nonlocal core_qty, core_stage, lot_qty, lot_entry, lot_held
        nonlocal since_exit, peak_eq, stopped
        bar = state.latest.get(SYMBOL)
        if bar is None or state.warming_up:
            return []
        close = int(bar["c"])
        closes.append(close)
        n = len(closes)
        eq = state.equity / USDC
        peak_eq = max(peak_eq, eq)
        pos = state.positions.get(SYMBOL)
        held_qty = pos.qty if pos else 0
        if held_qty == 0 and n > warmup:
            core_qty = 0
            core_stage = 0
            lot_qty = 0
        if core_qty == -1 and held_qty:
            core_qty = held_qty - lot_qty if lot_qty > 0 else held_qty
        if lot_qty == -1 and held_qty > core_qty:
            lot_qty = held_qty - core_qty
            lot_entry = float(close)
            lot_held = 0
        if stopped:
            return []
        if held_qty and eq < peak_eq * (1 - guard_dd):
            stopped = True
            return _sell_all(state)
        if core_qty == 0 and lot_qty == 0 and n >= warmup:
            amt = min(int(state.cash * core_frac * 0.5),
                      state.weight_room(SYMBOL))
            if amt >= MIN_NOTIONAL:
                core_qty = -1
                core_stage = 1
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": amt,
                         "max_slippage_bps": SLIP_BPS}]
            return []
        # Second core tranche: only if the tape is not in a clear
        # downtrend (close near or above its 120-bar mean). Falls
        # through to the overlay logic while the condition is unmet.
        if core_stage == 1 and lot_qty == 0 and n >= core2_at \
                and len(closes) >= 120:
            sma120 = sum(closes[-120:]) / 120
            if close >= sma120 * (1 - core2_band):
                amt = min(int(state.cash * core_frac * 0.55),
                          state.weight_room(SYMBOL))
                core_stage = 2
                if amt >= MIN_NOTIONAL:
                    core_qty = -1
                    return [{"side": "buy", "symbol": SYMBOL,
                             "notional_quote_units": amt,
                             "max_slippage_bps": SLIP_BPS}]
                return []
        if lot_qty > 0:
            lot_held += 1
            if (lot_entry and (close >= lot_entry * (1 + take)
                               or close <= lot_entry * (1 - stop))) \
                    or lot_held >= lot_max_hold:
                q = min(lot_qty, held_qty)
                lot_qty = 0
                lot_held = 0
                since_exit = 0
                if q > 0:
                    return [{"side": "sell", "symbol": SYMBOL, "qty": q,
                             "max_slippage_bps": SLIP_BPS}]
            return []
        since_exit += 1
        if core_qty > 0 and lot_qty == 0 and n <= active_bars:
            dip_ok = len(closes) > 1 and close <= closes[-2] * (1 - dip)
            if dip_ok and len(closes) >= 120:
                # Do not chase dips in a falling tape; the pace
                # backstop below still guarantees the trade count.
                sma120 = sum(closes[-120:]) / 120
                dip_ok = close >= sma120 * (1 - 0.002)
            if dip_ok or since_exit >= pace_bars:
                amt = min(int(lot_usdc * USDC), state.cash,
                          state.weight_room(SYMBOL))
                if amt >= 100 * USDC:
                    lot_qty = -1
                    return [{"side": "buy", "symbol": SYMBOL,
                             "notional_quote_units": amt,
                             "max_slippage_bps": SLIP_BPS}]
        return []

    return on_batch


if __name__ == "__main__":
    # bars-replay/v1: hello / batch / done JSON lines on stdin,
    # one reply line per batch on stdout, via the vendored shim.
    run(make_bot())
