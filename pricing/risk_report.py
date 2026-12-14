import sqlite3
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from instruments import parse_instrument, time_to_expiry
from black76 import delta, gamma, vega, theta

position = {"BTC-25JUN27-58000-C": -10.0, "BTC-25JUN27-42000-P": 5.0}
conn = sqlite3.connect('../quotes.db', timeout=30)
cursor = conn.execute('SELECT ts FROM quotes ORDER BY rowid DESC LIMIT 1')
latest_ts = cursor.fetchone()[0]
now_utc = datetime.strptime(latest_ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZoneInfo("Europe/Madrid")).astimezone(timezone.utc)
print("Report time (UTC):", now_utc)

total_delta = 0.0
total_gamma = 0.0
total_vega = 0.0
total_theta = 0.0

for name, quantity in position.items():

    row = conn.execute('SELECT mark_iv, underlying_price FROM quotes WHERE ts = ? AND instrument = ?', (latest_ts, name)).fetchone()
    if row is None:
        print(f"No quote found for {name} at {latest_ts}")
        continue
    mark_iv, underlying_price = row
    expiry, K, option_type = parse_instrument(name)
    T = time_to_expiry(expiry, now_utc)
    F = underlying_price
    iv = mark_iv / 100
    option_delta = delta(F, K, T, iv, option_type)
    option_gamma = gamma(F, K, T, iv)
    option_vega = vega(F, K, T, iv)
    option_theta = theta(F, K, T, iv)

    total_delta += quantity * option_delta
    total_gamma += quantity * option_gamma
    total_vega += quantity * option_vega
    total_theta += quantity * option_theta

    print(f"{name}: qty={quantity:+.0f}  iv={iv*100:.2f}%  T={T*365:.1f}d  delta={quantity * option_delta:+.4f} BTC")

hedge = -total_delta
action = "BUY" if hedge > 0 else "SELL"

print()
print("=== RISK REPORT ===")
print(f"Delta: {total_delta:+.4f} BTC")
print(f"Hedge: {action} {abs(hedge):.4f} BTC")
print(f"Gamma: {total_gamma * 1000:+.6f} delta change per $1,000 BTC move")
print(f"Vega:  {total_vega / 100:+.2f} $ per 1 vol point")
print(f"Theta: {total_theta:+.2f} $ per day")

conn.close()