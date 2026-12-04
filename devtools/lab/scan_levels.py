"""Runs the receiver's spectrum watch next to the receiver and prints what it measures for the channels given.
For checking what the scanner (owrx/scanner.py) has to go by.

PYTHONPATH=. python3 devtools/lab/scan_levels.py CENTER_HZ RATE SECONDS MHZ[,MHZ...]
(in the directory of the receiver, while the SDR runs. Without PYTHONPATH a script that lies somewhere
else gets the receiver that is installed as a package, not this one.)"""
import re, subprocess, sys, time
from pycsdr.modules import Buffer, TcpSource
from pycsdr.types import Format
from csdr.module.spectrum import SpectrumWatch
from owrx.scanner import ChannelPowers, fftSizeFor, parseChannels

center, rate, seconds = int(float(sys.argv[1])), int(float(sys.argv[2])), float(sys.argv[3])
channels = parseChannels(sys.argv[4])
port = None
for line in subprocess.run(["ps", "-eo", "args"], stdout=subprocess.PIPE, universal_newlines=True).stdout.splitlines():
    if "_connector" in line and " -p " in line:
        port = int(dict(re.findall(r" -([a-z]) (\S+)", line))["p"])
source = TcpSource(port, Format.COMPLEX_FLOAT)
iq = Buffer(Format.COMPLEX_FLOAT)
source.setWriter(iq)
size = fftSizeFor(rate)
powers = ChannelPowers(channels, center, rate, size)
print("size", size, "bins", powers.bins)
frames = []
watch = SpectrumWatch(rate, size, 10, lambda spectrum: frames.append((time.monotonic(), powers.measure(spectrum), min(spectrum), max(spectrum))))
watch.setReader(iq.getReader())
time.sleep(seconds)
watch.stop(); source.stop()
print("spectra in %.0f s: %d" % (seconds, len(frames)))
if frames:
    print("range of one spectrum: %.1f to %.1f dB" % (frames[-1][2], frames[-1][3]))
    for channel in channels:
        values = sorted(f[1].get(channel, float("nan")) for f in frames)
        print("%.5f MHz: lowest %.1f, middle %.1f, highest %.1f dB over noise; over 8 dB in %d of %d" % (
            channel / 1e6, values[0], values[len(values) // 2], values[-1], sum(1 for v in values if v >= 8), len(values)))
