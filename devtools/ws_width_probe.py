"""Listens in a mode at one frequency, with filters of several widths one after the other, and says
what the receiver's meter reads at each: on a channel with nobody on it, the noise, which grows with
the width of the filter by 10 log of the ratio, as long as the channel is taken wide enough for it.
From 8 to 16 kHz that is 3 dB where FM is taken at twice the audio rate (csdr.chain.demodulator.
WideIfChain), and 1.8 dB where it is cut off at 12 kHz. Also says which services the receiver says
there are in its band (owrx.widths), and how much audio arrives. Changes nothing for anybody else.

Usage: python ws_width_probe.py HOST PORT MOD FREQ_HZ WIDTH_HZ[,WIDTH_HZ...]
  for example: ws_width_probe.py HOST 8073 nfm 462612500 4000,8000,16000
"""
import base64, json, math, os, socket, struct, sys, time

host, port, mod, freq = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
widths = [int(w) for w in sys.argv[5].split(",")]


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
    "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: width-probe\r\n\r\n" % (host, port, base64.b64encode(os.urandom(16)).decode())
).encode())
response = b""
while not response.endswith(b"\r\n\r\n"):
    response += sock.recv(1)
sock.sendall(frame(1, "SERVER DE CLIENT client=openwebrx.js type=receiver"))
sock.sendall(frame(1, json.dumps({"type": "connectionproperties", "params": {"output_rate": 12000, "hd_output_rate": 48000}})))
sock.settimeout(0.1)

buffer = bytearray()
state = {"config": {}, "smeter": [], "widths": None, "audio": 0}


def handle(opcode, payload):
    if opcode == 2 and payload and payload[0] == 2:
        state["audio"] += len(payload) - 1
    elif opcode == 9:
        sock.sendall(frame(10, payload))
    elif opcode == 1 and payload.startswith(b"{"):
        message = json.loads(payload.decode("utf-8", "replace"))
        kind, value = message.get("type"), message.get("value")
        if kind == "config":
            state["config"].update(value)
        elif kind == "smeter":
            state["smeter"].append(value)
        elif kind == "widths":
            state["widths"] = value


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            data = sock.recv(65536)
        except socket.timeout:
            continue
        if not data:
            sys.exit("the server closed the connection")
        buffer.extend(data)
        while True:
            b = buffer
            if len(b) < 2:
                break
            n, off = b[1] & 0x7F, 2
            if n == 126:
                if len(b) < 4:
                    break
                (n,) = struct.unpack_from("!H", b, 2)
                off = 4
            elif n == 127:
                if len(b) < 10:
                    break
                (n,) = struct.unpack_from("!Q", b, 2)
                off = 10
            if len(b) < off + n:
                break
            opcode, payload = b[0] & 0x0F, bytes(b[off:off + n])
            del b[:off + n]
            handle(opcode, payload)


pump(3)
center = state["config"]["center_freq"]
print("the SDR is at %.3f MHz, %.1f MHz wide" % (center / 1e6, state["config"].get("samp_rate", 0) / 1e6))
if state["widths"] is not None:
    for w in state["widths"]:
        where = ("%d channels" % len(w["channels"])) if "channels" in w else ("%.4f to %.4f MHz" % (w["low"] / 1e6, w["high"] / 1e6))
        print("  service %-22s %-4s %6d Hz  %s" % (w["name"], w["mode"], w["width"], where))
else:
    print("the receiver said nothing of services")

first = True
for width in widths:
    params = {"low_cut": -width // 2, "high_cut": width // 2}
    if first:
        params.update({"offset_freq": freq - center, "mod": mod, "squelch_level": -150, "secondary_mod": False})
    sock.sendall(frame(1, json.dumps({"type": "dspcontrol", "params": params})))
    if first:
        sock.sendall(frame(1, json.dumps({"type": "dspcontrol", "action": "start"})))
        first = False
    pump(2)
    state["smeter"] = []
    state["audio"] = 0
    pump(4)
    readings = [v for v in state["smeter"] if v and v > 0]
    level = 10 * math.log10(sum(readings) / len(readings)) if readings else float("nan")
    print("%s %6d Hz: meter %.2f dB over %d readings; audio %d bytes a second" % (mod, width, level, len(readings), state["audio"] / 4))
sock.sendall(frame(8, struct.pack("!H", 1000)))
