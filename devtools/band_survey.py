"""Lists what is on the air in the band the SDR is receiving right now: frequency, width and level of
every signal that stands out of the noise. For finding the channels of a system before pointing a
decoder at them.

Run it on the machine the receiver runs on, from the directory of the receiver, while somebody is
listening (the SDR is stopped when nobody is):

    python3 devtools/band_survey.py [SECONDS] [DB_ABOVE_NOISE] [CENTER_HZ SAMPLE_RATE]

It reads the same stream of samples the receiver reads, next to it, and changes nothing.

Give it the center frequency and sample rate of the profile that is active (the receiver page shows
them, and so does ws_trunk_probe.py). Without them it takes what the SDR was started with, which is
no longer true once somebody has switched profiles: the SDR is then retuned, not restarted.
"""
import re
import struct
import subprocess
import sys
import time

from pycsdr.modules import Buffer, Fft, FftSwap, LogAveragePower, TcpSource
from pycsdr.types import Format

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 5
threshold = float(sys.argv[2]) if len(sys.argv) > 2 else 8

# the program that talks to the SDR says on its command line what it is tuned to and where it serves samples
connectors = subprocess.run(["ps", "-eo", "args"], stdout=subprocess.PIPE, universal_newlines=True).stdout
found = None
for line in connectors.splitlines():
    if "_connector" in line and " -p " in line:
        values = dict(re.findall(r" -([a-z]) (\S+)", line))
        if {"s", "f", "p"} <= set(values):
            found = values
if found is None:
    sys.exit("no SDR is running. It runs while somebody listens.")
rate, center, port = int(found["s"]), int(float(found["f"])), int(found["p"])
if len(sys.argv) > 4:
    center, rate = int(float(sys.argv[3])), int(float(sys.argv[4]))

SIZE = 32768
AVERAGES = 20
source = TcpSource(port, Format.COMPLEX_FLOAT)
samples = Buffer(Format.COMPLEX_FLOAT)
source.setWriter(samples)
fft = Fft(size=SIZE, every_n_samples=SIZE * 2)
power = LogAveragePower(add_db=0, fft_size=SIZE, avg_number=AVERAGES)
swap = FftSwap(fft_size=SIZE)
stages = [fft, power, swap]
fft.setReader(samples.getReader())
buffers = []
for a, b in zip(stages, stages[1:]):
    buffers.append(Buffer(a.getOutputFormat()))
    a.setWriter(buffers[-1])
    b.setReader(buffers[-1].getReader())
out = Buffer(Format.FLOAT)
swap.setWriter(out)
reader = out.getReader()

# the strongest each bin gets, over the time asked for: what transmits now and then counts as well
best = [-999.0] * SIZE
data = b""
frames = 0
end = time.monotonic() + seconds
while time.monotonic() < end or frames == 0:
    chunk = reader.read()
    if chunk is None:
        break
    data += bytes(chunk)
    while len(data) >= SIZE * 4:
        frame = struct.unpack("%df" % SIZE, data[:SIZE * 4])
        data = data[SIZE * 4:]
        frames += 1
        best = [a if a > b else b for a, b in zip(best, frame)]
source.stop()

floor = sorted(best)[SIZE // 2]
width = rate / SIZE
signals = []
current = None
for i, level in enumerate(best):
    # not the spike every SDR has in the middle of what it receives
    if level > floor + threshold and abs(i - SIZE // 2) > 2:
        if current is not None and i - current[-1][0] <= max(1, int(1500 / width)):
            current.append((i, level))
        else:
            current = [(i, level)]
            signals.append(current)

print("SDR at %.4f MHz, %.1f MHz wide. Noise at %.1f dB. %d spectra over %.0f s, %.0f Hz per bin." % (
    center / 1e6, rate / 1e6, floor, frames, seconds, width))
print("Signals more than %.0f dB above the noise:" % threshold)
for signal in signals:
    low, high = signal[0][0], signal[-1][0]
    span = (high - low + 1) * width
    if span < 2000:
        continue
    # the middle of what it occupies
    middle = center + ((low + high + 1) / 2 - SIZE / 2) * width
    peak = max(level for _, level in signal)
    print("  %10.4f MHz  %5.1f kHz wide  %+5.1f dB over noise" % (middle / 1e6, span / 1e3, peak - floor))
