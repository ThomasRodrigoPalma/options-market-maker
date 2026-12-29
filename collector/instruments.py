import json
from urllib.request import urlopen
from datetime import datetime, timezone
from config import REST_URL, CURRENCY 

def fetch_instruments(kind): # Returns the list of live options on CURRENCY. Returns a list of dicts. CHANGE: We tuen it into a general function that can ask for options or futures. Now the function receives the type of the product (future or option)

    url = (
        f"{REST_URL}/public/get_instruments" # is Deribit's address plus the function we are calling
        f"?currency={CURRENCY}" # starts the options of the request with ?
        f"&kind={kind}" # the line we actually have changed. & adds another option to the request
        "&expired=false" # asks only for products that are still trading
    )
    with urlopen(url, timeout=10) as resp: # send request and gives up after 10 seconds without a reply
        data =json.loads(resp.read()) # Read reply text and turn it into a dict
    return data["result"] # gives back only the list of products. why: the reply also brings technical details we dont need

def fetch_options(): # function that asks for the options
    return fetch_instruments("option")

def fetch_futures(): # function that asks for the futures
    return fetch_instruments("future")

def to_date(ms): # Deribit timestamp in ms transformed to datetime in UTC

    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc) # /1000 as Python needs seconds

if __name__ == "__main__":                     # only run this part when we run this file directly

    options = fetch_options() # we ask Deribit for the options and we save the list
    print(f"Live {CURRENCY} options: {len(options)}") # we show how many there are, so that we know that the function still works

    futures = fetch_futures() # saves the list of futures
    print(f"\nLive {CURRENCY} futures: {len(futures)}") # we show how many there are
    for f in sorted(futures, key=lambda f: f["expiration_timestamp"]): # goes through them, soonest expiry first. we use key as each future is a dictionary, and Python doesnt know to order dictionaries. The lambda tells it to look at expiries
        print(f["instrument_name"], to_date(f["expiration_timestamp"]).strftime("%Y-%m-%d")) # we show the name and the date. to_date turns ms into date, and strftime chooses how to write it




