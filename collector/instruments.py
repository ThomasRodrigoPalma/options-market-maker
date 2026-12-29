import json
from urllib.request import urlopen
from datetime import datetime, timezone
from config import REST_URL, CURRENCY, DATA_DIR # CHANGE: DATA_DIR is our data folder, from config.py. why: test data goes to data/test and real data to data/raw, so thye never mix
from pathlib import Path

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

def save_instruments(items): # adds the details of every live option and future (K, T, tick size, fees, minimum size) to one file per day, without losing the ones that expired earlier that day, and returns how many are saved

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d") # we write today date as text
    path = Path(DATA_DIR) / today / "instruments.json" # builds the full path, e.g. data/test/2026-12-29/instruments.json
    path.parent.mkdir(parents=True, exist_ok=True) # creates the folder. path.parent is the folder that contains the file. parents=True also creates the folders above it, and exist_ok=True says no problem if already exists
    known = json.loads(path.read_text()) if path.exists() else {} # loads what we saved earlier today, or starts with an empty dictionary: if file exists read it, if not, start empty. why: this function runs every 10mins, if we started empty each time, we'd lose the options that expired this morning at 08:00 UTC
    for i in items: # goes through the products one by one
        known[i["instrument_name"]] = i # saves each product under its name. why: a name cant appear twice in a dictionary. if its already there, it gets updated. if its new, it gets added
    tmp = path.with_suffix(".tmp") # makes the same path with a different ending
    tmp.write_text(json.dumps(known)) # writes everything to the temporary file. dumps turns dict into text, the opposite from loads
    tmp.replace(path) # swaps the old file with the new one. why: if power went off halfway, we'd have half a file, and we couldnt read it. This way, the good one is only replaced when the new one is complete
    return len(known) # gives back how many products are saved today

def to_date(ms): # Deribit timestamp in ms transformed to datetime in UTC

    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc) # /1000 as Python needs seconds

if __name__ == "__main__":                     # only run this part when we run this file directly

    options = fetch_options() # we ask Deribit for the options and we save the list
    print(f"Live {CURRENCY} options: {len(options)}") # we show how many there are, so that we know that the function still works

    futures = fetch_futures() # saves the list of futures
    print(f"\nLive {CURRENCY} futures: {len(futures)}") # we show how many there are
    for f in sorted(futures, key=lambda f: f["expiration_timestamp"]): # goes through them, soonest expiry first. we use key as each future is a dictionary, and Python doesnt know to order dictionaries. The lambda tells it to look at expiries
        print(f["instrument_name"], to_date(f["expiration_timestamp"]).strftime("%Y-%m-%d")) # we show the name and the date. to_date turns ms into date, and strftime chooses how to write it
    print("saved:", save_instruments(options + futures)) # shows the number in the test




