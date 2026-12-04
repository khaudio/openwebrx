"""Does what the browser does on opening the receiver page, and reports whether audio actually arrives.

Usage: python ws_listener_probe.py HOST PORT PLAN [early]
  PLAN is a comma separated list of sessions, each "<gap>:<listen>:<close>", for example "0:8:clean,3:8:abrupt"
    gap    seconds to wait before connecting
    listen seconds to keep listening after the demodulator has been started
    close  "clean" sends a close frame, "abrupt" just drops the TCP connection

It never changes profile or frequency. It only attaches as a listener, like a browser tab would.
"""
import base64, json, os, socket, struct, sys, time

host, port, plan = sys.argv[1], int(sys.argv[2]), sys.argv[3]
# "early" as a fourth argument: behave like a page that reconnects, see maybeStart()
EARLY = len(sys.argv) > 4 and sys.argv[4] == "early"
BINARY_TYPES = {1: "fft", 2: "audio", 3: "fft2", 4: "hd_audio", 6: "hd_stereo"}


def frame(opcode, payload=b""):
    if isinstance(payload, str):
        payload = payload.encode()
    mask = os.urandom(4)
    n = len(payload)
    head = bytes([0x80 | opcode, 0x80 | n]) if n < 126 else bytes([0x80 | opcode, 0x80 | 126]) + struct.pack("!H", n)
    masked = (int.from_bytes(payload, "big") ^ int.from_bytes((mask * (n // 4 + 1))[:n], "big")).to_bytes(n, "big") if n else b""
    return head + mask + masked


class Session:
    def __init__(self):
        self.buffer = bytearray()
        self.config = {}
        self.modes = None
        self.features = None
        self.notes = []
        self.counts = {}
        self.first = {}
        self.startAt = None      # when the 50 ms timer of the page would fire
        self.startedAt = None    # when we have sent "start"
        self.starts = 0
        self.closedByServer = None

    def connect(self):
        self.t0 = time.monotonic()
        self.sock = socket.create_connection((host, port), timeout=10)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((
            "GET /ws/ HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: audio-start-probe\r\n\r\n" % (host, port, key)
        ).encode())
        response = b""
        while not response.endswith(b"\r\n\r\n"):
            chunk = self.sock.recv(1)
            if not chunk:
                raise EOFError("closed during handshake")
            response += chunk
        self.sock.sendall(frame(1, "SERVER DE CLIENT client=openwebrx.js type=receiver"))
        self.sock.sendall(frame(1, json.dumps({"type": "connectionproperties", "params": {"output_rate": 12000, "hd_output_rate": 48000}})))
        self.sock.settimeout(0.05)

    def now(self):
        return time.monotonic() - self.t0

    def pump(self):
        try:
            data = self.sock.recv(65536)
        except socket.timeout:
            return
        except (ConnectionError, OSError) as e:
            self.closedByServer = "%s at %.1fs" % (type(e).__name__, self.now())
            return
        if not data:
            self.closedByServer = "TCP close at %.1fs" % self.now()
            return
        self.buffer += data
        while True:
            parsed = self.parse()
            if parsed is None:
                break
            self.handle(*parsed)

    def parse(self):
        b = self.buffer
        if len(b) < 2:
            return None
        n, off = b[1] & 0x7F, 2
        if n == 126:
            if len(b) < 4:
                return None
            (n,) = struct.unpack_from("!H", b, 2)
            off = 4
        elif n == 127:
            if len(b) < 10:
                return None
            (n,) = struct.unpack_from("!Q", b, 2)
            off = 10
        if len(b) < off + n:
            return None
        opcode, payload = b[0] & 0x0F, bytes(b[off:off + n])
        del b[:off + n]
        return opcode, payload

    def handle(self, opcode, payload):
        if opcode == 2 and payload:
            kind = BINARY_TYPES.get(payload[0], "type%d" % payload[0])
            self.counts[kind] = self.counts.get(kind, 0) + 1
            self.first.setdefault(kind, self.now())
        elif opcode == 1:
            text = payload.decode("utf-8", "replace")
            if not text.startswith("{"):
                return
            message = json.loads(text)
            kind = message.get("type")
            if kind == "config":
                value = message["value"]
                self.config.update(value)
                if "center_freq" in value:
                    self.first.setdefault("config with center_freq", self.now())
                # the page restarts its demodulator 50 ms after every config message
                self.startAt = time.monotonic() + 0.05
            elif kind == "modes":
                self.modes = message["value"]
                self.maybeStart()
            elif kind == "features":
                self.features = message["value"]
            elif kind in ("sdr_error", "demodulator_error", "log_message", "backoff"):
                self.notes.append("%.1fs %s: %s" % (self.now(), kind, message.get("value", message.get("reason"))))
        elif opcode == 9:
            self.sock.sendall(frame(10, payload))
        elif opcode == 8:
            self.closedByServer = "close frame at %.1fs" % self.now()

    def maybeStart(self):
        # same conditions as DemodulatorPanel.startDemodulator()
        if not EARLY and not (self.modes and self.features and self.config.get("center_freq")):
            return
        mod = self.config.get("start_mod") or "nfm"
        mode = next((m for m in (self.modes or []) if m.get("modulation") == mod), {})
        bandpass = mode.get("bandpass") or {"low_cut": -4000, "high_cut": 4000}
        squelch = self.config.get("initial_squelch_level")
        params = {
            "low_cut": bandpass.get("low_cut"),
            "high_cut": bandpass.get("high_cut"),
            "offset_freq": self.config.get("start_offset_freq", 0),
            "mod": mod,
            "dmr_filter": 3,
            "audio_service_id": 0,
            "squelch_level": -150,
            "secondary_mod": False,
            "secondary_offset_freq": 1000,
        }
        self.squelchSent = params["squelch_level"]
        self.sock.sendall(frame(1, json.dumps({"type": "dspcontrol", "params": params})))
        self.sock.sendall(frame(1, json.dumps({"type": "dspcontrol", "action": "start"})))
        self.starts += 1
        self.mod = mod
        if self.startedAt is None:
            self.startedAt = time.monotonic()
            self.first["demodulator start sent"] = self.now()

    def run(self, listen, close):
        self.connect()
        deadline = time.monotonic() + 45
        while self.closedByServer is None and time.monotonic() < deadline:
            self.pump()
            if self.startAt is not None and time.monotonic() >= self.startAt:
                self.startAt = None
                self.maybeStart()
            if self.startedAt is not None and time.monotonic() - self.startedAt >= listen:
                break
        if close == "clean" and self.closedByServer is None:
            try:
                self.sock.sendall(frame(8, struct.pack("!H", 1000)))
                self.sock.settimeout(1)
                self.sock.recv(1024)
            except OSError:
                pass
        self.sock.close()

    def report(self, label):
        audio = sum(self.counts.get(k, 0) for k in ("audio", "hd_audio", "hd_stereo"))
        verdict = "AUDIO OK" if audio else ("NO AUDIO (waterfall running)" if self.counts.get("fft") else "NO AUDIO, NO WATERFALL")
        if self.startedAt is None:
            verdict = "NEVER GOT TO START (no config with center_freq)"
        print("%-22s %s" % (label, verdict))
        print("    mod=%s  starts sent=%d  frames=%s" % (getattr(self, "mod", "-"), self.starts, dict(sorted(self.counts.items()))))
        print("    first seen (s after connect): " + ", ".join("%s %.1f" % (k, v) for k, v in sorted(self.first.items(), key=lambda kv: kv[1])))
        print("    profile: center %s, rate %s, start_mod %s, start offset %s, squelch from config %r; squelch sent %r" % (
            self.config.get("center_freq"), self.config.get("samp_rate"), self.config.get("start_mod"),
            self.config.get("start_offset_freq"), self.config.get("initial_squelch_level"), getattr(self, "squelchSent", None)))
        if self.closedByServer:
            print("    server ended the connection: " + self.closedByServer)
        for note in self.notes[:6]:
            print("    " + note)


for index, spec in enumerate(plan.split(",")):
    gap, listen, close = spec.split(":")
    time.sleep(float(gap))
    session = Session()
    try:
        session.run(float(listen), close)
    except Exception as e:
        print("session %d failed: %s %s" % (index + 1, type(e).__name__, e))
        continue
    session.report("#%d gap=%ss %s" % (index + 1, gap, close))
