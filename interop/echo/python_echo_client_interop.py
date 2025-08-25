#!/usr/bin/env python3
"""
Python echo client for interop testing with nim-libp2p echo server.

This client is specifically designed to work with the nim-libp2p echo server
and handles the length-prefixed protocol that nim-libp2p uses.
"""

import argparse
import asyncio
import struct
import sys

import multiaddr
import trio

from libp2p import new_host
from libp2p.crypto.secp256k1 import create_new_key_pair
from libp2p.custom_types import TProtocol
from libp2p.network.stream.net_stream import INetStream
from libp2p.peer.peerinfo import info_from_p2p_addr

PROTOCOL_ID = TProtocol("/echo/1.0.0")
MAX_READ_LEN = 2**32 - 1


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


async def send_length_prefixed_message(stream: INetStream, message: str) -> None:
    """Send a length-prefixed message using LEB128 encoding."""
    data = message.encode('utf-8')
    length_bytes = encode_leb128(len(data))
    await stream.write(length_bytes + data)


async def read_length_prefixed_message(stream: INetStream) -> bytes:
    """Read a length-prefixed message using LEB128 encoding."""
    # Read LEB128 length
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
        if shift >= 64:
            raise ValueError("LEB128 value too large")
    
    # Read the message data
    if length > 0:
        return await stream.read(length)
    else:
        return b""


async def echo_client(host, destination: str, messages: list[str]) -> None:
    """Echo client that connects to nim-libp2p server."""
    try:
        # Parse destination address
        maddr = multiaddr.Multiaddr(destination)
        info = info_from_p2p_addr(maddr)
        
        print(f"Connecting to {info.peer_id.to_string()} at {destination}")
        
        # Connect to the peer
        await host.connect(info)
        print("Connected successfully!")
        
        # Create a stream
        stream = await host.new_stream(info.peer_id, [PROTOCOL_ID])
        print("Stream created successfully!")
        
        # Send test messages
        for i, message in enumerate(messages, 1):
            print(f"\n--- Message {i} ---")
            print(f"Sending: {message}")
            
            # Send length-prefixed message
            await send_length_prefixed_message(stream, message)
            
            # Read length-prefixed response
            response_data = await read_length_prefixed_message(stream)
            response = response_data.decode('utf-8')
            
            print(f"Received echo: {response}")
            
            # Verify the echo
            if message == response:
                print("✓ Echo verified!")
            else:
                print("✗ Echo mismatch!")
                print(f"  Expected: {repr(message)}")
                print(f"  Got:      {repr(response)}")
            
            # Create a new stream for the next message
            if i < len(messages):
                stream = await host.new_stream(info.peer_id, [PROTOCOL_ID])
        
        print("\nAll messages sent and received")
        
    except Exception as e:
        print(f"Error: {e}")
        raise


async def run(port: int, destination: str, seed: int | None = None) -> None:
    """Main run function."""
    listen_addr = multiaddr.Multiaddr(f"/ip4/0.0.0.0/tcp/{port}")

    if seed:
        import random
        random.seed(seed)
        secret_number = random.getrandbits(32 * 8)
        secret = secret_number.to_bytes(length=32, byteorder="big")
    else:
        import secrets
        secret = secrets.token_bytes(32)

    host = new_host(key_pair=create_new_key_pair(secret))
    
    async with host.run(listen_addrs=[listen_addr]), trio.open_nursery() as nursery:
        # Start the peer-store cleanup task
        nursery.start_soon(host.get_peerstore().start_cleanup_task, 60)

        print(f"Python echo client started")
        print(f"Peer ID: {host.get_id().to_string()}")

        if destination:
            # Test messages
            test_messages = [
                "Hello from Python client!",
                "This is a test message",
                "Echo protocol working!",
                "Goodbye from Python!"
            ]
            
            await echo_client(host, destination, test_messages)
        else:
            print("No destination specified. Use -d to specify a destination address.")
            print("Example: python python_echo_client_interop.py -d /ip4/127.0.0.1/tcp/8080/p2p/QmServerPeerId")


def main() -> None:
    """Main entry point."""
    description = """
    Python echo client for interop testing with nim-libp2p echo server.
    
    This client connects to a nim-libp2p echo server and sends test messages
    to verify the echo protocol works correctly between the two implementations.
    
    The key difference from the original py-libp2p echo demo is using
    length-prefixed messages (LEB128 encoding) that nim-libp2p expects.
    """
    
    example_maddr = "/ip4/127.0.0.1/tcp/8080/p2p/QmServerPeerId"
    
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("-p", "--port", default=0, type=int, help="source port number")
    parser.add_argument(
        "-d",
        "--destination",
        type=str,
        help=f"destination multiaddr string, e.g. {example_maddr}",
    )
    parser.add_argument(
        "-s",
        "--seed",
        type=int,
        help="provide a seed to the random number generator (e.g. to fix peer IDs across runs)",
    )
    
    args = parser.parse_args()
    
    try:
        trio.run(run, args.port, args.destination, args.seed)
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
