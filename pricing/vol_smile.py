import math
import sqlite3
import matplotlib.pyplot as plt
from instruments import parse_instrument

EXPIRY = "25JUN27"
conn = sqlite3.connect('../quotes.db', timeout=30)
cursor = conn.execute('SELECT ts FROM quotes ORDER BY rowid DESC LIMIT 1')
latest_ts = cursor.fetchone()[0]
rows = conn.execute('SELECT instrument, mark_iv, underlying_price FROM quotes WHERE ts = ? AND instrument LIKE ?', (latest_ts, f"%{EXPIRY}%")).fetchall()
print(len(rows))

xs = []
ivs = []
for name, mark_iv, F in rows:
    if mark_iv is None or F is None:
        continue
    expiry, K, option_type = parse_instrument(name)
    # keep OTM only
    if option_type == "P" and K >= F:
        continue
    if option_type == "C" and K <= F:
        continue

    x = math.log(K / F)
    xs.append(x)
    ivs.append(mark_iv)

print(f"Points kept: {len(xs)} of {len(rows)}")

plt.figure(figsize=(10, 6))
plt.scatter(xs, ivs, s=20)
plt.axvline(0, color="gray", linestyle="--", label="At the money (K = F)")
plt.xlabel("Log-moneyness  ln(K/F)")
plt.ylabel("Implied volatility (%)")
plt.title(f"BTC vol smile, expiry {EXPIRY}, snapshot {latest_ts} (Madrid)")
plt.legend()
plt.grid(alpha=0.3)
plt.savefig(f"smile_{EXPIRY}.png", dpi=150, bbox_inches="tight")
print(f"Saved smile_{EXPIRY}.png")

conn.close()