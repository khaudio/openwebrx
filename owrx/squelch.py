"""
When to let a channel be heard, among several that are listened to at once.

One channel that is open with nobody on it is noise; twenty of them are unbearable. A listener to one
channel sets the level a signal has to reach by hand. For many channels the level can be found: most
of them are free most of the time, so what half of them are below is the noise, and a channel with
somebody on it stands out of that.

Nothing in here needs the DSP library, so that it can be tested without one.
"""

from collections import deque
from threading import Lock
import math
import time

# what a channel that has not been heard from, or has nothing at all on it, counts as, in dB
SILENCE = -200.0


def toDb(power: float) -> float:
    return 10 * math.log10(power) if power > 0 else SILENCE


class AutoSquelch:
    """
    Is told the power on each channel as it is measured (onPower), and says how much there has to be
    on a channel for it to be heard (threshold), in dB.

    - The noise is what half of the channels are below right now. It follows a change of the SDR's
      gain within one measurement, and does not care about the channels somebody is on.
    - A channel is heard if it is `MARGIN` above the noise.
    - A channel that was never lower than it is now for `WINDOW` seconds has a carrier on it that
      does not go away, and whatever that is, it is not somebody talking. Its own lowest counts as
      its noise then. This also ends a transmission that goes on for longer than that.
    - One channel on its own has nothing to be compared with but what it was like before.
    """

    MARGIN = 6.0
    WINDOW = 300.0
    # the lowest of a channel is kept for stretches of this many seconds
    STRETCH = 10.0

    def __init__(self, channels, clock=time.monotonic):
        self.channels = list(channels)
        self.clock = clock
        self.lock = Lock()
        self.levels = {}
        # for each channel the lowest it was in each stretch of time: (number of the stretch, dB)
        self.lowest = {channel: deque() for channel in self.channels}
        self.since = {}

    def onPower(self, channel, power: float) -> None:
        """What was measured on a channel just now, as the mean of the squares of its samples."""
        if channel not in self.lowest or not power > 0:
            # nothing at all is not a measurement: no samples, or a filter that has yet to fill
            return
        level = toDb(power)
        now = self.clock()
        stretch = int(now // self.STRETCH)
        with self.lock:
            self.levels[channel] = level
            self.since.setdefault(channel, now)
            kept = self.lowest[channel]
            if kept and kept[-1][0] == stretch:
                if level < kept[-1][1]:
                    kept[-1] = (stretch, level)
            else:
                kept.append((stretch, level))
            oldest = stretch - int(self.WINDOW // self.STRETCH)
            while kept and kept[0][0] < oldest:
                kept.popleft()

    def _ownLowest(self, channel):
        kept = self.lowest[channel]
        return min(level for _, level in kept) if kept else None

    def _noise(self):
        if not self.levels:
            return None
        if len(self.channels) == 1:
            return self._ownLowest(self.channels[0])
        levels = sorted(self.levels.values())
        # of an even number the lower of the two in the middle: of two channels, the free one
        return levels[(len(levels) - 1) // 2]

    def noise(self):
        """The level of the noise in dB, or None as long as nothing has been measured."""
        with self.lock:
            return self._noise()

    def level(self, channel):
        """What was last measured on a channel, in dB."""
        return self.levels.get(channel)

    def strongest(self):
        """The most that was last measured on any channel, in dB."""
        with self.lock:
            return max(self.levels.values()) if self.levels else None

    def over(self, channel):
        """By how many dB a channel stands out of the noise."""
        with self.lock:
            noise = self._noise()
            level = self.levels.get(channel)
        if noise is None or level is None:
            return None
        return level - noise

    def threshold(self, channel):
        """
        How much there has to be on a channel for it to be heard, in dB. None as long as nothing has
        been measured on it: keep it closed until then.
        """
        with self.lock:
            noise = self._noise()
            if noise is None or channel not in self.levels:
                return None
            since = self.since[channel]
            if self.clock() - since >= self.WINDOW:
                # watched for long enough to know what does not go away
                noise = max(noise, self._ownLowest(channel))
            return noise + self.MARGIN
