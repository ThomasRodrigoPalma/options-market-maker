import sys # access to what we typed in terminal. why: so script works for any day, without writing folder inside the code
from collections import defaultdict, deque # deque is a queue: taking the first item out is fast, while a normal list has to shift all the others. defaultdict is a dictionary that creates a missing entry by itself instead of crashing. Why: the first time an option trades, it has no queue yet, so a normal dictionary would crash with a KeyError
from pathlib import Path # it lets us join folders and files with /, which is easy to read
import duckdb # runs SQL directly on our Parquet files. why: filtering and sorting take a few lines of SQL, and there is no database to set up
from book import Book # we use the function from book.py: judge needs the best bid and ask ç, and our class already works them out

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
        return "no book" # we give the label and leave the function´
    if price == best: # did it trade exactky at best price?
        return "at best" # the results we hope tro see most often 
    if direction == "buy": # price is different from best, so we need to know on which side
        went_through = price > best # Saves True or False. A buyer went through if they paid more than the best ask
    else: # covers the sells
        went_through = price < best # the mirror image
    return "through" if went_through else "inside" # we choose the last label. inside means a better price than our book showed, like buying at 0.0145 when the ask was 0.0150. Often, someone posted a better offer and it was taken before our next update, about 200ms later

if __name__ == "__main__":

    b = Book() # we make one empty book
    print("empty:", judge("buy", 0.0150, b)) # asks before adding any prices (to prove we are protected from crashes)
    # we add one buyer at 0.0140 and one seller at 0.0150
    b.apply("bid", "new", 0.0140, 5.0)
    b.apply("ask", "new", 0.0150, 5.0)
    # we test every laber for buys and for sells
    print("buy 0.0150:", judge("buy", 0.0150, b))
    print("buy 0.0155:", judge("buy", 0.0155, b))
    print("buy 0.0145:", judge("buy", 0.0145, b))
    print("sell 0.0140:", judge("sell", 0.0140, b))
    print("sell 0.0135:", judge("sell", 0.0135, b))
    print("sell 0.0145:", judge("sell", 0.0145, b))

