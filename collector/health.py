# Counts messages and prints/saves a one-line health report every minute
import time
from datetime import datetime, timezone
from pathlib import Path
import orjson
from config import DATA_DIR
from alert import send_alert, send_alive # our function that sends a message to the phone. CHANGE: we also import send_alive

ALERT_AFTER_NS = 90 * 1_000_000_000 # 90s in ns: how long to wait before the alarm
REPEAT_NS = 300 * 1_000_000_000 # 5mins in ns: how often to repeat it
BURST = 10 # how many alerts to send quickly at the start
BURST_NS = 4 * 1_000_000_000 # 4s in ns: the wait between those quick alerts

class Health: # We define a class because we must remember counts between messages

    def __init__(self, gaps=None, base_dir=DATA_DIR, every_s=60): # gaps is the optional GapDetector and every_s is how often it reports. None means to work without one too

        self.log_path = Path(base_dir) / "health.jsonl" # sets where the report lines are saved: data/raw/health.jsonl, one JSON per line
        self.log_path.parent.mkdir(parents=True, exist_ok=True) # creates data/raw/ if it doesnt exist yet, with no error if it already does
        self.gaps = gaps # keeps a reference to the GapDetector, so each report can show its gap count
        self.every_ns = every_s * 1_000_000_000 # Converts the interval from seconds to nanoseconds, because all of our timestamps are in nanoseconds
        self.last_report_ns = time.time_ns() # starts the clock, so the first minute begins now
        self.last_msg_ns = None # Will hold the arrival time of the newest message. It stays None until the first one comes in
        self.last_seen = {"order books": time.time_ns(), "index": time.time_ns()} # when each one last arrived. Both start at "now"
        self.last_alert_ns = None # when we last sent an alarm. None means there's no problem
        self.alerts_sent = 0 # how many times we've rung for this problem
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
            self.last_seen["order books"] = recv_ns # an order book just arrived, so remember
        elif '"trades.' in raw: # We check if there is a trade message instead
            self.trades += 1 # We count it as a trade
        else:
            self.other += 1
            if '"deribit_price_index.' in raw: #is it the index price?
                self.last_seen["index"] = recv_ns # yes, so remember the time

    def check_feeds(self, now_ns): # rings the phone if the order books or the index have stopped. A function that looks at the clock every 5s and asks "how long since I last saw each one?"

        quiet = [name for name, seen_ns in self.last_seen.items() if now_ns - seen_ns > ALERT_AFTER_NS] # names the ones that have been quiet for 90s
        if quiet: # is there at least one?
            wait_ns = REPEAT_NS if self.alerts_sent > 0 and self.alerts_sent % BURST == 0 else BURST_NS # after every 10 alerts, wait 5mins. Otherwise, wait 4s
            if self.last_alert_ns is None or now_ns - self.last_alert_ns >= wait_ns: # first alarm, or have we waited long enough?
                send_alert(f"No data for over 90s: {', '.join(quiet)}", urgent=True) # ring the phone and say which one
                self.last_alert_ns = now_ns # remember when we rang
                self.alerts_sent += 1 # count one more
        elif self.last_alert_ns is not None: # all is fine now, but had we rung before?
            send_alert("Data is back") # a normal message: the problem is over
            self.last_alert_ns = None # no problem anymore
            self.alerts_sent = 0 # start from 0, so the next problem also gets 10 quickly alerts
        
    def tick(self, now_ns): # We implement a clock check. The timer task will call it every 5 seconds with the current time, whether messages came in or not

        self.check_feeds(now_ns) # check the alarm every 5 seconds
        if now_ns - self.last_report_ns >= self.every_ns: # we ask if a minute has passed
            self._report(now_ns) # We print the line and save

    def _report(self, now_ns): # An internal helper, called from tick when a minute has passed. now_ns is the current time given by the clock

        elapsed_s = (now_ns - self.last_report_ns) / 1e9 # Measures how long this window really lasted, in seconds. Its a bit over 60, because we only notice the minute is up when the next tick runs (up to 5 s late)
        t = datetime.fromtimestamp(now_ns / 1e9, tz=timezone.utc) # Turns nanoseconds into a UTC date/time (we do the same as in the writer)
        gaps = self.gaps.gaps if self.gaps else None # Reads the GapDetector's total gap count, or None if we didnt give it one
        silent_s = (now_ns - self.last_msg_ns) / 1e9 if self.last_msg_ns else None # We compute seconds since the last message arrived. If no message has ever arrived, its None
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
            "silent_s": round(silent_s, 1) if silent_s is not None else None, # We save it in the JSON line, rounded to 0.1s (or None)
        }

        with open(self.log_path, "ab") as f: # opens a health.jsonl to add at the end, in bytes. One write per minute is cheap, so we open and close each time, like _log in gaps
            f.write(orjson.dumps(rec) + b"\n") # saves the dict as one JSON line

        print(f"{t:%H:%M:%S} UTC  msgs={self.msgs} ({rec['per_s']}/s)  "
              f"book={self.book} trades={self.trades} other={self.other}  "
              f"MB={rec['mb']}  gaps={gaps}  silent={rec['silent_s']}s")

        if silent_s is None or silent_s > 30: # We check whethe the feed has been quiet for more than 30 seconds (heartbeat alone is 10 seconds, so if nothing came in 30 seconds, it means something is broken)
            print(f"WARNING: no messages for {rec['silent_s']} s") # We print it so that we can catch it immediately

        self._reset() # zeroes the counter for the next minute
        self.last_report_ns = now_ns # starts the next minute's clock from now
        if self.last_alert_ns is None: # is there no problem with the data right now?
            send_alive() # then tell the website that all is well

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
        health.count(raw, recv_ns)               # 3) count it (the clock task does the reporting now)

    async def clock(every_s=5):                  # the timer: a small async task that runs next to the connection
        while True:                              # forever
            await asyncio.sleep(every_s)         # wait 5 s without blocking the connection
            health.tick(time.time_ns())          # ask "has the report interval passed?" using the real clock

    async def main():                            # one function that starts both tasks
        await asyncio.gather(run(channels, on_message), clock())   # run the connection and the clock at the same time

    channels = ["book.BTC-PERPETUAL.100ms", "trades.option.BTC.100ms"]   # 2 small test channels: perp order book + all BTC option trades
    try:                                         # start the part that can be stopped with Ctrl+C
        asyncio.run(main())                      # start main(): connection + clock together
    except KeyboardInterrupt:                    # you pressed Ctrl+C
        print("stopped by user")                 # stop cleanly instead of showing a long error
    finally:                                     # always runs, whether stopped by Ctrl+C or by a crash
        writer.close()                           # flush and close the compressed file so the last messages aren't lost

