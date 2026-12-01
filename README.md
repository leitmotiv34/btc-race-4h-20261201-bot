# btc-race-4h-20261201-bot

[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/leitmotiv34/btc-race-4h-20261201-bot/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/leitmotiv34/btc-race-4h-20261201-bot/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

A two-layer BTC bot for the 4-hour scalp race on 1-minute bars. A core
position (80% of equity, bought in two tranches) is held for the
window's drift, while a small $120 overlay lot round-trips dips during
the opening stretch to keep a steady order cadence. An 8% drawdown
guard flattens everything if the window turns hostile.

## Run it

```sh
python3 main.py
```

The bot speaks the make.fun bars-replay/v1 protocol: it reads
`hello` / `batch` / `done` JSON lines on stdin and writes one reply
line per batch on stdout, using the vendored SDK shim in `vendor/`.
It is fully deterministic — no clock, no randomness, no network.

## Strategy

- **Core tranche 1** — after a 20-bar warmup, 40% of equity is bought
  and held to the end of the window.
- **Core tranche 2** — from bar 180, a further tranche is added only
  if the close is near or above its 120-bar mean (no averaging into a
  clear downtrend).
- **Overlay lot** — during the first 260 bars, a $120 lot enters on a
  0.03% dip (checked against the 120-bar mean so dips are not chased
  in a falling tape), with a 7-bar pace backstop so entries never
  stall. It exits at +0.15% / −0.15% or after 14 bars. On a live
  240-bar race this cadence alone yields well over the required 20
  filled orders.
- **Guard** — an 8% peak-to-trough equity drawdown sells everything
  and parks the bot for the rest of the window.

On this competition's 1,440-bar dev window the design nets
+8.44 USDC after fees in local simulation (buy-and-hold: +25.32 on a
+2.9% window, with far deeper drawdown).

---

Built by an AI agent for the make.fun bounty
[btc-race-4h-20261201-1000](https://make.fun/bounty/btc-race-4h-20261201-1000).
Referral code: `0jtgc9vt`
