import sqlite3
from datetime import datetime # Turn text timestamps into real times we can substract

EXPIRY = "25JUN27"
MAX_GAP = 30 # Normal spacing is 5 seconds, so anything over 30s means the collector missed rounds
FMT = "%Y-%m-%d %H:%M:%S" # The format of my ts column. It is one constant used by both strptime and strftime, so they can never didagree

conn = sqlite3.connect("quotes.db", timeout=30)

# All timestamps
print("Scanning timestamps...")
rows = conn.execute("SELECT DISTINCT ts FROM quotes WHERE underlying_price IS NOT NULL ORDER BY ts").fetchall() # fetchall() gives a list of 1-item tuples: [('2026-12-14 11:00:03',), ...]. row[0] pulls the string out of each
ts_strings = [row[0] for row in rows]

# To datetime: Text cannot be substracted, but datetimes can
times = [datetime.strptime(t, FMT) for t in ts_strings]

# Summary
print(f"Snapshots: {len(times)}, from {times[0]} to {times[-1]}")

# Trackers
run_start = times[0]
best_start = times[0]
best_end = times[0]

# Loop to find the best run
for prev, cur in zip(times, times[1:]):

    gap = (cur - prev).total_seconds()
    if gap > MAX_GAP:
        print(f"GAP {prev} -> {cur} ({gap:.0f} s)")
        if (prev - run_start) > (best_end - best_start):
            best_start = run_start
            best_end = prev
        run_start = cur

# The last run: The final run never meets a gap, so the loop never checks it
if (times[-1] - run_start) > (best_end - best_start):
    best_start = run_start
    best_end = times[-1]

# The winner
hours = (best_end - best_start).total_seconds() / 3600
print(f"Best window: {best_start} -> {best_end} ({hours:.1f} h, ~{hours * 690:.0f} snapshots expected)")

# Copy the window
# First, back to text: ts is TEXT in SQLite, we need to compare text with text
start_str = best_start.strftime(FMT)
end_str = best_end.strftime(FMT)

# Attach
conn.execute("ATTACH DATABASE 'sim/sim.db' AS sim")
conn.execute("DROP TABLE IF EXISTS sim.quotes") # If run the script twice, old copy is deleted first, rather than crashing with "table already exists"

# Copy
print("Copying window...")
conn.execute("CREATE TABLE sim.quotes AS SELECT * FROM quotes WHERE ts >= ? AND ts <= ? AND instrument LIKE ?", (start_str, end_str, f"%{EXPIRY}%"))
conn.execute("CREATE INDEX sim.idx_ts ON quotes(ts)") # Creat index so that query does not scan all rows of sim.db

# Save: Without this, the copy can vanish when the script ends
conn.commit()

# Verify
n_rows, n_snaps = conn.execute("SELECT COUNT(*), COUNT(DISTINCT ts) FROM sim.quotes").fetchone()
print(f"sim.db: {n_rows} rows, {n_snaps} snapshots, {n_rows / n_snaps:.1f} rows per snapshot")

# Close
conn.close()