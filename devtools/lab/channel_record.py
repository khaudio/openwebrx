"""Records one channel as the receiver's selector cuts it out: complex float, 48 kHz.
python3 channel_record.py FREQ_HZ SECONDS OUT.cf32 [HALF_WIDTH_HZ]   (run in the directory the receiver runs from, while the SDR runs)"""
import re, subprocess, sys
from pycsdr.modules import Buffer, TcpSource
from pycsdr.types import Format
from csdr.chain.selector import Selector

frequency, seconds, path = int(float(sys.argv[1])), float(sys.argv[2]), sys.argv[3]
half = int(sys.argv[4]) if len(sys.argv) > 4 else 6250
found = None
for line in subprocess.run(["ps", "-eo", "args"], stdout=subprocess.PIPE, universal_newlines=True).stdout.splitlines():
    if "_connector" in line and " -p " in line:
        found = dict(re.findall(r" -([a-z]) (\S+)", line))
rate, center, port = int(found["s"]), int(float(found["f"])), int(found["p"])
import os
center, rate = int(os.environ.get("CENTER", center)), int(os.environ.get("RATE", rate))
source = TcpSource(port, Format.COMPLEX_FLOAT)
iq = Buffer(Format.COMPLEX_FLOAT)
source.setWriter(iq)
selector = Selector(rate, 48000, withSquelch=False)
selector.setFrequencyOffset(frequency - center)
selector.setBandpass(-half, half)
selector.setReader(iq.getReader())
out = Buffer(Format.COMPLEX_FLOAT)
selector.setWriter(out)
reader = out.getReader()
want, got = int(seconds * 48000 * 8), 0
with open(path, "wb") as f:
    while got < want:
        chunk = reader.read()
        if chunk is None:
            break
        f.write(bytes(chunk)); got += len(chunk)
source.stop()
print("recorded %d bytes of %.5f MHz, +-%d Hz" % (got, frequency / 1e6, half))
