#!/bin/bash
set -e
echo "Building Nim echo client..."
nim c -d:release --threads:on interop/echo/nim_echo_client.nim
echo "Build successful! Client binary created as: nim_echo_client"
