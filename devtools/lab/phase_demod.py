"""Phase difference over DELAY samples, in place of what an FM discriminator gives.
python3 phase_demod.py IN.cf32 OUT.raw DELAY SCALE"""
import array, cmath, math, sys
src, dst, delay, scale = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4])
a = array.array("f", open(src, "rb").read())
x = [complex(a[i], a[i + 1]) for i in range(0, len(a) - 1, 2)]
out = array.array("h", [0] * len(x))
k = scale * 32767 / math.pi
for n in range(delay, len(x)):
    v = int(cmath.phase(x[n] * x[n - delay].conjugate()) * k)
    out[n] = 32767 if v > 32767 else -32767 if v < -32767 else v
open(dst, "wb").write(out.tobytes())
