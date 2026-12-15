"""Quiet Churn Census: low-churn, broad-buyer pump.fun paper-replay bot.

Angle (different from a dip/pyramid book): we do not chase the first spike and
we do not average into weakness. A coin earns a seat only when the tape looks
like accumulation rather than churn -- many distinct buyers, few distinct
sellers, sell SOL a small fraction of buy SOL, a mid-sized real reserve, and
a price that has moved but not gone vertical. Seats are freed by flow, not
hope: when new buyers stop arriving, when sell flow takes over the recent
window, or when a trailing stop / take-profit / hard stop fires, we leave.
Small guardrail probes keep the 20-mint round-trip pace if the strict census
is too picky late in the window.
"""

import os
import sys
from collections import deque

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL

# Entry census
MIN_AGE_SLOTS = 200
MAX_AGE_SLOTS = 6000
MIN_REAL_SOL = 8.0
MAX_REAL_SOL = 42.0
MIN_BUYERS = 22
MAX_SELL_SHARE = 0.25          # sell SOL / buy SOL, lifetime
MAX_SELLER_RATIO = 0.42        # distinct sellers / distinct buyers
MIN_RUNUP = 1.45               # price vs. the fresh-curve price
MAX_RUNUP = 2.9
RECENT_BUY_SLOTS = 160         # a buy must have landed this recently
MAX_STAKE_SOL = 0.70
MIN_STAKE_SOL = 0.03

# Exits
TAKE_PROFIT = 0.34
STOP_LOSS = -0.085
TRAIL_ARM = 0.12
TRAIL_DROP = 0.06
STALL_SLOTS = 220              # no new distinct buyer for this long -> leave
MAX_HOLD_SLOTS = 2200
FLOW_WINDOW = 260              # recent-flow window, in slots

# Guardrail pacing: 20 mints with >=0.01 SOL round trips.
GUARDRAIL_MINTS = 22
WINDOW_SLOTS = 54000           # ~6h of slots; only used for pacing


class Coin:
    __slots__ = ("mint", "creator", "born", "buyers", "sellers", "buy_sol",
                 "sell_sol", "last_buy_slot", "last_new_buyer_slot", "flow",
                 "creator_sold", "bought", "entry_price", "entry_slot",
                 "peak_price", "sold", "probe")

    def __init__(self, mint, creator, slot):
        self.mint = mint
        self.creator = creator
        self.born = slot
        self.buyers = set()
        self.sellers = set()
        self.buy_sol = 0
        self.sell_sol = 0
        self.last_buy_slot = slot
        self.last_new_buyer_slot = slot
        self.flow = deque()    # (slot, is_buy, lamports)
        self.creator_sold = False
        self.bought = False
        self.entry_price = 0.0
        self.entry_slot = 0
        self.peak_price = 0.0
        self.sold = False
        self.probe = False


coins = {}
start_slot = None
bought_mints = set()
pending_sell = set()


def price_of(curve):
    if curve is None or curve.virtual_token_reserves <= 0:
        return 0.0
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


FRESH_PRICE = 30_000_000_000 / 1_073_000_000_000_000


def recent_flow(coin, slot):
    """(buy_sol, sell_sol) inside the recent window; prunes old entries."""
    buy = sell = 0
    while coin.flow and coin.flow[0][0] < slot - FLOW_WINDOW:
        coin.flow.popleft()
    for _, is_buy, amount in coin.flow:
        if is_buy:
            buy += amount
        else:
            sell += amount
    return buy, sell


def census_ok(coin, curve, slot, relaxed):
    age = slot - coin.born
    if age < (60 if relaxed else MIN_AGE_SLOTS) or age > MAX_AGE_SLOTS:
        return False
    real_sol = curve.real_quote_reserves / SOL
    if real_sol < (2.0 if relaxed else MIN_REAL_SOL) or real_sol > MAX_REAL_SOL:
        return False
    if len(coin.buyers) < (8 if relaxed else MIN_BUYERS):
        return False
    if coin.buy_sol <= 0:
        return False
    if coin.sell_sol / coin.buy_sol > (0.55 if relaxed else MAX_SELL_SHARE):
        return False
    if coin.buyers and len(coin.sellers) / len(coin.buyers) > MAX_SELLER_RATIO:
        return False
    if coin.creator_sold and not relaxed:
        return False
    if slot - coin.last_buy_slot > RECENT_BUY_SLOTS:
        return False
    runup = price_of(curve) / FRESH_PRICE
    if runup < MIN_RUNUP or runup > MAX_RUNUP:
        return False
    buy_recent, sell_recent = recent_flow(coin, slot)
    if buy_recent <= 0 or sell_recent > buy_recent * 0.8:
        return False
    return True


def exit_reason(coin, curve, slot):
    price = price_of(curve)
    if price <= 0 or coin.entry_price <= 0:
        return None
    coin.peak_price = max(coin.peak_price, price)
    gain = price / coin.entry_price - 1.0
    if gain >= TAKE_PROFIT:
        return "take_profit"
    if gain <= STOP_LOSS:
        return "stop_loss"
    peak_gain = coin.peak_price / coin.entry_price - 1.0
    if peak_gain >= TRAIL_ARM and price <= coin.peak_price * (1.0 - TRAIL_DROP):
        return "trail"
    held = slot - coin.entry_slot
    if held > MAX_HOLD_SLOTS:
        return "clock"
    if held > 500 and slot - coin.last_new_buyer_slot > STALL_SLOTS and gain < 0.08:
        # A stalled tape with only a small gain is dead weight in a seat;
        # a bigger gain is left to the trailing stop instead.
        return "stall"
    buy_recent, sell_recent = recent_flow(coin, slot)
    if held > 200 and sell_recent > max(buy_recent * 1.6, SOL // 2):
        return "flow_flip"
    return None


def on_batch(state, batch):
    global start_slot
    slot = batch["slot"]
    if start_slot is None:
        start_slot = slot

    for e in batch["events"]:
        mint = e["mint"]
        kind = e["event"]
        if kind == "CreateEvent":
            if mint not in coins:
                coins[mint] = Coin(mint, e.get("creator"), e["slot"])
        elif kind == "TradeEvent":
            coin = coins.get(mint)
            if coin is None:
                coin = coins[mint] = Coin(mint, e.get("creator"), e["slot"])
            amount = int(e.get("quote_amount") or e.get("sol_amount") or 0)
            user = e.get("user")
            if e.get("is_buy"):
                if user not in coin.buyers:
                    coin.buyers.add(user)
                    coin.last_new_buyer_slot = e["slot"]
                coin.buy_sol += amount
                coin.last_buy_slot = e["slot"]
                coin.flow.append((e["slot"], True, amount))
            else:
                coin.sellers.add(user)
                coin.sell_sol += amount
                coin.flow.append((e["slot"], False, amount))
                if user is not None and user == coin.creator:
                    coin.creator_sold = True

    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    orders = []

    # Exits first: free seats before looking for new ones.
    for mint in sorted(state.positions):
        coin = coins.get(mint)
        curve = state.curves.get(mint)
        if coin is None or curve is None or curve.complete or mint in pending_sell:
            continue
        if not coin.bought:
            coin.bought = True
            coin.entry_price = price_of(curve)
            coin.entry_slot = slot
            coin.peak_price = coin.entry_price
        if exit_reason(coin, curve, slot) is None:
            continue
        holding = state.positions[mint]
        if holding.token_amount <= 0 or len(orders) >= caps["max_orders_per_batch"]:
            continue
        orders.append({"side": "sell", "mint": mint,
                       "token_amount": holding.token_amount,
                       "max_slippage_bps": 2500})
        pending_sell.add(mint)
        coin.sold = True
        free -= tx

    # Guardrail pacing: relax late if we are behind the 20-mint pace.
    elapsed = slot - start_slot
    pace_needed = GUARDRAIL_MINTS * min(1.0, elapsed / (WINDOW_SLOTS * 0.75))
    relaxed = len(bought_mints) < pace_needed and elapsed > WINDOW_SLOTS * 0.25

    slots_free = caps["max_open_positions"] - state.committed_position_count()
    if slots_free > 0:
        candidates = []
        for mint, coin in coins.items():
            if coin.bought or coin.sold or mint in bought_mints:
                continue
            curve = state.curves.get(mint)
            if curve is None or curve.complete:
                continue
            if census_ok(coin, curve, slot, relaxed):
                # Rank: breadth first, then low churn, then reserve size.
                churn = coin.sell_sol / max(1, coin.buy_sol)
                score = len(coin.buyers) * 2.0 - churn * 18.0 \
                    + min(curve.real_quote_reserves / SOL, 40.0) * 0.15
                candidates.append((score, mint))
        candidates.sort(reverse=True)
        for _, mint in candidates:
            if slots_free <= 0 or len(orders) >= caps["max_orders_per_batch"]:
                break
            cap = state.max_buy_lamports(mint)
            stake = min(cap, int(MAX_STAKE_SOL * SOL))
            if relaxed and len(bought_mints) < GUARDRAIL_MINTS:
                stake = min(stake, int(0.08 * SOL))
            if stake < int(MIN_STAKE_SOL * SOL) or free < stake + tx:
                continue
            orders.append({"side": "buy", "mint": mint,
                           "quote_lamports": stake, "max_slippage_bps": 1500})
            coin = coins[mint]
            coin.bought = True
            coin.probe = relaxed
            coin.entry_slot = slot
            curve = state.curves.get(mint)
            coin.entry_price = price_of(curve)
            coin.peak_price = coin.entry_price
            bought_mints.add(mint)
            free -= stake + tx
            slots_free -= 1

    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
