import sqlite3
import math
from replay import snapshots

DB = "sim/sim.db"
TEST = "BTC-25JUN27-40000-P"
TICK = 0.0005                     
HALF_SPREAD = 0.001
LIMIT = 10
FEE_RATE = 0.0003
FEE_CAP = 0.125
SKEW = 0.0005 # BTC we shift our quotes per contract held. How hard we learn against inventory (Simple version of Avellaneda-Stoikov). Holding 2 moves both quotes 1 tick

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

    for ts, snap in snapshots(conn):
        quote = snap.get(TEST)
        if quote is None or quote[2] is None:
            missing += 1
            continue
        bid, ask, F = quote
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
    conn.close()

