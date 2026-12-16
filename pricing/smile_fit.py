import math
import sqlite3
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import least_squares
from instruments import parse_instrument, time_to_expiry
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from implied_vol import implied_volatility_newton
from black76 import black76, vega

EXPIRY = "25JUN27"
conn = sqlite3.connect('../quotes.db', timeout=30)
cursor = conn.execute('SELECT ts FROM quotes ORDER BY rowid DESC LIMIT 1')
latest_ts = cursor.fetchone()[0]
now_utc = datetime.strptime(latest_ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZoneInfo("Europe/Madrid")).astimezone(timezone.utc)
rows = conn.execute('SELECT instrument, bid, ask, underlying_price FROM quotes WHERE ts = ? AND instrument LIKE ?', (latest_ts, f"%{EXPIRY}%")).fetchall()
print(len(rows))

ks = []
mids = []
spreads = []

for name, bid, ask, F in rows:
    if F is None:
        continue
    expiry, K, option_type = parse_instrument(name)
    # keep OTM only
    if option_type == "P" and K >= F:
        continue
    if option_type == "C" and K <= F:
        continue
    T = time_to_expiry(expiry, now_utc)

    x = math.log(K / F)

    if (bid is not None and bid >= 0.0005) and (ask is not None and ask >= 0.0005):
        try:
            iv_bid = implied_volatility_newton(bid * F, F, K, T, option_type)
            iv_ask = implied_volatility_newton(ask * F, F, K, T, option_type)
            mid = (iv_bid + iv_ask) / 2
            spread = iv_ask - iv_bid
            ks.append(x)
            mids.append(mid * 100)
            spreads.append(spread * 100)

        except ValueError:
            pass

if not ks:
    raise SystemExit("No strikes with both bid and ask IV, nothing to fit.")

ks = np.array(ks)
mids = np.array(mids)
spreads = np.array(spreads)
weights = 1 / np.maximum(spreads, 0.1)
market_vol = mids / 100

# --- Model 1: cubic ---
coeffs = np.polyfit(ks, mids, 3, w=weights)
cubic = np.poly1d(coeffs)

# --- Model 2: SVI ---
def svi_w(k, a, b, rho, m, s):

    return a + b * (rho * (k - m) + np.sqrt((k - m) ** 2 + s ** 2))

def svi_vol(k, params, T):

    a, b, rho, m, s = params
    w = svi_w(k, a, b, rho, m, s)
    return np.sqrt(w / T) * 100

def residuals(params):

    model = svi_vol(ks, params, T)
    return weights * (model - mids)

a0 = 0.5 * (market_vol.min() ** 2) * T
b = 0.1
rho = -0.3
m = ks[np.argmin(mids)]
s = 0.1

x0 = [a0, b, rho, m, s]
lower = [-1, 0, -0.999, -2, 1e-4]
upper = [1, 5, 0.999, 2, 5]

res = least_squares(residuals, x0, bounds=(lower, upper))

a_fit, b_fit, rho_fit, m_fit, s_fit = res.x
print(f"Convergence: {res.success}")
print(f"a = {a_fit:.4f}, b = {b_fit:.4f}, rho = {rho_fit:.4f}, m = {m_fit:.4f}, s = {s_fit:.4f}")

cubic_fit = cubic(ks)
svi_fit = svi_vol(ks, res.x, T)

# Score both models: A model is right at a strike if it lands inside the bid-ask band
cubic_miss = np.abs(cubic_fit - mids)
cubic_inside = np.sum(cubic_miss <= spreads / 2)
print(f"Cubic: {cubic_inside}/{len(ks)} inside, avg miss {cubic_miss.mean():.2f}")

svi_miss = np.abs(svi_fit - mids)
svi_inside = np.sum(svi_miss <= spreads / 2)
print(f"SVI: {svi_inside}/{len(ks)} inside, avg miss {svi_miss.mean():.2f}")

grid = np.linspace(ks.min() - 0.5, ks.max() + 0.5, 300)

plt.figure(figsize=(10, 6))
plt.errorbar(ks, mids, yerr=spreads / 2, fmt="o", markersize=3, capsize=2, label="market (bid-ask band)")
plt.plot(grid, cubic(grid), label="cubic")
plt.plot(grid, svi_vol(grid, res.x, T), label="SVI")

plt.xlabel("k = ln(K/F)")
plt.ylabel("IV (%)")
plt.title(f"BTC {EXPIRY} smile fit: cubic vs SVI")
plt.legend()
plt.grid(alpha=0.3)
plt.savefig(f"smile_fit_{EXPIRY}.png", dpi=150)
plt.close()
print(f"Saved smile_fit_{EXPIRY}.png")

# Butterfly Arbitrage Check: g(k) must be >= 0
def butterfly_g(w, k):

    w1 = np.gradient(w, k)
    w2 = np.gradient(w1, k)
    return (1 - k * w1 / (2 *w )) ** 2 - (w1 ** 2 / 4) * (1 / w + 0.25) + w2 / 2

w_svi = svi_w(grid, *res.x)
w_cubic = (cubic(grid) / 100) ** 2 * T

g_svi = butterfly_g(w_svi, grid)
g_cubic = butterfly_g(w_cubic, grid)

print(f"SVI   min g = {g_svi.min():.4f}")
print(f"Cubic min g = {g_cubic.min():.4f}")

# Price 1 option using both models: Model Risk
K_test = 40000
k_test = math.log(K_test / F)

vol_cubic = cubic(k_test) / 100
vol_svi = svi_vol(k_test, res.x, T) / 100

price_cubic = black76(F, K_test, T, vol_cubic, "P")
price_svi = black76(F, K_test, T, vol_svi, "P")
v = vega(F, K_test, T, vol_svi) / 100

print(f"K={K_test} put | F={F:.0f}, k={k_test:.3f}")
print(f"Cubic: vol {vol_cubic*100:.2f}% -> ${price_cubic:.2f}")
print(f"SVI:   vol {vol_svi*100:.2f}% -> ${price_svi:.2f}")
print(f"Gap: ${abs(price_cubic - price_svi):.2f}  (vega ${v:.2f} per vol pt)")

# Compare with real market
target = f"BTC-{EXPIRY}-{K_test}-P"
market = None
for name, bid, ask, F_row in rows:
    if name == target:
        market = (bid, ask, F_row)
        break

if market is None or market[0] is None or market[1] is None:
    print(f"No two-sided market for {target}")
else:
    bid, ask, F_row = market
    bid_usd = bid * F_row
    ask_usd = ask * F_row
    print(f"Market: bid ${bid_usd:.2f} / ask ${ask_usd:.2f}")
    for label, price in [("Cubic", price_cubic), ("SVI", price_svi)]:
        inside = bid_usd <= price <= ask_usd
        print(f"{label} inside the market? {inside}")

conn.close()