#!/bin/bash

# Test script for nim-libp2p ↔ py-libp2p echo protocol interop

set -e

echo "=== Nim-libp2p ↔ Py-libp2p Echo Protocol Interop Test ==="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if we're in the right directory
if [ ! -f "interop/echo/nim_echo_server" ]; then
    print_error "Nim echo server not found. Please run the build script first:"
    echo "  ./interop/echo/build_nim_server.sh"
    exit 1
fi

# Check if Python client exists
if [ ! -f "interop/echo/python_echo_client_interop.py" ]; then
    print_error "Python echo client not found: interop/echo/python_echo_client_interop.py"
    exit 1
fi

print_status "Starting Nim echo server in background..."
cd interop/echo

# Start the server in background and capture its output
./nim_echo_server > server_output.txt 2>&1 &
SERVER_PID=$!

# Wait a moment for the server to start
sleep 3

# Check if server is still running
if ! kill -0 $SERVER_PID 2>/dev/null; then
    print_error "Server failed to start. Check server_output.txt for details:"
    cat server_output.txt
    exit 1
fi

print_success "Nim echo server started (PID: $SERVER_PID)"

# Extract the server address from the output
SERVER_ADDR=$(grep -o "/ip4/[0-9.]\+/tcp/[0-9]\+/p2p/[A-Za-z0-9]\+" server_output.txt | head -1)

if [ -z "$SERVER_ADDR" ]; then
    print_error "Could not extract server address from output:"
    cat server_output.txt
    kill $SERVER_PID 2>/dev/null || true
    exit 1
fi

print_status "Server address: $SERVER_ADDR"

# Test with Python client
print_status "Testing with Python client..."
echo ""

# Run the Python client
python3 python_echo_client_interop.py -d "$SERVER_ADDR" 2>&1 | tee client_output.txt

# Check if the test was successful
if grep -q "✓ Echo verified!" client_output.txt; then
    print_success "Interop test completed successfully!"
    echo ""
    print_status "Test summary:"
    echo "  - Nim server: Running (PID: $SERVER_PID)"
    echo "  - Python client: Connected and verified echo protocol"
    echo "  - Protocol: /echo/1.0.0"
    echo "  - Transport: TCP with Noise security and Mplex multiplexing"
    echo ""
    print_status "Server logs:"
    cat server_output.txt
    echo ""
    print_status "Client logs:"
    cat client_output.txt
else
    print_error "Interop test failed!"
    echo ""
    print_status "Server logs:"
    cat server_output.txt
    echo ""
    print_status "Client logs:"
    cat client_output.txt
    kill $SERVER_PID 2>/dev/null || true
    exit 1
fi

# Cleanup
print_status "Cleaning up..."
kill $SERVER_PID 2>/dev/null || true
rm -f server_output.txt client_output.txt

print_success "Interop test completed!"
echo ""
echo "=== Next Steps ==="
echo "1. Try modifying the test messages in python_echo_client_interop.py"
echo "2. Test with different message sizes"
echo "3. Test with concurrent connections"
echo "4. Integrate this pattern into your own protocols"
echo ""
echo "For more information, see interop/echo/README.md"
