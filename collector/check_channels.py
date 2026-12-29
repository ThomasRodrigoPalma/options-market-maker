import sys # reads what we write in terminal
from collections import Counter # dict made for counting
from normalize import read_messages # our own function that opens a .zst file and gives its messages

counts = Counter() # starts empty, and every new name starts at 0

for line_no, recv_ns, msg in read_messages(sys.argv[1]): # goes through every message of the file we typed
    if msg.get("method") != "subscription": # not market data (a heartbeat or a reply)?
        continue # skip it
    channel = msg["params"]["channel"] # the channel it came from
    if channel.startswith("book."): # is it an order book?
        is_option = channel.split(".")[1].endswith(("-C", "-P")) # we take the product's name, and we check if it ends in C or -P
        name = "book (options)" if is_option else "book (futures)" # groups 861 books into 2 names
    else: # any other channel
        name = channel # keep its own name
    counts[name] += 1 # count one more

for name, n in counts.most_common(): # from the most messages to the fewest
    print(f"{n:>8}  {name}") # the number, aligned to the right, and the name