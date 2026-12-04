"""Shows what a receiver tells a page about the gain of its SDR, and asks it to change it.

Usage: python ws_gain_probe.py HOST PORT [--key KEY] [STAGE=VALUE ...]
  Without stages it only reports. With them, for example  LNA=32 VGA=20 , it asks for that gain and
  reports what the receiver answers. THIS CHANGES WHAT EVERY LISTENER OF THAT SDR RECEIVES, until
  the profile changes.
"""
import base64, json, os, socket, struct, sys, time

args = sys.argv[1:]
KEY = None
if "--key" in args:
    i = args.index("--key")
    KEY = args[i + 1]
    del args[i:i + 2]
host, port = args[0], int(args[1])
wanted = {}
for arg in args[2:]:
    name, _, value = arg.partition("=")
    wanted[name] = float(value)


def frame(opcode, payload=b""):
    if isinstance(payload, str):
        payload = payload.encode()
    mask = os.urandom(4)
    n = len(payload)
    head = bytes([0x80 | opcode, 0x80 | n]) if n < 126 else bytes([0x80 | opcode, 0x80 | 126]) + struct.pack("!H", n)
    masked = (int.from_bytes(payload, "big") ^ int.from_bytes((mask * (n // 4 + 1))[:n], "big")).to_bytes(n, "big") if n else b""
    return head + mask + masked


sock = socket.create_connection((host, port), timeout=10)
sock.sendall((
    "GET /ws/ HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
    "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: gain-probe\r\n\r\n"
    % (host, port, base64.b64encode(os.urandom(16)).decode())
).encode())
response = b""
while not response.endswith(b"\r\n\r\n"):
    response += sock.recv(1)
sock.sendall(frame(1, "SERVER DE CLIENT client=openwebrx.js type=receiver"))
sock.settimeout(0.1)
t0 = time.monotonic()
buffer = bytearray()
seen = {}


def say(text):
    print("%5.1fs  %s" % (time.monotonic() - t0, text), flush=True)


def pump(duration):
    end = time.monotonic() + duration
    while time.monotonic() < end:
        try:
            data = sock.recv(65536)
        except socket.timeout:
            continue
        if not data:
            say("the server closed the connection")
            sys.exit(1)
        buffer.extend(data)
        while len(buffer) >= 2:
            n, off = buffer[1] & 0x7F, 2
            if n == 126:
                if len(buffer) < 4:
                    break
                (n,) = struct.unpack_from("!H", buffer, 2)
                off = 4
            elif n == 127:
                if len(buffer) < 10:
                    break
                (n,) = struct.unpack_from("!Q", buffer, 2)
                off = 10
            if len(buffer) < off + n:
                break
            opcode, payload = buffer[0] & 0x0F, bytes(buffer[off:off + n])
            del buffer[:off + n]
            if opcode == 9:
                sock.sendall(frame(10, payload))
            elif opcode == 1 and payload.startswith(b"{"):
                message = json.loads(payload.decode("utf-8", "replace"))
                if message.get("type") == "config":
                    for name in ("allow_gain_changes", "gain_stages", "rf_gain"):
                        if name in message["value"] and seen.get(name) != message["value"][name]:
                            seen[name] = message["value"][name]
                            say("%s: %s" % (name, json.dumps(seen[name])))
                elif message.get("type") in ("log_message", "sdr_error"):
                    say("%s: %s" % (message["type"], message.get("value")))


pump(3)
for name in ("allow_gain_changes", "gain_stages", "rf_gain"):
    if name not in seen:
        say("%s: not told" % name)
if wanted:
    params = {"gain": wanted}
    if KEY:
        params["key"] = KEY
    say("asking for %s" % json.dumps(wanted))
    sock.sendall(frame(1, json.dumps({"type": "setgain", "params": params})))
    pump(3)
sock.sendall(frame(8, struct.pack("!H", 1000)))
