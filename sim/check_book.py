import sys # reads what we typed in the terminal
from itertools import groupby # puts neighbouring rows that share something into one group
from pathlib import Path # handles path files
import duckdb # runs SQL on the files
from book import Book # our class

# We chose 8 columns, (?) is a gap we will fill with the file name, keeps the order in which messages arrived
QUERY = """
SELECT line_no, ts_ms, instrument, type, side, action, price, size
FROM read_parquet(?) ORDER BY line_no
"""

def read_rows(path): # hands over the rows of one file, one by one

    cur = duckdb.execute(QUERY, [str(path)]) # runs the query and puts the file name in the ?. cur (cursor) is like a bookmark in the results
    while True: 
        batch = cur.fetchmany(100_000) # takes the next 100,000 rows, to save memory
        if not batch: # is it empty?
            break  # we are done, so we leave the loop
        yield from batch # hands over each row of the batch

def check_file(path, books, examples): # replays one hour and counts the problems. receives the file, all the books so far and the list of examples

    checked = 0 # counts books with both sides
    one_sided = 0 # counts books missing a bid or an ask
    crossed = 0 # counts crossed books
    for line_no, group in groupby(read_rows(path), key=lambda row: row[0]): # gives us one message at a time. the lambda part is a mini function meaning "group by column 0", the line_no
        rows = list(group) # turns the group into a list
        _, ts_ms, name, kind, *_ = rows[0] # unpack the first row. _ means "I dont need this one" and *_ means "nor the rest"
        if name not in books: # is it the first time we see this option?
            books[name] = Book() # then give it a empty book
        book = books[name] # is a short name for this option's book
        if kind == "snapshot": # is it a full photo
            book.clear() # then wipe the board first
        for row in rows: # goes through every edit in the message
            book.apply(*row[4:]) # row[4:] is side, action, price, size, and the * passes them as 4 separate values
        bid = book.best_bid() # we only look now, after the last edit. That avoids the trap
        ask = book.best_ask() # is the same for the ask
        if bid is None or ask is None: # is one side empty?
            one_sided += 1 # counts it
            continue
        checked += 1
        if bid >= ask: # is it crossed or both prices equal?
            crossed += 1
            if len(examples) < 5: # do we have fewer then 5 examples
                examples.append((path.name, line_no, ts_ms, name, bid, ask)) # saves the details so that we can investigate
    return checked, one_sided, crossed # gives back the 3 counts

if __name__ == "__main__":
    folder = Path(sys.argv[1]) # is the folder we typed
    books = {} # holds all the books. Its outside the loop because a book must survive from one hour to the next
    examples = [] # is the list of examples
    for path in sorted(folder.glob("book_*.parquet")): # goes through the hours in order
        checked, one_sided, crossed = check_file(path, books, examples) # checks that hour
        print(path.name, "checked:", checked, "one-sided:", one_sided, "crossed:", crossed) # prints one line per hour
    print("books:", len(books)) # shows how many instruments we saw
    for example in examples: # goes through the examples
        print(example) # shows each one

        




