# collector/peek.py — print the first lines of a .jsonl.zst file and count them

import io                                    # tools to treat a stream of bytes as text
import sys                                   # gives access to what you typed in the terminal
import orjson                                # fast JSON: text -> dict
import zstandard as zstd                     # zstd decompression

path = sys.argv[1]                           # the file name you typed after "python collector/peek.py"
with open(path, "rb") as f:                  # open the file for reading bytes; closed automatically at the end
    reader = zstd.ZstdDecompressor().stream_reader(f, read_across_frames=True)  # decompress as we read, through all frames
    lines = io.TextIOWrapper(reader, encoding="utf-8")  # turn the decompressed bytes into text we can read line by line
    n = 0                                    # counter of messages read
    for line in lines:                       # go through the file one line (= one message) at a time
        if not line.endswith("\n"): # is it cut off?
            break # stop reading here
        rec = orjson.loads(line)             # the line's text -> dict {"recv_ns": ..., "raw": "..."}
        if n < 3:                            # only for the first 3 messages...
            print(rec["recv_ns"], rec["raw"][:100])  # ...show arrival time + first 100 characters of the message
        n += 1                               # one more message counted
print(f"{n} messages in {path}")             # after the loop: total number of messages in the file