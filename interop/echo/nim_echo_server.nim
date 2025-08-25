{.used.}

import chronos
import stew/byteutils
import ../../libp2p

##
# Echo Protocol Implementation
##
const EchoCodec = "/echo/1.0.0"

type EchoProto = ref object of LPProtocol

proc new(T: typedesc[EchoProto]): T =
  proc handle(conn: Connection, proto: string) {.async: (raises: [CancelledError]).} =
    try:
      echo "Echo server: Received connection from ", conn.peerId
      
      # Read the incoming message
      let message = await conn.readLp(1024)
      let messageStr = string.fromBytes(message)
      
      echo "Echo server: Received message: ", messageStr
      
      # Echo back the exact same message
      await conn.writeLp(message)
      echo "Echo server: Echoed back: ", messageStr
      
    except CancelledError as e:
      echo "Echo server: Connection cancelled"
      raise e
    except CatchableError as e:
      echo "Echo server: Exception in handler: ", e.msg
    finally:
      echo "Echo server: Closing connection"
      await conn.close()

  return T.new(codecs = @[EchoCodec], handler = handle)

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
# Main server application
##
proc main() {.async.} =
  let
    rng = newRng()
    # Use a specific port for easier testing, or use 0 for random port
    localAddr = MultiAddress.init("/ip4/0.0.0.0/tcp/0").tryGet()
    echoProto = EchoProto.new()

  # Create and configure the switch
  let switch = createSwitch(localAddr, rng)
  
  # Mount the echo protocol
  switch.mount(echoProto)
  
  # Start the switch
  await switch.start()
  
  # Print connection information
  echo "=== Nim Echo Server Started ==="
  echo "Peer ID: ", $switch.peerInfo.peerId
  echo "Listening on:"
  for addr in switch.peerInfo.addrs:
    echo "  ", $addr, "/p2p/", $switch.peerInfo.peerId
  echo "Protocol: ", EchoCodec
  echo "================================"
  
  # Keep the server running
  try:
    # Wait for connections
    await sleepAsync(100.hours)  # This will be cancelled when the program is stopped
  except CancelledError:
    echo "Server shutting down..."
  finally:
    await switch.stop()

when isMainModule:
  waitFor(main())
