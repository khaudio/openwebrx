"""How clean is a four-level FSK signal in a recorded channel? python3 fsk_eye.py IN.cf32 SAMPLES_PER_SYMBOL"""
import array, cmath, math, sys
a = array.array("f", open(sys.argv[1], "rb").read())
sps = int(sys.argv[2])
x = [complex(a[i], a[i + 1]) for i in range(0, len(a) - 1, 2)]
x = x[48000:48000 * 6]
# frequency at every sample, in Hz
f = [cmath.phase(x[n] * x[n - 1].conjugate()) * 48000 / (2 * math.pi) for n in range(1, len(x))]
best = None
for t0 in range(sps):
    # the mean over one symbol, which is what a simple receiver decides on
    sym = [sum(f[i:i + sps]) / sps for i in range(t0, len(f) - sps, sps)]
    mean = sum(sym) / len(sym)
    sym = [s - mean for s in sym]
    s = sorted(abs(v) for v in sym)
    outer = s[int(len(s) * 0.75)]            # half of the symbols are the outer two levels
    step = outer / 1.5                       # levels at +-0.5 and +-1.5 steps
    err = 0.0
    for v in sym:
        level = min((-1.5, -0.5, 0.5, 1.5), key=lambda l: abs(v / step - l))
        err += (v / step - level) ** 2
    rms = math.sqrt(err / len(sym))
    if best is None or rms < best[0]:
        best = (rms, t0, step, mean, len(sym))
rms, t0, step, mean, n = best
print("%d symbols. Outer levels at +-%.0f Hz, center %+.0f Hz. Spread around the four levels: %.0f%% of the distance between them (a decision goes wrong beyond 50%%; a clean signal has under 15%%)." % (n, step * 1.5, mean, rms * 100))
