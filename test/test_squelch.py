from owrx.squelch import AutoSquelch, toDb, SILENCE
from unittest import TestCase

A, B, C, D, E = 462550000, 462562500, 462575000, 462587500, 462600000


def power(db):
    return 10 ** (db / 10)


class AutoSquelchTest(TestCase):
    def setUp(self):
        self.now = 1000.0
        self.squelch = AutoSquelch([A, B, C, D, E], clock=lambda: self.now)

    def measure(self, levels=None, seconds=0.25, **changed):
        """All channels at the level of the noise, but for those that are named."""
        self.now += seconds
        for channel in self.squelch.channels:
            level = (levels or {}).get(channel, -60.0)
            self.squelch.onPower(channel, power(level))

    def testDecibels(self):
        self.assertAlmostEqual(toDb(1.0), 0.0)
        self.assertAlmostEqual(toDb(0.001), -30.0)
        self.assertEqual(toDb(0.0), SILENCE)

    def testNothingIsKnownBeforeAnythingIsMeasured(self):
        self.assertIsNone(self.squelch.noise())
        self.assertIsNone(self.squelch.threshold(A))
        self.assertIsNone(self.squelch.over(A))
        self.assertIsNone(self.squelch.strongest())

    def testAChannelThatHasNotBeenMeasuredStaysClosed(self):
        self.squelch.onPower(A, power(-60))
        self.assertIsNotNone(self.squelch.threshold(A))
        self.assertIsNone(self.squelch.threshold(B))

    def testTheNoiseIsWhatMostChannelsAreAt(self):
        self.measure()
        self.assertAlmostEqual(self.squelch.noise(), -60.0)
        self.assertAlmostEqual(self.squelch.threshold(A), -60.0 + AutoSquelch.MARGIN)

    def testSomebodyOnAChannelStandsOut(self):
        self.measure({B: -35.0})
        self.assertAlmostEqual(self.squelch.noise(), -60.0)
        self.assertAlmostEqual(self.squelch.over(B), 25.0)
        self.assertAlmostEqual(self.squelch.over(A), 0.0)
        self.assertAlmostEqual(self.squelch.strongest(), -35.0)
        # and does not make it harder for the others to be heard
        self.assertAlmostEqual(self.squelch.threshold(A), -60.0 + AutoSquelch.MARGIN)
        self.assertGreater(-35.0, self.squelch.threshold(B))

    def testTwoChannelsInUseOutOfFive(self):
        self.measure({A: -30.0, D: -40.0})
        self.assertAlmostEqual(self.squelch.noise(), -60.0)

    def testFollowsTheGainAtOnce(self):
        self.measure()
        # the gain of the SDR is turned up by 12 dB: everything is, and nothing opens
        self.measure({channel: -48.0 for channel in self.squelch.channels})
        self.assertAlmostEqual(self.squelch.noise(), -48.0)
        self.assertGreater(self.squelch.threshold(A), -48.0)
        self.measure({channel: -70.0 for channel in self.squelch.channels})
        self.assertAlmostEqual(self.squelch.threshold(A), -70.0 + AutoSquelch.MARGIN)

    def testACarrierThatDoesNotGoAwayIsLeftAloneAfterAWhile(self):
        for _ in range(int(AutoSquelch.WINDOW / 0.25) - 8):
            self.measure({C: -40.0})
        # still heard: it has not been there for long enough
        self.assertLess(self.squelch.threshold(C), -40.0)
        for _ in range(16):
            self.measure({C: -40.0})
        self.assertGreater(self.squelch.threshold(C), -40.0)
        # the others are as they were
        self.assertAlmostEqual(self.squelch.threshold(A), -60.0 + AutoSquelch.MARGIN)

    def testAChannelThatIsUsedNowAndThenStaysAudible(self):
        for i in range(int(2 * AutoSquelch.WINDOW / 0.25)):
            # a minute on, a minute off
            self.measure({C: -40.0} if (i // 240) % 2 == 0 else None)
        self.measure({C: -40.0})
        self.assertLess(self.squelch.threshold(C), -40.0)

    def testIsHeardAgainOnceTheCarrierHasGone(self):
        for _ in range(int(AutoSquelch.WINDOW / 0.25) + 8):
            self.measure({C: -40.0})
        self.assertGreater(self.squelch.threshold(C), -40.0)
        self.measure()
        self.assertAlmostEqual(self.squelch.threshold(C), -60.0 + AutoSquelch.MARGIN)

    def testWhatWasLongAgoIsForgotten(self):
        self.measure({C: -80.0})
        for _ in range(int(AutoSquelch.WINDOW / 0.25) + 80):
            self.measure({C: -40.0})
        # that it was lower once, longer ago than is looked back, does not count
        self.assertGreater(self.squelch.threshold(C), -40.0)

    def testOfTwoChannelsTheFreeOneIsTheNoise(self):
        squelch = AutoSquelch([A, B], clock=lambda: self.now)
        squelch.onPower(A, power(-30))
        squelch.onPower(B, power(-60))
        self.assertAlmostEqual(squelch.noise(), -60.0)
        self.assertLess(squelch.threshold(A), -30.0)

    def testOneChannelIsComparedWithWhatItWasLikeBefore(self):
        squelch = AutoSquelch([A], clock=lambda: self.now)
        squelch.onPower(A, power(-60))
        self.now += 5
        squelch.onPower(A, power(-35))
        self.assertAlmostEqual(squelch.noise(), -60.0)
        self.assertLess(squelch.threshold(A), -35.0)

    def testAChannelThatIsNotListenedToIsIgnored(self):
        self.squelch.onPower(123, power(-10))
        self.assertIsNone(self.squelch.strongest())

    def testNothingAtAllIsNotAMeasurement(self):
        self.measure()
        # no samples for a moment: that is not how quiet the band is
        for channel in (A, B, C):
            self.squelch.onPower(channel, 0.0)
        self.squelch.onPower(D, float("nan"))
        self.assertAlmostEqual(self.squelch.noise(), -60.0)
        self.assertAlmostEqual(self.squelch.level(D), -60.0)
