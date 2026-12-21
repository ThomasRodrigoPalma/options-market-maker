ENV = "test" # is the switch. "test" = testnet, "live" = real Deribit. Its the only line we will change when we are back

HOST = "test.deribit.com" if ENV == "test" else "www.deribit.com" # pick the server from the switch
WS_URL = f"wss://{HOST}/ws/api/v2" # built from the HOST, so the websocket and the option list (instruments.py) both follow the switch automatically
REST_URL = f"https://{HOST}/api/v2"
KEY_PREFIX = "DERIBIT_TEST" if ENV == "test" else "DERIBIT_LIVE" # which key to read from .env. The testnet and real keys never get mixed up
BOOK_INTERVAL = "raw" # every channel becomes raw (book, trades, perp), since main.py already builds the channel names from this
DATA_DIR = "data/raw" if ENV == "live" else "data/test" # testnet data goes to data/test, real data to data/raw. IMPORTANT: fake testnet prices must never end up mixed into our real data, or our sim would replay nonsense
CURRENCY = "BTC"                               # which coin we record
ZSTD_LEVEL = 3            # compression level: 1 = fastest, 22 = smallest. 3 is the usual balance