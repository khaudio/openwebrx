"""Listens the way a page does and measures what the receiver sends with the waterfall on, off and on again.

Usage: python ws_waterfall_probe.py HOST PORT [SECONDS]
  SECONDS is how long each of the three is listened to (6 unless given).

It says, for each of the three, how much arrived as waterfall, as audio and as everything else, in
kilobits a second. It never changes profile, frequency or gain: it attaches as a listener with the
squelch open, the way a browser tab would, and tells the receiver that it does not look at the waterfall.
"""
import base64, json, os, socket, struct, sys, time

host, port = sys.argv[1], int(sys.argv[2])
SECONDS = float(sys.argv[3]) if len(sys.argv) > 3 else 6.0
KINDS = {1: "waterfall", 2: "audio", 3: "waterfall", 4: "audio", 6: "audio"}


def frame(opcode, payload=b""):
    if isinstance(payload, str):
        payload = payload.encode()
    mask = os.urandom(4)
    n = len(payload)
    head = bytes([0x80 | opcode, 0x80 | n]) if n < 126 else bytes([0x80 | opcode, 0x80 | 126]) + struct.pack("!H", n)
    masked = (int.from_bytes(payload, "big") ^ int.from_bytes((mask * (n // 4 + 1))[:n], "big")).to_bytes(n, "big") if n else b""
    return head + mask + masked


class Listener:
    def __init__(self):
        self.buffer = bytearray()
        self.config = {}
        self.modes = None
        self.started = False
        self.bytes = {}
        self.lines = 0
        self.closed = None
        self.sock = socket.create_connection((host, port), timeout=10)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((
            "GET /ws/ HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: waterfall-probe\r\n\r\n" % (host, port, key)
        ).encode())
        response = b""
        while not response.endswith(b"\r\n\r\n"):
            chunk = self.sock.recv(1)
            if not chunk:
                raise EOFError("closed during handshake")
            response += chunk
        self.send("SERVER DE CLIENT client=openwebrx.js type=receiver")
        self.send({"type": "connectionproperties", "params": {"output_rate": 12000, "hd_output_rate": 48000}})
        self.sock.settimeout(0.05)

    def send(self, message):
        self.sock.sendall(frame(1, message if isinstance(message, str) else json.dumps(message)))

    def pump(self):
        try:
            data = self.sock.recv(65536)
        except socket.timeout:
            return
        except (ConnectionError, OSError) as e:
            self.closed = type(e).__name__
            return
        if not data:
            self.closed = "closed by the receiver"
            return
        self.buffer += data
        while True:
            b = self.buffer
            if len(b) < 2:
                return
            n, off = b[1] & 0x7F, 2
            if n == 126:
                if len(b) < 4:
                    return
                (n,) = struct.unpack_from("!H", b, 2)
                off = 4
            elif n == 127:
                if len(b) < 10:
                    return
                (n,) = struct.unpack_from("!Q", b, 2)
                off = 10
            if len(b) < off + n:
                return
            opcode, payload = b[0] & 0x0F, bytes(b[off:off + n])
            del b[:off + n]
            self.handle(opcode, payload, off + n)

    def handle(self, opcode, payload, size):
        if opcode == 2 and payload:
            kind = KINDS.get(payload[0], "other")
            if payload[0] == 1:
                self.lines += 1
        elif opcode == 1:
            kind = "other"
            text = payload.decode("utf-8", "replace")
            if text.startswith("{"):
                message = json.loads(text)
                if message.get("type") == "config":
                    self.config.update(message["value"])
                elif message.get("type") == "modes":
                    self.modes = message["value"]
        elif opcode == 9:
            self.sock.sendall(frame(10, payload))
            return
        elif opcode == 8:
            self.closed = "close frame"
            return
        else:
            return
        self.bytes[kind] = self.bytes.get(kind, 0) + size

    def start(self):
        # what the page sends when it knows the modes and where the receiver is: a demodulator, squelch open
        mod = self.config.get("start_mod") or "nfm"
        mode = next((m for m in (self.modes or []) if m.get("modulation") == mod), {})
        bandpass = mode.get("bandpass") or {"low_cut": -4000, "high_cut": 4000}
        self.send({"type": "dspcontrol", "params": {
            "low_cut": bandpass.get("low_cut"), "high_cut": bandpass.get("high_cut"),
            "offset_freq": self.config.get("start_offset_freq", 0), "mod": mod,
            "dmr_filter": 3, "audio_service_id": 0, "squelch_level": -150, "secondary_mod": False,
        }})
        self.send({"type": "dspcontrol", "action": "start"})
        self.started = True

    def listen(self, seconds):
        self.bytes, self.lines = {}, 0
        end = time.monotonic() + seconds
        while time.monotonic() < end and not self.closed:
            self.pump()
        return dict(self.bytes), self.lines


def kbit(count):
    return "%7.1f" % (count * 8 / 1000 / SECONDS)


listener = Listener()
deadline = time.monotonic() + 30
while not (listener.modes and listener.config.get("center_freq")) and time.monotonic() < deadline and not listener.closed:
    listener.pump()
if listener.closed or not listener.modes:
    sys.exit("the receiver did not say what it is set up as: %s" % (listener.closed or "nothing within 30 s"))
listener.start()
# let the first lines and the first audio come
listener.listen(2)

print("%-22s %9s %9s %9s %9s   lines of waterfall a second" % ("", "waterfall", "audio", "other", "all"))
for name, on in (("waterfall on", True), ("waterfall off", False), ("waterfall on again", True)):
    listener.send({"type": "waterfall", "params": {"on": on}})
    # what was on its way when this was said is not counted for either
    listener.listen(1)
    counts, lines = listener.listen(SECONDS)
    total = sum(counts.values())
    print("%-22s %s %s %s %s   %5.1f" % (
        name, kbit(counts.get("waterfall", 0)), kbit(counts.get("audio", 0)), kbit(counts.get("other", 0)), kbit(total),
        lines / SECONDS,
    ))
    if listener.closed:
        sys.exit("the connection ended: %s" % listener.closed)
print("in kilobits a second, over %g seconds each. A receiver that does not know the switch shows no difference." % SECONDS)
try:
    listener.sock.sendall(frame(8, struct.pack("!H", 1000)))
except OSError:
    pass
