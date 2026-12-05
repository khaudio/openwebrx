from unittest import TestCase, skipIf
import math
import struct
import threading

try:
    from csdr.chain.clientaudio import ClientAudioChain, Converter
    from pycsdr.modules import Buffer
    from pycsdr.types import Format
except ImportError:
    # needs the csdr bindings
    ClientAudioChain = None


@skipIf(ClientAudioChain is None, "needs the csdr bindings, which are not installed here")
class ClientAudioChainTest(TestCase):
    """What a demodulator puts out, turned into what the page takes."""

    FORMATS = ["FLOAT", "SHORT", "COMPLEX_FLOAT", "COMPLEX_SHORT"]

    def chain(self, format, inputRate, clientRate=12000, compression="adpcm", nr=False):
        chain = ClientAudioChain(format, inputRate, clientRate, compression, nr, 0)
        # the way it is used: something to read from, something to write to
        self.source = Buffer(format)
        self.sink = Buffer(chain.getOutputFormat())
        chain.setReader(self.source.getReader())
        chain.setWriter(self.sink)
        return chain

    def comesOut(self, seconds=3.0):
        """How much the chain puts out for half a second of a tone."""
        reader = self.sink.getReader()
        got = []

        def read():
            data = reader.read()
            if data is not None:
                got.append(len(data.tobytes()))

        thread = threading.Thread(target=read, daemon=True)
        thread.start()
        tone = [int(8000 * math.sin(2 * math.pi * 1000 * n / 12000)) for n in range(6000)]
        self.source.write(struct.pack("{}h".format(len(tone)), *tone))
        thread.join(seconds)
        reader.stop()
        return sum(got)

    def testNoiseReductionOnAudioThatNeedsNothingElseDone(self):
        # A zone of analog channels puts out what the page takes as it is. Switching noise reduction on used to leave the
        # audio in the format of the filter, which the encoder after it does not take: no audio from there on.
        chain = self.chain(Format.SHORT, 12000)
        chain.setNrEnabled(True)
        self.assertEqual(chain.getOutputFormat(), Format.CHAR)
        self.assertGreater(self.comesOut(), 0)
        chain.setNrEnabled(False)
        self.assertEqual(chain.getOutputFormat(), Format.CHAR)
        self.assertGreater(self.comesOut(), 0)
        chain.stop()

    def testAConverterEndsInWhatThePageTakes(self):
        for name in self.FORMATS:
            format = getattr(Format, name)
            stereo = name.startswith("COMPLEX")
            for inputRate in (8000, 12000, 48000):
                # there is no noise reduction for stereo
                for nr in ((False,) if stereo else (False, True)):
                    converter = Converter(format, inputRate, 12000, nr, 0)
                    wanted = Format.COMPLEX_SHORT if stereo else Format.SHORT
                    what = "{} at {} Hz, noise reduction {}".format(name, inputRate, "on" if nr else "off")
                    if converter.empty():
                        self.assertEqual(format, wanted, what)
                    else:
                        self.assertEqual(converter.getOutputFormat(), wanted, what)
                    converter.stop()

    def testNoiseReductionGoesOnAndOffWhateverComesIn(self):
        for name in ("FLOAT", "SHORT"):
            for inputRate in (8000, 12000, 48000):
                for compression in ("adpcm", "none"):
                    chain = self.chain(getattr(Format, name), inputRate, compression=compression)
                    before = chain.getOutputFormat()
                    for nr in (True, False, True):
                        chain.setNrEnabled(nr)
                        what = "{} at {} Hz, {}, noise reduction {}".format(name, inputRate, compression, nr)
                        self.assertEqual(chain.getOutputFormat(), before, what)
                    chain.stop()
