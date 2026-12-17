import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))
sys.path.append(str(Path(__file__).resolve().parent.parent / "pricing"))
from datetime import datetime
from zoneinfo import ZoneInfo
import sqlite3
import math
from replay import snapshots
from pricing.black76 import delta
from pricing.implied_vol import implied_volatility_newton
from pricing.instruments import parse_instrument, time_to_expiry


DB = "sim/sim.db"
TEST = "BTC-25JUN27-40000-P"
TICK = 0.0005                     
HALF_SPREAD = 0.0005
LIMIT = 10
FEE_RATE = 0.0003
FEE_CAP = 0.125
SKEW = 0.00025 # BTC we shift our quotes per contract held. How hard we learn against inventory (Simple version of Avellaneda-Stoikov). Holding 2 moves both quotes 1 tick
PERP_FEE = 0.00035
HEDGE_BAND = 0.1 # Only re-hedge when off by more than 0.1 BTC
MADRID = ZoneInfo("Europe/Madrid") # Create the Madrid zone

def round_down(x, tick):

    return math.floor(x / tick + 1e-9) * tick

def round_up(x, tick):

    return math.ceil(x /tick - 1e-9) * tick

def make_quotes(bid_mkt, ask_mkt, h, position): # Add inventory-aware

    fv = (bid_mkt + ask_mkt) / 2
    r = fv - SKEW * position # Reservation price: Our FV given what we hold
    my_bid = round_down(r - h, TICK)          
    my_ask = round_up(r + h, TICK)             
    return fv, my_bid, my_ask

def to_ticks(p):

    return round(p / TICK)

def fee(price):

    return min(FEE_RATE, FEE_CAP * price)

def option_delta(mid_btc, F, ts, K, expiry, option_type):

    now = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=MADRID)
    T = time_to_expiry(expiry, now)
    price_usd = mid_btc * F
    sigma = implied_volatility_newton(price_usd, F, K, T, option_type)
    return delta(F, K, T, sigma, option_type)

if __name__ == "__main__":
    conn = sqlite3.connect(DB)
    n = missing = best_bid = best_ask = 0
    my_bid = my_ask = prev_fv = None       # no quotes before the first frame
    position = 0                 # contracts: + long, − short
    cash = 0.0                   # BTC: goes down when we buy, up when we sell
    buys = sells = 0
    spread_pnl = 0.0
    fees = 0.0
    mtm = 0.0
    last_F = None
    max_abs_pos = 0
    expiry, K, option_type = parse_instrument(TEST)
    hedge = 0.0
    hedge_pnl = 0.0
    hedge_fees = 0.0
    hedge_trades = 0
    prev_F = None

    for ts, snap in snapshots(conn):
        quote = snap.get(TEST)
        if quote is None or quote[2] is None:
            missing += 1
            continue
        bid, ask, F = quote
        if prev_F is not None:
            hedge_pnl += hedge * (F - prev_F)
        prev_F = F
        n += 1
        last_F = F

        # 1) did LAST frame's quotes get filled? (only uses data from now → no look-ahead)
        if my_bid is not None:
            if to_ticks(ask) <= to_ticks(my_bid) and position < LIMIT:
                position += 1            # someone sold to us
                cash -= my_bid           # we paid our bid
                buys += 1
                spread_pnl += prev_fv - my_bid
                f = fee(my_bid)
                fees += f
                cash -= f
                print(f"  FILL {ts} BUY  @ {my_bid:.4f} (${my_bid*F:,.0f}) | mid {prev_fv:.4f} | pos {position:+d} | cash {cash:+.4f}")
            if to_ticks(bid) >= to_ticks(my_ask) and position > -LIMIT:
                position -= 1            # someone bought from us
                cash += my_ask           # we received our ask
                sells += 1
                spread_pnl += my_ask - prev_fv
                f = fee(my_ask)
                fees += f
                cash -= f
                print(f"  FILL {ts} SELL @ {my_ask:.4f} (${my_ask*F:,.0f}) | mid {prev_fv:.4f} | pos {position:+d} | cash {cash:+.4f}")

        max_abs_pos = max(max_abs_pos, abs(position))
        if position != 0:
            mid = (bid + ask) / 2
            target = -position * option_delta(mid, F, ts, K, expiry, option_type)
        else:
            target = 0.0

        if abs(target - hedge) > HEDGE_BAND or (position == 0 and hedge != 0):
            traded = abs(target - hedge)
            hedge_fees += PERP_FEE * traded * F
            hedge = target
            hedge_trades += 1
            print(f"  HEDGE {ts} -> {hedge:+.3f} BTC @ ${F:,.0f}")

        # 2) post new quotes for the next frame
        fv, my_bid, my_ask = make_quotes(bid, ask, HALF_SPREAD, position)
        prev_fv = fv                     # NEW
        mtm = cash + position * fv            # NEW

        if n % 1000 == 0:
            print(f"{ts} | pos {position:+d} | MTM {mtm:+.4f} | spread {spread_pnl:+.4f} | fees {fees:.4f}")

    inventory = mtm - spread_pnl + fees  # NEW
    print(f"Frames {n}, missing {missing}, buys {buys}, sells {sells}, final pos {position}, max |pos| {max_abs_pos}")
    for name, v in [("MTM", mtm), ("Spread", spread_pnl), ("Inventory", inventory), ("Fees", -fees)]:
        print(f"{name:10s} {v:+.4f} BTC  (${v * last_F:+,.0f})")

    # Hedged Results
    options_usd = mtm * last_F
    total_usd = options_usd + hedge_pnl - hedge_fees
    print(f"Options P&L  ${options_usd:+,.0f}")
    print(f"Hedge P&L    ${hedge_pnl:+,.0f}")
    print(f"Hedge fees   ${-hedge_fees:+,.0f}  ({hedge_trades} trades)")
    print(f"TOTAL        ${total_usd:+,.0f}")

    conn.close()

