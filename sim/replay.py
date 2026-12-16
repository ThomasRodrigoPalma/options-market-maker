import sqlite3
import time

DB = "sim/sim.db" # The replay file
TEST = "BTC-25JUN27-40000-P" # The option we follow

def snapshots(conn):   # Give me the film one frame at a time: takes a database connection

    times = [row[0] for row in conn.execute("SELECT DISTINCT ts FROM quotes ORDER BY ts")]
    for ts in times:

        rows = conn.execute("SELECT instrument, bid, ask, underlying_price FROM quotes WHERE ts = ?", (ts,),).fetchall() # fetchall as we want the 128 rows of this moment, , is needed as it is 1-item tuple
        snap = {name: (bid, ask, F) for name, bid, ask, F in rows}
        yield ts, snap # Hand over this frame, pause until the next is asked for

if __name__ == "__main__":

    conn = sqlite3.connect(DB) 
    start = time.perf_counter() # Start the stopwatch
    n = 0 # frame counter

    for ts, snap in snapshots(conn):     # the loop pulls frames from the generator one by one
        n += 1
        if n % 1000 == 0:                
            bid, ask, F = snap[TEST]     # look up our option by name, unpack the tuple
            if bid is None or ask is None or F is None:
                print(f"{ts} | {TEST}: missing data")
                continue
            mid_usd = (bid + ask) / 2 * F    # mid in BTC × F = dollars
            print(f"{ts} | F={F:.0f} | {TEST} mid ${mid_usd:.2f}")

    elapsed = time.perf_counter() - start # Stopwatch now - stopwatch at start = seconds taken
    print(f"Replayed {n} snapshots in {elapsed:.1f} s")
    conn.close()
