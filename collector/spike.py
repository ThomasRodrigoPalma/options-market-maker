import asyncio # Engine for pausing functions
import json # Convert between text and dictionaries
from websockets.asyncio.client import connect  # Opens a websocket connection

URL = "wss://www.deribit.com/ws/api/v2" # Deribit's live websocket address
CHANNELS = [
    "book.BTC-PERPETUAL.100ms",                  # perp order book
    "trades.option.BTC.100ms",                   # every BTC option trade
]

async def main():
    async with connect(URL) as ws:
        request = {
            "jsonrpc": "2.0",                    # message format version Deribit uses
            "id": 1,                             # our label, so we can match the reply
            "method": "public/subscribe",        # what we're asking for
            "params": {"channels": CHANNELS},    # which channels
        }
        await ws.send(json.dumps(request))       # Dict to text, then send it

        for i in range(20):
            text = await ws.recv() # Pause until the next message arrives
            msg = json.loads(text) # text to dict
            print(f"---message {i + 1}")
            print(json.dumps(msg, indent=2)[:1500]) # Cut at 1500 characters

asyncio.run(main())
