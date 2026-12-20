import asyncio
import time
import orjson
import urllib.request # lets us ask Deribit's REST address for data
from pathlib import Path
from websockets.asyncio.client import connect

TEST_URL = "wss://test.deribit.com/ws/api/v2" # the testnet address

def load_env(path=".env"): # a function that reads our .env file and returns a dictionary

    env = {} # empty dictionary to fill
    for line in Path(path).read_text().splitlines(): # read the whole file as text and cut it into lines
        line = line.strip() # removes spaces and the newline at the end
        if line and not line.startswith("#") and "=" in line: # skip empty lines, comments, and anything without =
            key, value = line.split("=", 1) # cut the line at the first = only. DERIBIT_CLIENT_ID=abc becomes "DERIBIT_CLIENT_ID" and "abc". The 1 protects secrets that contain = themselves
            env[key] = value # save it in the dictionary
    return env # hand it back. Later, env["DERIBIT_CLIENT_SECRET"] gives the secret without it ever written in code

def top_options(n=10): # returns the names of the 10 most traded testnet BTC options

    url = "https://test.deribit.com/api/v2/public/get_book_summary_by_currency?currency=BTC&kind=option" # the testnet's "summary of every BTC option" request
    with urllib.request.urlopen(url, timeout=10) as r: # download it, giving up after 10 seconds
        rows = orjson.loads(r.read())["result"] # the list of options, one dict each
    rows.sort(key=lambda x: x.get("volume") or 0, reverse=True) # sort by traded volume, bigger first. or 0 handles options with no volume (None)
    return [x["instrument_name"] for x in rows[:n]] # keep the first 10 names. We want the active ones, otherwise there'd be nothing to compare

async def main(): # logs in to the Deribit testnet with our key, listens to the perp book on both 100ms and raw for 30 seconds, and prints which one updates more often

    env = load_env() # reads our .env 
    async with connect(TEST_URL) as ws: # opens the websocket to the testnet
        auth = {"jsonrpc": "2.0", "id": 1, "method": "public/auth",      # the login request. client_credentials means "Im going in with an API key". The ID and secret come from the dictionary, never typed in the code
                "params": {"grant_type": "client_credentials",
                           "client_id": env["DERIBIT_CLIENT_ID"],
                           "client_secret": env["DERIBIT_CLIENT_SECRET"]}}
        await ws.send(orjson.dumps(auth).decode()) # sends the login. reply = ....ws.recv() waits for Deribit answer
        reply = orjson.loads(await ws.recv())
        if "error" in reply: # means a wrong key: it prints why and stops. Otherwise it prints the scope, i.e. what the key is allowed to do. We should see account:read, which proves the key is read-only
            print("login failed:", reply["error"])
            return
        print("logged in, scope:", reply["result"]["scope"])
 
        names = top_options() + ["BTC-PERPETUAL"] # every option (plus the perp) twice, once per feed: 22 channels
        channels = [f"book.{n}.{iv}" for n in names for iv in ("100ms", "raw")] # the same perp book twice, once bundled (100ms) and once raw. Same instrument, same moment, so its a fair comparison
        sub = {"jsonrpc": "2.0", "id": 2, "method": "private/subscribe",   # the logged-in version of subscribe. Raw channels need it
               "params": {"channels": channels}}
        await ws.send(orjson.dumps(sub).decode()) 

        counts = {ch: 0 for ch in channels} # a message counter per channel, the last Deribit timestamp seen, and a list of time gaps between messages
        last_ts = {}
        gaps = {ch: [] for ch in channels}
        end = time.time() + 300 # listen for 5 minutes
        while time.time() < end:
            msg = orjson.loads(await ws.recv())
            if msg.get("method") != "subscription": # replies arent data. If its the reply to our subscribe (id 2), we print it so we see whether raw was accepted or refused. continue skips to the next message
                if msg.get("id") == 2:
                    print("subscribed:", msg.get("result", msg.get("error")))
                continue
            ch = msg["params"]["channel"] # which channel this message came from, and Deribit's time for it
            ts = msg["params"]["data"]["timestamp"]
            counts[ch] += 1 # then save the gap since that channel's previous message
            if ch in last_ts:
                gaps[ch].append(ts - last_ts[ch])
            last_ts[ch] = ts

        for iv in ("100ms", "raw"): # prints, per channel, how many messages, the smallest gap and the typical gap. Do it once for 100ms, once for raw
            chs = [c for c in channels if c.endswith(iv)] # the feed's channels
            opt = [c for c in chs if "PERPETUAL" not in c] # only the options (we already know the perp answer)
            total = sum(counts[c] for c in opt) # add up their messages
            g = sorted(x for c in opt for x in gaps[c]) # put all their gaps in one sorted list
            if g: # ptint the total messages, min and median gap, like before
                print(f"options {iv}: msgs={total}  min gap={g[0]} ms  median gap={g[len(g) // 2]} ms")
            else:
                print(f"options {iv}: msgs={total}  (not enough messages)")

asyncio.run(main())
