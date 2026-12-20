# The final collector: all BTC option books on one connection, trades/perp/index on another

import asyncio
import time
from config import CURRENCY, BOOK_INTERVAL
from instruments import fetch_options
from ws_conn import run
from writer import Writer
from gaps import GapDetector
from health import Health

def build_channels(): # Ask Deribit for today's live BTC options and turns them into 2 lists of channels to subscribe to: every option's order book for connection A, and option trades, the perp book and the BTC index for connection B

    options = fetch_options() # one dict per different option
    names = [o["instrument_name"] for o in options] # For each option dictionary o, we take its name
    books = [f"book.{n}.{BOOK_INTERVAL}" for n in names] # We turn each name into a channel name. These go to connection A
    others = [                                           # Shortlist for connection B
        f"trades.option.{CURRENCY}.{BOOK_INTERVAL}", # every BTC option trade
        f"book.{CURRENCY}-PERPETUAL.{BOOK_INTERVAL}", # the perp book, our hedge instrument
        f"deribit_price_index.{CURRENCY.lower()}_usd", # the BTC index price, what options settle against
    ]
    return books, others

async def clock(health, every_s=5): # Wakes up every 5s and asks health whether its time to print a report or raise the silent alarm. Its the smar timer as in our health.py test, now taking health as an argument so it lives on its own

    while True:
        await asyncio.sleep(every_s) # waits 5 seconds without blocking: while it sleeps, both connections keep receiving
        health.tick(time.time_ns()) # asks health if a minute passed, and it reports if so. It also raises the silent alarm

async def main(writer): # Is the whole collector. Builds the channel lists and the tools, then runs both websocket connections and the clock at the same time, with every message saved, gap-checked and counted

    books, others = build_channels() 
    print(f"{len(books)} option books + {len(others)} other channels")

    repair_q = asyncio.Queue() # we create the waiting line for broken books. Its created inside main, because an asyncio queue must belong to the running event loop
    gaps = GapDetector(on_gap=repair_q.put_nowait) # We give the GapDetector the queue's "drop a name in" function. we add no () as we want to hand over the function itself, so the detector can call it later. put_nowait adds without waiting, which is what we need, since check is a normal function and cant await
    health = Health(gaps=gaps, every_s=60) # report every 60 seconds

    def on_message(raw, recv_ns): # is the single callback that both connections call

        writer.write(raw, recv_ns) # saves first, so that data is on disk even if a later step crashes
        gaps.check(raw, recv_ns) # checks for missing book updates
        health.count(raw, recv_ns) # counts it

    await asyncio.gather( # starts the 3 tasks together and waits on all of them, forever
        run(books, on_message, resub=repair_q), # is connection A, the option books. We give the same queue to connection A, so its worker takes out what the detector puts in
        run(others, on_message), # is connectrion B: trades, perp, index
        clock(health), # is the timer
    )

if __name__ == "__main__":
    writer = Writer() # We create the saver outside main, so we still hold it after main stops
    try: 
        asyncio.run(main(writer)) # we start the event loop and runs the whole collector until something stops it
    except KeyboardInterrupt:
        print("stopped by user")
    finally:
        writer.close() # flushes and closes the current .zst file. Without it, the last few seconds are lost and the file cant be fully read back (zstd needs its end maker)
