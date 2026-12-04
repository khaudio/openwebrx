"""
One stream of audio out of several that come and go.

Each source is a decoder on a channel of its own. It puts out audio while there is a call on its
channel and nothing in between, and what it puts out comes in pieces: a quarter of a second at
once, then nothing for a while. The listener gets one stream, in which every call that is under
way can be heard, at the pace at which it was spoken.

Nothing in here needs the DSP library, so that it can be tested without one.
"""

from array import array
from threading import Condition
import sys
import time


class AudioMixer:
    """
    Sources hand in audio as it comes (feed). Every `tick` seconds the mixer takes that much audio
    from every source that is playing and adds it up (mix). A source starts to play when it has
    `lead` seconds waiting, so that a piece that comes late does not make a gap, and stops when it
    has run dry.

    Audio is 16 bit, one channel, `rate` samples per second, least significant byte first.
    """

    def __init__(self, rate: int = 8000, tick: float = 0.02, lead: float = 0.2, most: float = 2.0):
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

    def feed(self, source, data: bytes) -> None:
        with self.condition:
            queue = self.waiting.setdefault(source, bytearray())
            queue += data
            if len(queue) > self.most:
                del queue[:len(queue) - self.most]
            if source not in self.playing and len(queue) >= self.lead:
                self.playing.add(source)
                self.condition.notify_all()

    def mix(self):
        """One tick of what is playing, added up. None if nothing is."""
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
                    pieces.append(piece)
        if not pieces:
            return None
        if len(pieces) == 1 and len(pieces[0]) == self.perTick:
            return pieces[0]
        total = [0] * (self.perTick // 2)
        for piece in pieces:
            samples = array("h", piece[:len(piece) - len(piece) % 2])
            if sys.byteorder != "little":
                samples.byteswap()
            for i, sample in enumerate(samples):
                total[i] += sample
        result = array("h", [max(-32768, min(32767, value)) for value in total])
        if sys.byteorder != "little":
            result.byteswap()
        return result.tobytes()

    def run(self, write) -> None:
        """Hands what is mixed to `write`, at the pace of the audio, until stop() is called."""
        due = None
        while self.running:
            with self.condition:
                while self.running and not self.playing:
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
