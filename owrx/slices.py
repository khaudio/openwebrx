"""
Which channels to cut out of the band together.

Cutting a narrow channel out of what a wide SDR receives means moving the whole band in frequency
and filtering it, at the full sample rate. That is what a channel costs, however narrow it is, and
why twenty of them cannot each be cut out of the band on their own. Channels that are close to each
other can share that work: the band is moved and filtered once, to a slice that holds all of them
at a fraction of the samples per second, and each channel is then cut out of the slice for a
fraction of the cost.

What is in here decides which channels share a slice, given where they are. Nothing in here needs
the DSP library, so that it can be tested without one.
"""

# What the two stages of cutting something out cost per sample that goes into them, relative to
# each other: moving it in frequency, and filtering it. The filter is the longer, the narrower its
# transition is, as a part of the sample rate that comes out. Measured with
# devtools/lab/stage_cost.py; only the proportions matter.
SHIFT = 1.0
FILTER_FIXED = 0.54
FILTER_PER_TRANSITION = 0.435

# the transition of the filter that cuts a channel out (csdr.chain.selector.Decimator)
CHANNEL_TRANSITION = 0.15
# those a slice may have. A wide one makes a cheap filter and leaves less of the slice usable.
SLICE_TRANSITIONS = (0.15, 0.3, 0.5)
# a slice has at least this many times the samples per second of a channel that is cut out of it
SLICE_OVER_CHANNEL = 2
# a slice is made if it costs less than this part of what its channels cost on their own
WORTH_IT = 0.85


def stageCost(transition: float) -> float:
    """What moving and filtering costs per sample that goes in."""
    return SHIFT + FILTER_FIXED + FILTER_PER_TRANSITION / transition


class Slice:
    """
    Channels that are cut out of the band together. With a decimation of 1 there is no slice: the
    channel is cut out of the band itself.
    """

    def __init__(self, channels, center: int = None, decimation: int = 1, transition: float = None):
        self.channels = list(channels)
        self.center = center
        self.decimation = decimation
        self.transition = transition

    def shared(self) -> bool:
        return self.decimation > 1

    def rate(self, sampleRate) -> float:
        """Samples per second of the slice, given those of the band."""
        return sampleRate / self.decimation

    def usable(self, sampleRate) -> float:
        """How many Hz in the middle of the slice come through its filter undisturbed."""
        return self.rate(sampleRate) * (1 - self.transition) if self.shared() else float(sampleRate)

    def cost(self, sampleRate) -> float:
        channel = stageCost(CHANNEL_TRANSITION)
        if not self.shared():
            return len(self.channels) * channel * sampleRate
        return stageCost(self.transition) * sampleRate + len(self.channels) * channel * self.rate(sampleRate)

    def __repr__(self):
        if not self.shared():
            return "Slice({0})".format(self.channels)
        return "Slice({0}, center={1}, decimation={2}, transition={3})".format(
            self.channels, self.center, self.decimation, self.transition
        )


def _of(value, channel):
    """One number for all channels, or one for each (a mapping of a channel to its number)."""
    return value[channel] if isinstance(value, dict) else value


def _together(group, sampleRate, width, channelRate):
    """The cheapest slice that holds all of these channels, or None if there is none worth making."""
    low = min(channel - _of(width, channel) / 2 for channel in group)
    high = max(channel + _of(width, channel) / 2 for channel in group)
    span = high - low
    rate = max(_of(channelRate, channel) for channel in group)
    best = None
    for transition in SLICE_TRANSITIONS:
        # what the slice has to have per second for the channels to be in the part that is usable
        needed = max(span / (1 - transition), SLICE_OVER_CHANNEL * rate)
        decimation = int(sampleRate // needed)
        if decimation < 2:
            continue
        candidate = Slice(group, int((low + high) // 2), decimation, transition)
        if best is None or candidate.cost(sampleRate) < best.cost(sampleRate):
            best = candidate
    if best is None:
        return None
    apart = Slice(group).cost(sampleRate)
    return best if best.cost(sampleRate) < WORTH_IT * apart else None


def plan(channels, sampleRate, width, channelRate) -> list:
    """
    How to cut these channels out of a band of `sampleRate` samples per second for the least work:
    a list of slices, each with the channels that are cut out of it. Channels that are better off on
    their own come as a slice each that is none (see Slice).

    channels: their frequencies in Hz
    width: how many Hz of a channel have to come through undisturbed
    channelRate: samples per second a channel is cut down to
    Either of the two is one number for all, or a mapping of each channel to its own: channels that
    are cut down to different rates can share a slice, which is as wide as the widest needs.
    """
    ordered = sorted(set(channels))
    # channels that share a slice are neighbours. cheapest[i] is the least the first i channels
    # can be had for, and how.
    cheapest = [(0.0, [])]
    for end in range(1, len(ordered) + 1):
        choice = None
        for start in range(end):
            group = ordered[start:end]
            made = Slice(group) if len(group) == 1 else _together(group, sampleRate, width, channelRate)
            if made is None:
                continue
            cost = cheapest[start][0] + made.cost(sampleRate)
            if choice is None or cost < choice[0]:
                choice = (cost, cheapest[start][1] + [made])
        cheapest.append(choice)
    return cheapest[-1][1]


def saving(slices, sampleRate) -> float:
    """What part of the work of cutting every channel out of the band on its own a plan needs."""
    channels = [channel for made in slices for channel in made.channels]
    if not channels:
        return 1.0
    return sum(made.cost(sampleRate) for made in slices) / Slice(channels).cost(sampleRate)
