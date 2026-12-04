"""Connects as a receiver client and hangs up while the server is still starting the SDR for it.
Usage: python ws_hangup_probe.py HOST PORT"""
import base64, os, socket, struct, sys, time
host, port = sys.argv[1], int(sys.argv[2])
payload = b"SERVER DE CLIENT client=openwebrx.js type=receiver"
mask = os.urandom(4)
frame = bytes([0x81, 0x80 | len(payload)]) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
s = socket.create_connection((host, port), timeout=8)
s.sendall(("GET /ws/ HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
           "Sec-WebSocket-Version: 13\r\nUser-Agent: hangup-probe\r\n\r\n" % base64.b64encode(os.urandom(16)).decode()).encode())
buf = b""
while not buf.endswith(b"\r\n\r\n"):
    buf += s.recv(1)
s.sendall(frame)
time.sleep(0.25)
# gone, without a word
s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))
s.close()
print("hung up 0.25 s after the handshake")
