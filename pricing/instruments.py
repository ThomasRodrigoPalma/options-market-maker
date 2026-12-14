from datetime import datetime, timezone

def parse_instrument(name):

    parts = name.split('-')
    if len(parts) != 4:
        raise ValueError(f"Invalid instrument name format: {name}")

    date_text = parts[1]
    strike = float(parts[2])
    option_type = parts[3]
    expiry = datetime.strptime(date_text, "%d%b%y")
    expiry = expiry.replace(hour=8, tzinfo=timezone.utc)

    return expiry, strike, option_type

if __name__ == "__main__":
    for name in ["BTC-27DEC26-100000-C", "BTC-5JAN27-90000-P"]:
        expiry, strike, option_type = parse_instrument(name)
        print(name, ":", expiry, strike, option_type)