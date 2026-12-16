import sqlite3
import math
from replay import snapshots

DB = "sim/sim.db"
TEST = "BTC-25JUN27-40000-P"
TICK = 0.0005                     
HALF_SPREAD = 0.0005
LIMIT = 10

def round_down(x, tick):

    return math.floor(x / tick + 1e-9) * tick

def round_up(x, tick):

    return math.ceil(x /tick - 1e-9) * tick

def make_quotes(bid_mkt, ask_mkt, h):

    fv = (bid_mkt + ask_mkt) / 2
    my_bid = round_down(fv - h, TICK)          
    my_ask = round_up(fv + h, TICK)             
    return fv, my_bid, my_ask

def to_ticks(p):

    return round(p / TICK)

if __name__ == "__main__":
    conn = sqlite3.connect(DB)
    n = missing = best_bid = best_ask = 0
    my_bid = my_ask = None       # no quotes before the first frame
    position = 0                 # contracts: + long, − short
    cash = 0.0                   # BTC: goes down when we buy, up when we sell
    buys = sells = 0

    for ts, snap in snapshots(conn):
        quote = snap.get(TEST)
        if quote is None or quote[2] is None:
            missing += 1
            continue
        bid, ask, F = quote
        n += 1

        # 1) did LAST frame's quotes get filled? (only uses data from now → no look-ahead)
        if my_bid is not None:
            if to_ticks(ask) <= to_ticks(my_bid) and position < LIMIT:
                position += 1            # someone sold to us
                cash -= my_bid           # we paid our bid
                buys += 1
            if to_ticks(bid) >= to_ticks(my_ask) and position > -LIMIT:
                position -= 1            # someone bought from us
                cash += my_ask           # we received our ask
                sells += 1

        # 2) post new quotes for the next frame
        fv, my_bid, my_ask = make_quotes(bid, ask, HALF_SPREAD)

        if to_ticks(my_bid) > to_ticks(bid):   # strictly better, in whole ticks
            best_bid += 1
        if to_ticks(my_ask) < to_ticks(ask):
            best_ask += 1

        if n % 1000 == 0:
            print(f"{ts} | mkt {bid:.4f}/{ask:.4f} | me {my_bid:.4f}/{my_ask:.4f} | pos {position}")

    print(f"Frames {n}, missing {missing}")
    print(f"Best bid {best_bid/n:.1%}, best ask {best_ask/n:.1%}")
    print(f"Buys {buys}, sells {sells}, final position {position}, cash {cash:.4f} BTC")
    conn.close()

