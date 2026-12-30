# The final collector: all BTC option books on one connection, trades/perp/index on another

import asyncio
import time
from config import CURRENCY, BOOK_INTERVAL
from instruments import fetch_options, fetch_futures, save_instruments
from ws_conn import run, log_event
from writer import Writer
from gaps import GapDetector
from health import Health
from alert import send_alert # our function that sends a message to the phone

def build_channels(): # Ask Deribit for today's live BTC options and futures and turns them into 2 lists of channels to subscribe to: every option's and futures order book for connection A, and option trades, the mark price and the BTC index for connection B

    options = fetch_options() # one dict per different option
    futures = fetch_futures()
    save_instruments(options + futures) # saves the list each time we built the channels (the rules of all the products)
    names = [i["instrument_name"] for i in options + futures] # For each option and future dictionary i, we take its name. We make a list with all the names. options + futures joins 2 lists
    books = [f"book.{n}.{BOOK_INTERVAL}" for n in names] # We turn each name into a channel name. These go to connection A. Deribit wants the format book.NAME.SPEED
    others = [                                           # Starts the list for connection B
        f"trades.option.{CURRENCY}.{BOOK_INTERVAL}", # asks for every BTC option trade
        f"trades.future.{CURRENCY}.{BOOK_INTERVAL}", # asks for every BTC future trade. A single channel covers all the BTC futures, including the perpetual.
        f"markprice.options.{CURRENCY.lower()}_usd", # Deribit's market price and IV for every option. this channel wants lower case letters
        f"deribit_price_index.{CURRENCY.lower()}_usd", # the BTC index price, what options settle against
        f"instrument.state.option.{CURRENCY}", # asks: tell me when an option opens, pauses or closes?
        f"instrument.state.future.{CURRENCY}", # asks the same but for futures
    ]
    return books, others # gives back both lists, A first and B second

async def clock(health, every_s=5): # Wakes up every 5s and asks health whether its time to print a report or raise the silent alarm. Its the smar timer as in our health.py test, now taking health as an argument so it lives on its own

    while True:
        await asyncio.sleep(every_s) # waits 5 seconds without blocking: while it sleeps, both connections keep receiving
        health.tick(time.time_ns()) # asks health if a minute passed, and it reports if so. It also raises the silent alarm

async def refresh(books, repair_q, wake, every_s=600, pause_s=30): # Every 10 mins, we compare Deribit's live option list with ours, subscribe to the new ones through the repair queue, and keep the list current for reconnects. CHANGE: now it also receives the bell and a 30s pause

    while True:
        try: # we try the next line, because it may raise a timeout error
            await asyncio.wait_for(wake.wait(), timeout=every_s) # sleep until the bell rings, or 10mins at most
        except asyncio.TimeoutError: # 10 mins passed and nobody rang
            pass # we carry on with the normal check
        await asyncio.sleep(pause_s) # waits 30s, so many changes at once need only one command
        wake.clear() # reset the bell, so it can ring again

        try: 
            new_books, _ = await asyncio.to_thread(build_channels) # calls our build_channels() in a separate thread. It uses urlopen, a normal blocking function, and if it ran directly, all books would freeze while it waited for the reply. to_thread lets the connections keep receiving meanwhile. new_books, _ = ... keeps the book list and ignores the "others" list (_ means I dont need this)
        except Exception as e:
            print(time.strftime("%H:%M:%S UTC", time.gmtime()), f"refresh failed: {type(e).__name__}: {e}")
            continue # skips this round and tries again in 10 mins. A failed refresh must never kill the collector
        added = sorted(set(new_books) - set(books)) # newly listed options (in the new list but not in ours)
        removed = set(books) - set(new_books) # expired options (in our list but not in the new list)
        for ch in added: # Loops over each new channel
            repair_q.put_nowait(ch) # drops it in the queue, so connection A's worker subscribes to it and gets its snapshot
        books[:] = new_books # replaces the contents of the list, not the list itself. run(books, ...) holds a reference to this same list object, so its next reconnect automatically uses the updated channels. A plain books = new_books would only change our local name, and run would never see it
        if added or removed: # prints only when something changed, so it doesnt spam every 10 minutes
            print(time.strftime("%H:%M:%S UTC", time.gmtime()),
                  f"refresh: +{len(added)} new, -{len(removed)} expired, now {len(books)} books")


async def main(writer): # Is the whole collector. Builds the channel lists and the tools, then runs both websocket connections and the clock at the same time, with every message saved, gap-checked and counted

    books, others = build_channels() 
    print(f"{len(books)} books + {len(others)} other channels")

    repair_q = asyncio.Queue() # we create the waiting line for broken books. Its created inside main, because an asyncio queue must belong to the running event loop
    wake = asyncio.Event() # creates the bell, which starts as "not rung"
    gaps = GapDetector(on_gap=repair_q.put_nowait) # We give the GapDetector the queue's "drop a name in" function. we add no () as we want to hand over the function itself, so the detector can call it later. put_nowait adds without waiting, which is what we need, since check is a normal function and cant await
    health = Health(gaps=gaps, every_s=60) # report every 60 seconds

    def on_message(raw, recv_ns): # is the single callback that both connections call

        writer.write(raw, recv_ns) # saves first, so that data is on disk even if a later step crashes
        gaps.check(raw, recv_ns) # checks for missing book updates
        health.count(raw, recv_ns) # counts it
        if '"instrument.state.' in raw: # is this message about a product state?
            wake.set() # yes, so ring the bell

    await asyncio.gather( # starts the 4 tasks together and waits on all of them, forever
        run(books, on_message, resub=repair_q, name="A"), # is connection A, the option books. We give the same queue to connection A, so its worker takes out what the detector puts in
        run(others, on_message, name="B"), # is connectrion B: trades, perp, index
        clock(health), # is the timer
        refresh(books, repair_q, wake), # gives refresh the same bell that on_message rings
    )

if __name__ == "__main__":
    writer = Writer() # We create the saver outside main, so we still hold it after main stops
    log_event("all", "started") # Marks when the whole collector began. Anything before it, since the last "stopped", is a hole
    try: 
        asyncio.run(main(writer)) # we start the event loop and runs the whole collector until something stops it
    except KeyboardInterrupt:
        print("stopped by user")
    except Exception as e: # an other error: the collector has crashed
        send_alert(f"Collector crashed: {type(e).__name__}: {e}", urgent=True) # we ring the phone and say why
        raise # let the error continue, so we see all its details in the terminal
    finally:
        log_event("all", "stopped") # is inside finally, so its written on Ctrl+C and on a crash. A stop with no matching "stopped" line in the morning means the PC itself died (power, sleep, Windows Update) 
        writer.close() # flushes and closes the current .zst file. Without it, the last few seconds are lost and the file cant be fully read back (zstd needs its end maker)
