# Saves every message (raw text + arrival time) into hourly compressed files: data/raw/2026-12-18/17.jsonl.zst
from pathlib import Path # folder/file paths as objects
from datetime import datetime, timezone # To turn recv_ns into a date and hour
import orjson # Very fast JSON that gives bytes
import zstandard as zstd # zstd compressor
from config import DATA_DIR, ZSTD_LEVEL

class Writer: # Callback that appends each message to an hourly .json.zst file. Starts the blueprint

    def __init__(self, base_dir=DATA_DIR): # __init__ is a special method: Python runs it automatically when create an object: w = Writer(). self is the new object being built
        self.base_dir = Path(base_dir) # Where files go. Store the folder on the object. everything written as self.something is remembered for as long as the object lives, and every method can read it
        self.hour = None # which hour the open file is for (none yet)
        self.raw_file = None # the real file on disk, opened in binary mode
        self.zfile = None # The compressing "wrapper" around it. You write() normal bytes into it, and it compresses them before they reach raw_file
        self.count = 0 # messages written to the current file
        self.cctx = zstd.ZstdCompressor(level=ZSTD_LEVEL) # The compressor made once

    def _hour_key(self, recv_ns): # _ means internal helper. Only used inside the class. Other files should call write and close, not these. Turns a message's arrival time into a label for which hour's file it belongs to: "2026-12-18/17", "2026-12-18/18..."

        t = datetime.fromtimestamp(recv_ns / 1e9, tz=timezone.utc) # nanoseconds to datetime in UTC
        return t.strftime("%Y-%m-%d/%H")  # datetime to text like "2026-12-18/17"

    def _open(self, hour): # Close the current file (if any) and open the file for this hour and continue the file for that hour, ready to write compressed data into

        self.close() # Before opening a new file, close the old one
        path = self.base_dir / f"{hour}.jsonl.zst" # Pth's / joins the pieces: data/raw/2026-12-18/. It builds the new file name
        path.parent.mkdir(parents=True, exist_ok=True) # Create the day's folder if it doesnt exist yet
        self.raw_file = open(path, "ab") # Open the file to add bytes at the end, never erasing what's there. ab = append binary
        self.zfile = self.cctx.stream_writer(self.raw_file) # Put a "compress before saving" layer on top of the file
        self.hour = hour # Remember which hour this file is for
        self.count = 0 # Start counting messages from 0 for this new file
        print(f"writer: now writing {path}") # We show in terminal which file it's writing for

    # write and close are like the menu: They are the public methods that other code is meant to call. ws_conn calls writer.write(...), and main.py calls writer.close() when stopping
    # _hour_key and _open are like the kitchen: They are internal helpers that only the class itself uses, inside write
    # __init__ is like opening the restaurant in the morning: Python calls it automatically when we create the object (writer = Writer() -> Python runs __init__ on the new object); its job is to set up the object's memory (the self.something = ... lines), so that other methods find everything ready

    def write(self, raw, recv_ns):

        hour = self._hour_key(recv_ns) # Work out which hour's file this message belongs to
        if hour != self.hour: # is it a different hpur from the file that is open?
            self._open(hour) # if yes, close the old file and open the new one
        line = orjson.dumps({"recv_ns": recv_ns, "raw": raw}) + b"\n" # pack arrival time + original text into one JSON line, as bytes
        self.zfile.write(line) # Compress that line and add it to the file
        self.count += 1 # Count one more message saved in this file

    def close(self):

        if self.zfile is not None: # Only do something if a file is actually open
            self.zfile.close() # Write the last compressed bytes and close the file on disk
            self.zfile = None # forget the closed file, so "no file open" is true again
            self.raw_file = None

if __name__ == "__main__":
    import asyncio
    from ws_conn import run

    writer = Writer()
    test_channels = ["book.BTC-PERPETUAL.100ms", "trades.option.BTC.100ms"]
    try:
        asyncio.run(run(test_channels, writer.write))
    except KeyboardInterrupt:
        print("stopped by user")
    finally:
        writer.close()
        print(f"closed, {writer.count} messages in the last file")