"""One-byte change to the standalone Canon manual settings receiver."""
from hashlib import sha256
from pathlib import Path
from inspect_bin import CURRENT, STOCK

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / CURRENT.name
HASH = 'af5ab67130d8d7362c0798ed673647faf7a15f3a031e2bfaa26926b52f460046'
STOCK_HASH = 'a3a3107a7198eca7a5b642b299f27e99ccb7f002c29e19f21b48f1b22def75cd'
SITE = 0x7c7a

def images():
    current, stock = CURRENT.read_bytes(), STOCK.read_bytes()
    assert sha256(current).hexdigest() == HASH and sha256(stock).hexdigest() == STOCK_HASH
    assert current[SITE-2:SITE+10] == stock[SITE-2:SITE+10] == bytes.fromhex('b07b 5a28 88bf 5a20 0c49 f3e7')
    return stock, current

def candidate(current):
    return current[:SITE] + bytes([100]) + current[SITE+1:]

if __name__ == '__main__':
    _, current = images()
    OUTPUT.write_bytes(candidate(current))
    print(sha256(OUTPUT.read_bytes()).hexdigest(), OUTPUT)
