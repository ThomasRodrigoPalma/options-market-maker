import sys # access to what we typed in terminal. why: so script works for any day, without writing folder inside the code
from collections import Counter, defaultdict, deque # deque is a queue: taking the first item out is fast, while a normal list has to shift all the others. defaultdict is a dictionary that creates a missing entry by itself instead of crashing. Why: the first time an option trades, it has no queue yet, so a normal dictionary would crash with a KeyError. Counter is a dictionary made for counting: missing entries start at 0.
from pathlib import Path # it lets us join folders and files with /, which is easy to read
import duckdb # runs SQL directly on our Parquet files. why: filtering and sorting take a few lines of SQL, and there is no database to set up
from book import Book # we use the function from book.py: judge needs the best bid and ask ç, and our class already works them out
from itertools import groupby # puts neighbouring rows that share something into one group. why: one message can take several rows, and we want whole messages.
from check_book import read_rows # we reuse the function from check_book

# Starts a text that can take several lines (used for SQL)
TRADES_QUERY = """ 
SELECT ts_ms, instrument, direction, price
FROM read_parquet(?)
WHERE block_trade_id IS NULL AND combo_id IS NULL
ORDER BY ts_ms, line_no
"""

def load_trades(path, waiting): # a function that receives a file and the dictionary of queues

    rows = duckdb.execute(TRADES_QUERY, [str(path)]).fetchall() # duckdb.execute(query, values) runs the query and puts the values into the ? gaps. [str(path)] is a list cause a query can have many ? (we have just one, so the list has only one item). str() turns the path into plain text. fetchall brings all the results as a list
    for ts_ms, name, direction, price in rows: # takes one row at a time and splits it into 4 names
        waiting[name].append((ts_ms, direction, price)) # finds the option's queue and adds the trade at the back
    return len(rows) # how many trades we loaded so that we can check that none got lost

def judge(direction, price, book): # receives the trade's direction, price and that option's book

    best = book.best_ask() if direction == "buy" else book.best_bid() # picks the price to compare with. why: direction is what the person in a hurry did
    if best is None: 
        return "no book" # we give the label and leave the function
    if price == best: # did it trade exactky at best price?
        return "at best" # the results we hope tro see most often 
    if direction == "buy": # price is different from best, so we need to know on which side
        went_through = price > best # Saves True or False. A buyer went through if they paid more than the best ask
    else: # covers the sells
        went_through = price < best # the mirror image
    return "through" if went_through else "inside" # we choose the last label. inside means a better price than our book showed, like buying at 0.0145 when the ask was 0.0150. Often, someone posted a better offer and it was taken before our next update, about 200ms later

def replay_hour(path, books, waiting): # receives one hour's file, all the books and all the queues

    counts = Counter() # starts this hour's score at 0
    for line_no, group in groupby(read_rows(path), key=lambda row: row[0]): # gives one message at a time. How: column 0 is line_no, and all the rows of a message share it
        rows = list(group) # saves the group as a list. why: a group can only be read once, and we need it twice
        _, ts_ms, name, kind, *_ = rows[0] # takes the time, option and type from the first row. only first row as they are the same in every row of the message
        book = books[name] # we get the option's book or a new empty one
        queue = waiting[name] # gets this option's waiting trades
        while queue and queue[0][0] <= ts_ms: #while trades are left and the front trade happened at or before this message ( first 0 is the front trade and the second 0 is its time)
            _, direction, price = queue.popleft() # we take the front trade out and unpack it so that each trade is judged only once
            counts[judge(direction, price, book)] += 1 # asks the function for a label and adds 1 to it (at best, inside or through)
        if kind == "snapshot": 
            book.clear() #we wipe the board when a full photo arrives
        for row in rows:
            book.apply(*row[4:]) # writes the edits. row[4:] is side, action, price and size, and * hands them over as 4 separate values. why at the end: the trades must be judged against the book before this message
    return counts # gives back the hour's score

if __name__ == "__main__":
    folder = Path(sys.argv[1]) # the folder we typed in terminal
    books = defaultdict(Book) # we create an empty book for each new option. outside loop as only hours 00 and 12 have snapshots. If we reset the books every hour, hour 1 would have edits but not starting photo
    waiting = defaultdict(deque) #holds the queues. outside loop as a trade at 01:59:59 may only be judged by a message at 02:00:01
    # start the overall score and the number of loaded trades
    total = Counter() 
    loaded = 0
    for path in sorted(folder.glob("book_*.parquet")): # we go through the hours in order. sorted:glob doesnt promise any order
        hour = path.stem[-2:] # we take the hour from the file name (stem. removes the ending after .: book_13.parquet)
        loaded += load_trades(folder / f"trades_{hour}.parquet", waiting) # loads the trades of the same hour and adds how many there were
        counts = replay_hour(path, books, waiting) # replays that hour
        total += counts # adds 2 Counters label by label. Example: {"at best": 10} + {"at best": 5, "inside": 1} = {"at best": 15, "inside": 1}
        print(hour, dict(counts)) # we show the hour's score (dict( just makes it look cleaner))
    judged = sum(total.values()) # adds up all the labels
    print("loaded:", loaded, "judged:", judged, "never judged:", loaded - judged) # compares loaded with judged. why: a trade is never judged if no later book message arrives for its option. If many are missing we have a problem
    for label, n in total.most_common(): # goes through the labels, biggest first
        print(f"{label}: {n} ({n / judged:.1%})") # shows the count and the percentage. :.1% turns 0.8734 into 87.3%

