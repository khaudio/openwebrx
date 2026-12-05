"""Listens the way a page would, in a mode that follows calls, and prints what the server says about it:
what is decoded (metadata), where the server moves the listener (tuned), errors, and how much audio arrives.

Usage: python ws_trunk_probe.py HOST PORT SECONDS MOD [--profile NAME] [--freq HZ] [--gain GAIN] [--squelch DB]
                                                      [--zones IDS] [--restore] [--key KEY]
  MOD         the modulation to listen in, for example dsdp25q, or zones
  --zones     for the mode zones: the zones to switch on, as the receiver lists them (it says which there
              are as the probe connects), with commas. Without it, the zones that are on by themselves.
  --profile   switch the SDR to the profile of this name first. THIS CHANGES WHAT EVERY LISTENER HEARS.
  --freq      tune to this frequency in Hz, in place of the one the profile starts on
  --gain      set the gain of the SDR first, for example LNA=32,VGA=20. This too is for every listener.
  --squelch   the squelch level in dB, in place of none (-150)
  --restore   switch back to the profile that was active, when done
  --key       the receiver's magic key, if profiles are locked
"""
import base64, json, math, os, socket, struct, sys, time

args = sys.argv[1:]


def option(name, takes_value=True):
    if name not in args:
        return None
    i = args.index(name)
    value = args[i + 1] if takes_value else True
    del args[i:i + (2 if takes_value else 1)]
    return value


PROFILE, FREQ, KEY, GAIN = option("--profile"), option("--freq"), option("--key"), option("--gain")
SQUELCH = float(option("--squelch") or -150)
ZONES = option("--zones")
RESTORE = option("--restore", False)
host, port, seconds, mod = args[0], int(args[1]), float(args[2]), args[3]


def frame(opcode, payload=b""):
    if isinstance(payload, str):
        payload = payload.encode()
    mask = os.urandom(4)
    n = len(payload)
    head = bytes([0x80 | opcode, 0x80 | n]) if n < 126 else bytes([0x80 | opcode, 0x80 | 126]) + struct.pack("!H", n)
    masked = (int.from_bytes(payload, "big") ^ int.from_bytes((mask * (n // 4 + 1))[:n], "big")).to_bytes(n, "big") if n else b""
    return head + mask + masked


class Probe:
    def __init__(self):
        self.buffer = bytearray()
        self.config = {}
        self.profiles = []
        self.audio = 0
        self.audioBytes = 0
        self.smeter = None
        self.shown = None
        self.t0 = time.monotonic()
        self.sock = socket.create_connection((host, port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((
            "GET /ws/ HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: trunk-probe\r\n\r\n" % (host, port, key)
        ).encode())
        response = b""
        while not response.endswith(b"\r\n\r\n"):
            response += self.sock.recv(1)
        self.send_text("SERVER DE CLIENT client=openwebrx.js type=receiver")
        self.send({"type": "connectionproperties", "params": {"output_rate": 12000, "hd_output_rate": 48000}})
        self.sock.settimeout(0.1)

    def now(self):
        return time.monotonic() - self.t0

    def say(self, text):
        print("%6.1fs  %s" % (self.now(), text), flush=True)

    def send_text(self, text):
        self.sock.sendall(frame(1, text))

    def send(self, message):
        self.send_text(json.dumps(message))

    def pump(self, duration):
        end = time.monotonic() + duration
        while time.monotonic() < end:
            try:
                data = self.sock.recv(65536)
            except socket.timeout:
                continue
            if not data:
                self.say("the server closed the connection")
                sys.exit(1)
            self.buffer += data
            while self.parse():
                pass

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
        self.handle(opcode, payload)
        return True

    def handle(self, opcode, payload):
        if opcode == 2 and payload:
            if payload[0] == 2:
                self.audio += 1
                self.audioBytes += len(payload) - 1
        elif opcode == 9:
            self.sock.sendall(frame(10, payload))
        elif opcode == 1 and payload.startswith(b"{"):
            message = json.loads(payload.decode("utf-8", "replace"))
            kind, value = message.get("type"), message.get("value")
            if kind == "config":
                if "rf_gain" in value and value["rf_gain"] != self.config.get("rf_gain"):
                    self.say("gain     %s" % value["rf_gain"])
                self.config.update(value)
            elif kind == "profiles":
                self.profiles = value
            elif kind == "smeter":
                self.smeter = value
            elif kind == "zones":
                self.say("zones    " + (", ".join(
                    "%s (%s) %d of %d here%s" % (z["name"], z["id"], z["here"], z["channels"], ", on" if z["on"] else "")
                    for z in value) or "none"))
            elif kind == "metadata" and isinstance(value, dict) and "channels" in value:
                self.channels(value)
            elif kind == "metadata":
                self.say("metadata " + json.dumps(value, sort_keys=True))
            elif kind == "tuned":
                frequency = self.config.get("center_freq", 0) + value["offset_freq"]
                self.say("tuned    to %.5f MHz (offset %+d Hz)" % (frequency / 1e6, value["offset_freq"]))
            elif kind in ("sdr_error", "demodulator_error", "log_message", "backoff"):
                self.say("%s: %s" % (kind, value if value is not None else message.get("reason")))

    def channels(self, table):
        """Several channels at once: the whole table comes every time. Say what is on them when that changes."""
        def name(line):
            return line.get("name") or "%.5f" % (line["frequency"] / 1e6)
        busy = []
        for line in table["channels"]:
            if line.get("calls"):
                busy.append("%s %s" % (name(line), json.dumps(line["calls"], sort_keys=True)))
            elif line.get("active"):
                busy.append("%s %+d dB" % (name(line), line.get("level", 0)))
            elif line.get("signal"):
                busy.append("%s signal" % name(line))
        modes = {}
        for line in table["channels"]:
            modes[line.get("mode", "?")] = modes.get(line.get("mode", "?"), 0) + 1
        shown = (len(table["channels"]), tuple(busy), table.get("more"))
        if shown != self.shown:
            self.shown = shown
            self.say("channels %d (%s)%s, in use: %s" % (
                len(table["channels"]), ", ".join("%d %s" % (n, m) for m, n in modes.items()) or "none",
                ", %d more left out" % table["more"] if table.get("more") else "", "; ".join(busy) or "none"))

    def select(self, profile_id):
        params = {"profile": profile_id}
        if KEY:
            params["key"] = KEY
        self.config.pop("center_freq", None)
        self.send({"type": "selectprofile", "params": params})
        for _ in range(300):
            self.pump(0.1)
            if "center_freq" in self.config:
                return
        self.say("no configuration after selecting the profile")
        sys.exit(1)


probe = Probe()
probe.pump(2)
previous = "%s|%s" % (probe.config.get("sdr_id"), probe.config.get("profile_id"))
names = {p["id"]: p["name"] for p in probe.profiles}
probe.say("connected. Profile: %s" % names.get(previous, previous))

if PROFILE:
    # profiles are listed as "<name of the SDR> <name of the profile>"
    wanted = [p["id"] for p in probe.profiles if p["name"] == PROFILE or p["name"].endswith(" " + PROFILE)]
    if not wanted:
        probe.say("there is no profile named \"%s\". There are: %s" % (PROFILE, ", ".join(names.values())))
        sys.exit(1)
    if wanted[0] != previous:
        probe.select(wanted[0])
        probe.say("switched to profile: %s" % names[wanted[0]])

if GAIN:
    params = {"gain": {name: float(value) for name, value in (part.split("=") for part in GAIN.split(","))}}
    if KEY:
        params["key"] = KEY
    probe.send({"type": "setgain", "params": params})
    probe.pump(1)

center = probe.config["center_freq"]
frequency = int(FREQ) if FREQ else probe.config.get("start_freq", center)
low, high = {"dsdnxdn48": (-3250, 3250), "zones": (-5000, 5000), "nfm": (-4000, 4000)}.get(mod, (-6250, 6250))
if ZONES is not None:
    # before the mode, as the page does it: which zones there are to listen to has to be known first
    probe.send({"type": "dspcontrol", "params": {"zones": ZONES}})
probe.send({"type": "dspcontrol", "params": {
    "low_cut": low, "high_cut": high, "offset_freq": frequency - center, "mod": mod, "squelch_level": SQUELCH,
    "secondary_mod": False,
}})
probe.send({"type": "dspcontrol", "action": "start"})
probe.say("listening on %.5f MHz in %s (the SDR is at %.3f MHz, %.1f MHz wide)" % (
    frequency / 1e6, mod, center / 1e6, probe.config.get("samp_rate", 0) / 1e6))

end = time.monotonic() + seconds
while time.monotonic() < end:
    before = probe.audioBytes
    probe.pump(min(10, max(0.1, end - time.monotonic())))
    meter = "" if not probe.smeter or probe.smeter <= 0 else ", meter %.1f dB" % (10 * math.log10(probe.smeter))
    probe.say("audio: %d bytes in the last stretch, %d frames in all%s" % (probe.audioBytes - before, probe.audio, meter))

if RESTORE and PROFILE and previous in names and "%s|%s" % (probe.config.get("sdr_id"), probe.config.get("profile_id")) != previous:
    probe.select(previous)
    probe.say("back on profile: %s" % names[previous])
probe.sock.sendall(frame(8, struct.pack("!H", 1000)))
