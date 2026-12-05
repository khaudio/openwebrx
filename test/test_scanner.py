from owrx.scanner import ChannelPowers, ChannelScanner, fftSizeFor, parseChannels, parseChannelNames
from unittest import TestCase

A, B, C = 851012500, 851512500, 852012500


class ParseChannelsTest(TestCase):
    def testReadsAList(self):
        self.assertEqual(parseChannels("851.0125, 851.5125 852.0125;851.0125"), [A, B, C])

    def testLeavesOutWhatIsNotAFrequency(self):
        self.assertEqual(parseChannels("851.0125, control, -3, 0, 852.0125"), [A, C])
        self.assertEqual(parseChannels("851.0125 -3 0 852.0125 inf"), [A, C])
        for text in (None, "", "   ", 851.0125, ["851.0125"]):
            self.assertEqual(parseChannels(text), [])
            self.assertEqual(parseChannelNames(text), {})

    def testAFrequencyCanHaveAName(self):
        text = "851.0125 Fire 1, 851.5125 Dispatch; 852.0125"
        self.assertEqual(parseChannels(text), [A, B, C])
        self.assertEqual(parseChannelNames(text), {A: "Fire 1", B: "Dispatch"})

    def testOneChannelToALine(self):
        text = "851.0125 Fire 1\n851.5125\n852.0125   Public  works\n"
        self.assertEqual(parseChannels(text), [A, B, C])
        self.assertEqual(parseChannelNames(text), {A: "Fire 1", C: "Public works"})

    def testANameBelongsToTheFrequencyBeforeIt(self):
        # several frequencies between two commas: the name is that of the last
        self.assertEqual(parseChannelNames("851.0125 851.5125 Dispatch"), {B: "Dispatch"})
        # what comes before any frequency is nobody's name
        self.assertEqual(parseChannelNames("Dispatch 851.0125"), {})
        self.assertEqual(parseChannels("Dispatch 851.0125"), [A])

    def testTheNameOfAFrequencyThatIsListedTwiceIsThatOfTheFirst(self):
        text = "851.0125 Fire, 851.0125 Again, 851.5125"
        self.assertEqual(parseChannels(text), [A, B])
        self.assertEqual(parseChannelNames(text), {A: "Fire"})


class FftSizeTest(TestCase):
    def testANarrowChannelIsSeveralBins(self):
        for rate in (2400000, 8000000, 10000000, 20000000):
            size = fftSizeFor(rate)
            self.assertLessEqual(rate / size, 2500, rate)
            # and no finer than it has to be: every bin costs
            self.assertGreater(rate / (size / 2), 2500, rate)
        self.assertEqual(fftSizeFor(8000000), 4096)
        self.assertEqual(fftSizeFor(250000), 1024)


class ChannelPowersTest(TestCase):
    def setUp(self):
        # 8 MHz around 852 MHz in 4096 bins of 1953 Hz
        self.center, self.rate, self.size = 852000000, 8000000, 4096
        self.powers = ChannelPowers([A, B, C], self.center, self.rate, self.size)

    def spectrum(self, signals):
        spectrum = [-90.0] * self.size
        for frequency, level in signals.items():
            middle = (frequency - self.center) * self.size / self.rate + self.size / 2
            for i in range(int(middle) - 2, int(middle) + 4):
                spectrum[i] = level
        return spectrum

    def testNoiseOnly(self):
        levels = self.powers.measure(self.spectrum({}))
        self.assertEqual(set(levels), {A, B, C})
        for level in levels.values():
            self.assertAlmostEqual(level, 0)

    def testACarrierStandsOut(self):
        levels = self.powers.measure(self.spectrum({B: -60.0}))
        self.assertGreater(levels[B], 20)
        self.assertAlmostEqual(levels[A], 0)
        self.assertAlmostEqual(levels[C], 0)

    def testNeighbourDoesNotCount(self):
        # 25 kHz away
        levels = self.powers.measure(self.spectrum({B + 25000: -40.0}))
        self.assertAlmostEqual(levels[B], 0)

    def testChannelsOutsideTheBandAreLeftOut(self):
        powers = ChannelPowers([A, 860000000, 840000000], self.center, self.rate, self.size)
        self.assertEqual(set(powers.measure(self.spectrum({}))), {A})

    def testTheMiddleOfTheBandIsLeftOut(self):
        # every SDR has a spike there that is not a signal
        powers = ChannelPowers([self.center, A], self.center, self.rate, self.size)
        self.assertEqual(set(powers.measure(self.spectrum({}))), {A})

    def testASpectrumOfAnotherSizeSaysNothing(self):
        self.assertEqual(self.powers.measure([-90.0] * 1024), {})


class ChannelScannerTest(TestCase):
    def setUp(self):
        self.now = 1000.0
        self.tuned = []
        self.reachable = True
        self.scanner = ChannelScanner([A, B, C], self.tune, clock=lambda: self.now)

    def tune(self, frequency):
        self.tuned.append(frequency)
        return self.reachable

    def spectrum(self, *carriers, seconds=0.1):
        self.now += seconds
        self.scanner.onSpectrum({c: (20.0 if c in carriers else 0.0) for c in (A, B, C)})

    def call(self, slot=0, encrypted=False):
        self.scanner.onDecoder({"protocol": "DSD", "slot": slot, "sync": "voice", "encrypted": encrypted})

    def endOfCall(self, slot=0):
        self.scanner.onDecoder({"protocol": "DSD", "slot": slot, "sync": None})

    def testStaysPutWhileNothingHappens(self):
        self.scanner.onListenerTuned(A)
        for _ in range(50):
            self.spectrum()
        self.assertEqual(self.tuned, [])

    def testGoesToACarrier(self):
        self.scanner.onListenerTuned(A)
        self.spectrum(B)
        self.assertEqual(self.tuned, [B])

    def testGoesToACarrierFromWhereverItStarts(self):
        # a profile may start on a frequency that is not on the list
        self.spectrum(C)
        self.assertEqual(self.tuned, [C])

    def testStartingOffTheListIsNotAWishToStayThere(self):
        self.scanner.startAt(853000000)
        self.spectrum(C)
        self.assertEqual(self.tuned, [C])

    def testStartingOnTheListGivesThatChannelItsTime(self):
        self.scanner.startAt(A)
        self.spectrum(A)
        for _ in range(30):
            self.spectrum(A, B)
        self.assertEqual(self.tuned, [])

    def testStaysWithACall(self):
        self.scanner.onListenerTuned(A)
        self.spectrum(A)
        self.call()
        for _ in range(100):
            self.spectrum(A, B)
        self.assertEqual(self.tuned, [])

    def testGivesTheDecoderTimeToFindACall(self):
        self.scanner.onListenerTuned(A)
        self.spectrum(A)
        for _ in range(30):
            self.spectrum(A, B)
        # three seconds: still waiting for the decoder
        self.assertEqual(self.tuned, [])
        self.call()
        for _ in range(100):
            self.spectrum(A, B)
        self.assertEqual(self.tuned, [])

    def testLeavesACarrierThatHasNoCall(self):
        self.scanner.onListenerTuned(A)
        self.spectrum(A)
        for _ in range(45):
            self.spectrum(A, B)
        self.assertEqual(self.tuned, [B])

    def testDoesNotComeBackToACarrierThatNeverHasACall(self):
        self.scanner.onListenerTuned(A)
        for _ in range(45):
            self.spectrum(A)
        # A transmits all the time. B comes and goes, with nothing to decode either.
        for _ in range(60):
            self.spectrum(A, B)
        for _ in range(100):
            self.spectrum(A)
        self.assertEqual(self.tuned, [B])

    def testLooksAgainAfterAWhileAndThenLeavesItAloneForLonger(self):
        self.scanner.onListenerTuned(A)
        for _ in range(45):
            self.spectrum(A)
        self.spectrum(A, B)
        self.assertEqual(self.tuned, [B])
        self.spectrum(A)
        # B is silent again; A still transmits. After half a minute it gets another look.
        for _ in range(400):
            self.spectrum(A)
        self.assertEqual(self.tuned, [B, A])
        # and with nothing on it again, a minute passes before the next
        for _ in range(45):
            self.spectrum(A)
        self.spectrum(A, B)
        self.spectrum(A)
        for _ in range(400):
            self.spectrum(A)
        self.assertEqual(self.tuned, [B, A, B])

    def testANewTransmissionIsAlwaysWorthALook(self):
        self.scanner.onListenerTuned(A)
        for _ in range(45):
            self.spectrum(B)
        self.assertEqual(self.tuned, [B])
        for _ in range(45):
            self.spectrum(B, C)
        self.assertEqual(self.tuned, [B, C])
        # B was left because nothing was found on it. Now somebody new keys up there.
        self.spectrum()
        self.spectrum(B)
        self.assertEqual(self.tuned, [B, C, B])

    def testMovesOnWhenACallEndsAndAnotherChannelIsBusy(self):
        self.scanner.onListenerTuned(A)
        self.spectrum(A)
        self.call()
        self.spectrum(A, B)
        self.endOfCall()
        self.spectrum(B)
        self.assertEqual(self.tuned, [B])

    def testBothTimeSlotsCount(self):
        self.scanner.onListenerTuned(A)
        self.spectrum(A)
        self.call(0)
        self.call(1)
        self.endOfCall(0)
        for _ in range(100):
            self.spectrum(A, B)
        self.assertEqual(self.tuned, [])

    def testLeavesAnEncryptedCall(self):
        self.scanner.onListenerTuned(A)
        self.spectrum(A)
        self.call(encrypted=True)
        self.spectrum(A, B)
        self.assertEqual(self.tuned, [B])

    def testStaysOnAnEncryptedCallIfThereIsNowhereElseToGo(self):
        self.scanner.onListenerTuned(A)
        self.spectrum(A)
        self.call(encrypted=True)
        for _ in range(100):
            self.spectrum(A)
        self.assertEqual(self.tuned, [])

    def testAClearCallNextToAnEncryptedOneIsWorthStayingFor(self):
        self.scanner.onListenerTuned(A)
        self.spectrum(A)
        self.call(0, encrypted=True)
        self.call(1)
        for _ in range(100):
            self.spectrum(A, B)
        self.assertEqual(self.tuned, [])

    def testLosingTheSignalEndsTheCalls(self):
        self.scanner.onListenerTuned(A)
        self.spectrum(A)
        self.call()
        self.scanner.onDecoder({"protocol": "DSD", "signal": None})
        self.spectrum(B)
        self.assertEqual(self.tuned, [B])

    def testAListenerWhoTunesAwayIsLeftAlone(self):
        self.scanner.onListenerTuned(A)
        self.scanner.onListenerTuned(853000000)
        for _ in range(100):
            self.spectrum(A, B, C)
        self.assertEqual(self.tuned, [])

    def testScanningGoesOnWhenTheListenerComesBack(self):
        self.scanner.onListenerTuned(853000000)
        self.spectrum(B)
        self.scanner.onListenerTuned(A + 300)
        self.spectrum(B)
        self.assertEqual(self.tuned, [B])

    def testAListenerCanGoBackToAChannelThatWasLeft(self):
        self.scanner.onListenerTuned(A)
        for _ in range(45):
            self.spectrum(A)
        self.spectrum(A, B)
        self.assertEqual(self.tuned, [B])
        self.scanner.onListenerTuned(A)
        # it gets its time again, even though nothing was found on it before
        for _ in range(30):
            self.spectrum(A, B)
        self.assertEqual(self.tuned, [B])

    def testHysteresis(self):
        self.scanner.onListenerTuned(A)
        self.now += 0.1
        self.scanner.onSpectrum({A: 0.0, B: 6.5, C: 0.0})
        # not enough to count as a carrier
        self.assertEqual(self.tuned, [])
        self.now += 0.1
        self.scanner.onSpectrum({A: 0.0, B: 9.0, C: 0.0})
        self.assertEqual(self.tuned, [B])

    def testAChannelThatCannotBeReachedIsNotTriedAgain(self):
        self.reachable = False
        self.scanner.onListenerTuned(A)
        for _ in range(20):
            self.spectrum(B)
        self.assertEqual(self.tuned, [B])
