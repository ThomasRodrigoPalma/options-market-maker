import io # turns bytes into readable text
import sys # reads what we type after the script name
import orjson # turns JSON text into Python dictionaries fast
from pathlib import Path # tool for handling file paths
import pyarrow as pa # builds tables in memory
import pyarrow.parquet as pq # reads and writes Parquet files
import zstandard as zstd # opens .zst files

TRADES_SCHEMA = pa.schema([ # starts the list. The schema is the list of columns and their types
    ("line_no", pa.int64()), # a whole number
    ("ts_ms", pa.int64()),
    ("recv_ns", pa.int64()),
    ("instrument", pa.string()), # text
    ("trade_id", pa.string()),
    ("trade_seq", pa.int64()),
    ("price", pa.float64()), # a decimal number
    ("amount", pa.float64()),
    ("direction", pa.string()),
    ("iv", pa.float64()),
    ("mark_price", pa.float64()),
    ("index_price", pa.float64()),
    ("block_trade_id", pa.string()),
    ("combo_id", pa.string()),
])

def read_messages(path): # opens one file and hands over its messages one at a time

    with open(path, "rb") as f: # opens the file and calls it f. rb = read bytes. with closes it automatically at the end, even after an error
        reader = zstd.ZstdDecompressor().stream_reader(f, read_across_frames=True) # ZstdDecompressor() creates the decompressor machine. stream_reader(f, ...) connects it to the file and decompresses a bit at a time, to save memory. read_across_frames=True: each time the collector starts, it adds a new compressed piece. This says to read them all, not on,y the frist.
        text = io.TextIOWrapper(reader, encoding="utf-8") # turns bytes into text you can read line by line. 
        for line_no, line in enumerate(text): # we loop over the lines. enumerate adds a counter, so we get (0, first line), (1, second line)...
            rec = orjson.loads(line) # turns the line of text into a dictionary with 2 keys: recv_ns and raw
            yield line_no, rec["recv_ns"], orjson.loads(rec["raw"]) # we hand over 3 things: the line number, the time received, and Deribit's message. raw is still text, thats why it needs its own load. yield is like return, but the function pauses and continues from there next time

def parse_trades(path): # goes through the messages, keeps only trades, and returns them as table rows

    rows = [] # we make an empty list, which will be our table
    for line_no, recv_ns, msg in read_messages(path): # we take messages from function 1 and unpacks the 3 things it yields
        if msg.get("method") != "subscription": # We check whether this is not market data (we use get so that it doesnt crashes)
            continue # we skip this message
        params = msg["params"] # is a shortcut to the part holding channel and data
        if not params["channel"].startswith("trades."): # checks whether the channel is not a trades one. .startswith returns True or False
            continue # we skip books and the index
        for t in params["data"]: # loops over the trades in the message. t is one trade
            rows.append({ # adds one new row (a dict) to the table. on each line below, the left is our column name and the right is where the value comes from
                "line_no": line_no, # position in the file
                "ts_ms": t["timestamp"], # when the trade happened, on Deribit's clock, on ms
                "recv_ns": recv_ns, #when our PC got it, in ns
                "instrument": t["instrument_name"], # which option
                "trade_id": t["trade_id"], # the trade's unique ID
                "trade_seq": t["trade_seq"], #the trade's number within an option (1218 = its 1,218th)
                "price": t["price"], #price in BTC
                "amount": t["amount"], # size in BTC
                "direction": t["direction"], # whether the aggressor bought or sold
                "iv": t.get("iv"), # implied vol, or None, if missing
                "mark_price": t["mark_price"], # Deribit's FV at that moment
                "index_price": t["index_price"], #the BTC price at the moemnt
                "block_trade_id": t.get("block_trade_id"), # filled only for privately negotiated trades, otherwise None
                "combo_id": t.get("combo_id"), # filled only for multi-leg trades, otherwise None
            })
    return rows # gives back the finished table.

def save_parquet(rows, schema, out_path): # takes the rows, the column types and where to save

    out_path.parent.mkdir(parents=True, exist_ok=True) # .parent is the folder, and mkdir creates it. parents=True also creates missing folders above it, and exist_ok=True means no error if it already exists
    table = pa.Table.from_pylist(rows, schema=schema) # turns the list of dictionaries into a table with those types
    pq.write_table(table, out_path, compression="zstd") # writes it to disk, compressed

if __name__ == "__main__":
    path = Path(sys.argv[1]) # turns the text we typed in terminal into a path object
    day = path.parent.name # is the folder's name: 2026-12-20
    hour = path.name[:2] #is the first 2 characters of the file name: e.g. 13
    trades = parse_trades(path) # gets the trades
    out_path = Path("data/clean") / day / f"trades_{hour}.parquet" # builds the path. / joins folders, and the f-string inserts the hour
    save_parquet(trades, TRADES_SCHEMA, out_path) # saves the file
    print("trades:", len(trades), "->", out_path) # shows the count and where it went
