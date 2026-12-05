"""What the stages of cutting a slice out of a band cost, each on its own, at the pace of a real SDR.

python3 stage_cost.py [RATE] [SECONDS]"""
import random, resource, sys, threading, time
from array import array
from pycsdr.modules import Buffer, Shift, FirDecimate
from pycsdr.types import Format

rate = int(float(sys.argv[1])) if len(sys.argv) > 1 else 8000000
seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 4.0
TICK = 0.02
random.seed(1)
chunk = array("f", [random.gauss(0, 0.05) for _ in range(int(rate * TICK) * 2)]).tobytes()


def cpu():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return usage.ru_utime + usage.ru_stime


def drain(reader):
    while reader.read() is not None:
        pass


def measure(name, build):
    source = Buffer(Format.COMPLEX_FLOAT)
    modules = build(source)
    readers = []
    last = modules[-1] if modules else None
    if last is not None:
        out = Buffer(Format.COMPLEX_FLOAT)
        last.setWriter(out)
        reader = out.getReader()
    else:
        reader = source.getReader()
    readers.append(reader)
    thread = threading.Thread(target=drain, args=(reader,), daemon=True)
    thread.start()
    begin, used = time.monotonic(), cpu()
    due = begin
    while time.monotonic() - begin < seconds:
        source.write(chunk)
        due += TICK
        wait = due - time.monotonic()
        if wait > 0:
            time.sleep(wait)
    used = cpu() - used
    took = time.monotonic() - begin
    for module in modules:
        module.stop()
    reader.stop()
    print("%-34s %5.1f %% of a core" % (name, 100 * used / took), flush=True)
    return used / took


def chain(*workers):
    def build(source):
        reader = source.getReader()
        for index, worker in enumerate(workers):
            worker.setReader(reader)
            if index < len(workers) - 1:
                between = Buffer(Format.COMPLEX_FLOAT)
                worker.setWriter(between)
                reader = between.getReader()
        return list(workers)
    return build


print("at %.1f MS/s" % (rate / 1e6))
measure("feeding and reading only", lambda source: [])
measure("shift", chain(Shift(0.123)))
for decimation in (4, 32):
    for transition in (0.15, 0.3, 0.5):
        measure(
            "decimate by %d, transition %.2f" % (decimation, transition),
            chain(FirDecimate(decimation, transition / decimation, 0.5)),
        )
measure("shift, decimate by 32 (0.15)", chain(Shift(0.123), FirDecimate(32, 0.15 / 32, 0.5)))
measure("shift, decimate by 32 (0.50)", chain(Shift(0.123), FirDecimate(32, 0.5 / 32, 0.5)))
