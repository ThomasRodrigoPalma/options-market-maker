import sqlite3
import statistics
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from instruments import parse_instrument, time_to_expiry
from implied_vol import implied_volatility_newton

conn = sqlite3.connect('../quotes.db', timeout=30)
cursor = conn.execute('SELECT ts FROM quotes ORDER BY rowid DESC LIMIT 1')
latest_ts = cursor.fetchone()[0]
cursor = conn.execute('SELECT instrument, mark_price, underlying_price, mark_iv FROM quotes WHERE ts = ?', (latest_ts,))
rows = cursor.fetchall()
print(len(rows))
now_utc = datetime.strptime(latest_ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZoneInfo("Europe/Madrid")).astimezone(timezone.utc)
print(now_utc)

diffs = []
skipped_cheap = 0
skipped_error = 0
skipped_short = 0
skipped_itm = 0
worst_diff = 0
worst_name = None

for instrument, mark_price, underlying_price, mark_iv in rows:

    try:

        if mark_price is None or mark_price < 0.0005:

            skipped_cheap += 1
            continue

        expiry, K, option_type = parse_instrument(instrument)
        T = time_to_expiry(expiry, now_utc)
        if T <= (1 / 365):

            skipped_short += 1
            continue 
        F = underlying_price
        if (option_type == 'C' and F > K) or (option_type == 'P' and F < K):

            skipped_itm += 1
            continue
        price_usd = underlying_price * mark_price
        my_iv = implied_volatility_newton(price_usd, F, K, T, option_type)
        diff = my_iv * 100 - mark_iv
        diffs.append(diff)
        if abs(diff) > worst_diff:

            worst_diff = abs(diff)
            worst_name = instrument

        if len(diffs) <= 10:

            print(f"{instrument}: mark_iv={mark_iv:.2f} my_iv={my_iv*100:.2f} diff={diff:.2f}")

    except ValueError as e:

        skipped_error += 1
        continue

print()
print("Compared:", len(diffs))
print("Skipped (cheap):", skipped_cheap)
print("Skipped (error):", skipped_error)
print("Skipped (short):", skipped_short)
print("Skipped (ITM):", skipped_itm)

if len(diffs) > 0:
    avg_abs = sum(abs(d) for d in diffs) / len(diffs)
    median_abs = statistics.median(abs(d) for d in diffs)
    print(f"Average abs diff: {avg_abs:.4f} vol points")
    print(f"Median abs diff: {median_abs:.4f} vol points")
    print(f"Worst abs diff: {worst_diff:.4f} on {worst_name}")
else:
    print("Nothing compared, check the skip conditions")

conn.close()

    
