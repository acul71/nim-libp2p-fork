#!/usr/bin/env python3
"""
Python echo server for interop testing with nim-libp2p echo client.

This server implements the echo protocol using length-prefixed messages
(LEB128 encoding) to be compatible with nim-libp2p clients.
"""

import argparse
import logging
import sys
from typing import List

import trio
import multiaddr
from libp2p import new_host
from libp2p.crypto.secp256k1 import create_new_key_pair
from libp2p.custom_types import TProtocol
from libp2p.network.stream.net_stream import INetStream


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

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


async def send_length_prefixed_message(stream: INetStream, message: str) -> None:
    """Send a length-prefixed message using LEB128 encoding."""
    data = message.encode('utf-8')
    length_bytes = encode_leb128(len(data))
    await stream.write(length_bytes + data)


async def echo_stream_handler(stream: INetStream) -> None:
    """Handle echo protocol stream."""
    try:
        logger.info(f"Echo server: Received connection from {stream.muxed_conn.peer_id}")
        
        # Read length-prefixed message
        message_data = await read_length_prefixed_message(stream)
        message = message_data.decode('utf-8')
        
        logger.info(f"Echo server: Received message: {message}")
        
        # Echo back the exact same message
        await send_length_prefixed_message(stream, message)
        logger.info(f"Echo server: Echoed back: {message}")
        
    except Exception as e:
        logger.error(f"Echo server: Exception in handler: {e}")
    finally:
        logger.info("Echo server: Closing connection")
        await stream.close()


async def run(port: int) -> None:
    """Main run function."""
    listen_addr = multiaddr.Multiaddr(f"/ip4/0.0.0.0/tcp/{port}")
    
    # Create host with random key
    import secrets
    secret = secrets.token_bytes(32)
    host = new_host(key_pair=create_new_key_pair(secret))
    
    # Set up echo protocol handler
    host.set_stream_handler(PROTOCOL_ID, echo_stream_handler)
    
    logger.info("Python echo server starting...")
    logger.info(f"Peer ID: {host.get_id()}")
    logger.info(f"Listening on: {listen_addr}")
    logger.info(f"Protocol: {PROTOCOL_ID}")
    logger.info("=" * 50)
    
    async with host.run(listen_addrs=[listen_addr]), trio.open_nursery() as nursery:
        # Start the peer-store cleanup task
        nursery.start_soon(host.get_peerstore().start_cleanup_task, 60)
        
        # Keep the server running
        await trio.sleep_forever()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Python echo server for interop testing with nim-libp2p"
    )
    parser.add_argument(
        "-p", "--port", 
        type=int, 
        default=0,
        help="Port to listen on (default: random port)"
    )
    
    args = parser.parse_args()
    
    try:
        trio.run(run, args.port)
    except KeyboardInterrupt:
        logger.info("Server shutting down...")


if __name__ == "__main__":
    main()
