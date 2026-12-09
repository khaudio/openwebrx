"""
How wide a filter a channel wants, by where it is and how it is sent.

A mode had one width it started at wherever it was tuned (owrx.modes): FM 8 kHz, narrower than even
narrowband FM is. How wide a channel really is depends on the service it belongs to. FM on a GMRS
main channel, on marine VHF and on the weather radio swings 5 kHz either way and takes some 16 kHz
(16K0F3E); FM on land mobile channels since 2013, on FRS and on PMR446 swings 2.5 kHz and takes some
11 kHz. A filter narrower than the signal cuts off its loud syllables and distorts them; one that is
wider lets in noise (10 log of the ratio of the widths) and the neighbours.

This is the table of what the rules of those services say a receiver should start at, and the width
each mode starts at elsewhere. A page is sent what lies in the band the SDR receives, and starts a
listener's filter at the width of the entry the tuned frequency is in; a zone's channel of a wide
service is listened to wide. What a listener sets is theirs, and kept by their browser for that
entry.

The rules read for it, what other receivers start at, and what speaks against it are in
docs/ux-notes.md ("How wide a channel is"). Nothing in here needs the DSP library.
"""

# The regions of the band plans (owrx.bands, setting "bandplan_region"): 0 is the plan for all
# regions, 1 to 3 the ITU regions. An entry is for the regions where it holds.
ALL = (0, 1, 2, 3)
AMERICAS = (0, 2)
NOT_AMERICAS = (1, 3)

# how far from a channel's frequency a tuned frequency may be and still be on that channel, in Hz:
# the step of a receiver may put it a little to the side
NEAR = 1500

# what covers every frequency: the width a mode starts at where no service says otherwise
EVERYWHERE = (0, 10 ** 12)

# FM voice with 5 kHz deviation: 16 kHz (16K0F3E, Carson's rule with audio to 3 kHz)
WIDE_FM = 16000
# FM voice with 2.5 kHz deviation takes 11 kHz (11K0F3E); with what a transmitter and an SDR may be
# off by, 12.5 kHz, which is what SDR++, CubicSDR and SDRangel start at
NARROW_FM = 12500


class Width:
    def __init__(self, name: str, mode: str, width: int, low: int = None, high: int = None, channels=(), regions=ALL):
        # what the service is called, for whoever reads the table or the page's tooltip
        self.name = name
        # the receiver's modulation it is for: nfm, am, wfm
        self.mode = mode
        # how wide a filter a listener starts at there, in Hz, from edge to edge
        self.width = width
        # a range of frequencies, from and to, in Hz; or single channels
        self.low = low
        self.high = high
        self.channels = tuple(channels)
        self.regions = regions

    def key(self) -> str:
        """What a page keeps a width that a listener has set there under."""
        return "{0}:{1}".format(self.name, self.mode)

    def holds(self, frequency) -> bool:
        if self.channels:
            return any(abs(frequency - channel) <= NEAR for channel in self.channels)
        return self.low <= frequency <= self.high

    def overlaps(self, low, high) -> bool:
        if self.channels:
            return any(low <= channel <= high for channel in self.channels)
        return self.low <= high and self.high >= low

    def span(self) -> int:
        """How much of the spectrum it covers: the smaller, the more it has to say."""
        if self.channels:
            return 0
        return self.high - self.low

    def __dict__(self):
        entry = {"name": self.name, "mode": self.mode, "width": self.width, "key": self.key()}
        if self.channels:
            entry["channels"] = list(self.channels)
        else:
            entry["low"] = self.low
            entry["high"] = self.high
        return entry


def _hz(*mhz):
    return [int(round(f * 1e6)) for f in mhz]


def _grid(first, last, step):
    """channels from the first to the last, step apart, in MHz"""
    count = int(round((last - first) / step)) + 1
    return _hz(*[first + n * step for n in range(count)])


# GMRS and FRS share 22 frequencies. The main channels (462.550 to 462.725, 25 kHz apart) and the
# repeater inputs 5 MHz above them are GMRS's of 20 kHz, 5 kHz deviation; FRS radios on them are
# 12.5 kHz. Between the main channels (462.5625 to 462.7125, and 467.5625 to 467.7125, FRS 1 to 14)
# the neighbours are 12.5 kHz away: a wide filter would take them in.
GMRS_MAIN = _grid(462.550, 462.725, 0.025)
GMRS_INPUT = _grid(467.550, 467.725, 0.025)
GMRS_BETWEEN = _grid(462.5625, 462.7125, 0.025) + _grid(467.5625, 467.7125, 0.025)
MURS_WIDE = _hz(154.570, 154.600)
NOAA_WEATHER = _grid(162.400, 162.550, 0.025)

# shortwave broadcast, as the shipped band plan has its bands: carriers 5 kHz apart
SHORTWAVE_BROADCAST = [
    (2.300, 2.495), (3.200, 3.400), (3.900, 4.000), (4.750, 4.995), (5.900, 6.200), (7.200, 7.450),
    (9.400, 9.900), (11.600, 12.100), (13.570, 13.870), (15.100, 15.830), (17.480, 17.900),
    (18.900, 19.020), (21.450, 21.850), (25.670, 26.100),
]

# amateur FM: 5 kHz deviation by custom in the Americas; 3 kHz in Region 1 (IARU Region 1, FM.1:
# 12K0F3E, 12.5 kHz channels)
AMATEUR_FM = [
    ("Amateur 10 m", 29.5, 29.7), ("Amateur 6 m", 51.0, 54.0), ("Amateur 2 m", 144.0, 148.0),
    ("Amateur 1.25 m", 222.0, 225.0), ("Amateur 70 cm", 420.0, 450.0), ("Amateur 33 cm", 902.0, 928.0),
    ("Amateur 23 cm", 1240.0, 1300.0),
]

TABLE = [
    # where nothing else is said
    Width("FM", "nfm", NARROW_FM, *EVERYWHERE),
    Width("Broadcast FM", "wfm", 180000, *EVERYWHERE),
    # FM voice, 5 kHz deviation
    Width("GMRS", "nfm", WIDE_FM, channels=GMRS_MAIN + GMRS_INPUT, regions=AMERICAS),
    Width("FRS", "nfm", NARROW_FM, channels=GMRS_BETWEEN, regions=AMERICAS),
    Width("MURS", "nfm", WIDE_FM, channels=MURS_WIDE, regions=AMERICAS),
    Width("Weather radio", "nfm", WIDE_FM, channels=NOAA_WEATHER, regions=AMERICAS),
    Width("Marine VHF", "nfm", WIDE_FM, *_hz(156.0, 162.025)),
    # 800 MHz trunked and public safety: not narrowbanded, channels of 25 kHz that are 20 kHz wide
    Width("Land mobile 800", "nfm", WIDE_FM, *_hz(806.0, 824.0), regions=AMERICAS),
    Width("Land mobile 800", "nfm", WIDE_FM, *_hz(851.0, 869.0), regions=AMERICAS),
    # CB: FM swings 2 kHz at the most; AM is 8 kHz
    Width("CB", "nfm", 10000, *_hz(26.965, 27.405), regions=AMERICAS),
    Width("CB", "am", 8000, *_hz(26.965, 27.405)),
    # aviation AM: 25 kHz channels, 6 kHz necessary bandwidth; 8.33 kHz channels in Region 1
    Width("Aviation", "am", 8000, *_hz(118.0, 137.0), regions=(0, 2, 3)),
    Width("Aviation", "am", 6000, *_hz(118.0, 137.0), regions=(1,)),
    # AM broadcast on medium wave: 10 kHz channels in the Americas, 9 kHz elsewhere
    Width("AM broadcast", "am", 10000, *_hz(0.53, 1.71), regions=AMERICAS),
    Width("AM broadcast", "am", 9000, *_hz(0.5265, 1.6065), regions=NOT_AMERICAS),
]
TABLE += [Width("Shortwave broadcast", "am", 9000, *_hz(low, high)) for low, high in SHORTWAVE_BROADCAST]
TABLE += [Width(name, "nfm", WIDE_FM, *_hz(low, high), regions=AMERICAS) for name, low, high in AMATEUR_FM]
TABLE += [Width(name, "nfm", NARROW_FM, *_hz(low, high), regions=NOT_AMERICAS) for name, low, high in AMATEUR_FM]


def within(low, high, region: int = 0) -> list:
    """The entries that lie in a band, for a page that receives it."""
    return [w for w in TABLE if region in w.regions and w.overlaps(low, high)]


def at(frequency, mode: str, region: int = 0):
    """The entry a frequency is in for a mode, the most particular one where several are: a single
    channel before a range, a narrow range before a wide one. None where none says anything."""
    found = [w for w in TABLE if w.mode == mode and region in w.regions and w.holds(frequency)]
    found.sort(key=lambda w: w.span())
    return found[0] if found else None
