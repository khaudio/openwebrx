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
