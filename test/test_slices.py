from owrx.slices import Slice, plan, saving, stageCost, SLICE_OVER_CHANNEL
from unittest import TestCase

# the channels handheld radios share in the USA: two groups, five MHz apart
LOW = [462550000 + i * 12500 for i in range(15)]
HIGH = [467562500 + i * 25000 for i in range(7)]
RATE = 8000000


class PlanTest(TestCase):
    def assertHolds(self, slices, channels, sampleRate, width, channelRate):
        """Every channel once, and each where its slice lets it through undisturbed."""
        self.assertEqual(sorted(c for made in slices for c in made.channels), sorted(set(channels)))
        for made in slices:
            if not made.shared():
                self.assertEqual(len(made.channels), 1)
                continue
            self.assertGreaterEqual(made.decimation, 2)
            self.assertGreaterEqual(made.rate(sampleRate), SLICE_OVER_CHANNEL * channelRate)
            for channel in made.channels:
                self.assertLessEqual(abs(channel - made.center) + width / 2, made.usable(sampleRate) / 2)

    def testNothing(self):
        self.assertEqual(plan([], RATE, 16000, 16000), [])

    def testOneChannelIsCutOutOfTheBand(self):
        slices = plan([462550000], RATE, 16000, 16000)
        self.assertEqual(len(slices), 1)
        self.assertFalse(slices[0].shared())
        self.assertEqual(slices[0].channels, [462550000])

    def testChannelsThatAreCloseShareASlice(self):
        slices = plan(LOW, RATE, 16000, 16000)
        self.assertEqual(len(slices), 1)
        self.assertTrue(slices[0].shared())
        self.assertEqual(slices[0].channels, LOW)
        self.assertHolds(slices, LOW, RATE, 16000, 16000)

    def testTwoGroupsGetASliceEach(self):
        slices = plan(LOW + HIGH, RATE, 16000, 16000)
        self.assertEqual([made.channels for made in slices], [LOW, HIGH])
        self.assertTrue(all(made.shared() for made in slices))
        self.assertHolds(slices, LOW + HIGH, RATE, 16000, 16000)
        # this is what makes it affordable: a fraction of twenty-two channels on their own
        self.assertLess(saving(slices, RATE), 0.15)

    def testTheOrderOfTheListDoesNotMatter(self):
        mixed = HIGH[::-1] + LOW[::2] + LOW[1::2] + [LOW[0]]
        self.assertEqual([made.channels for made in plan(mixed, RATE, 16000, 16000)], [LOW, HIGH])

    def testChannelsThatAreFarApartStayOnTheirOwn(self):
        # a slice that held both would be most of the band
        channels = [460000000, 465000000]
        slices = plan(channels, RATE, 16000, 16000)
        self.assertEqual(len(slices), 2)
        self.assertFalse(any(made.shared() for made in slices))
        self.assertEqual(saving(slices, RATE), 1.0)

    def testAFewChannelsOverAWideStretchAreStillCheaperTogether(self):
        # four channels of a trunked system, spread over 1.75 MHz
        channels = [851012500, 851437500, 852062500, 852762500]
        slices = plan(channels, RATE, 48000, 48000)
        self.assertHolds(slices, channels, RATE, 48000, 48000)
        self.assertTrue(any(made.shared() for made in slices))
        self.assertLess(saving(slices, RATE), 0.75)

    def testAStragglerDoesNotWidenTheSliceOfTheOthers(self):
        channels = LOW + [465500000]
        slices = plan(channels, RATE, 16000, 16000)
        self.assertEqual([made.channels for made in slices], [LOW, [465500000]])
        self.assertFalse(slices[1].shared())

    def testASliceIsNeverNarrowerThanItsChannelsNeed(self):
        # two channels next to each other: the slice could be tiny, and may not be
        channels = [462550000, 462562500]
        slices = plan(channels, RATE, 16000, 16000)
        self.assertHolds(slices, channels, RATE, 16000, 16000)
        self.assertTrue(slices[0].shared())

    def testNoSliceOfABandThatIsNarrowItself(self):
        # nothing to gain where the band has little more than the channels need
        slices = plan([100000, 130000], 96000, 16000, 48000)
        self.assertFalse(any(made.shared() for made in slices))

    def testChannelsOfDifferentRatesShareASlice(self):
        # wide FM on the GMRS main channels, narrow FM on the FRS channels between them: one slice,
        # as wide and as fast as the widest needs
        rates = {f: 24000 if (f - 462550000) % 25000 == 0 else 12000 for f in LOW}
        slices = plan(LOW, RATE, rates, rates)
        self.assertEqual([made.channels for made in slices], [LOW])
        self.assertHolds(slices, LOW, RATE, 24000, 24000)

    def testTheSameChannelTwiceIsOneChannel(self):
        slices = plan([462550000, 462550000], RATE, 16000, 16000)
        self.assertEqual([made.channels for made in slices], [[462550000]])

    def testAWiderBandMakesSharingWorthMore(self):
        narrow = saving(plan(LOW + HIGH, RATE, 16000, 16000), RATE)
        wide = saving(plan(LOW + HIGH, 20000000, 16000, 16000), 20000000)
        self.assertLess(wide, narrow)


class SliceTest(TestCase):
    def testWhatASliceCosts(self):
        # moving and filtering the band once, and each channel out of a tenth of it
        made = Slice([1, 2, 3], center=2, decimation=10, transition=0.3)
        self.assertAlmostEqual(made.cost(1000), stageCost(0.3) * 1000 + 3 * stageCost(0.15) * 100)
        self.assertAlmostEqual(Slice([1, 2, 3]).cost(1000), 3 * stageCost(0.15) * 1000)

    def testAWiderTransitionIsCheaperAndLeavesLess(self):
        self.assertLess(stageCost(0.5), stageCost(0.15))
        narrow = Slice([1], center=1, decimation=10, transition=0.15)
        wide = Slice([1], center=1, decimation=10, transition=0.5)
        self.assertGreater(narrow.usable(1000), wide.usable(1000))
        self.assertAlmostEqual(wide.usable(1000), 50)
