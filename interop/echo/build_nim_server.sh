#!/bin/bash

# Build script for Nim echo server
set -e

echo "Building Nim echo server..."

# Compile the server
nim c -d:release --threads:on interop/echo/nim_echo_server.nim

echo "Build successful! Server binary created as: nim_echo_server"
echo ""
echo "To run the server:"
echo "  ./nim_echo_server"
echo ""
echo "The server will output its Peer ID and listening address."
echo "Use that address with the Python client."
