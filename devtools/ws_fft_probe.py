"""Records the waterfall lines a receiver sends and says what the noise floor does between them.

Usage: python ws_fft_probe.py HOST PORT [LINES] [--save FILE.npy-like]
  LINES is how many waterfall lines to collect (120 unless given).

It attaches as a listener the way a page does, with the squelch shut so that no audio is asked for,
and decodes the lines (IMA ADPCM, reset per line, as the page does). It changes nothing: no profile,
no frequency, no gain, and it sets no global setting.

What it says:
  - what the line looks like: how many bins, and the median level of each decile of the band
  - how much a bin moves from line to line (the noise of the measurement itself)
  - whether what is left after the median line is taken away has a shape that MOVES sideways: the
    lines are smoothed into 64 blocks, each line is compared with the one before it at every shift,
    and the shift that fits best is reported. A pattern that stands still gives 0 almost every time;
    one that drifts gives the same sign again and again.
  - the same for lines in a shuffled order, as a control: that is what "no pattern" looks like here.
"""
import base64, json, math, os, random, socket, struct, sys, time

host, port = sys.argv[1], int(sys.argv[2])
LINES = int(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else 120
PAD = 10  # COMPRESS_FFT_PAD_N in the page

INDEX_TABLE = [-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8]
STEP_TABLE = [
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45,
    50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307,
    337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552,
    1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484,
    7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385,
    24623, 27086, 29794, 32767,
]


def decode_adpcm(data):
    """One line, the way the page decodes it: state reset, pad skipped, hundredths of a dB."""
    predictor, index = 0, 0
    out = []
    for byte in data:
        for nibble in (byte & 0x0F, (byte >> 4) & 0x0F):
            step = STEP_TABLE[index]
            diff = step >> 3
            if nibble & 1:
                diff += step >> 2
            if nibble & 2:
                diff += step >> 1
            if nibble & 4:
                diff += step
            predictor += -diff if nibble & 8 else diff
            predictor = max(-32768, min(32767, predictor))
            index = max(0, min(len(STEP_TABLE) - 1, index + INDEX_TABLE[nibble]))
            out.append(predictor)
    return [v / 100.0 for v in out[PAD:]]


def frame(opcode, payload=b""):
    if isinstance(payload, str):
        payload = payload.encode()
    mask = os.urandom(4)
    n = len(payload)
    if n < 126:
        head = bytes([0x80 | opcode, 0x80 | n])
    elif n < 65536:
        head = bytes([0x80 | opcode, 0x80 | 126]) + struct.pack("!H", n)
    else:
        head = bytes([0x80 | opcode, 0x80 | 127]) + struct.pack("!Q", n)
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return head + mask + masked


class Listener:
    def __init__(self):
        self.buffer = bytearray()
        self.config = {}
        self.modes = None
        self.lines = []
        self.closed = None
        self.compression = None
        self.sock = socket.create_connection((host, port), timeout=10)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((
            "GET /ws/ HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: fft-probe\r\n\r\n"
            % (host, port, key)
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
            data = self.sock.recv(1 << 20)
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
            self.handle(opcode, payload)

    def handle(self, opcode, payload):
        if opcode == 2 and payload and payload[0] == 1:
            if self.compression == "adpcm":
                self.lines.append(decode_adpcm(payload[1:]))
            else:
                n = (len(payload) - 1) // 4
                self.lines.append(list(struct.unpack_from("<%df" % n, payload, 1)))
        elif opcode == 1:
            text = payload.decode("utf-8", "replace")
            if text.startswith("{"):
                message = json.loads(text)
                if message.get("type") == "config":
                    self.config.update(message["value"])
                    self.compression = self.config.get("fft_compression", self.compression)
                elif message.get("type") == "modes":
                    self.modes = message["value"]
        elif opcode == 9:
            self.sock.sendall(frame(10, payload))
        elif opcode == 8:
            self.closed = "close frame"

    def start(self):
        mod = self.config.get("start_mod") or "nfm"
        mode = next((m for m in (self.modes or []) if m.get("modulation") == mod), {})
        bandpass = mode.get("bandpass") or {"low_cut": -4000, "high_cut": 4000}
        self.send({"type": "dspcontrol", "params": {
            "low_cut": bandpass.get("low_cut"), "high_cut": bandpass.get("high_cut"),
            "offset_freq": self.config.get("start_offset_freq", 0), "mod": mod,
            "dmr_filter": 3, "audio_service_id": 0, "squelch_level": 0, "secondary_mod": False,
        }})
        self.send({"type": "dspcontrol", "action": "start"})


def median(values):
    s = sorted(values)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def smooth(line, blocks):
    """The line as a few blocks, each the mean of its bins: what a wide view of it shows."""
    per = len(line) // blocks
    return [sum(line[i * per:(i + 1) * per]) / per for i in range(blocks)]


def best_shift(a, b, most):
    """The shift of b against a that fits best, and how well, over the shifts up to `most`."""
    n = len(a)
    am = sum(a) / n
    bm = sum(b) / n
    best, where = None, 0
    for shift in range(-most, most + 1):
        num = 0.0
        count = 0
        for i in range(n):
            j = i + shift
            if 0 <= j < n:
                num += (a[i] - am) * (b[j] - bm)
                count += 1
        if count:
            num /= count
            if best is None or num > best:
                best, where = num, shift
    return where, best


listener = Listener()
deadline = time.monotonic() + 30
while not (listener.modes and listener.config.get("center_freq")) and time.monotonic() < deadline and not listener.closed:
    listener.pump()
if listener.closed:
    sys.exit("the receiver closed the connection: %s" % listener.closed)
listener.start()

print("band %.4f MHz, %.1f MHz wide, %d bins asked for, %s, %d lines a second"
      % (listener.config.get("center_freq", 0) / 1e6, listener.config.get("samp_rate", 0) / 1e6,
         listener.config.get("fft_size", 0), listener.compression, listener.config.get("fft_fps", 0)))

start = time.monotonic()
while len(listener.lines) < LINES and time.monotonic() - start < 60 and not listener.closed:
    listener.pump()
lines = [l for l in listener.lines if len(l) == len(listener.lines[-1])]
print("%d lines of %d bins in %.1f s" % (len(lines), len(lines[0]) if lines else 0, time.monotonic() - start))
if len(lines) < 20:
    sys.exit("not enough lines")

SAVE = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--save=")), None)
if SAVE:
    with open(SAVE, "wb") as f:
        f.write(struct.pack("<II", len(lines), len(lines[0])))
        for l in lines:
            f.write(struct.pack("<%df" % len(l), *l))
    print("saved %d lines to %s" % (len(lines), SAVE))

bins = len(lines[0])
# the line as it stands still: what is there all the time (the filter's shape, the signals)
still = [median([l[i] for l in lines]) for i in range(bins)]
print("the band, by tenths, median level: %s"
      % " ".join("%.0f" % median(still[i * bins // 10:(i + 1) * bins // 10]) for i in range(10)))

# how much one bin moves from line to line
moves = []
for i in range(0, bins, max(1, bins // 200)):
    column = [l[i] for l in lines]
    mean = sum(column) / len(column)
    moves.append(math.sqrt(sum((v - mean) ** 2 for v in column) / len(column)))
print("a bin moves by %.2f dB from line to line (the measurement's own noise)" % (sum(moves) / len(moves)))

# what is left when the standing line is taken away, as 64 blocks: the shape of a wide view
BLOCKS = 64
rest = [smooth([l[i] - still[i] for i in range(bins)], BLOCKS) for l in lines]
swing = []
for r in rest:
    swing.append(max(r) - min(r))
print("over %d blocks, what is left swings by %.2f dB within a line" % (BLOCKS, sum(swing) / len(swing)))

# How much of what is left is the same in a later line, and how much is new in every line. A
# shape that is really on the air stays for a while; one that the coding or the measurement makes
# is new every time. Reported as how alike two lines are (1 is the same shape, 0 is nothing in
# common), for lines that are 1, 2, 5, 20 and 50 apart.
def alike(a, b):
    n = len(a)
    am, bm = sum(a) / n, sum(b) / n
    num = sum((a[i] - am) * (b[i] - bm) for i in range(n))
    da = math.sqrt(sum((v - am) ** 2 for v in a))
    db = math.sqrt(sum((v - bm) ** 2 for v in b))
    return num / (da * db) if da and db else 0.0


# Where in the band the humps are, and whether they grow when something strong is on the air:
# that is what tells a front end that is being driven too hard from weather of its own.
tenth = BLOCKS // 10
for i in range(10):
    block = [r[i * tenth:(i + 1) * tenth] for r in rest]
    flat = [v for row in block for v in row]
    mean = sum(flat) / len(flat)
    print("  tenth %d of the band: the humps are %.2f dB"
          % (i + 1, math.sqrt(sum((v - mean) ** 2 for v in flat) / len(flat))), end="\n" if i == 9 else "")
    if i != 9:
        print("", end="")


def spread(values):
    m = sum(values) / len(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / len(values))


# A block that holds a signal deviates from the standing line by itself, so it would say that the
# humps grow with the signal whether or not anything else does. The blocks that ever carry
# something strong are left out, and what is asked of the rest is whether the quiet parts of the
# band lift while something strong is on the air.
floor = median(still)
busy = set()
for b in range(BLOCKS):
    per = bins // BLOCKS
    hottest = max(max(l[b * per:(b + 1) * per]) for l in lines)
    if hottest > floor + 6 or median(still[b * per:(b + 1) * per]) > floor + 2:
        busy.add(b)
quiet = [b for b in range(BLOCKS) if b not in busy]
print("%d of %d blocks carry something strong at some point; the other %d are the quiet band"
      % (len(busy), BLOCKS, len(quiet)))
loud = [max(l) for l in lines]
if quiet:
    size = [spread([r[b] for b in quiet]) for r in rest]
    level = [sum(r[b] for b in quiet) / len(quiet) for r in rest]
    print("in the quiet band only: the humps are %.2f dB, they grow with the loudest thing by %+.2f,"
          " and the level of the quiet band follows it by %+.2f"
          % (sum(size) / len(size), alike(size, loud), alike(level, loud)))

print("how alike what is left is, in lines that are N apart:")
for gap in (1, 2, 5, 20, 50):
    pairs = [alike(rest[i], rest[i + gap]) for i in range(len(rest) - gap)]
    if pairs:
        shifted = [best_shift(rest[i], rest[i + gap], 12)[0] for i in range(0, len(rest) - gap, 3)]
        print("  %2d apart (%4.2f s): alike %+.2f, best shift %+5.2f blocks (%+6.1f kHz)"
              % (gap, gap / 20.0, sum(pairs) / len(pairs), sum(shifted) / len(shifted),
                 sum(shifted) / len(shifted) * listener.config.get("samp_rate", 0) / 1e3 / BLOCKS))

MOST = 8
shifts = [best_shift(rest[i - 1], rest[i], MOST)[0] for i in range(1, len(rest))]
order = list(range(len(rest)))
random.seed(1)
random.shuffle(order)
control = [best_shift(rest[order[i - 1]], rest[order[i]], MOST)[0] for i in range(1, len(order))]


def tell(name, values):
    zero = sum(1 for v in values if v == 0) * 100.0 / len(values)
    mean = sum(values) / len(values)
    same = sum(1 for i in range(1, len(values)) if values[i] * values[i - 1] > 0) * 100.0 / max(1, len(values) - 1)
    print("%-22s best shift: 0 in %3.0f%% of them, mean %+5.2f blocks, the same sign twice running %3.0f%%"
          % (name, zero, mean, same))


tell("one line to the next", shifts)
tell("lines shuffled", control)
print("blocks: %d bins each, %.1f kHz" % (bins // BLOCKS, listener.config.get("samp_rate", 0) / 1e3 / BLOCKS))
