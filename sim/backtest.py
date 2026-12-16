import sqlite3
import math
from replay import snapshots

DB = "sim/sim.db"
TEST = "BTC-25JUN27-40000-P"
TICK = 0.0005                     
HALF_SPREAD = 0.0005

def round_down(x, tick):

    return math.floor(x / tick + 1e-9) * tick

def round_up(x, tick):

    return math.ceil(x /tick - 1e-9) * tick

def make_quotes(bid_mkt, ask_mkt, h):

    fv = (bid_mkt + ask_mkt) / 2
    my_bid = round_down(fv - h, TICK)          
    my_ask = round_up(fv + h, TICK)             
    return fv, my_bid, my_ask

if __name__ == "__main__":
    conn = sqlite3.connect(DB)
    n = missing = best_bid = best_ask = 0      # 4 counters at once

    for ts, snap in snapshots(conn):
        quote = snap.get(TEST)                  # .get → None instead of a KeyError crash
        if quote is None or quote[2] is None:   # option missing, or no F
            missing += 1
            continue
        bid, ask, F = quote
        n += 1
        fv, my_bid, my_ask = make_quotes(bid, ask, HALF_SPREAD)

        if my_bid > bid:                        # we'd pay more than anyone → top of the bid side
            best_bid += 1
        if my_ask < ask:                        # we'd sell cheaper than anyone → top of the ask side
            best_ask += 1

        if n % 1000 == 0:                       # sample print, like replay.py
            print(f"{ts} | mkt {bid:.4f}/{ask:.4f} | me {my_bid:.4f}/{my_ask:.4f} "
                  f"| me ${my_bid*F:.0f}/${my_ask*F:.0f}")

    print(f"Frames {n}, missing {missing}")
    print(f"Best bid {best_bid/n:.1%} of frames, best ask {best_ask/n:.1%}")
    conn.close()

