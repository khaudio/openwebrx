from unittest import TestCase

from owrx import widths
from owrx.widths import at, within


def mhz(f):
    return int(round(f * 1e6))


class WidthTest(TestCase):
    """How wide a filter a channel starts at, by the service it belongs to (owrx.widths)."""

    def width(self, f, mode="nfm", region=2):
        return at(mhz(f), mode, region).width

    def testFmVoiceWithFiveKilohertzDeviationIsSixteenWide(self):
        # GMRS main channels and repeater inputs, marine VHF, the weather radio, the wide MURS
        # channels, amateur FM in the Americas, 800 MHz
        for f in (462.550, 462.725, 467.600, 156.800, 162.475, 154.570, 146.520, 446.000, 860.0125):
            self.assertEqual(16000, self.width(f), f)

    def testFmVoiceWithTwoAndAHalfIsTwelveAndAHalf(self):
        # FRS between the GMRS main channels, where the neighbours are 12.5 kHz away; land mobile
        # since 2013; the narrow MURS channels; wherever nothing else is said
        for f in (462.5625, 467.7125, 155.000, 460.500, 151.820):
            self.assertEqual(12500, self.width(f), f)

    def testNarrowerThanBeforeNowhere(self):
        # 8 kHz, which FM had everywhere, is narrower than any FM voice
        self.assertTrue(all(w.width >= 10000 for w in widths.TABLE if w.mode == "nfm"))

    def testAChannelIsTheChannelsNotTheRanges(self):
        # a channel of the GMRS list lies in a range that says otherwise; the channel's own width wins
        self.assertEqual("GMRS", at(mhz(462.600), "nfm", 2).name)
        self.assertEqual("FRS", at(mhz(462.5875), "nfm", 2).name)

    def testATunedFrequencyALittleToTheSideIsOnTheChannel(self):
        self.assertEqual("GMRS", at(mhz(462.600) + 1000, "nfm", 2).name)
        self.assertEqual("FM", at(mhz(462.600) + 3000, "nfm", 2).name)

    def testAmByService(self):
        self.assertEqual(8000, self.width(121.500, "am"))
        self.assertEqual(8000, self.width(27.185, "am"))
        self.assertEqual(10000, self.width(0.810, "am"))
        self.assertEqual(9000, self.width(9.600, "am"))
        # nothing said: the mode's own
        self.assertIsNone(at(mhz(50.0), "am", 2))

    def testRegions(self):
        # 8.33 kHz aviation channels and 9 kHz medium wave in Region 1, amateur FM at 3 kHz deviation
        self.assertEqual(6000, self.width(121.500, "am", 1))
        self.assertEqual(9000, self.width(0.810, "am", 1))
        self.assertEqual(12500, self.width(145.500, "nfm", 1))
        # GMRS exists in the Americas only
        self.assertEqual("FM", at(mhz(462.600), "nfm", 1).name)

    def testBroadcastFm(self):
        self.assertEqual(180000, self.width(98.1, "wfm"))

    def testWhatAPageIsSent(self):
        sent = within(mhz(460.0), mhz(470.0), 2)
        names = {w.name for w in sent}
        self.assertEqual({"FM", "Broadcast FM", "GMRS", "FRS"}, names)
        entry = next(w for w in sent if w.name == "GMRS").__dict__()
        self.assertEqual({"name", "mode", "width", "key", "channels"}, set(entry))
        self.assertEqual("GMRS:nfm", entry["key"])
        self.assertIn(mhz(462.550), entry["channels"])
        ranged = next(w for w in sent if w.name == "FM").__dict__()
        self.assertEqual({"name", "mode", "width", "key", "low", "high"}, set(ranged))

    def testKeysAreOnePerServiceAndMode(self):
        # what a listener sets is kept under the key: one service, one width, in every region
        keys = {}
        for w in widths.TABLE:
            for region in w.regions:
                keys.setdefault((w.key(), region), set()).add(w.width)
        self.assertTrue(all(len(v) == 1 for v in keys.values()), [k for k, v in keys.items() if len(v) > 1])
