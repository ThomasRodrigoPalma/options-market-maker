# Counts messages and prints/saves a one-line health report every minute
import time
from datetime import datetime, timezone
from pathlib import Path
import orjson
from config import DATA_DIR

class Health: # We define a class because we must remember counts between messages

    def __init__(self, gaps=None, base_dir=DATA_DIR, every_s=60): # gaps is the optional GapDetector and every_s is how often it reports. None means to work without one too

        self.log_path = Path(base_dir) / "health.jsonl" # sets where the report lines are saved: data/raw/health.jsonl, one JSON per line
        self.log_path.parent.mkdir(parents=True, exist_ok=True) # creates data/raw/ if it doesnt exist yet, with no error if it already does
        self.gaps = gaps # keeps a reference to the GapDetector, so each report can show its gap count
        self.every_ns = every_s * 1_000_000_000 # Converts the interval from seconds to nanoseconds, because all of our timestamps are in nanoseconds
        self.last_report_ns = time.time_ns() # starts the clock, so the first minute begins now
        self.last_msg_ns = None # Will hold the arrival time of the newest message. It stays None until the first one comes in
        self._reset() # Sets all the per-minute counters to 0. It is the following method we have written

    def _reset(self): # Internal helper that zeroes the counters for a new minute. We call it from __init__ and again after each report

        self.msgs = 0 # Counts all messages this minute
        self.book = 0 # Counts order book messages (snapshots + changes)
        self.trades = 0 # Counts trade messages
        self.other = 0 # Counts everything else: heartbeats, replies to our requests
        self.bytes = 0 # Adds up the size of the messages this minute. Its the raw size, before compression, so the file on disk will be several times smaller

    def count(self, raw, recv_ns): # Is the callback, the same shape as writer.write and gaps.check, so it plugs into on_message the same way

        self.msgs += 1 # Adds one message to the total
        self.bytes += len(raw) # Adds this message's length in characters (for this JSON, 1character is similar to 1 byte)
        self.last_msg_ns = recv_ns # Remembers when the newest message arrived (used later for the "silent" alarm)
        if '"book.' in raw: # We check if there is a book message 
            self.book += 1 # We count it as a book message
        elif '"trades.' in raw: # We check if there is a trade message instead
            self.trades += 1 # We count it as a trade
        else:
            self.other += 1
        
        if recv_ns - self.last_report_ns >= self.every_ns: # We ask: "has a full minute passed since the last report?", using the message's own arrival time
            self._report(recv_ns) # We print and save the line

    def _report(self, now_ns): # An internal helper, called from count when a minute has passed. now_ns is the arrival time of the message that triggered it

        elapsed_s = (now_ns - self.last_report_ns) / 1e9 # Measures how long this window really lasted, in seconds. Its a bit over 60, because we only notice the minute is up when the next message arrives
        t = datetime.fromtimestamp(now_ns / 1e9, tz=timezone.utc) # Turns nanoseconds into a UTC date/time (we do the same as in the writer)
        gaps = self.gaps.gaps if self.gaps else None # Reads the GapDetector's total gap count, or None if we didnt give it one
        rec = { # We start a dict with everything for this minute, so that it can be saved as one JSON line
            "ts": t.isoformat(timespec="seconds"), # time as text: 2026-12-19T14:36:02+00:00
            "secs": round(elapsed_s, 1), # real window length, rounded to 0.1s
            "msgs": self.msgs, # total number of messages in window
            "per_s": round(self.msgs / elapsed_s, 1), # messages per second
            "book": self.book, # total number of book, trade and other messages in window
            "trades": self.trades,
            "other": self.other,
            "mb": round(self.bytes / 1e6, 2), # raw size in megabytes, before compression
            "gaps": gaps, # Total gaps found so far (its cumulative, not per minute)
        }

        with open(self.log_path, "ab") as f: # opens a health.jsonl to add at the end, in bytes. One write per minute is cheap, so we open and close each time, like _log in gaps
            f.write(orjson.dumps(rec) + b"\n") # saves the dict as one JSON line

        print(f"{t:%H:%M:%S} UTC  msgs={self.msgs} ({rec['per_s']}/s)  "
              f"book={self.book} trades={self.trades} other={self.other}  "
              f"MB={rec['mb']}  gaps={gaps}")

        self._reset() # zeroes the counter for the next minute
        self.last_report_ns = now_ns # starts the next minute's clock from now

if __name__ == "__main__":                       # run this test only when health.py is started directly, not when imported
    import asyncio                               # needed to run the async run() loop from ws_conn
    from ws_conn import run                      # the connection loop from C2: heartbeat, subscribe, auto-reconnect
    from writer import Writer                    # the saver from C3: hourly compressed files
    from gaps import GapDetector                 # the checker from C4 

    writer = Writer()                            # create the saver; files go to data/raw/YYYY-MM-DD/HH.jsonl.zst
    gaps = GapDetector()                         # create the change_id chain checker
    health = Health(gaps=gaps, every_s=10)       # create the counter, give it the checker for the gap count, report every 10 s for testing

    def on_message(raw, recv_ns):                # the single callback ws_conn calls for every message
        writer.write(raw, recv_ns)               # 1) save FIRST, so the data is on disk even if a later step crashes
        gaps.check(raw, recv_ns)                 # 2) check the book's change_id chain for missing updates
        health.count(raw, recv_ns)               # 3) count it, and print/save a report once 10 s have passed

    channels = ["book.BTC-PERPETUAL.100ms", "trades.option.BTC.100ms"]   # 2 small test channels: perp order book + all BTC option trades
    try:                                         # start the part that can be stopped with Ctrl+C
        asyncio.run(run(channels, on_message))   # connect and run forever, sending each message to on_message
    except KeyboardInterrupt:                    # you pressed Ctrl+C
        print("stopped by user")                 # stop cleanly instead of showing a long error
    finally:                                     # always runs, whether stopped by Ctrl+C or by a crash
        writer.close()                           # flush and close the compressed file so the last messages aren't lost

