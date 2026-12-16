import requests
import time
import sqlite3

conn = sqlite3.connect('quotes.db', timeout=30)
conn.execute('CREATE TABLE IF NOT EXISTS quotes (ts TEXT, instrument TEXT, bid REAL, ask REAL, underlying_price REAL, mark_price REAL, mark_iv REAL)')
conn.commit()
last_ts = None

while True:
    print(f"--- {time.strftime('%H:%M:%S')} ---")
    try:
        response = requests.get('https://www.deribit.com/api/v2/public/get_book_summary_by_currency?currency=BTC&kind=option', timeout = 2)
        data = response.json()

    except requests.exceptions.RequestException as e:

        print(f"{type(e).__name__}: {e}")

        time.sleep(5)
        continue

    if 'result' not in data:
        print(f"Unexpected response format: {data}")
        time.sleep(5)
        continue
    options = data['result']

    quoted = []

    for option in options:
        if option['bid_price'] is not None and option['ask_price'] is not None:
            quoted.append(option)

    ts = time.strftime('%Y-%m-%d %H:%M:%S')
    if ts == last_ts:
        raise SystemExit(f"Clock frozen at {ts}. Run wsl --shutdown and restart.")
    last_ts = ts

    try:

        for option in quoted:
            conn.execute('INSERT INTO quotes (ts, instrument, bid, ask, underlying_price, mark_price, mark_iv) VALUES (?, ?, ?, ?, ?, ?, ?)',
                         (ts, option['instrument_name'], option['bid_price'], option['ask_price'], option['underlying_price'], option['mark_price'], option['mark_iv']))

        conn.commit()
   
    except sqlite3.OperationalError as e:

        print(f"Database error: {e}")
        conn.rollback()
        time.sleep(5)
        continue

    print(f"Number of options in total: {len(options)}")
    print(f"Number of quoted options: {len(quoted)}")
    print(f"Number of unquoted options: {len(options) - len(quoted)}")
    print(f"Saved {len(quoted)} rows to the database.")

    time.sleep(5)