"""Turns a recorded channel into what a decoder is fed. python3 channel_demod.py IN.cf32 OUT.raw GAIN [nodc]"""
import sys, threading, time
from pycsdr.modules import Buffer, FmDemod, DcBlock, Gain, Limit, Convert
from pycsdr.types import Format
src, dst, gain = sys.argv[1], sys.argv[2], float(sys.argv[3])
stages = [FmDemod()] + ([] if "nodc" in sys.argv else [DcBlock()]) + [Gain(Format.FLOAT, gain), Limit(Format.FLOAT), Convert(Format.FLOAT, Format.SHORT)]
inp = Buffer(Format.COMPLEX_FLOAT)
stages[0].setReader(inp.getReader())
bufs = []
for a, b in zip(stages, stages[1:]):
    bufs.append(Buffer(a.getOutputFormat())); a.setWriter(bufs[-1]); b.setReader(bufs[-1].getReader())
out = Buffer(Format.SHORT); stages[-1].setWriter(out); reader = out.getReader()
data = open(src, "rb").read()
def feed():
    # no faster than the stages take it: a buffer that is overrun drops what it held
    for i in range(0, len(data), 8192):
        inp.write(data[i:i + 8192]); time.sleep(0.002)
    time.sleep(1)
    reader.stop()
threading.Thread(target=feed, daemon=True).start()
with open(dst, "wb") as f:
    while True:
        chunk = reader.read()
        if chunk is None: break
        f.write(bytes(chunk))
