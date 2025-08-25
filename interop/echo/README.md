# Py-libp2p ↔ Nim-libp2p Echo Protocol Interop

This directory contains the necessary files to test interoperability between py-libp2p and nim-libp2p using a custom echo protocol.

## Overview

The echo protocol is a simple protocol where:
1. Client sends a message to server
2. Server echoes back the exact same message
3. Client verifies the echo matches the original message

## Bidirectional Interop Status

### ✅ Nim Server + Python Client (WORKING)
- **Nim server**: Uses `readLp`/`writeLp` for length-prefixed messages
- **Python client**: Implements LEB128 encoding/decoding
- **Status**: ✅ Fully functional

### ❌ Python Server + Nim Client (NOT WORKING)
- **Python server**: Uses length-prefixed messages with LEB128 encoding
- **Nim client**: Uses `writeLp`/`readLp` for length-prefixed messages
- **Issue**: Security protocol mismatch during connection establishment
- **Error**: "failed to upgrade security for peer"
- **Status**: ❌ Connection fails during security handshake

## Files

- `nim_echo_server.nim` - Nim echo server implementation
- `nim_echo_client.nim` - Nim echo client for testing
- `python_echo_client_interop.py` - Python client for interop testing
- `build_nim_server.sh` - Build script for the Nim server
- `README.md` - This file

## Protocol Details

- **Protocol ID**: `/echo/1.0.0`
- **Transport**: TCP
- **Multiplexer**: Mplex
- **Security**: Noise
- **Message Format**: Length-prefixed (nim-libp2p style)

## Quick Start

### 1. Build the Nim Server

```bash
# Make the build script executable
chmod +x interop/echo/build_nim_server.sh

# Build the server
./interop/echo/build_nim_server.sh
```

### 2. Run the Nim Server

```bash
# Run the server
./nim_echo_server
```

The server will output something like:
```
=== Nim Echo Server Started ===
Peer ID: QmNimServerPeerId123...
Listening on:
  /ip4/127.0.0.1/tcp/8080/p2p/QmNimServerPeerId123...
Protocol: /echo/1.0.0
================================
```

### 3. Test with Python Client

Copy the server's full address (including the peer ID) and use it with the Python client:

```bash
# From the py-libp2p directory
python interop/echo/python_echo_client_interop.py -d "/ip4/127.0.0.1/tcp/8080/p2p/QmNimServerPeerId123..."
```

## Troubleshooting

### Common Issues

1. **Connection Refused**
   - Make sure the Nim server is running
   - Check that the port is correct
   - Verify the peer ID in the address

2. **Protocol Not Supported**
   - Ensure both client and server use the same protocol ID: `/echo/1.0.0`
   - Check that the protocol is properly mounted on the server

3. **Client Hangs Waiting for Response**
   - The most common issue is stream lifecycle mismatch
   - The Python client must close the stream after sending to signal EOF
   - The server waits for EOF before processing the message

### Debug Steps

1. **Check Server Logs**
   ```bash
   # Run server with verbose output
   nim c -d:debug --threads:on interop/echo/nim_echo_server.nim
   ./nim_echo_server
   ```

2. **Check Python Client Logs**
   ```bash
   # Run with debug output
   python -u interop/echo/python_echo_client_interop.py -d "server_address"
   ```

3. **Test with Nim Client First**
   ```bash
   # Test server with Nim client to verify it works
   nim c -d:release --threads:on interop/echo/nim_echo_client.nim
   ./nim_echo_client "server_address"
   ```

## Protocol Implementation Details

### Length-Prefixed Messages

The key insight is that **nim-libp2p uses length-prefixed messages** with LEB128 encoding:

- **LEB128**: Little Endian Base 128 encoding (Google Protocol Buffer varint)
- **Format**: `[length_bytes][message_data]`
- **Example**: For message "Hello" (5 bytes): `0x05 0x48 0x65 0x6c 0x6c 0x6f`

### Stream Lifecycle Management

The key issue with the original py-libp2p echo demo was **stream lifecycle handling**:

- **nim-libp2p**: Uses `writeLp`/`readLp` methods and expects proper stream closure
- **py-libp2p**: Uses raw `write`/`read` methods and waits for EOF

### The Problem

The original py-libp2p echo handler:
```python
async def _echo_stream_handler(stream: INetStream) -> None:
    msg = await stream.read(MAX_READ_LEN)  # Waits until EOF
    await stream.write(msg)
    await stream.close()
```

This waits indefinitely for EOF because nim-libp2p doesn't close the stream after sending.

### The Solution

The corrected approach:
1. **Send length-prefixed message** using LEB128 encoding
2. **Read length-prefixed response** using LEB128 decoding
3. **Create new stream** for each message exchange

### Example Message Flow

1. Client sends: `[0x05][0x48 0x65 0x6c 0x6c 0x6f]` (length-prefixed "Hello")
2. Server reads length (0x05), then reads 5 bytes, gets `"Hello"`
3. Server echoes back: `[0x05][0x48 0x65 0x6c 0x6c 0x6f]` (length-prefixed "Hello")
4. Client reads length (0x05), then reads 5 bytes, gets `"Hello"`
5. Client verifies the echo matches

## Testing Different Scenarios

### 1. Basic Echo Test
```bash
# Server
./nim_echo_server

# Client (in another terminal)
python interop/echo/python_echo_client_interop.py -d "server_address"
```

### 2. Multiple Messages Test
The Python client sends multiple test messages to verify the protocol works correctly.

### 3. Large Message Test
You can modify the test messages in the Python client to test with larger payloads.

### 4. Concurrent Connections Test
Run multiple Python clients simultaneously to test server concurrency.

## Integration with Existing py-libp2p

The Python client in this directory is specifically designed for interop testing. To integrate with your existing py-libp2p setup:

1. **Use length-prefixed messages** with LEB128 encoding for nim-libp2p compatibility
2. **Implement LEB128 encoding/decoding** for message lengths
3. **Use the same protocol ID**: `/echo/1.0.0`
4. **Handle stream lifecycle properly** for each message exchange

## Security Protocol Issue

The reverse direction (Python server + Nim client) fails due to security protocol incompatibility:
- Both sides use Noise protocol for security
- However, there appears to be a version or configuration mismatch
- The connection fails during the security handshake phase
- Error: "failed to upgrade security for peer"

## Next Steps

Once the basic echo protocol works, you can:

1. **Add more complex protocols** - Extend the stream lifecycle pattern to other protocols
2. **Test different transports** - Try WebSocket, QUIC, etc.
3. **Test different security protocols** - Try different Noise patterns
4. **Performance testing** - Measure latency and throughput
5. **Stress testing** - Test with many concurrent connections
6. **Optimize stream reuse** - Instead of creating new streams for each message

## Contributing

If you find issues or want to improve the interop:

1. Test with different message sizes
2. Test with different character encodings
3. Test with concurrent connections
4. Test stream reuse patterns (keeping streams open for multiple messages)
5. Add more comprehensive error handling
6. Improve the debugging output

## References

- [nim-libp2p Documentation](https://vacp2p.github.io/nim-libp2p/docs/)
- [py-libp2p Documentation](https://py-libp2p.readthedocs.io/)
- [libp2p Specifications](https://github.com/libp2p/specs)
