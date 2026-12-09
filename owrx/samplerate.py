"""
How wide the band is that an SDR receives, as a page can set it while listening.

That is the sample rate of the device. A profile has one, and so far a listener could only take what
the profile had. The description of a device says which rates it takes: ranges, of which some are a
single rate. Out of those comes what a page offers to choose from, and what is asked for is held
against them. Nothing in here needs the DSP library.
"""

import math

# What is offered within a range that a device takes any rate of, per decade. It has the rates that
# programs for SDRs offer for such devices (2, 4, 8, 10, 12.5, 16, 20 MHz) and stays short.
SERIES = (1, 1.25, 1.6, 2, 2.5, 4, 5, 8)


def ranges(description) -> list:
    """(lowest, highest) for each range of rates the description of a device has."""
    return [(r.start, r.end) for r in description.getSampleRateRanges()]


def limits(profiles: list, taken: list) -> tuple:
    """
    The lowest and the highest rate a listener may ask for: those of the narrowest and of the
    widest profile of the device. That is what whoever runs the receiver has set it up to do.

    Beyond the widest, nobody has shown this receiver to keep up: every listener's share of the
    work grows with the rate. Below the narrowest, a device may take a rate and not filter for it,
    so that what is next to the band folds into it (the maker of the HackRF advises against less
    than 8 MHz for that), and the description of a device does not say where that begins.

    Without profiles that say, whatever the device takes.
    """
    rates = [rate for rate in profiles if _isRate(rate)]
    if rates:
        return min(rates), max(rates)
    if not taken:
        return None, None
    return min(low for low, _ in taken), max(high for _, high in taken)


def isRate(value) -> bool:
    """Whether a value is a number of samples per second at all."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value) and value > 0
    except OverflowError:
        # a whole number too large to be a float
        return False


_isRate = isRate


def fit(rate, taken: list, profiles: list = ()) -> int:
    """
    The rate that was asked for, if the device takes it and it lies between its narrowest and its
    widest profile. Raises ValueError otherwise: a rate is not rounded to something else, which
    would be another band than the one that was asked for.
    """
    if not _isRate(rate):
        raise ValueError("the sample rate is not a number")
    rate = int(round(rate))
    if not taken:
        raise ValueError("this device does not say which sample rates it takes")
    if not any(low <= rate <= high for low, high in taken):
        raise ValueError("this device does not take {} samples per second".format(rate))
    least, most = limits(profiles, taken)
    if rate > most:
        raise ValueError("no profile of this device is wider than {} samples per second".format(int(most)))
    if rate < least:
        raise ValueError("no profile of this device is narrower than {} samples per second".format(int(least)))
    return rate


def choices(taken: list, profiles: list, current=None) -> list:
    """
    What a page offers: the rates of the profiles of the device, and between the narrowest and the
    widest of those, the single rates the device takes and, within a range that it takes any rate
    of, a short series. What is set now is among them whatever it is, so that a page can show it.
    """
    least, most = limits(profiles, taken)
    found = set()
    for low, high in taken:
        if low == high:
            found.add(int(low))
            continue
        decade = 10 ** math.floor(math.log10(low)) if low > 0 else 1
        while decade <= high:
            for step in SERIES:
                rate = step * decade
                if low <= rate <= high:
                    found.add(int(round(rate)))
            decade *= 10
    for rate in profiles:
        if _isRate(rate) and any(low <= rate <= high for low, high in taken):
            found.add(int(round(rate)))
    if least is not None:
        found = {rate for rate in found if least <= rate <= most}
    if _isRate(current):
        found.add(int(round(current)))
    return sorted(found)
