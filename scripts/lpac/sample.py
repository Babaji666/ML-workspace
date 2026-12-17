"""Synthetic isolated CPython worker."""

import os
import sys
import time

with open("input", "rb") as source:
    data = source.read(34)
if len(data) != 33 or data[:1] != b"X":
    raise ValueError("input")
if sys.argv[1] == "math":
    import math
    import threading
    import zlib

    results = []
    t = threading.Thread(target=lambda: results.append(math.fsum(range(10001))))
    t.start()
    t.join(2)
    if results != [50005000] or zlib.decompress(zlib.compress(data)) != data:
        raise ValueError("numeric check")
    try:
        with open("private", "rb"):
            private = 0
    except PermissionError:
        private = 5
    with open("scratch", "r+b") as target:
        target.write(data[1:])
    print(f"private={private} numeric=50005000", end=" ")
print(f"pid={os.getpid()} input=0 ready", flush=True)
time.sleep(15)
