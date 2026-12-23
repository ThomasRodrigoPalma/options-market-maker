class Book:
    def __init__(self): # runs automatically when we write Book()
        self.bids = {}
        self.asks = {}

    def clear(self): # wipes the board when a snapshot arrives
        self.bids.clear() # empty dict for buyers
        self.asks.clear() # empty dict for sellers
    
    def apply(self, side, action, price, size): # makes one edit
        if action is None: # is this a market row from an empty message?
            return # we leave, there is nothing to change
        levels = self.bids if side == "bid" else self.asks # we pick which side to edit. levels isnt a copy: its another name for the same dict, so changing it changes the book
        if action == "delete": # we ask if the price disappeared
            levels.pop(price, None) # we remove it. we add None so that the program doesnt crash if the price is not there
        else: # for "new" and "change"
            levels[price] = size # we write the size at that price. If there was one alredy, we replace it, because Deribit sends the new total

    def best_bid(self): # the highest price someone will pay
        return max(self.bids) if self.bids else None # max of a dict looks at its keys (here there are our prices). If there are no bids, we return None, because the max of something empty crashes

    def best_ask(self): # the lowest price someone will sell at
        return min(self.asks) if self.asks else None # we do the same as the previous method, but with the lowest price

if __name__ == "__main__": 
    b = Book() # we create one empty book
    for price, size in [(46936.5, 22170.0), (46935.5, 12750.0), (46935.0, 1000.0), (46934.5, 8350.0)]: # goes through the 4 bids of our example, splitting each pair in two
        b.apply("bid", "new", price, size) # we write each one down
    b.apply("ask", "new", 46937.0, 500.0) # adds one seller
    print("before:", b.best_bid(), b.best_ask()) # show the best prices

    for price in [46936.5, 46935.5, 46935.0]: # goes through the three prices that disappeared
        b.apply("bid", "delete", price, 0.0) # deletes each one
    b.apply("bid", "change", 46934.5, 6950.0) # updates the size of the one thats left
    b.apply("ask", "new", 46935.0, 100.0) # adds the new, cheaper seller
    print("after:", b.best_bid(), b.best_ask()) # shows the new best prices
    print("bids:", b.bids) # shows all the bids left
        