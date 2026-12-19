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

