#!/usr/bin/env python3
"""
Simple test script to demonstrate the corrected py-libp2p ↔ nim-libp2p interop.

This shows the key fix: using length-prefixed messages (LEB128 encoding).
"""

import asyncio
import multiaddr
import trio

from libp2p import new_host
from libp2p.crypto.secp256k1 import create_new_key_pair
from libp2p.custom_types import TProtocol
from libp2p.network.stream.net_stream import INetStream
from libp2p.peer.peerinfo import info_from_p2p_addr

PROTOCOL_ID = TProtocol("/echo/1.0.0")


def encode_leb128(value: int) -> bytes:
    """Encode a value using LEB128 (Little Endian Base 128) encoding."""
    result = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value == 0:
            result.append(byte)
            break
        else:
            result.append(byte | 0x80)
    return bytes(result)


async def echo_client(host, destination: str) -> None:
    """Simple echo client that demonstrates the correct approach."""
    try:
        # Parse destination address
        maddr = multiaddr.Multiaddr(destination)
        info = info_from_p2p_addr(maddr)
        
        print(f"Connecting to {info.peer_id.to_string()}")
        
        # Connect to the peer
        await host.connect(info)
        print("Connected successfully!")
        
        # Test message
        test_message = "Hello from Python!"
        print(f"Sending: {test_message}")
        
        # Create a stream
        stream = await host.new_stream(info.peer_id, [PROTOCOL_ID])
        
        # Send length-prefixed message
        data = test_message.encode('utf-8')
        length_bytes = encode_leb128(len(data))
        await stream.write(length_bytes + data)
        
        # Read length-prefixed response
        length = 0
        shift = 0
        while True:
            byte_data = await stream.read(1)
            if not byte_data:
                raise EOFError("Connection closed")
            
            byte = byte_data[0]
            length |= (byte & 0x7F) << shift
            if (byte & 0x80) == 0:
                break
            shift += 7
        
        response_data = await stream.read(length)
        response = response_data.decode('utf-8')
        
        print(f"Received: {response}")
        
        if test_message == response:
            print("✓ SUCCESS: Echo verified!")
        else:
            print("✗ FAILED: Echo mismatch!")
            
    except Exception as e:
        print(f"Error: {e}")


async def run(port: int, destination: str) -> None:
    """Main run function."""
    listen_addr = multiaddr.Multiaddr(f"/ip4/0.0.0.0/tcp/{port}")
    import secrets
    secret = secrets.token_bytes(32)
    host = new_host(key_pair=create_new_key_pair(secret))
    
    async with host.run(listen_addrs=[listen_addr]), trio.open_nursery() as nursery:
        nursery.start_soon(host.get_peerstore().start_cleanup_task, 60)
        
        print(f"Python client started (Peer ID: {host.get_id().to_string()})")
        
        if destination:
            await echo_client(host, destination)
        else:
            print("No destination specified. Use -d to specify a destination address.")


def main() -> None:
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Simple echo client test")
    parser.add_argument("-p", "--port", default=0, type=int, help="source port number")
    parser.add_argument("-d", "--destination", type=str, help="destination multiaddr string")
    
    args = parser.parse_args()
    
    try:
        trio.run(run, args.port, args.destination)
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    main()
