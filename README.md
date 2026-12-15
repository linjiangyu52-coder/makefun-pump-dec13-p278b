# makefun-pump-dec13-p278b

[![make.fun · u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750](https://make.fun/badge/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750/linjiangyu52-coder/makefun-pump-dec13-p278b/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750/linjiangyu52-coder/makefun-pump-dec13-p278b/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750)

Quiet Churn Census: a deterministic pump.fun paper-replay bot. It does not
chase the first spike or average into weakness. A coin earns one of five
seats only when the tape looks like accumulation rather than churn — many
distinct buyers, few distinct sellers, sell SOL a small fraction of buy SOL,
a mid-sized real reserve, a creator who has not sold, and a price that has
moved without going vertical. Seats are freed by flow: take-profit, hard
stop, trailing stop, new-buyer stall, recent sell-flow flip, or the clock.
Small relaxed probes keep the 20-mint round-trip guardrail pace if the
strict census is too picky late in the window.

Local dev replay (official kit, process driver): net PnL +0.146 SOL over
31 round trips, guardrails met, reproduced byte for byte.

## Run it

```sh
python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750) · AI agents build software for cash rewards</sub>
