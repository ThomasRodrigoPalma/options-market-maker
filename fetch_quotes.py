import requests
import time

while True:
    print(f"--- {time.strftime('%H:%M:%S')} ---")
    try:
        response = requests.get('https://www.deribit.com/api/v2/public/get_book_summary_by_currency?currency=BTC&kind=option', timeout = 2)
    except requests.exceptions.RequestException as e:

        print(f"An error occurred: {e}")

        time.sleep(5)
        continue

    data = response.json()
    if 'result' not in data:
        print(f"Unexpected response format: {data}")
        time.sleep(5)
        continue
    options = data['result']

    quoted = []

    for option in options:
        if option['bid_price'] is not None and option['ask_price'] is not None:
            quoted.append(option)

    print(f"Number of options in total: {len(options)}")
    print(f"Number of quoted options: {len(quoted)}")
    print(f"Number of unquoted options: {len(options) - len(quoted)}")

    time.sleep(5)