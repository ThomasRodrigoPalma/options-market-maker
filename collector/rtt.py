import asyncio
import statistics
import time
import orjson
from websockets.asyncio.client import connect
from config import WS_URL

N = 20 # how many pings we will send. 1 ping can be unlucky, 20 give a fair picture

async def main(): # the whole test lives in this async function

    rtts = [] # empty list that will hold each round-trip time (ms)
    async with connect(WS_URL) as ws: # open one connection to Deribit, closes itself at the end
        for i in range(N): # repeat 20 times
            req = {"jsonrpc": "2.0", "id": i, "method": "public/test", "params": {}} # build the ping: public/test is Deribit's "are you there?"; id = i so we know which answer is ours
            t0 = time.perf_counter_ns() # start stopwatch in ns
            await ws.send(orjson.dumps(req).decode()) # turn dict into JSON text and send it to Deribit
            while True: # keep reading messages until we find our answer
                msg = orjson.loads(await ws.recv()) # wait for the next message and turn it back to a dict
                if msg.get("id") == i: # is this the reply to our ping (same id)?
                    break # yes: stop waiting
            rtts.append((time.perf_counter_ns() - t0) / 1e6) # stop the stopwatch: now - start, ns to ms, save it in the end
            await asyncio.sleep(0.5) # wait half a second before the next ping, so that we dont spam Deribit
    print(f"round trip: min={min(rtts):.1f}  median={statistics.median(rtts):.1f}  max={max(rtts):.1f} ms") # show the fastest, typical, and slowest round trip to 1 decimal
    print(f"one-way estimate (median / 2): {statistics.median(rtts) / 2:.1f} ms") # half the typical round trip = rough one-way delay

asyncio.run(main()) # start the async machinery and run main