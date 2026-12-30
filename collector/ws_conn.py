import asyncio
import json
import time
import orjson
from pathlib import Path
from websockets.asyncio.client  import connect  # Opens the websocket line
from websockets.exceptions import ConnectionClosed, InvalidHandshake # The Error raised when the line dies
from config import WS_URL, DATA_DIR, KEY_PREFIX # Deribit address from config.py: Deribit address, data folder, and which key to use

BATCH = 50
HEARTBEAT_S = 10
MAX_BACKOFF = 60
SUBSCRIBE_GAP = 0.4
EVENTS = Path(DATA_DIR) / "events.jsonl" # Where the log goes: data/raw/events.jsonl. Its defined once at the top so every connection writes to the same file

def log_event(conn, kind, detail=""): # Saves one event. conn is "A" or "B", kind is "connected/disconnected"/etc., and detail is any extra text
    rec = {"ts_ns": time.time_ns(), "conn": conn, "kind": kind, "detail": detail} # we build the line. ts_ns uses the same clock as recv_ns on messages, so the sim can line them exactly
    EVENTS.parent.mkdir(parents=True, exist_ok=True) # creates the folder if it doesnt exist
    with open(EVENTS, "ab") as f: # appends in bytes, so old events are never erased (same as gaps.jsonl)
        f.write(orjson.dumps(rec) + b"\n") # writes one JSON per line
    print(time.strftime("%H:%M:%S UTC", time.gmtime()), f"event: {conn} {kind} {detail}") # we show it live too

def load_env(path=".env"): # reads the .env file and retuens its lines as a dict {name: value}

    env = {} 
    for line in Path(path).read_text().splitlines(): # Path(...).read_text() reads the whole file as one text; .splitlines() cuts it into a list of lines
        line = line.strip() # .strip() removes spaces and the invisible newline at both ends
        if line and not line.startswith("#") and "=" in line: # skip empty lines, comment lines, and lines without =
            key, value = line.split("=", 1) # cuts the text at the first =
            env[key] = value # store it
    return env # give finished dict back

async def login(ws): # logs this websocket connection in with our API key; async because it waits for Deribit's answer

    env = load_env() # get the keys from .env
    request = { # the login message, in Deribit's JSON-RPC format (same shape as subscribe/heartbeat)
        "jsonrpc": "2.0",  # protocol version Deribit expects in every request
        "id": 1,  # our number for this request, so we can recognise the reply
        "method": "public/auth",  # Deribit's login method
        "params": {"grant_type": "client_credentials",  # "I'm logging in with an API key (client id + secret)"
                   "client_id": env[f"{KEY_PREFIX}_CLIENT_ID"],  # f-string builds the name: KEY_PREFIX "DERIBIT_TEST" → "DERIBIT_TEST_CLIENT_ID", then we look it up in env
                   "client_secret": env[f"{KEY_PREFIX}_CLIENT_SECRET"]},  # same for the secret
    }
    await ws.send(json.dumps(request)) # json.dumps turns the dict into text; ws.send sends it down the websocket
    reply = json.loads(await ws.recv()) # ws.recv() waits for the next message(Deribit's answer); json.loads turns the text back into a dict
    if "error" in reply: # Deribit puts an "error" key in the reply when the login is refused (wrong key, etc...)
        raise RuntimeError(f"login failed: {reply['error']}") # raise = stop the program on purpose with this message; a wrong key must never fail silently
    print(time.strftime("%H:%M:%S UTC", time.gmtime()), "logged in, scope:", reply["result"]["scope"]) # time.strftime formats the current time as HH:MM:SS; shows what the key can do (account:read)


async def subscribe(ws, channels):     # Subscribe to all channels, one BATCH at a time, pausing between requests

    for n, i in enumerate(range(0, len(channels), BATCH)):
        chunk = channels[i:i + BATCH]
        request = {
            "jsonrpc": "2.0",
            "id": 100 + n,                             # a different id per batch starting at 100 so ids are apart from the heartbeat ones
            "method": "private/subscribe", # the logged-in version of subscribe; raw channels need it
            "params": {"channels": chunk},
        }
        await ws.send(json.dumps(request)) # From dict to text and then we send it
        await asyncio.sleep(SUBSCRIBE_GAP) # Respect the rate limit: wait 0.4s before the next batch

async def set_heartbeat(ws):   # Ask Deribit to check on us every 10 seconds. One request after connecting. Tells Deribit to check if still alive after 10 seconds

    request = {
        "jsonrpc": "2.0",
        "id": 9000,
        "method": "public/set_heartbeat",
        "params": {"interval": HEARTBEAT_S},
    }
    await ws.send(json.dumps(request))

async def handle_heartbeat(ws, msg): # Caleed for every message. Most arent heartbeats, so it has to be quick. If message is from Deribit and is: "Are you there?", answer it. Returns True if it was 1.

    if msg.get("method") != "heartbeat":
        return False
    if msg["params"]["type"] == "test_request":
        reply = {"jsonrpc": "2.0", "id": 9001, "method": "public/test", "params": {}}
        await ws.send(json.dumps(reply))              # "yes, I'm here"
    return True

async def resub_worker(ws, queue): # helper that lives next to one connection and repairs book on it

    n = 0 #count repairs, so each request gets its own id
    while True: # keeps going as long as the connection lives
        channel = await queue.get() # waits until a channel name is in the queue
        n += 1 # one more repair
        for method in ("private/unsubscribe", "private/subscribe"): # we send 2 requests: first unsubscribe, then subscribe. repairs must use the logged-in version too, or a raw book couldnt be repaired
            request = {                  # we build the same kind of request as in subscribe(), but with just one channel
                "jsonrpc": "2.0",
                "id": 5000 + n,
                "method": method,
                "params": {"channels": [channel]},
            }
            await ws.send(json.dumps(request)) # sends it
        print(time.strftime("%H:%M:%S UTC", time.gmtime()), f"repair: re-subscribed {channel}") # so we can see each repair live
        await asyncio.sleep(0.2) # at most 5 repairs per second, so 24 new options at 08:00 cant burst 48b requests at Deribit at once

async def run(channels, on_message, resub=None, name="?"):   # Connect, subscribe, pass every message to on_message. Reconnect forever. on_message is a callback: whatever function we pass in gets called for every message. resub=None is a new optional input: the queue. Connection B gets no queue, because it has no option books. ? is a new optional input: the connection's name. ? is the default, so the old test in ws_conn.py still runs

    backoff = 1 # How many seconds to wait before next reconnect. Starts at 1
    while True: # Loop forever. Each round = one connection attempt.
        try: # Run this, but if one of the errors happens, dont crash, jump to except (ConnectionClosed = the line was open and then died, InvalidHandshake = Deribit refused to open the line, OSError = network-level problems)
            async with connect(WS_URL, max_size=None) as ws: # We use connect() to open the line and ws is the open connection. async with = when this block ends, connection is closed cleanly. library rejects by default messages bigger than 1 MB, so we remove that limit
                await login(ws) # log in first, on every (re)connect, because raw channels need it
                await set_heartbeat(ws) 
                await subscribe(ws, channels)
                print(time.strftime("%H:%M:%S UTC", time.gmtime()), f"connected, {len(channels)} channels") # Current time as text, so we can see exactly when it connected or dropped
                log_event(name, "connected", f"{len(channels)} channels") # Marks the moment data becomes valid: subscribed and flowing
                backoff = 1
                worker = None # means no helper by default
                if resub is not None: 
                    worker = asyncio.create_task(resub_worker(ws, resub)) # starts the helper in the background on this connection. Runs alongside the async for loop, taking turns
                try: # whatever happens to the loop (normal close, an error, or Ctrl+C), the finally parts run
                    async for raw in ws:
                        recv_ns = time.time_ns()
                        msg = json.loads(raw)
                        await handle_heartbeat(ws, msg)
                        on_message(raw, recv_ns)
                finally:
                    if worker is not None:
                        worker.cancel()

            print(time.strftime("%H:%M:%S UTC", time.gmtime()), "connection closed by server")
            log_event(name, "disconnected", "closed by server") # Marks the moment data stops being valid, with the reason (e.g. ConnectionClosedError: keepalive ping timeout)

        except (ConnectionClosed, InvalidHandshake, OSError) as e:
            print(time.strftime("%H:%M:%S UTC", time.gmtime()), f"{type(e).__name__}: {e}")
            log_event(name, "disconnected", f"{type(e).__name__}: {e}")

        print(f"reconnecting in {backoff} s")
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, MAX_BACKOFF)

if __name__ == "__main__":
    def print_it(raw, recv_ns):
        """Test callback: show when each message arrived and its start."""
        print(recv_ns, raw[:120])

    test_channels = ["book.BTC-PERPETUAL.100ms", "trades.option.BTC.100ms"]
    try:
        asyncio.run(run(test_channels, print_it))
    except KeyboardInterrupt:
        print("stopped by user")
