import threading # lets python do something in the background. why: sending an alert musnt stop the recording
import time # tools for time. why: we need a 5s pause in the test
from urllib.request import Request, urlopen # 2 tools to talk to websites. Request writes the letter and urlopen posts it
from ws_conn import load_env # our own function that reads

TOPIC = load_env().get("NTFY_TOPIC") # load_env() gives a dict and get takes out our topic name. If it isnt there it gives None instead of error. why from .env: this goes to GitHub, so the secret name cant be written in it
HEALTHCHECK_URL = load_env().get("HEALTHCHECK_URL") # we get the secret address of our check, or None if its not in .env

# post is going to send the mesage
def post(text, urgent): # It receives the message and whether its urgent (True or False)

    request = Request( # Starts preparing the letter. Nothing is sent yet
        f"https://ntfy.sh/{TOPIC}", # the address
        data=text.encode("utf-8"), # the message itself. encode turns text into bytes. why: internet sends bytes, not text. "utf-8" is the standard way to do it, and it also works with letter like ñ
        headers={"Title": "Collector", "Priority": "urgent" if urgent else "default"}, # Title is the title of the notification. Priority is how loud it is
    )

    try:
        with urlopen(request, timeout=10): # sends it. it gives up after 10s without an answer. with closes the connection at the end
            print("alert sent:", text) # we only get here if it worked, so we show it on the screen
    except Exception as e: # a problem with the alert must never stop the recording
        print("alert failed:", type(e).__name__) # shows the kind of error, such as URLError

def send_alert(text, urgent=False): # This is the buttom we will press. The function the rest of the collector will use. urgent=False means its normal unless we say otherwise

    if not TOPIC: # no name in .env
        print("alert not sent: NTFY_TOPIC is missing in .env") # we say what the problem is
        return # we stop here because there is nowhere to send it: we leave the function
    threading.Thread(target=post, args=(text, urgent)).start() # Runs post in the background: target=post is which function to run; args(text, urgent) is what to give; .start() is "go". why: without this, a slow internet connection could freeze for 10s, and it wouldnt read any prices. Its like a waiter who gives the order to the kitchen and keeps serving tables

def ping(): # visits our secret address, so the website knows we're alive

    try: # it may fail, for example without internet
        with urlopen(HEALTHCHECK_URL, timeout=10): # visit it, and give up after 10s
            pass # nothing else to do: the visit is the message
    except Exception as e: # if it fails
        print("ping failed:", type(e).__name__) # we show the error, but we never stop the collector

def send_alive(): # the function health.py will use

    if not HEALTHCHECK_URL: # no address in .env?
        return # then thre's nowhere to go
    threading.Thread(target=ping).start() # do the visit in the background, so the recording doesnt wait


if __name__ == "__main__":

    send_alert("Test 1: normal alert") # we send a normal alert
    time.sleep(10) # we wait 5s, so that we can tell them apart
    send_alert("Test 2: urgent alert", urgent=True) #we send a loud one