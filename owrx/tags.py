"""
What a bookmark belongs to, so that a listener can take sets of them off the band.

A receiver with a few hundred bookmarks draws a few hundred flags over its scale, and a listener who
is after one service reads all of them. A bookmark carries tags; a listener switches tags off in
their own browser, and a bookmark is drawn while any of its tags is on. Several tags on one bookmark
are for real double membership (a business channel that a school uses), where either one is reason
enough to show it.

Tagging a few hundred bookmarks by hand is work that an import undoes, so a bookmark that says
nothing is tagged from where it is: this is the table of what lies where, by the allocations of the
band plan. A frequency says more than a mode does about what a channel is for, so the table is read
first and the mode only answers for what no allocation covers. One derived tag per bookmark, never
two: a bookmark with a second tag that is still on would not go away when the first is switched off,
and a switch that does nothing reads as a switch that is broken. What is set by hand may be several.

The names are the ones the services are called by where they are used, and nothing here is anybody's
own channel: these are allocations, the same everywhere in a region. What a particular system is
called belongs in that receiver's own bookmarks, as tags set by hand.

Why tags and not groups, what GQRX does, and what speaks against it is in docs/ux-notes.md
("Tags on bookmarks"). Nothing in here needs the DSP library.
"""

# The regions of the band plans (owrx.bands, setting "bandplan_region"): 0 is the plan for all
# regions, 1 to 3 the ITU regions. An entry is for the regions where it holds.
ALL = (0, 1, 2, 3)
AMERICAS = (0, 2)
NOT_AMERICAS = (1, 3)

# what a bookmark is tagged that no allocation and no mode says anything about
OTHER = "Other"

# how far from a channel a frequency may be and still be on it, in Hz
NEAR = 1500


def _hz(low, high):
    return int(low * 1e6), int(high * 1e6)


def _grid(low, high, step):
    """The channels from one frequency to another, in MHz, as Hz."""
    out = []
    f = low
    while f <= high + step / 1000:
        out.append(int(round(f * 1e6)))
        f += step
    return out


# GMRS and FRS share 22 frequencies. The main channels are GMRS repeater outputs and the simplex
# channels 5 MHz above them are the repeater inputs, which a listener hears nothing on unless a
# radio is close by: the inputs are their own tag, so that they can be taken off the band without
# taking the main channels with them.
GMRS_MAIN = _grid(462.550, 462.725, 0.025)
GMRS_INPUT = _grid(467.550, 467.725, 0.025)
FRS_ONLY = _grid(462.5625, 462.7125, 0.025) + _grid(467.5625, 467.7125, 0.025)
MURS = [151820000, 151880000, 151940000, 154570000, 154600000]
NOAA_WEATHER = _grid(162.400, 162.550, 0.025)


class Tag:
    def __init__(self, name: str, low: int = None, high: int = None, channels=(), regions=ALL):
        self.name = name
        self.low = low
        self.high = high
        self.channels = tuple(channels)
        self.regions = regions

    def holds(self, frequency) -> bool:
        if self.channels:
            return any(abs(frequency - c) <= NEAR for c in self.channels)
        return self.low is not None and self.low <= frequency <= self.high

    def span(self) -> int:
        """How much of the spectrum it covers: the smaller, the more particular it is."""
        if self.channels:
            return 0
        return self.high - self.low


# Read from the most particular that holds a frequency: single channels before a range, a narrow
# range before a wide one. So the weather radio is not the marine band, and the public safety pool
# at the top of the 800 MHz band is not land mobile.
TABLE = [
    # broadcasting
    Tag("AM broadcast", *_hz(0.530, 1.710), regions=AMERICAS),
    Tag("AM broadcast", *_hz(0.5265, 1.6065), regions=NOT_AMERICAS),
    Tag("Shortwave", *_hz(2.3, 26.1)),
    Tag("Broadcast FM", *_hz(87.5, 108.0)),
    # amateur, generously: the tag says which service, not which sub-band
    Tag("Amateur", *_hz(1.8, 2.0)),
    Tag("Amateur", *_hz(3.5, 4.0)),
    Tag("Amateur", *_hz(7.0, 7.3)),
    Tag("Amateur", *_hz(10.1, 10.15)),
    Tag("Amateur", *_hz(14.0, 14.35)),
    Tag("Amateur", *_hz(18.068, 18.168)),
    Tag("Amateur", *_hz(21.0, 21.45)),
    Tag("Amateur", *_hz(24.89, 24.99)),
    Tag("Amateur", *_hz(28.0, 29.7)),
    Tag("Amateur", *_hz(50.0, 54.0)),
    Tag("Amateur", *_hz(144.0, 148.0)),
    Tag("Amateur", *_hz(222.0, 225.0)),
    Tag("Amateur", *_hz(420.0, 450.0)),
    Tag("Amateur", *_hz(902.0, 928.0)),
    Tag("Amateur", *_hz(1240.0, 1300.0)),
    # citizens' and personal radio
    Tag("CB", *_hz(26.965, 27.405)),
    Tag("MURS", channels=MURS, regions=AMERICAS),
    Tag("GMRS", channels=GMRS_MAIN, regions=AMERICAS),
    Tag("GMRS input", channels=GMRS_INPUT, regions=AMERICAS),
    Tag("FRS", channels=FRS_ONLY, regions=AMERICAS),
    Tag("PMR446", *_hz(446.0, 446.2), regions=NOT_AMERICAS),
    # aviation, marine, weather, rail
    Tag("Aviation", *_hz(108.0, 137.0)),
    Tag("UAT", *_hz(977.0, 979.0)),
    Tag("ADS-B", *_hz(1087.0, 1093.0)),
    Tag("Marine", *_hz(156.0, 162.025)),
    # the meteorological satellites just above the aviation band
    Tag("Weather satellite", *_hz(137.0, 138.0)),
    Tag("Weather radio", channels=NOAA_WEATHER, regions=AMERICAS),
    Tag("Railroad", *_hz(160.215, 161.565), regions=AMERICAS),
    # land mobile in the Americas: the pools of part 90, by who may use them
    Tag("Public safety", *_hz(153.740, 154.445), regions=AMERICAS),
    Tag("Public safety", *_hz(154.650, 155.985), regions=AMERICAS),
    Tag("Public safety", *_hz(158.730, 159.465), regions=AMERICAS),
    Tag("Public safety", *_hz(453.000, 454.000), regions=AMERICAS),
    Tag("Public safety", *_hz(458.000, 459.000), regions=AMERICAS),
    Tag("Public safety", *_hz(460.0125, 460.6375), regions=AMERICAS),
    Tag("Public safety", *_hz(465.0125, 465.6375), regions=AMERICAS),
    Tag("Public safety", *_hz(769.0, 775.0), regions=AMERICAS),
    Tag("Public safety", *_hz(799.0, 805.0), regions=AMERICAS),
    Tag("Public safety", *_hz(866.0, 869.0), regions=AMERICAS),
    Tag("Business", *_hz(450.000, 453.000), regions=AMERICAS),
    Tag("Business", *_hz(454.000, 458.000), regions=AMERICAS),
    Tag("Business", *_hz(459.000, 460.0125), regions=AMERICAS),
    Tag("Business", *_hz(460.6375, 462.5375), regions=AMERICAS),
    Tag("Business", *_hz(462.7375, 465.0125), regions=AMERICAS),
    Tag("Business", *_hz(465.6375, 467.5375), regions=AMERICAS),
    Tag("Business", *_hz(467.7375, 470.000), regions=AMERICAS),
    Tag("800 MHz", *_hz(806.0, 824.0), regions=AMERICAS),
    Tag("800 MHz", *_hz(851.0, 866.0), regions=AMERICAS),
    # what is not voice
    Tag("ISM", *_hz(433.05, 434.79)),
    Tag("Paging", *_hz(929.0, 932.0), regions=AMERICAS),
]

# What a mode says, for a bookmark that no allocation covers. The modes a receiver has are its own
# (owrx.modes); these are the ones whose name says what the channel is for.
BY_MODE = {
    "wfm": "Broadcast FM",
    "adsb": "ADS-B",
    "uat": "UAT",
    "ism": "ISM",
    "page": "Paging",
    "pocsag": "Paging",
    "flex": "Paging",
    "packet": "APRS",
    "aprs": "APRS",
    "acars": "Aircraft data",
    "vdl2": "Aircraft data",
    "hfdl": "Aircraft data",
    "dmr": "Digital voice",
    "dstar": "Digital voice",
    "nxdn": "Digital voice",
    "ysf": "Digital voice",
    "m17": "Digital voice",
    "p25": "Digital voice",
}


def at(frequency, mode: str = "", region: int = 0) -> str:
    """What a bookmark at a frequency is tagged where it says nothing itself: the most particular
    allocation that holds it, else what its mode says, else Other."""
    found = [t for t in TABLE if region in t.regions and t.holds(frequency)]
    if found:
        found.sort(key=lambda t: t.span())
        return found[0].name
    if mode:
        name = BY_MODE.get(mode)
        if name is not None:
            return name
        # the decoders of DSD-FME are dsdp25, dsddmr and the like
        if mode.startswith("dsd"):
            return "Digital voice"
    return OTHER
