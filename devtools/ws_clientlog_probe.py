"""Checks that the server asks pages for reports and writes what it gets into its log.
Usage: python ws_clientlog_probe.py HOST PORT"""
import base64, json, os, socket, struct, sys, time
host, port = sys.argv[1], int(sys.argv[2])

def frame(opcode, payload):
    payload = payload.encode()
    mask = os.urandom(4); n = len(payload)
    head = bytes([0x80 | opcode, 0x80 | n]) if n < 126 else bytes([0x80 | opcode, 0x80 | 126]) + struct.pack("!H", n)
    return head + mask + (int.from_bytes(payload, "big") ^ int.from_bytes((mask * (n // 4 + 1))[:n], "big")).to_bytes(n, "big")

s = socket.create_connection((host, port), timeout=8)
s.sendall(("GET /ws/ HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
           "Sec-WebSocket-Version: 13\r\nUser-Agent: clientlog-probe\r\n\r\n" % base64.b64encode(os.urandom(16)).decode()).encode())
buf = b""
while not buf.endswith(b"\r\n\r\n"):
    buf += s.recv(1)
s.sendall(frame(1, "SERVER DE CLIENT client=openwebrx.js type=receiver"))
buf = bytearray(); asked = None; ready = False; deadline = time.time() + 10
# the server only starts listening to us once it has set everything up, which ends with it sending the modes
while not ready and time.time() < deadline:
    buf += s.recv(65536)
    while len(buf) >= 2:
        n, off = buf[1] & 0x7F, 2
        if n == 126:
            if len(buf) < 4: break
            n, off = struct.unpack_from("!H", buf, 2)[0], 4
        elif n == 127:
            if len(buf) < 10: break
            n, off = struct.unpack_from("!Q", buf, 2)[0], 10
        if len(buf) < off + n: break
        opcode, payload = buf[0] & 0x0F, bytes(buf[off:off + n]); del buf[:off + n]
        if opcode == 1 and payload[:1] == b"{":
            m = json.loads(payload)
            if m.get("type") == "config" and asked is None:
                asked = bool(m["value"].get("client_debug"))
            if m.get("type") == "modes":
                ready = True
print("first configuration asks for reports:", asked)
s.sendall(frame(1, json.dumps({"type": "clientlog", "value": "probe: this line\nshould arrive \x1b[31min one piece"})))
time.sleep(1)
s.sendall(frame(8, ""))
time.sleep(0.5); s.close()
