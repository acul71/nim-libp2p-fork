{.used.}

import chronos
import stew/byteutils
import os
import ../../libp2p

##
# Echo Protocol Implementation
##
const EchoCodec = "/echo/1.0.0"

##
# Helper to create a switch/node
##
proc createSwitch(ma: MultiAddress, rng: ref HmacDrbgContext): Switch =
  var switch = SwitchBuilder
    .new()
    .withRng(rng)
    .withAddress(ma)
    .withTcpTransport()
    .withMplex()
    .withNoise()
    .build()

  result = switch

##
# Main client application
##
proc main() {.async.} =
  let
    rng = newRng()
    # Use a specific port for easier testing, or use 0 for random port
    localAddr = MultiAddress.init("/ip4/0.0.0.0/tcp/0").tryGet()

  # Create and configure the switch
  let switch = createSwitch(localAddr, rng)
  
  # Start the switch
  await switch.start()
  
  # Print connection information
  echo "=== Nim Echo Client Started ==="
  echo "Peer ID: ", $switch.peerInfo.peerId
  echo "Local address: ", $switch.peerInfo.addrs[0], "/p2p/", $switch.peerInfo.peerId
  echo "Protocol: ", EchoCodec
  echo "================================"
  
  # Test messages to send
  let testMessages = @[
    "Hello from Nim client!",
    "This is a test message",
    "Echo protocol working!",
    "Goodbye from Nim!"
  ]
  
  # Get destination from command line args
  if os.paramCount() < 1:
    echo "Usage: ", os.getAppFilename(), " <destination_address>"
    echo "Example: ", os.getAppFilename(), " /ip4/127.0.0.1/tcp/12345/p2p/12D3KooW..."
    quit(1)
  
  let destinationStr = os.paramStr(1)
  let destination = MultiAddress.init(destinationStr).tryGet()
  let peerIdBytes = destination[multiCodec("p2p")].tryGet().protoAddress().tryGet()
  let peerId = PeerId.init(peerIdBytes).tryGet()
  
  echo "Connecting to: ", $destination
  echo "Peer ID: ", $peerId
  
  try:
    # Connect to the destination
    await switch.connect(peerId, @[destination])
    echo "Connected successfully!"
    
    # Send test messages
    for i, message in testMessages:
      echo "\n--- Message ", i + 1, " ---"
      echo "Sending: ", message
      
      # Create a new stream for each message
      let conn = await switch.dial(peerId, @[EchoCodec])
      
      # Send length-prefixed message
      await conn.writeLp(message.toBytes())
      
      # Read length-prefixed response
      let response = await conn.readLp(1024)
      let responseStr = string.fromBytes(response)
      
      echo "Received echo: ", responseStr
      
      # Verify the echo
      if message == responseStr:
        echo "✓ Echo verified!"
      else:
        echo "✗ Echo mismatch!"
        echo "  Expected: ", repr(message)
        echo "  Got:      ", repr(responseStr)
      
      # Close the connection
      await conn.close()
      
  except CatchableError as e:
    echo "Error: ", e.msg
  finally:
    await switch.stop()

when isMainModule:
  waitFor(main())
