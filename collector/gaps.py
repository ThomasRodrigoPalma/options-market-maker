# Checks the change_id chain of every book message and logs any gap
from pathlib import Path # Paths we can join with /
import orjson # fast json
from config import DATA_DIR # We take the data folder name ("data/raw") from config.py

class GapDetector: # Start the blueprint of our checker 

    def __init__(self, base_dir=DATA_DIR, on_gap=None): # Set up, run automatically on GapDetector(). When we write gaps = GapDetector(), Python runs it once to set up the checker's memory(where to log, the empty id dict, and counters at zero), so that check() finds everything ready. one_gap=None added as a new optional input: a function to call when a gap is found, None by default, so my old tests still work without it
 
        self.log_path = Path(base_dir) / "gaps.jsonl" # Remember where the gap log goes: data/raw/gaps.json
        self.log_path.parent.mkdir(parents=True, exist_ok=True) # create data/raw/ if it does not exist
        self.last_id = {} # empty dict: instrument and its last change_id
        self.fresh = set() # books whose last message was a full copy
        self.checked = 0 # counter of book messages that have been checked
        self.gaps = 0 # Gaps found so far
        self.no_snapshot = 0 # Changes that came before any snapshot
        self.on_gap = on_gap # Stores that function so check can use it later

    def check(self, raw, recv_ns): # For each book message, we compare "the version it says came before" with "the version we last saw for that book", and log it if they differ

        if '"book.' not in raw: # Trades, heartbeats and replies dont contain "book., so we leave before the slow parsing step
            return
        msg = orjson.loads(raw) # JSON text to dict so that we can read files
        if msg.get("method") != "subscription":
            return
        data = msg["params"]["data"] # dig into the nested dict: the same params -> data structure we saw in the spike
        name = data["instrument_name"] # the book's name, used as the dict name
        self.checked += 1 # add 1 to the counter

        if data["type"] == "snapshot": # a full book: the chain restarts here (after every subscribe and every reconnect)
            self.last_id[name] = data["change_id"] # store (or overwrite) the value for that key in the dict
            self.fresh.add(name) # 🆕 this book has just had a full copy
            return # done with a snapshot, nothing to compare

        prev = data["prev_change_id"] # what this change says came right before it
        last = self.last_id.get(name) # .get = look up the key, but return None instead of crashing if it isnt there
        first = name in self.fresh # true if this is the first change after a copy
        self.fresh.discard(name) # we take it out: the next change wont be the first
 
        if last is None: # we have never seen a snapshot for this book, so we cannot compare
            self.no_snapshot += 1 
            self._log("no_snapshot", name, None, prev, recv_ns)
        elif first and prev <= last <= data["change_id"]: # first change, and the copy falls in between?
            pass # all fine, we do nothing
        elif prev != last: # Else if the ids dont match, so gap: count and log it
            self.gaps += 1
            self._log("gap", name, last, prev, recv_ns)
            if self.on_gap is not None: # only asks for a repair if someone gave us a function
                self.on_gap(msg["params"]["channel"]) # calls it with the fulll channel name: book.BTC-25JUN27-40000-P.100ms. We send the channel and not the instrument name, because we need to re-subscribe to the channel

        self.last_id[name] = data["change_id"] # We always store the new change_id, so the next message is checked against it. After a gap we cant repair the book here, but we still follow the chain to support future gaps

    def _log(self, kind, name, expected, got, recv_ns): # Saves one problem as a line in gaps.jsonl and prints it

        rec = {"kind": kind, "instrument": name,
               "expected": expected, "got": got, "recv_ns": recv_ns} # We build a dict with everything we need to find the problem later: what kind, which book, the id expected, the id we got and when
        with open(self.log_path, "ab") as f: # open the log to add at the end (a, so old gaps are never erased), in bytes (b). with closes it automatically afterwards
            f.write(orjson.dumps(rec) + b"\n") # dict to JSON bytes, plus a new line, so that we can get one gap per line
        print(f"GAP? {kind} {name} expected={expected} got={got}") # We print it so that we notice right away

if __name__ == "__main__":
    import asyncio
    from ws_conn import run
    from writer import Writer

    # --- Test 1: fake messages, to prove a gap IS caught ---
    fake = GapDetector(base_dir="data/test")
    snap = '{"method":"subscription","params":{"channel":"book.X","data":{"type":"snapshot","instrument_name":"X","change_id":100}}}'
    ok   = '{"method":"subscription","params":{"channel":"book.X","data":{"type":"change","instrument_name":"X","prev_change_id":100,"change_id":105}}}'
    bad  = '{"method":"subscription","params":{"channel":"book.X","data":{"type":"change","instrument_name":"X","prev_change_id":118,"change_id":121}}}'
    for raw in (snap, ok, bad):
        fake.check(raw, 0)
    print(f"fake test: checked={fake.checked} gaps={fake.gaps} (expect 3 and 1)")

    # --- Test 2: live, writer + checker together ---
    writer = Writer()
    gaps = GapDetector()

    def on_message(raw, recv_ns):
        writer.write(raw, recv_ns)    # save FIRST, always
        gaps.check(raw, recv_ns)      # then check

    channels = ["book.BTC-PERPETUAL.100ms", "trades.option.BTC.100ms"]
    try:
        asyncio.run(run(channels, on_message))
    except KeyboardInterrupt:
        print("stopped by user")
    finally:
        writer.close()
        print(f"checked={gaps.checked} gaps={gaps.gaps} no_snapshot={gaps.no_snapshot}")

