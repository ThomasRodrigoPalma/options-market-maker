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

def time_to_expiry(expiry, now):

    remaining = expiry - now
    seconds = remaining.total_seconds()

    if seconds <= 0:
        raise ValueError(f"Option has already expired: expiry={expiry}, now={now}")

    return seconds / (365 * 24 * 60 * 60)

if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    print("Now (UTC):", now)

    for name in ["BTC-27DEC26-100000-C", "BTC-5JAN27-90000-P"]:
        expiry, strike, option_type = parse_instrument(name)
        T = time_to_expiry(expiry, now)
        print(f"{name}: expiry={expiry} K={strike} type={option_type} T={T:.6f} years ({T*365:.2f} days)")

    try:
        expiry, strike, option_type = parse_instrument("BTC-1DEC26-100000-C")
        time_to_expiry(expiry, now)
    except ValueError as e:
        print("Expired test OK:", e)