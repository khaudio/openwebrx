from unittest import TestCase, skipIf
import math
import time

try:
    from csdr.chain.analog import NFm, Am
    from csdr.chain.demodulator import WideIfChain
    from owrx.dsp import ClientDemodulatorChain
    from pycsdr.modules import Buffer, AudioResampler
    from pycsdr.types import Format
except ImportError:
    # these need the csdr bindings
    NFm = None

AUDIO = 12000


def fm(rate, deviation, seconds=3.0, tone=1000):
    """FM that moves the carrier by as much as is said with a tone, at a rate, as an SDR's samples."""
    from array import array
    samples = array("f")
    beta = deviation / tone
    step = 2 * math.pi * tone / rate
    for n in range(int(rate * seconds)):
        phase = beta * math.sin(step * n)
        samples.append(0.5 * math.cos(phase))
        samples.append(0.5 * math.sin(phase))
    return samples.tobytes()


def through(chain, samples, want):
    """What a chain puts out for the samples, as floats: as many as are wanted."""
    from array import array
    source = Buffer(Format.COMPLEX_FLOAT)
    out = Buffer(Format.FLOAT)
    reader = out.getReader()
    chain.setReader(source.getReader())
    chain.setWriter(out)
    heard = array("f")
    source.write(samples)
    end = time.monotonic() + 5
    while time.monotonic() < end and len(heard) < want:
        data = reader.read()
        if data is None:
            break
        heard.frombytes(data.tobytes())
    chain.stop()
    reader.stop()
    return heard


def rms(samples):
    return math.sqrt(sum(s * s for s in samples) / len(samples))


@skipIf(NFm is None, "needs the csdr bindings, which are not installed here")
class WideIfTest(TestCase):
    """A demodulator that takes its channel at twice the audio rate, for a filter wider than 12 kHz."""

    def testFmComesDownToTheAudioRateBeforeItsAgc(self):
        chain = NFm(AUDIO)
        try:
            chain.setWide(True)
            self.assertIsInstance(chain.workers[2], AudioResampler)
            # the AGC is last: it runs at the audio rate, with the times it was made for
            self.assertIs(chain.workers[-1], chain.agc)
            chain.setSampleRate(11025)
            self.assertIsInstance(chain.workers[2], AudioResampler)
            chain.setWide(False)
            self.assertEqual(4, len(chain.workers))
            self.assertFalse(any(isinstance(w, AudioResampler) for w in chain.workers))
        finally:
            chain.stop()

    def testAmToo(self):
        chain = Am()
        try:
            chain.setSampleRate(AUDIO)
            chain.setWide(True)
            self.assertIsInstance(chain.workers[1], AudioResampler)
            chain.setWide(False)
            self.assertEqual(3, len(chain.workers))
        finally:
            chain.stop()
        # told before it knows its rate: wide as soon as it does
        chain = Am()
        try:
            chain.setWide(True)
            self.assertEqual(3, len(chain.workers))
            chain.setSampleRate(AUDIO)
            self.assertIsInstance(chain.workers[1], AudioResampler)
        finally:
            chain.stop()

    def testWideFmIsAsLoudAsNarrow(self):
        # FmDemod puts out the phase step, half as large at twice the rate; the AGC has to make up
        # for it. FM with 2.5 kHz deviation, which at the audio rate needs gain to be heard.
        narrow = NFm(AUDIO)
        heardNarrow = through(narrow, fm(AUDIO, 2500), 2 * AUDIO)
        wide = NFm(AUDIO)
        wide.setWide(True)
        heardWide = through(wide, fm(2 * AUDIO, 2500), 2 * AUDIO)
        # the same second of both, after the AGC has settled
        a, b = rms(heardNarrow[AUDIO:2 * AUDIO]), rms(heardWide[AUDIO:2 * AUDIO])
        self.assertGreater(a, 0.1)
        self.assertLess(abs(20 * math.log10(b / a)), 1.0, (a, b))

    def testTheChainTakesItWideWhereNothingIsOnTopOfIt(self):
        chain = ClientDemodulatorChain(NFm(AUDIO), 2400000, AUDIO, 48000, "none", False, 0, None)
        try:
            self.assertEqual(2 * AUDIO, chain.selector.outputRate)
            self.assertTrue(chain.demodulator.wide)
            # the listener's audio is not converted: it comes out at the audio rate
            self.assertEqual(AUDIO, chain._getClientAudioInputRate())
        finally:
            chain.stop()
