"""
One stream of audio out of several that come and go.

Each source is a decoder on a channel of its own. It puts out audio while there is a call on its
channel and nothing in between, and what it puts out comes in pieces: a quarter of a second at
once, then nothing for a while. The listener gets one stream, in which every call that is under
way can be heard, at the pace at which it was spoken.

Each source can be given a gain of its own. Two things can be done to the sum, as a mixer for many
microphones does them: it can be turned down by how many are talking at once, so that it stays as
loud as one of them, and it can be kept below a ceiling by a limiter that sees what is coming.

Nothing in here needs the DSP library, so that it can be tested without one.
"""

from array import array
from threading import Condition
import math
import sys
import time

FULL = 32767


class AudioMixer:
    """
    Sources hand in audio as it comes (feed). Every `tick` seconds the mixer takes that much audio
    from every source that is playing and adds it up (mix). A source starts to play when it has
    `lead` seconds waiting, so that a piece that comes late does not make a gap, and stops when it
    has run dry.

    - A source has a gain (setGain), 1 unless it is given another; 0 leaves it out.
    - With `auto`, the sum is turned down by 3 dB for every doubling of the sources that are in it
      at the moment: two voices that have nothing to do with each other are 3 dB louder than one.
      It is how many are talking that counts, not how many could.
    - With `limit`, in dB below full scale, the sum does not go over that. The limiter holds a
      tick back, so that it knows what is coming and is down before it comes, and lets go slowly.
      Without it the sum is cut off at full scale, and goes out at once.

    Audio is 16 bit, one channel, `rate` samples per second, least significant byte first.
    """

    # how long the limiter takes to let go of all it can hold back, in seconds
    RELEASE = 0.5

    def __init__(self, rate: int = 8000, tick: float = 0.02, lead: float = 0.2, most: float = 2.0,
                 auto: bool = False, limit: float = None):
        self.rate = rate
        self.tick = tick
        self.perTick = int(rate * tick) * 2
        self.lead = int(rate * lead) * 2
        # more than this waiting means that nobody takes it: the oldest goes
        self.most = int(rate * most) * 2
        self.waiting = {}
        self.playing = set()
        self.condition = Condition()
        self.running = True
        self.gains = {}
        self.auto = auto
        self.limit = limit
        # what the sum is turned down to for how many are talking, at the end of the last tick
        self.share = 1.0
        # the tick the limiter holds back, with what it has to be turned down to: (samples, gain)
        self.held = None
        # what the limiter had turned the sum down to at the end of the last tick that went out
        self.limiting = 1.0
        # for meters: how loud each source was in the last tick, after its gain, and how loud what
        # went out was, of full scale; and by how many dB the limiter had it down
        self.peaks = {}
        self.outPeak = 0.0
        self.reduction = 0.0
        # the most of each since somebody last took a look (takeMeters)
        self.most_seen = [{}, 0.0, 0.0]

    def setGain(self, source, gain: float) -> None:
        with self.condition:
            if gain == 1.0:
                self.gains.pop(source, None)
            else:
                self.gains[source] = max(0.0, float(gain))

    def setAuto(self, auto: bool) -> None:
        self.auto = bool(auto)

    def setLimit(self, limit) -> None:
        self.limit = None if limit is None else min(0.0, float(limit))

    def meters(self):
        """How loud each source and the sum were in the last tick (of full scale), and the limiter's reduction in dB."""
        return dict(self.peaks), self.outPeak, self.reduction

    def takeMeters(self):
        """
        The most each source, the sum and the limiter's reduction were at since this was last asked:
        a meter that is looked at five times a second shows what was loudest in between.
        """
        seen, self.most_seen = self.most_seen, [{}, 0.0, 0.0]
        return seen[0], seen[1], seen[2]

    def _seen(self):
        seen = self.most_seen
        for source, peak in self.peaks.items():
            if peak > seen[0].get(source, 0.0):
                seen[0][source] = peak
        seen[1] = max(seen[1], self.outPeak)
        seen[2] = max(seen[2], self.reduction)

    def feed(self, source, data: bytes) -> None:
        with self.condition:
            queue = self.waiting.setdefault(source, bytearray())
            queue += data
            if len(queue) > self.most:
                del queue[:len(queue) - self.most]
            if source not in self.playing and len(queue) >= self.lead:
                self.playing.add(source)
                self.condition.notify_all()

    @staticmethod
    def _peak(samples) -> int:
        return max(max(samples), -min(samples)) if len(samples) else 0

    def mix(self):
        """One tick of what is playing, added up. None if there is nothing to put out."""
        pieces = []
        with self.condition:
            for source in list(self.playing):
                queue = self.waiting[source]
                # whole samples only: half of one stays for the next time
                usable = min(len(queue), self.perTick)
                usable -= usable % 2
                piece = bytes(queue[:usable])
                del queue[:usable]
                if len(queue) < 2:
                    # run dry: the next that comes waits for its lead again
                    self.playing.discard(source)
                if piece:
                    pieces.append((source, piece))
            gains = dict(self.gains)
        count = self.perTick // 2
        if not pieces:
            self.peaks = {}
            data = self._out(None)
            self._seen()
            return data

        total = None
        peaks = {}
        talking = 0
        for source, piece in pieces:
            samples = array("h", piece[:len(piece) - len(piece) % 2])
            if sys.byteorder != "little":
                samples.byteswap()
            gain = gains.get(source, 1.0)
            if gain <= 0:
                peaks[source] = 0.0
                continue
            talking += 1
            peaks[source] = min(1.0, self._peak(samples) * gain / FULL)
            if total is None and gain == 1.0 and len(samples) == count:
                # the only one so far, as it is: nothing to work out
                total = samples
                continue
            if total is None:
                total = [0] * count
            elif isinstance(total, array):
                total = list(total)
            if gain == 1.0:
                for i, sample in enumerate(samples):
                    total[i] += sample
            else:
                for i, sample in enumerate(samples):
                    total[i] += int(sample * gain)
        self.peaks = peaks
        if total is None:
            # all of them left out: that is nothing, not silence that somebody would have to be sent
            data = self._out(None)
            self._seen()
            return data

        share = 1.0 / math.sqrt(talking) if self.auto and talking > 1 else 1.0
        if share != 1.0 or self.share != 1.0:
            # from where it was to where it is to be, over the tick: no step that could be heard
            start = self.share
            step = (share - start) / count
            total = [int(sample * (start + step * (i + 1))) for i, sample in enumerate(total)]
            self.share = share
        data = self._out(total)
        self._seen()
        return data

    def _out(self, total):
        """What goes out now that this tick has been added up: itself, or, with a limiter, the one before it."""
        limit = self.limit
        if limit is None:
            if total is None:
                return None
            result = total if isinstance(total, array) else array("h", [max(-32768, min(FULL, v)) for v in total])
            self.outPeak, self.reduction = min(1.0, self._peak(result) / FULL), 0.0
            return self._bytes(result)

        # by how much this tick has to be down not to go over the ceiling
        ceiling = FULL * 10 ** (limit / 20)
        peak = self._peak(total) if total is not None else 0
        needs = min(1.0, ceiling / peak) if peak > 0 else 1.0
        held = self.held
        self.held = (total, needs) if total is not None else None
        if held is None:
            if total is None:
                # nothing going on: begin afresh when something does
                self.limiting = self.share = 1.0
                self.outPeak = self.reduction = 0.0
            return None
        samples, own = held
        # Down far enough for this tick all the way through it, and at its end far enough for the next:
        # that is what the tick is held back for. Up again only slowly.
        start = min(self.limiting, own)
        end = min(own, needs, start + self.tick / self.RELEASE)
        self.limiting = end
        if start == 1.0 and end == 1.0:
            result = samples if isinstance(samples, array) else array("h", samples)
        else:
            step = (end - start) / len(samples)
            result = array("h", [
                max(-32768, min(FULL, int(sample * (start + step * (i + 1))))) for i, sample in enumerate(samples)
            ])
        self.outPeak = min(1.0, self._peak(result) / FULL)
        self.reduction = -20 * math.log10(min(start, end)) if min(start, end) < 1.0 else 0.0
        return self._bytes(result)

    @staticmethod
    def _bytes(samples) -> bytes:
        if sys.byteorder != "little":
            samples = array("h", samples)
            samples.byteswap()
        return samples.tobytes()

    def run(self, write) -> None:
        """Hands what is mixed to `write`, at the pace of the audio, until stop() is called."""
        due = None
        while self.running:
            with self.condition:
                while self.running and not self.playing and self.held is None:
                    # nothing to do until a source has enough to begin with
                    self.condition.wait(1)
                    due = None
            if not self.running:
                break
            now = time.monotonic()
            if due is None:
                due = now
            if due > now:
                time.sleep(due - now)
            data = self.mix()
            if data is not None:
                write(data)
            due += self.tick
            if due < time.monotonic() - 0.5:
                # held up for long: do not try to catch up by rushing
                due = None

    def stop(self) -> None:
        with self.condition:
            self.running = False
            self.condition.notify_all()
