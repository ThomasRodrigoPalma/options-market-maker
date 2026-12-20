import asyncio
import json
import time
from websockets.asyncio.client  import connect  # Opens the websocket line
from websockets.exceptions import ConnectionClosed, InvalidHandshake # The Error raised when the line dies
from config import WS_URL # Deribit address from config.py

BATCH = 50
HEARTBEAT_S = 10
MAX_BACKOFF = 60
SUBSCRIBE_GAP = 0.4

async def subscribe(ws, channels):     # Subscribe to all channels, one BATCH at a time, pausing between requests

    for n, i in enumerate(range(0, len(channels), BATCH)):
        chunk = channels[i:i + BATCH]
        request = {
            "jsonrpc": "2.0",
            "id": 100 + n,                             # a different id per batch starting at 100 so ids are apart from the heartbeat ones
            "method": "public/subscribe",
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
        for method in ("public/unsubscribe", "public/subscribe"): # we send 2 requests: first unsubscribe, then subscribe
            request = {                  # we build the same kind of request as in subscribe(), but with just one channel
                "jsonrpc": "2.0",
                "id": 5000 + n,
                "method": method,
                "params": {"channels": [channel]},
            }
            await ws.send(json.dumps(request)) # sends it
        print(time.strftime("%H:%M:%S"), f"repair: re-subscribed {channel}") # so we can see each repair live
        await asyncio.sleep(0.2) # at most 5 repairs per second, so 24 new options at 08:00 cant burst 48b requests at Deribit at once

async def run(channels, on_message, resub=None):   # Connect, subscribe, pass every message to on_message. Reconnect forever. on_message is a callback: whatever function we pass in gets called for every message. resub=None is a new optional input: the queue. Connection B gets no queue, because it has no option books

    backoff = 1 # How many seconds to wait before next reconnect. Starts at 1
    while True: # Loop forever. Each round = one connection attempt.
        try: # Run this, but if one of the errors happens, dont crash, jump to except (ConnectionClosed = the line was open and then died, InvalidHandshake = Deribit refused to open the line, OSError = network-level problems)
            async with connect(WS_URL, max_size=None) as ws: # We use connect() to open the line and ws is the open connection. async with = when this block ends, connection is closed cleanly. library rejects by default messages bigger than 1 MB, so we remove that limit
                await set_heartbeat(ws) 
                await subscribe(ws, channels)
                print(time.strftime("%H:%M:%S"), f"connected, {len(channels)} channels") # Current time as text, so we can see exactly when it connected or dropped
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

            print(time.strftime("%H:%M:%S"), "connection closed by server")

        except (ConnectionClosed, InvalidHandshake, OSError) as e:
            print(time.strftime("%H:%M:%S"), f"{type(e).__name__}: {e}")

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
