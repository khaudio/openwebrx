"""Checks a running OpenWebRX server for the partial-frame fix, from the outside.

Usage: python ws_split_probe.py HOST [PORT]

Opens one websocket as a map client (which does not start the SDR), sends its handshake frame in two TCP
segments 150 ms apart, then a split ping, then a close frame. One connection, about two seconds.
"""
import base64, os, socket, struct, sys, time

host = sys.argv[1]
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8073


def frame(opcode, payload=b""):
    mask = os.urandom(4)
    return bytes([0x80 | opcode, 0x80 | len(payload)]) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload))


def read_exact(sock, n):
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise EOFError("server closed the connection")
        data += chunk
    return data


def read_frame(sock):
    head = read_exact(sock, 2)
    size = head[1] & 0x7F
    if size == 126:
        (size,) = struct.unpack("!H", read_exact(sock, 2))
    elif size == 127:
        (size,) = struct.unpack("!Q", read_exact(sock, 8))
    return head[0] & 0x0F, read_exact(sock, size)


def read_until(sock, wanted_opcode, limit=200):
    """Skips whatever else the server streams at us until a frame with the wanted opcode shows up."""
    for _ in range(limit):
        opcode, payload = read_frame(sock)
        if opcode == wanted_opcode:
            return payload
    raise RuntimeError("no frame with opcode %d within %d frames" % (wanted_opcode, limit))


sock = socket.create_connection((host, port), timeout=8)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
key = base64.b64encode(os.urandom(16)).decode()
sock.sendall(
    (
        "GET /ws/ HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
        "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: split-frame-probe\r\n\r\n" % (host, port, key)
    ).encode()
)
response = b""
while not response.endswith(b"\r\n\r\n"):
    response += read_exact(sock, 1)
print("handshake:", response.split(b"\r\n")[0].decode())

results = []
try:
    hello = frame(1, b"SERVER DE CLIENT client=probe type=map")
    sock.sendall(hello[:2])
    time.sleep(0.15)
    sock.sendall(hello[2:])
    reply = read_until(sock, 1)
    ok = reply.startswith(b"CLIENT DE SERVER")
    results.append(ok)
    print("split handshake frame :", "answered -> " + reply.decode(errors="replace")[:60] if ok else "unexpected reply %r" % reply[:60])

    ping = frame(9, b"probe")
    sock.sendall(ping[:3])
    time.sleep(0.15)
    sock.sendall(ping[3:])
    pong = read_until(sock, 10)
    ok = pong == b"probe"
    results.append(ok)
    print("split ping            :", "pong carries our payload" if ok else "pong payload is %r (old code answers with an empty pong)" % pong)

    sock.sendall(frame(8, struct.pack("!H", 1000)))
    status = read_until(sock, 8)
    ok = status == struct.pack("!H", 1000)
    results.append(ok)
    print("close frame           :", "answered with status 1000" if ok else "answered with %r (old code sends no status)" % status)
except (EOFError, ConnectionError, socket.timeout) as e:
    results.append(False)
    print("connection lost       :", type(e).__name__, e)
finally:
    sock.close()

print("RESULT:", "server has the fix" if results and all(results) else "server does NOT behave like the fixed code")
