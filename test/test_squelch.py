from owrx.squelch import AutoSquelch, toDb, SILENCE
from unittest import TestCase

A, B, C, D, E = 462550000, 462562500, 462575000, 462587500, 462600000
SEVEN = [162400000 + n * 25000 for n in range(7)]


def power(db):
    return 10 ** (db / 10)


class AutoSquelchTest(TestCase):
    def setUp(self):
        self.now = 1000.0
        self.squelch = AutoSquelch([A, B, C, D, E], clock=lambda: self.now)

    def measure(self, levels=None, seconds=0.25, noise=-60.0):
        """All channels at the level of the noise, but for those that are named."""
        self.now += seconds
        for channel in self.squelch.channels:
            self.squelch.onPower(channel, power((levels or {}).get(channel, noise)))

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
        self.squelch.onPower(A, power(-60.0))
        self.assertIsNotNone(self.squelch.threshold(A))
        self.assertIsNone(self.squelch.threshold(B))

    def testTheNoiseIsWhatTheQuietestChannelIsAt(self):
        self.measure()
        self.assertAlmostEqual(self.squelch.noise(), -60.0)
        self.assertAlmostEqual(self.squelch.threshold(A), -60.0 + AutoSquelch.OPEN)

    def testSomebodyOnAChannelStandsOut(self):
        self.measure({B: -35.0})
        self.assertAlmostEqual(self.squelch.noise(), -60.0)
        self.assertAlmostEqual(self.squelch.over(B), 25.0)
        self.assertAlmostEqual(self.squelch.over(A), 0.0)
        self.assertAlmostEqual(self.squelch.strongest(), -35.0)
        # and does not make it harder for the others to be heard
        self.assertAlmostEqual(self.squelch.threshold(A), -60.0 + AutoSquelch.OPEN)
        self.assertGreater(-35.0, self.squelch.threshold(B))

    def testMostChannelsInUseAtOnce(self):
        # Weather radio as it was found on the air: four of seven channels have a station that never
        # stops. Taking what half of the channels are below for the noise made a station the noise,
        # and only the strongest of them was heard.
        squelch = AutoSquelch(SEVEN, clock=lambda: self.now)
        stations = {SEVEN[0]: -42.0, SEVEN[1]: -30.0, SEVEN[2]: -37.0, SEVEN[6]: -41.0}
        for _ in range(2400):
            self.now += 0.25
            for channel in SEVEN:
                squelch.onPower(channel, power(stations.get(channel, -60.0)))
        self.assertAlmostEqual(squelch.noise(), -60.0)
        for channel, level in stations.items():
            self.assertAlmostEqual(squelch.over(channel), level + 60.0)
            self.assertGreater(level, squelch.threshold(channel))
        self.assertLess(-60.0, squelch.threshold(SEVEN[3]))

    def testFollowsTheGainAtOnce(self):
        for _ in range(100):
            self.measure()
        # the gain of the SDR goes up by 15 dB: so does everything, noise included
        self.measure(noise=-45.0)
        self.assertAlmostEqual(self.squelch.noise(), -45.0)
        for channel in self.squelch.channels:
            self.assertAlmostEqual(self.squelch.over(channel), 0.0)
            self.assertLess(-45.0, self.squelch.threshold(channel))

    def testAChannelThatTransmitsAllTheTimeIsHeardAllTheTime(self):
        for _ in range(2400):
            self.measure({B: -40.0})
        # ten minutes of it, and it has not become the noise of its channel
        self.assertAlmostEqual(self.squelch.over(B), 20.0)
        self.assertGreater(-40.0, self.squelch.threshold(B))

    def testAChannelThatIsAlwaysALittleNoisierIsNotSomebody(self):
        # the edge of a filter, a spur: its own noise, which it has to stand out of like any other
        for _ in range(100):
            self.measure({B: -58.0})
        self.assertAlmostEqual(self.squelch.over(B), 0.0)
        self.assertAlmostEqual(self.squelch.threshold(B), -58.0 + AutoSquelch.OPEN)
        self.assertAlmostEqual(self.squelch.threshold(A), -60.0 + AutoSquelch.OPEN)
        # more than that is not noise but somebody weak
        for _ in range(100):
            self.measure({C: -55.0})
        self.assertAlmostEqual(self.squelch.over(C), 5.0)

    def testAChannelThatIsBeingHeardHasLessToReach(self):
        self.measure()
        opens = self.squelch.threshold(A)
        goesOn = self.squelch.threshold(A, heard=True)
        self.assertAlmostEqual(opens - goesOn, AutoSquelch.HYSTERESIS)
        # a signal between the two: not enough to begin, enough to go on
        self.assertLess(-54.0, opens)
        self.assertGreater(-54.0, goesOn)

    def testTheListenerSaysHowFarAChannelHasToStandOut(self):
        self.measure()
        self.assertAlmostEqual(self.squelch.threshold(A, margin=3.0), -57.0)
        self.assertAlmostEqual(self.squelch.threshold(A, margin=20.0), -40.0)
        # what is being heard goes on a little below that, but never down in the noise
        self.assertAlmostEqual(self.squelch.threshold(A, heard=True, margin=20.0), -44.0)
        self.assertAlmostEqual(self.squelch.threshold(A, heard=True, margin=3.0), -59.0)
        self.assertAlmostEqual(self.squelch.threshold(A, heard=True, margin=0.5), -59.5)

    def testWhereFewChannelsCanBeHeardLessIsAsked(self):
        # thirty channels that open on a moment of noise are a nuisance, two are not
        self.assertEqual(self.squelch.margins(8.0, 30)[0], 8.0)
        self.assertEqual(self.squelch.margins(8.0, 8)[0], 6.0)
        self.assertEqual(self.squelch.margins(8.0, 2)[0], 4.0)
        self.assertEqual(self.squelch.margins(8.0, None)[0], 8.0)
        # but no less than a little, unless the listener has asked for less than that anyway
        self.assertEqual(self.squelch.margins(5.0, 1)[0], 3.0)
        self.assertEqual(self.squelch.margins(2.0, 1)[0], 2.0)

    def testOfTwoChannelsTheFreeOneIsTheNoise(self):
        squelch = AutoSquelch([A, B], clock=lambda: self.now)
        squelch.onPower(A, power(-30.0))
        squelch.onPower(B, power(-60.0))
        self.assertAlmostEqual(squelch.noise(), -60.0)
        self.assertAlmostEqual(squelch.over(A), 30.0)

    def testOneChannelIsComparedWithWhatItWasLikeBefore(self):
        squelch = AutoSquelch([A], clock=lambda: self.now)
        squelch.onPower(A, power(-60.0))
        self.now += 20
        squelch.onPower(A, power(-35.0))
        self.assertAlmostEqual(squelch.noise(), -60.0)
        self.assertAlmostEqual(squelch.over(A), 25.0)

    def testOneChannelForgetsWhatWasLongAgo(self):
        squelch = AutoSquelch([A], clock=lambda: self.now)
        squelch.onPower(A, power(-80.0))
        self.now += AutoSquelch.WINDOW + 2 * AutoSquelch.STRETCH
        squelch.onPower(A, power(-60.0))
        self.assertAlmostEqual(squelch.noise(), -60.0)

    def testAChannelThatIsNotListenedToIsIgnored(self):
        self.squelch.onPower(999, power(-10.0))
        self.assertIsNone(self.squelch.strongest())

    def testNothingAtAllIsNotAMeasurement(self):
        self.measure()
        self.squelch.onPower(A, 0.0)
        self.assertAlmostEqual(self.squelch.level(A), -60.0)
        self.assertAlmostEqual(self.squelch.noise(), -60.0)
