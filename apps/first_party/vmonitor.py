import os

def snapshot():
    load = os.getloadavg() if hasattr(os, 'getloadavg') else (0.0,0.0,0.0)
    return {"load": load[0], "pid": os.getpid()}
