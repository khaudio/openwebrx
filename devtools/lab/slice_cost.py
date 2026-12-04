"""What several FM channels cost when they share a slice of the band: the band is shifted and decimated
once per slice, and the channels are cut out of the slice. Run it next to the receiver and look at
the load with cpu_sample.sh.

PYTHONPATH=. python3 devtools/lab/slice_cost.py RATE SLICES CHANNELS_PER_SLICE SECONDS   (while the SDR runs)"""
import re, subprocess, sys, threading, time
from pycsdr.modules import Buffer, TcpSource, Shift, FirDecimate
from pycsdr.types import Format, AgcProfile
from csdr.chain.selector import Selector
from csdr.chain.analog import NFm

rate, slices, per, seconds = int(float(sys.argv[1])), int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
SLICE = 250000
port = None
for line in subprocess.run(["ps", "-eo", "args"], stdout=subprocess.PIPE, universal_newlines=True).stdout.splitlines():
    if "_connector" in line and " -p " in line:
        port = int(dict(re.findall(r" -([a-z]) (\S+)", line))["p"])
source = TcpSource(port, Format.COMPLEX_FLOAT)
iq = Buffer(Format.COMPLEX_FLOAT)
source.setWriter(iq)
keep, count = [], [0]

def drain(reader):
    while True:
        data = reader.read()
        if data is None:
            break
        count[0] += len(data)

for s in range(slices):
    shift = Shift(0.1 * (s + 1))
    shift.setReader(iq.getReader())
    shifted = Buffer(Format.COMPLEX_FLOAT)
    shift.setWriter(shifted)
    decimation = rate // SLICE
    decimate = FirDecimate(decimation, 0.15 * (SLICE / rate))
    decimate.setReader(shifted.getReader())
    narrow = Buffer(Format.COMPLEX_FLOAT)
    decimate.setWriter(narrow)
    keep += [shift, shifted, decimate, narrow]
    for c in range(per):
        selector = Selector(rate // decimation, 12000, withSquelch=True)
        selector.setFrequencyOffset(int((c - per / 2) * 12500))
        selector.setBandpass(-4000, 4000)
        selector.setSquelchLevel(-150)     # open all the time: the most it can cost
        selector.setReader(narrow.getReader())
        channel = Buffer(Format.COMPLEX_FLOAT)
        selector.setWriter(channel)
        demodulator = NFm(12000, AgcProfile.SLOW)
        demodulator.setReader(channel.getReader())
        audio = Buffer(demodulator.getOutputFormat())
        demodulator.setWriter(audio)
        threading.Thread(target=drain, args=(audio.getReader(),), daemon=True).start()
        keep += [selector, channel, demodulator, audio]
print("running %d slices of %d kHz with %d channels each" % (slices, SLICE // 1000, per), flush=True)
time.sleep(seconds)
print("audio produced: %d bytes, which is %.1f channels of 12 kHz 16 bit over %.0f s" % (count[0], count[0] / 24000 / seconds, seconds))
