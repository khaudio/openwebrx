"""Behaves like a listener whose device stops taking data for a while, then comes back.

Usage: python ws_stall_probe.py HOST PORT STALL_SECONDS [SLOW_BYTES_PER_SECOND]

Connects as a receiver client, starts the demodulator, reads normally for 3 seconds, then does not read at all for
STALL_SECONDS (the TCP connection stays up, like a phone whose browser is suspended), then reads again.
If SLOW_BYTES_PER_SECOND is given, it does not stall but reads no faster than that for STALL_SECONDS instead,
like a client on a slow link.

Reports whether the server kept the connection. It never changes profile or frequency.
"""
import base64, json, os, socket, struct, sys, time

host, port, stall = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
slow = int(sys.argv[4]) if len(sys.argv) > 4 else None


def frame(opcode, payload=b""):
    if isinstance(payload, str):
        payload = payload.encode()
    mask = os.urandom(4)
    n = len(payload)
    head = bytes([0x80 | opcode, 0x80 | n]) if n < 126 else bytes([0x80 | opcode, 0x80 | 126]) + struct.pack("!H", n)
    masked = (int.from_bytes(payload, "big") ^ int.from_bytes((mask * (n // 4 + 1))[:n], "big")).to_bytes(n, "big") if n else b""
    return head + mask + masked


class Reader:
    def __init__(self, sock):
        self.sock = sock
        self.buffer = bytearray()
        self.config = {}
        self.modes = None
        self.features = None
        self.counts = {}
        self.bytes = 0
        self.closed = None
        self.started = False
        self.startAt = None

    def pump(self, limit=65536):
        try:
            data = self.sock.recv(limit)
        except socket.timeout:
            return 0
        except OSError as e:
            self.closed = type(e).__name__
            return 0
        if not data:
            self.closed = "TCP close"
            return 0
        self.bytes += len(data)
        self.buffer += data
        while self.parse():
            pass
        if self.startAt is not None and time.monotonic() >= self.startAt:
            self.startAt = None
            self.start()
        return len(data)

    def parse(self):
        b = self.buffer
        if len(b) < 2:
            return False
        n, off = b[1] & 0x7F, 2
        if n == 126:
            if len(b) < 4:
                return False
            (n,) = struct.unpack_from("!H", b, 2)
            off = 4
        elif n == 127:
            if len(b) < 10:
                return False
            (n,) = struct.unpack_from("!Q", b, 2)
            off = 10
        if len(b) < off + n:
            return False
        opcode, payload = b[0] & 0x0F, bytes(b[off:off + n])
        del b[:off + n]
        if opcode == 2 and payload:
            kind = {1: "fft", 2: "audio", 4: "hd_audio", 6: "hd_stereo"}.get(payload[0], "other")
            self.counts[kind] = self.counts.get(kind, 0) + 1
        elif opcode == 1 and payload[:1] == b"{":
            message = json.loads(payload.decode("utf-8", "replace"))
            if message.get("type") == "config":
                self.config.update(message["value"])
                self.startAt = time.monotonic() + 0.05
            elif message.get("type") == "modes":
                self.modes = message["value"]
                self.start()
            elif message.get("type") == "features":
                self.features = message["value"]
        elif opcode == 9:
            self.sock.sendall(frame(10, payload))
        elif opcode == 8:
            self.closed = "close frame %s" % (struct.unpack("!H", payload[:2])[0] if len(payload) >= 2 else "without status")
        return True

    def start(self):
        if not (self.modes and self.features and self.config.get("center_freq")):
            return
        mod = self.config.get("start_mod") or "nfm"
        mode = next((m for m in self.modes if m.get("modulation") == mod), {})
        bandpass = mode.get("bandpass") or {}
        params = {
            "low_cut": bandpass.get("low_cut"), "high_cut": bandpass.get("high_cut"),
            "offset_freq": self.config.get("start_offset_freq", 0), "mod": mod, "dmr_filter": 3,
            "audio_service_id": 0, "squelch_level": -150, "secondary_mod": False, "secondary_offset_freq": 1000,
        }
        self.sock.sendall(frame(1, json.dumps({"type": "dspcontrol", "params": params})))
        self.sock.sendall(frame(1, json.dumps({"type": "dspcontrol", "action": "start"})))
        self.started = True

    def take(self):
        counts, size = self.counts, self.bytes
        self.counts, self.bytes = {}, 0
        return counts, size


sock = socket.socket()
# a small receive buffer, so that a reader that stops is felt by the server soon
sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
sock.settimeout(10)
sock.connect((host, port))
key = base64.b64encode(os.urandom(16)).decode()
sock.sendall((
    "GET /ws/ HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
    "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: stall-probe\r\n\r\n" % (host, port, key)
).encode())
response = b""
while not response.endswith(b"\r\n\r\n"):
    response += sock.recv(1)
sock.sendall(frame(1, "SERVER DE CLIENT client=openwebrx.js type=receiver"))
sock.sendall(frame(1, json.dumps({"type": "connectionproperties", "params": {"output_rate": 12000, "hd_output_rate": 48000}})))
sock.settimeout(0.05)
print("connected from local port %d" % sock.getsockname()[1])

reader = Reader(sock)
t0 = time.monotonic()
while time.monotonic() - t0 < 4 and reader.closed is None:
    reader.pump()
counts, size = reader.take()
print("normal reading, 4 s : %s, %d kB/s" % (dict(sorted(counts.items())), size / 4 / 1000))

t1 = time.monotonic()
if slow is None:
    print("not reading for %.0f s ..." % stall)
    time.sleep(stall)
else:
    print("reading at no more than %d kB/s for %.0f s ..." % (slow / 1000, stall))
    while time.monotonic() - t1 < stall and reader.closed is None:
        reader.pump(max(1, slow // 10))
        time.sleep(0.1)
    counts, size = reader.take()
    print("slow reading        : %s, %d kB/s" % (dict(sorted(counts.items())), size / stall / 1000))

t2 = time.monotonic()
while time.monotonic() - t2 < 6 and reader.closed is None:
    reader.pump()
counts, size = reader.take()
if reader.closed:
    print("after that          : connection is gone (%s); got %s before the end" % (reader.closed, dict(sorted(counts.items()))))
    print("RESULT: DROPPED by the server")
else:
    print("after that, 6 s     : %s, %d kB/s" % (dict(sorted(counts.items())), size / 6 / 1000))
    print("RESULT: connection SURVIVED")
    try:
        sock.sendall(frame(8, struct.pack("!H", 1000)))
    except OSError:
        pass
sock.close()
