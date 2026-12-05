"""
When to let a channel be heard, among several that are listened to at once.

One channel that is open with nobody on it is noise; twenty of them are unbearable. A listener to one
channel sets the level a signal has to reach by hand. For many channels the level can be found: at
any moment some channel is free, and the quietest of them is the noise. A channel with somebody on it
stands out of that.

What this is, in the words of somebody who mixes: a gate on every channel that is keyed not by the
audio but by how much there is on the channel, with a threshold that is given in dB over the noise.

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

    - The noise is what the quietest channel is at right now. It follows a change of the SDR's gain
      within one measurement, and does not care how many channels somebody is on, as long as one is
      free. (It used to be what half of the channels were below. With four of seven channels of
      weather radio on the air, that was a station, and only the strongest was heard.)
    - A channel can be a little noisier than the quietest all the time: the edge of a filter, a
      spur. Up to `LOCAL` dB of that is its own noise. More than that is somebody who transmits all
      the time, and whoever listed that channel wants to hear it.
    - A channel begins to be heard when it is the margin above its noise, and goes on being heard
      for as long as it is `HYSTERESIS` less than that above it: a weak signal that wavers is not
      chopped into pieces. The margin is the listener's to set; `OPEN` is what it is if they do not.
    - The fewer channels can be heard, the less a channel has to stand out: the margin is there
      because every channel that opens on a moment of noise is heard, and of thirty one always does.
    - One channel on its own has nothing to be compared with but what it was like before: its noise
      is the lowest it was in the last `WINDOW` seconds.
    """

    # FM is no pleasure below this, and one channel of hiss spoils what the others say
    OPEN = 8.0
    HYSTERESIS = 4.0
    # what a channel that is being heard has to stay above at the least
    LEAST = 1.0
    LOCAL = 3.0
    # by how much less a channel has to stand out where few can be heard: (up to so many, dB less)
    FEW = ((3, 4.0), (8, 2.0))
    # ... but not less than this, unless the listener asks for less
    FEW_LEAST = 3.0
    WINDOW = 300.0
    # the lowest of a channel is kept for stretches of this many seconds
    STRETCH = 10.0

    def __init__(self, channels, clock=time.monotonic):
        self.channels = list(channels)
        self.clock = clock
        self.lock = Lock()
        self.levels = {}
        # For each channel the lowest it was in each stretch of time: (number of the stretch, dB).
        # Of several channels, how far it was above the quietest of them then; of one, what it was.
        self.lowest = {channel: deque() for channel in self.channels}

    def onPower(self, channel, power: float) -> None:
        """What was measured on a channel just now, as the mean of the squares of its samples."""
        if channel not in self.lowest or not power > 0:
            # nothing at all is not a measurement: no samples, or a filter that has yet to fill
            return
        level = toDb(power)
        stretch = int(self.clock() // self.STRETCH)
        with self.lock:
            self.levels[channel] = level
            value = level if len(self.channels) == 1 else level - min(self.levels.values())
            kept = self.lowest[channel]
            if kept and kept[-1][0] == stretch:
                if value < kept[-1][1]:
                    kept[-1] = (stretch, value)
            else:
                kept.append((stretch, value))
            oldest = stretch - int(self.WINDOW // self.STRETCH)
            while kept and kept[0][0] < oldest:
                kept.popleft()

    def _quietest(self):
        return min(self.levels.values()) if self.levels else None

    def _noiseOf(self, channel):
        """The noise on one channel: that of the quietest, and what this one always has more of."""
        if channel not in self.levels:
            return None
        kept = self.lowest[channel]
        if len(self.channels) == 1:
            return min(value for _, value in kept)
        more = min(value for _, value in kept) if kept else 0.0
        # more than a channel's own noise can be: a signal that never goes away
        return self._quietest() + (more if more <= self.LOCAL else 0.0)

    def noise(self):
        """The level of the noise in dB, or None as long as nothing has been measured."""
        with self.lock:
            if not self.levels:
                return None
            if len(self.channels) == 1:
                return self._noiseOf(self.channels[0])
            return self._quietest()

    def level(self, channel):
        """What was last measured on a channel, in dB."""
        return self.levels.get(channel)

    def strongest(self):
        """The most that was last measured on any channel, in dB."""
        with self.lock:
            return max(self.levels.values()) if self.levels else None

    def over(self, channel):
        """By how many dB a channel stands out of its noise."""
        with self.lock:
            noise = self._noiseOf(channel)
            level = self.levels.get(channel)
        if noise is None or level is None:
            return None
        return level - noise

    def margins(self, margin: float = None, count: int = None):
        """
        By how many dB a channel has to stand out of its noise to begin to be heard, and to go on
        being heard: from what the listener asks for, and how many channels can be heard.
        """
        asked = self.OPEN if margin is None else margin
        opens = asked
        if count is not None:
            for most, less in self.FEW:
                if count <= most:
                    opens = max(min(asked, self.FEW_LEAST), asked - less)
                    break
        return opens, min(opens, max(self.LEAST, opens - self.HYSTERESIS))

    def threshold(self, channel, heard: bool = False, margin: float = None, count: int = None):
        """
        How much there has to be on a channel for it to be heard, in dB: to begin with, or, if it is
        being heard, to go on. None as long as nothing has been measured on it: keep it closed
        until then.
        """
        with self.lock:
            noise = self._noiseOf(channel)
        if noise is None:
            return None
        opens, holds = self.margins(margin, count)
        return noise + (holds if heard else opens)
