import io # gives TextIOWrapper, which turns a stream of bytes into lines of text
import sys # lets us read the file name from the command line (sys.argv)
import statistics # gives median and quantiles
import zstandard as zstd # the compression library the writer uses
import orjson # fast JSON

def read_records(path): # Opens an hourly file and streams its records one by one, decompressing as it goes. Reads one .jsonl.zst file and hands back one record at a time
    with open(path, "rb") as f: # opens it in read bytes mode, because compressed data is bytes, not text
        reader = zstd.ZstdDecompressor().stream_reader(f, read_across_frames=True) # decompresses while reading, so a 100MB file never has to fit in RAM. read_across_frames = True is needed because the writer may have added several compresses "chunks" to the same hour file (e.g. after a restart), and without it, reading stops after the first one
        for line in io.TextIOWrapper(reader, encoding="utf-8"): # goes through the decompressed text line by line
            yield orjson.loads(line) # hands back one record, {"recv_ns": ..., "raw": "..."}. yield makes this a generator, just like snapshots() in Sim v1: one record at a time, never the whole file

def measure(path): # goes through one file and collects two lists of numbers
    last_ts = {} # holds, for each book, Deribit's timestamp of its previous message (the same idea as last_id in the GapDetector)
    intervals = [] # will hold the time between 2 updates of the same book, in ms. This answers my Question 1
    delays = [] # will hold arrival time minus Deribit's time, in ms. This answers my question 2
    for rec in read_records(path): # Takes one record at a time from Block 1
        raw = rec["raw"] # is the original message text
        if '"book.' not in raw: # uses the same fast text test as in gaps.py: skip trades, index and heartbeats before the slower parsing
            continue
        msg = orjson.loads(raw) # turns text into a dict
        if msg.get("method") != "subscription": # skips subncribe replies, which also contain "book."
            continue
        data = msg["params"]["data"] # digs to the book data
        name = data["instrument_name"] # says which option
        ts = data["timestamp"] # is Deribit's clock, in ms, when it built this update
        delays.append(rec["recv_ns"] / 1e6 - ts) # my arrival time in ns / 1,000,000 = ms, minus Deribit's ms
        if name in last_ts: # we can only measure an interval from the 2nd message of each book onwards
            intervals.append(ts - last_ts[name]) # gives the gap between this update and the previous one of the same option, using Deribit's clock on both sides, so my PC's clock error cancels out
        last_ts[name] = ts # remembers this one for next time
    return intervals, delays # hands both lists back

def summary(label, values): # prints one line of stats for a list of numbers
    q = statistics.quantiles(values, n=100) # cuts the sorted values into 100 equal slices and returns the 99 cut points: q[4] is the 5th percentile, q[49] the median, q[94] the 95th
    print(f"{label}: n={len(values)}  min={min(values):.0f}  p5={q[4]:.0f}  "
          f"median={q[49]:.0f}  p95={q[94]:.0f}  max={max(values):.0f}  (ms)")

if __name__ == "__main__":
    path = sys.argv[1] # file name we type after the script
    intervals, delays = measure(path) # Block 2
    print(path) # shows which files the numbers are for
    summary("update interval per book", intervals) # answers our Question 1
    fast = sum(1 for x in intervals if x < 150) # Counts updates that came less than 150ms after the previous one for the same book. If Deribit really sends every 200ms, this should be about 0. If ots 100ms, there will be lots 
    print(f"  intervals under 150 ms: {fast} of {len(intervals)} ({100 * fast / len(intervals):.1f}%)") # we show the counter as a %
    summary("arrival delay (your clock - Deribit)", delays) # Answers question 2