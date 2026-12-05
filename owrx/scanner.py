"""
Going to where a call is, among the channels a profile lists.

A scanner with one narrow receiver has to step through its channels and listen to each for a moment.
This receiver has all of them in what its SDR receives at once, so it can see on which of them
somebody transmits and go there straight away. What is in here is how it decides: which channels
have a carrier, given a spectrum, and where a listener should be, given that and what the decoder
says about the channel it is on.

Nothing in here needs the DSP library, so that it can be tested without one.
"""

from threading import Lock
import re
import time


def _parse(text) -> list:
    """
    Frequencies in Hz, each with the name it is given, from a text that lists frequencies in MHz, as
    a profile has it: "851.0125, 851.5125 852.0125" or "462.5625 FRS 1, 462.5875 FRS 2". Between
    commas, what follows a frequency and is not a number is its name, to the next comma. What is not
    a frequency is left out.
    """
    result = []
    if not isinstance(text, str):
        return result
    for part in re.split(r"[,;\n]+", text):
        words = part.split()
        # where in the result the frequency is that a name would belong to
        named = None
        for index, word in enumerate(words):
            try:
                frequency = int(round(float(word) * 1e6))
            except (ValueError, OverflowError):
                if named is None:
                    # not a frequency, and nobody's name
                    continue
                result[named] = (result[named][0], " ".join(words[index:]))
                break
            if frequency > 0 and all(frequency != known for known, _ in result):
                result.append((frequency, None))
                named = len(result) - 1
            else:
                named = None
    return result


def parseChannels(text) -> list:
    """Frequencies in Hz from a text that lists frequencies in MHz. See _parse."""
    return [frequency for frequency, _ in _parse(text)]


def parseChannelNames(text) -> dict:
    """The names of the frequencies that have one in such a text, by frequency in Hz."""
    return {frequency: name for frequency, name in _parse(text) if name}


def fftSizeFor(sampleRate: int) -> int:
    """How many bins a spectrum needs for a narrow channel to be several of them: 2.5 kHz each at most."""
    size = 1024
    while sampleRate / size > 2500:
        size *= 2
    return size


class ChannelPowers:
    """
    What a spectrum says about a list of channels: by how much each stands out of the noise, in dB.
    The spectrum is in dB, lowest frequency first, as wide as the SDR receives.
    """

    def __init__(self, channels, centerFrequency: int, sampleRate: int, fftSize: int, width: int = 10000):
        self.size = fftSize
        self.bins = {}
        perBin = sampleRate / fftSize
        for channel in channels:
            middle = (channel - centerFrequency) / perBin + fftSize / 2
            low = int(round(middle - width / 2 / perBin))
            high = int(round(middle + width / 2 / perBin))
            # only what is all inside, and not the middle of the band, where every SDR has a spike of its own
            if low >= 0 and high < fftSize and not low <= fftSize // 2 <= high:
                self.bins[channel] = (low, high + 1)

    def measure(self, spectrum) -> dict:
        if len(spectrum) != self.size:
            return {}
        # most of a band is noise; what half of it is below, is noise. Every eighth bin will do to find that.
        sample = sorted(spectrum[::8])
        floor = sample[len(sample) // 2]
        result = {}
        for channel, (low, high) in self.bins.items():
            result[channel] = sum(spectrum[low:high]) / (high - low) - floor
        return result


class ChannelScanner:
    """
    Decides where a listener should be. It is told how far each channel stands out of the noise
    (onSpectrum, several times a second), what the decoder makes of the channel the listener is on
    (onDecoder), and where the listener goes of their own accord (onListenerTuned). It tunes with the
    function it is given.

    The rules:
    - Stay with a call that can be listened to.
    - A channel with a carrier gets a few seconds for the decoder to find a call on it. If it finds
      none, or one that is encrypted, the channel is left alone for a while, longer every time: some
      channels transmit all the time and never carry a call.
    - Otherwise go to a channel that has a carrier, the one where it appeared last. A carrier that
      appears anew is always worth a look.
    - A listener who tunes to something that is not on the list wants to be left there. Scanning
      goes on when they come back to a channel on the list.
    """

    # dB over the noise at which a channel counts as having a carrier, and below which as free again
    ON = 8.0
    OFF = 5.0
    # how close to a channel a listener has to be to count as being on it, in Hz
    NEAR = 1000
    # seconds a decoder gets to find a call on a channel that has a carrier
    GRACE = 4.0
    # seconds to leave a channel alone that had a carrier and no call. Doubles every time, up to the most.
    SKIP = 30.0
    SKIP_MOST = 600.0
    # seconds to leave a channel alone whose call is encrypted
    SKIP_ENCRYPTED = 10.0

    def __init__(self, channels, tune, clock=time.monotonic):
        self.channels = list(channels)
        self.tune = tune
        self.clock = clock
        self.lock = Lock()
        self.levels = {}
        self.activeSince = {}
        self.skipUntil = {}
        self.skipTime = {}
        self.current = None
        self.tunedAt = clock()
        self.paused = False
        # the calls on the channel the listener is on, by time slot: whether each is encrypted
        self.calls = {}
        self.lastCall = float("-inf")

    def _channelAt(self, frequency):
        for channel in self.channels:
            if frequency is not None and abs(channel - frequency) <= self.NEAR:
                return channel
        return None

    def startAt(self, frequency) -> None:
        """Where the listener is when scanning begins. Being off the list then is not a wish to stay there."""
        with self.lock:
            self._arrive(self._channelAt(frequency))

    def onListenerTuned(self, frequency) -> None:
        """The listener has tuned, by hand."""
        with self.lock:
            channel = self._channelAt(frequency)
            self.paused = channel is None
            if channel != self.current:
                self._arrive(channel)
                if channel is not None:
                    # they want to hear this one, whatever was found on it before
                    self.skipUntil.pop(channel, None)

    def _arrive(self, channel):
        self.current = channel
        self.tunedAt = self.clock()
        self.calls = {}

    def onDecoder(self, meta: dict) -> None:
        """What the decoder reports: a call on a time slot, its end, or that the signal is gone."""
        with self.lock:
            if "slot" in meta:
                if meta.get("sync") == "voice":
                    encrypted = bool(meta.get("encrypted"))
                    self.calls[meta["slot"]] = encrypted
                    if not encrypted:
                        self.lastCall = self.clock()
                        if self.current is not None:
                            # a channel that carries calls after all
                            self.skipTime.pop(self.current, None)
                            self.skipUntil.pop(self.current, None)
                elif self.calls.pop(meta["slot"], True) is False:
                    self.lastCall = self.clock()
            elif "signal" in meta and meta["signal"] is None:
                if False in self.calls.values():
                    self.lastCall = self.clock()
                self.calls = {}

    def onSpectrum(self, levels: dict) -> None:
        """How far each channel stands out of the noise right now, in dB."""
        with self.lock:
            now = self.clock()
            self.levels = levels
            for channel in self.channels:
                level = levels.get(channel)
                if level is None or level < self.OFF:
                    self.activeSince.pop(channel, None)
                elif level >= self.ON and channel not in self.activeSince:
                    self.activeSince[channel] = now
                    # somebody has just begun to transmit there: worth another look, whatever was
                    # found before. A channel that transmits all the time never gets here again.
                    self.skipUntil.pop(channel, None)
            target = self._decide(now)
            if target is not None:
                self._arrive(target)
        # outside of the lock: tuning comes back to us by way of what it changes
        if target is not None and not self.tune(target):
            with self.lock:
                # cannot be reached: not again
                self.skipUntil[target] = float("inf")
                if self.current == target:
                    self.current = None

    def _decide(self, now):
        if self.paused:
            return None
        current = self.current
        if False in self.calls.values():
            # a call that can be listened to
            return None
        encrypted = True in self.calls.values()
        if current in self.activeSince:
            since = max(self.tunedAt, self.activeSince[current], self.lastCall)
            if not encrypted and now - since < self.GRACE:
                # give the decoder time to find the call
                return None
            if self.skipUntil.get(current, 0) <= now:
                # a carrier, and nothing to listen to
                if encrypted:
                    self.skipUntil[current] = now + self.SKIP_ENCRYPTED
                else:
                    duration = self.skipTime.get(current, self.SKIP)
                    self.skipUntil[current] = now + duration
                    self.skipTime[current] = min(self.SKIP_MOST, duration * 2)
        candidates = [
            c for c in self.channels
            if c != current and c in self.activeSince and self.skipUntil.get(c, 0) <= now
        ]
        if not candidates:
            return None
        # the one where a carrier appeared last is the one where something has just begun
        return max(candidates, key=lambda c: self.activeSince[c])
