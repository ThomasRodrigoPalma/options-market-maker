WS_URL = "wss://www.deribit.com/ws/api/v2"    # websocket address 
REST_URL = "https://www.deribit.com/api/v2"   # REST address 
CURRENCY = "BTC"                               # which coin we record
BOOK_INTERVAL = "100ms"                        # speed of book channels
DATA_DIR = "data/raw"     # where the raw hourly files go 
ZSTD_LEVEL = 3            # compression level: 1 = fastest, 22 = smallest. 3 is the usual balance