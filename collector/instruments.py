import json
from urllib.request import urlopen
from datetime import datetime, timezone
from collections import Counter
from config import REST_URL, CURRENCY 

def fetch_options(): # Returns the list of live options on CURRENCY. Returns a list of dicts

    url = (
        f"{REST_URL}/public/get_instruments"  # the function we call on Deribit
        f"?currency={CURRENCY}"               # only BTC
        "&kind=option"                         # only options
        "&expired=false"                       # only ones still trading
    )
    with urlopen(url, timeout=10) as resp: # send request and give up after 10 seconds
        data =json.loads(resp.read()) # Read reply text and turn it into a dict
    return data["result"] # The list of options lives under result

def to_date(ms): # Deribit timestamp in ms transformed to datetime in UTC

    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc) # /1000 as Python needs seconds

if __name__ == "__main__":                     # only run this part when we run this file directly
    options = fetch_options()                  # one request -> list of ~hundreds of dicts
    print(f"Live {CURRENCY} options: {len(options)}")   # how many options exist right now

    print(json.dumps(options[0], indent=2))    # show ONE option in full, so we see every field

    counts = Counter(o["expiration_timestamp"] for o in options)  # expiry -> how many options have it

    print("\n5 nearest expiries:")             # \n = blank line before, for readability
    for ts in sorted(counts)[:5]:              # sort expiries by time (soonest first), keep the first 5
        date = to_date(ts).strftime("%Y-%m-%d %H:%M UTC")  # format the date as text, e.g. 2026-12-18 08:00 UTC
        print(f"{date}  ->  {counts[ts]} options")         # date and how many options expire then



