#!/usr/bin/env python3
import trio
import multiaddr
from libp2p import new_host
from libp2p.crypto.secp256k1 import create_new_key_pair
import secrets

async def get_server_info():
    secret = secrets.token_bytes(32)
    host = new_host(key_pair=create_new_key_pair(secret))
    print(f"Peer ID: {host.get_id()}")
    addrs = host.get_addrs()
    if addrs:
        print(f"Address: {addrs[0]}")
    else:
        print("No addresses available")

if __name__ == "__main__":
    trio.run(get_server_info)
