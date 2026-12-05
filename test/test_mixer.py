from owrx.mixer import AudioMixer
from array import array
from threading import Thread
from unittest import TestCase
import sys
import time


def audio(*values):
    data = array("h", values)
    if sys.byteorder != "little":
        data.byteswap()
    return data.tobytes()


def samples(data):
    values = array("h", data)
    if sys.byteorder != "little":
        values.byteswap()
    return list(values)


class AudioMixerTest(TestCase):
    def setUp(self):
        # ticks of four samples, a lead of eight
        self.mixer = AudioMixer(rate=200, tick=0.02, lead=0.04, most=0.5)

    def testNothingToMix(self):
        self.assertIsNone(self.mixer.mix())

    def testASourceWaitsForItsLead(self):
        self.mixer.feed("a", audio(1, 2, 3, 4))
        self.assertIsNone(self.mixer.mix())
        self.mixer.feed("a", audio(5, 6, 7, 8))
        self.assertEqual(samples(self.mixer.mix()), [1, 2, 3, 4])
        self.assertEqual(samples(self.mixer.mix()), [5, 6, 7, 8])
        self.assertIsNone(self.mixer.mix())

    def testOneSourcePassesThroughUnchanged(self):
        data = audio(*range(100, 116))
        self.mixer.feed("a", data)
        out = b"".join(self.mixer.mix() for _ in range(4))
        self.assertEqual(out, data)

    def testTwoSourcesAreAddedUp(self):
        self.mixer.feed("a", audio(*[100] * 8))
        self.mixer.feed("b", audio(*[-30] * 8))
        self.assertEqual(samples(self.mixer.mix()), [70] * 4)
        self.assertEqual(samples(self.mixer.mix()), [70] * 4)

    def testTheSumDoesNotWrapAround(self):
        self.mixer.feed("a", audio(*[30000] * 8))
        self.mixer.feed("b", audio(*[30000, -30000] * 4))
        self.assertEqual(samples(self.mixer.mix()), [32767, 0, 32767, 0])
        self.mixer.feed("c", audio(*[-30000] * 12))
        self.mixer.feed("d", audio(*[-30000] * 12))
        self.assertEqual(samples(self.mixer.mix())[1], -32768)

    def testASourceThatJoinsLaterIsMixedIn(self):
        self.mixer.feed("a", audio(*[10] * 16))
        self.assertEqual(samples(self.mixer.mix()), [10] * 4)
        self.mixer.feed("b", audio(*[5] * 8))
        self.assertEqual(samples(self.mixer.mix()), [15] * 4)
        self.assertEqual(samples(self.mixer.mix()), [15] * 4)
        # b has run dry, a goes on
        self.assertEqual(samples(self.mixer.mix()), [10] * 4)

    def testAShortRestIsFilledWithSilence(self):
        self.mixer.feed("a", audio(*[10] * 10))
        self.mixer.mix()
        self.mixer.mix()
        self.assertEqual(samples(self.mixer.mix()), [10, 10, 0, 0])

    def testASourceThatRanDryWaitsForItsLeadAgain(self):
        self.mixer.feed("a", audio(*[10] * 8))
        self.mixer.mix()
        self.mixer.mix()
        self.mixer.feed("a", audio(*[20] * 4))
        self.assertIsNone(self.mixer.mix())
        self.mixer.feed("a", audio(*[20] * 4))
        self.assertEqual(samples(self.mixer.mix()), [20] * 4)

    def testWhatNobodyTakesDoesNotPileUp(self):
        for _ in range(100):
            self.mixer.feed("a", audio(*[1] * 20))
        self.assertLessEqual(len(self.mixer.waiting["a"]), 200)

    def testHalfASampleIsKept(self):
        data = audio(*range(1, 9))
        self.mixer.feed("a", data[:9])
        self.mixer.feed("a", data[9:])
        out = b"".join(self.mixer.mix() for _ in range(2))
        self.assertEqual(out, data)

    def testHalfASampleAtTheEndOfWhatIsWaitingIsNotTornApart(self):
        data = audio(*range(1, 13))
        self.mixer.feed("a", data[:17])
        self.assertEqual(samples(self.mixer.mix()), [1, 2, 3, 4])
        self.assertEqual(samples(self.mixer.mix()), [5, 6, 7, 8])
        # one byte is left, and the source has run dry
        self.assertIsNone(self.mixer.mix())
        self.mixer.feed("a", data[17:])
        self.mixer.feed("a", audio(*[0] * 8))
        self.assertEqual(samples(self.mixer.mix()), [9, 10, 11, 12])

    def testRunsAtThePaceOfTheAudio(self):
        mixer = AudioMixer(rate=8000, tick=0.02, lead=0.04)
        written = []
        thread = Thread(target=mixer.run, args=(lambda data: written.append((time.monotonic(), data)),))
        thread.start()
        try:
            # a second and a half of audio at once
            mixer.feed("a", audio(*[7] * 12000))
            time.sleep(0.5)
        finally:
            mixer.stop()
            thread.join(2)
        self.assertFalse(thread.is_alive())
        total = sum(len(data) for _, data in written) / 2 / 8000
        # half a second has passed: about half a second has been handed on, not all of it
        self.assertGreater(total, 0.35)
        self.assertLess(total, 0.65)


class MixingDeskTest(TestCase):
    """What can be done to the sources and to their sum."""

    def mixer(self, **how):
        # ticks of four samples, a lead of four
        return AudioMixer(rate=200, tick=0.02, lead=0.02, most=1.0, **how)

    def out(self, mixer, ticks):
        result = []
        for _ in range(ticks):
            data = mixer.mix()
            if data is not None:
                result += samples(data)
        return result

    def testASourceHasAGainOfItsOwn(self):
        mixer = self.mixer()
        mixer.setGain("a", 0.5)
        mixer.feed("a", audio(*[1000] * 4))
        mixer.feed("b", audio(*[100] * 4))
        self.assertEqual(samples(mixer.mix()), [600] * 4)
        self.assertEqual(mixer.meters()[0], {"a": 500 / 32767, "b": 100 / 32767})

    def testASourceThatIsTurnedOffIsLeftOut(self):
        mixer = self.mixer()
        mixer.setGain("a", 0)
        mixer.feed("a", audio(*[1000] * 4))
        mixer.feed("b", audio(*[100] * 4))
        self.assertEqual(samples(mixer.mix()), [100] * 4)
        mixer.setGain("a", 1.0)
        mixer.feed("a", audio(*[1000] * 4))
        self.assertEqual(samples(mixer.mix()), [1000] * 4)

    def testNothingGoesOutWhileAllThatTalkAreTurnedOff(self):
        mixer = self.mixer()
        mixer.setGain("a", 0)
        mixer.feed("a", audio(*[1000] * 8))
        self.assertIsNone(mixer.mix())
        mixer.setGain("a", 1.0)
        self.assertEqual(samples(mixer.mix()), [1000] * 4)

    def testTwoThatTalkAtOnceAreTurnedDownTogether(self):
        mixer = self.mixer(auto=True)
        mixer.feed("a", audio(*[10000] * 16))
        # one alone is as loud as it is
        self.assertEqual(samples(mixer.mix()), [10000] * 4)
        mixer.feed("b", audio(*[10000] * 8))
        # two are 3 dB down each, and get there over a tick, not in a step
        first = samples(mixer.mix())
        self.assertEqual(first, sorted(first, reverse=True))
        self.assertLess(first[0], 20000)
        self.assertEqual(first[-1], 14142)
        self.assertEqual(samples(mixer.mix()), [14142] * 4)
        # and one alone comes back up
        back = samples(mixer.mix())
        self.assertEqual(back[-1], 10000)

    def testItIsThoseWhoTalkThatCountNotThoseWhoCould(self):
        mixer = self.mixer(auto=True)
        mixer.setGain("b", 0)
        mixer.feed("a", audio(*[10000] * 4))
        mixer.feed("b", audio(*[10000] * 4))
        self.assertEqual(samples(mixer.mix()), [10000] * 4)

    def testTheLimiterKeepsTheSumBelowItsCeiling(self):
        mixer = self.mixer(limit=-6.0)
        ceiling = int(32767 * 10 ** (-6 / 20)) + 1
        quiet, loud = [1000, -1000] * 2, [30000, -30000] * 2
        for tick in (quiet, quiet, loud, loud, quiet, quiet):
            mixer.feed("a", audio(*tick))
        out = []
        reduced = []
        for _ in range(8):
            data = mixer.mix()
            out += samples(data) if data is not None else []
            reduced.append(mixer.meters()[2])
        # all of it comes out, a tick late
        self.assertEqual(len(out), 24)
        self.assertEqual(out[:4], quiet)
        self.assertLessEqual(max(abs(v) for v in out), ceiling)
        # the loud part is as loud as it may be, not quieter
        self.assertGreater(max(abs(v) for v in out[8:16]), ceiling * 0.95)
        # it was on its way down before the loud part came, and what follows comes up again slowly
        self.assertLess(abs(out[7]), 1000 * 0.6)
        self.assertLess(abs(out[16]), 1000 * 0.6)
        self.assertGreater(abs(out[23]), abs(out[16]))
        # and the meter says by how much it was down: about 5 dB from 30000 to the ceiling
        self.assertAlmostEqual(max(reduced), 5.2, delta=0.3)
        self.assertEqual(reduced[-1], 0.0)

    def testTheLimiterLeavesAloneWhatIsBelowItsCeiling(self):
        mixer = self.mixer(limit=-3.0)
        data = audio(*range(-8000, 8000, 1000))
        mixer.feed("a", data)
        self.assertEqual(self.out(mixer, 6), samples(data))
        self.assertEqual(mixer.meters()[2], 0.0)

    def testWhatTheLimiterHoldsBackComesOutWhenNothingFollows(self):
        mixer = self.mixer(limit=-3.0)
        mixer.feed("a", audio(*[500] * 4))
        self.assertIsNone(mixer.mix())
        self.assertEqual(samples(mixer.mix()), [500] * 4)
        self.assertIsNone(mixer.mix())

    def testRunsUntilWhatIsHeldBackIsOut(self):
        mixer = self.mixer(limit=-3.0)
        got = []
        thread = Thread(target=mixer.run, args=(got.append,), daemon=True)
        thread.start()
        mixer.feed("a", audio(*[500] * 8))
        time.sleep(0.3)
        mixer.stop()
        thread.join(2)
        self.assertEqual(samples(b"".join(got)), [500] * 8)

    def testAMeterShowsWhatWasLoudestSinceItWasLastLookedAt(self):
        mixer = self.mixer()
        mixer.feed("a", audio(*([20000] * 4 + [100] * 4)))
        mixer.mix()
        mixer.mix()
        peaks, out, reduction = mixer.takeMeters()
        self.assertAlmostEqual(peaks["a"], 20000 / 32767)
        self.assertAlmostEqual(out, 20000 / 32767)
        self.assertEqual(reduction, 0.0)
        self.assertEqual(mixer.takeMeters(), ({}, 0.0, 0.0))
