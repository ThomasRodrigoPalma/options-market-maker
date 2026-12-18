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

async def run(channels, on_message):   # Connect, subscribe, pass every message to on_message. Reconnect forever. on_message is a callback: whatever function we pass in gets called for every message

    backoff = 1 # How many seconds to wait before next reconnect. Starts at 1
    while True: # Loop forever. Each round = one connection attempt.
        try: # Run this, but if one of the errors happens, dont crash, jump to except (ConnectionClosed = the line was open and then died, InvalidHandshake = Deribit refused to open the line, OSError = network-level problems)
            async with connect(WS_URL, max_size=None) as ws: # We use connect() to open the line and ws is the open connection. async with = when this block ends, connection is closed cleanly. library rejects by default messages bigger than 1 MB, so we remove that limit
                await set_heartbeat(ws) 
                await subscribe(ws, channels)
                print(time.strftime("%H:%M:%S"), f"connected, {len(channels)} channels") # Current time as text, so we can see exactly when it connected or dropped
                backoff = 1 # Good connection, so we reset the wait

                async for raw in ws: # raw is the msg text. This is the wait for each msg
                    recv_ns = time.time_ns() # Arrival time
                    msg = json.loads(raw) # text to dict, so that handle_heartbeat can look inside
                    await handle_heartbeat(ws, msg) # Answers test_request and ignores everything else
                    on_message(raw, recv_ns) # Call the callback with the original text, not the dict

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
