import math
import sqlite3
import matplotlib.pyplot as plt
from instruments import parse_instrument, time_to_expiry
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from implied_vol import implied_volatility_newton

EXPIRY = "25JUN27"
conn = sqlite3.connect('../quotes.db', timeout=30)
cursor = conn.execute('SELECT ts FROM quotes ORDER BY rowid DESC LIMIT 1')
latest_ts = cursor.fetchone()[0]
now_utc = datetime.strptime(latest_ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZoneInfo("Europe/Madrid")).astimezone(timezone.utc)
rows = conn.execute('SELECT instrument, bid, ask, mark_iv, underlying_price FROM quotes WHERE ts = ? AND instrument LIKE ?', (latest_ts, f"%{EXPIRY}%")).fetchall()
print(len(rows))

x_bid = []
x_ask = []
x_mark = []
ivs_bid = []
ivs_ask = []
ivs_mark = []

for name, bid, ask, mark_iv, F in rows:
    if mark_iv is None or F is None:
        continue
    expiry, K, option_type = parse_instrument(name)
    # keep OTM only
    if option_type == "P" and K >= F:
        continue
    if option_type == "C" and K <= F:
        continue
    T = time_to_expiry(expiry, now_utc)

    x = math.log(K / F)
    x_mark.append(x)
    ivs_mark.append(mark_iv)

    if bid is not None and bid >= 0.0005:
        try:
            iv_bid = implied_volatility_newton(bid * F, F, K, T, option_type)
            x_bid.append(x)
            ivs_bid.append(iv_bid * 100)
        except ValueError:
            pass

    if ask is not None and ask >= 0.0005:
        try:
            iv_ask = implied_volatility_newton(ask * F, F, K, T, option_type)
            x_ask.append(x)
            ivs_ask.append(iv_ask * 100)
        except ValueError:
            pass

print(f"Points: bid={len(x_bid)}  mark={len(x_mark)}  ask={len(x_ask)}")

# spread in vol points, strike by strike
spread = [a - b for a, b in zip(ivs_ask, ivs_bid)]

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8), sharex=True)

# --- top panel: the smile with bid-ask bars ---
ax1.vlines(x_bid, ivs_bid, ivs_ask, color="gray", linewidth=1, label="Bid–ask IV range (my solver)")
ax1.scatter(x_mark, ivs_mark, s=8, label="Mark IV (Deribit)")
ax1.axvline(0, color="gray", linestyle="--", label="At the money (K = F)")
ax1.set_ylabel("Implied volatility (%)")
ax1.set_title(f"BTC smile and bid–ask spread, expiry {EXPIRY}, snapshot {latest_ts} (Madrid)")
ax1.legend()
ax1.grid(alpha=0.3)

# --- bottom panel: how wide the market is ---
ax2.scatter(x_bid, spread, s=12)
ax2.axvline(0, color="gray", linestyle="--")
ax2.set_ylabel("Bid–ask spread (vol pts)")
ax2.set_xlabel("Log-moneyness  ln(K/F)")
ax2.grid(alpha=0.3)

plt.savefig(f"smile_spread_{EXPIRY}.png", dpi=150, bbox_inches="tight")
print(f"Saved smile_spread_{EXPIRY}.png")

conn.close()