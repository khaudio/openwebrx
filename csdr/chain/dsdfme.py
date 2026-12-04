from csdr.chain import Chain
from csdr.chain.demodulator import BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, \
    DialFrequencyReceiver, MetaProvider, TunerUser, ChannelScanUser, WidebandUser
from csdr.chain.selector import Selector
from csdr.module import Module
from csdr.module.dsdfme import DsdFmeModule, PhaseStepModule
from owrx.dsdfme import INPUT_RATE, OUTPUT_RATE, MODES
from owrx.mixer import AudioMixer
from pycsdr.modules import Buffer, FmDemod, DcBlock, Gain, Limit, Convert, Writer
from pycsdr.types import Format
from threading import Lock, Thread
import pickle

import logging

logger = logging.getLogger(__name__)


def decoderWorkers(mode: str, module: DsdFmeModule) -> list:
    """What turns a channel, as it is cut out of what the SDR receives, into voice."""
    if MODES[mode].phaseStep:
        # for signals that are modulated in phase: the change of phase per symbol, which dsd-fme
        # decodes far better than what an FM discriminator gives
        return [PhaseStepModule(MODES[mode].phaseStep), module]
    return [
        FmDemod(),
        DcBlock(),
        # full scale here is a deviation of half the sample rate. These signals deviate by a few
        # kHz. Bring them to where other receivers put them, and where dsd-fme expects them.
        Gain(Format.FLOAT, 4.0),
        Limit(Format.FLOAT),
        Convert(Format.FLOAT, Format.SHORT),
        module,
    ]


class DsdFme(BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, DialFrequencyReceiver, MetaProvider,
             TunerUser, ChannelScanUser):
    """
    Digital voice by way of DSD-FME. It wants what an FM receiver has at its discriminator, the way
    other receivers put it out as audio. For signals that are modulated in phase it is given the
    change of phase per symbol instead, which it decodes far better.
    """

    def __init__(self, mode: str, system: str = None):
        self.mode = mode
        self.module = DsdFmeModule(mode, system)
        super().__init__(decoderWorkers(mode, self.module))

    def getFixedIfSampleRate(self) -> int:
        return INPUT_RATE

    def getFixedAudioRate(self) -> int:
        return OUTPUT_RATE

    def supportsSquelch(self) -> bool:
        return False

    def setMetaWriter(self, writer: Writer) -> None:
        self.module.setMetaWriter(writer)

    def setDialFrequency(self, frequency: int) -> None:
        self.module.setDialFrequency(frequency)

    def setTuner(self, tuner) -> None:
        self.module.setTuner(tuner)

    def scans(self) -> bool:
        # what follows calls by itself is not taken anywhere
        return not MODES[self.mode].follow

    def setCallListener(self, listener) -> None:
        self.module.setCallListener(listener)

    def reportTuned(self, frequency: int) -> None:
        self.module.reportTuned(frequency)


class BankOutlet(Module):
    """
    Where a bank of decoders sits in the chain of a listener. What that chain cuts out for it, it
    never reads: the bank takes its channels from all that the SDR receives. What the bank has mixed
    goes out from here.
    """

    def getInputFormat(self) -> Format:
        return Format.COMPLEX_FLOAT

    def getOutputFormat(self) -> Format:
        return Format.SHORT

    def write(self, data: bytes) -> None:
        writer = self.writer
        if writer is not None:
            writer.write(data)


class DsdFmeBank(BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, MetaProvider, WidebandUser):
    """
    One decoder for each of several channels, all at work at once, and their voice mixed into what
    the listener hears. A decoder that is taken from channel to channel misses the call that begins
    where it is not; here no call is missed, at the price of a decoder per channel.
    """

    # how close to the edge of what the SDR receives a channel may be, in Hz
    MARGIN = 10000

    def __init__(self, mode: str, system: str, channels: list, bandpass: tuple):
        self.mode = mode
        self.system = system
        self.channels = list(channels)
        self.bandpass = bandpass
        self.metaWriter = None
        self.lock = Lock()
        self.branches = []
        self.listening = []
        self.mixer = None
        self.outlet = BankOutlet()
        super().__init__([self.outlet])

    def getFixedIfSampleRate(self) -> int:
        return INPUT_RATE

    def getFixedAudioRate(self) -> int:
        return OUTPUT_RATE

    def supportsSquelch(self) -> bool:
        return False

    def setMetaWriter(self, writer: Writer) -> None:
        self.metaWriter = writer
        self._announce()

    def setWideband(self, buffer, centerFrequency: int, sampleRate: int) -> None:
        with self.lock:
            self._stopBranches()
            self.mixer = mixer = AudioMixer(OUTPUT_RATE)
            try:
                for channel in self.channels:
                    if abs(channel - centerFrequency) > sampleRate / 2 - self.MARGIN:
                        continue
                    selector = Selector(sampleRate, INPUT_RATE, withSquelch=False)
                    selector.setFrequencyOffset(channel - centerFrequency)
                    selector.setBandpass(*self.bandpass)
                    module = DsdFmeModule(self.mode, self.system)
                    module.setCallListener(lambda meta, channel=channel: self._onMeta(channel, meta))
                    branch = Chain([selector] + decoderWorkers(self.mode, module))
                    voice = Buffer(Format.SHORT)
                    reader = voice.getReader()
                    # known before it is started, so that it is stopped if starting it fails
                    self.branches.append((branch, reader))
                    branch.setWriter(voice)
                    branch.setReader(buffer.getReader())
                    Thread(
                        target=self._pump, args=(channel, reader, mixer), name="dsdfme-bank-voice", daemon=True
                    ).start()
                    self.listening.append(channel)
            except Exception:
                # not half a bank
                self._stopBranches()
                raise
            Thread(target=mixer.run, args=(self.outlet.write,), name="dsdfme-bank-mixer", daemon=True).start()
        logger.debug("decoding %i channels at once", len(self.listening))
        self._announce()

    @staticmethod
    def _pump(channel, reader, mixer):
        while True:
            data = reader.read()
            if data is None:
                break
            mixer.feed(channel, data.tobytes())

    def _stopBranches(self):
        if self.mixer is not None:
            self.mixer.stop()
            self.mixer = None
        for branch, reader in self.branches:
            branch.stop()
            reader.stop()
        self.branches = []
        self.listening = []

    def stop(self):
        with self.lock:
            self._stopBranches()
        super().stop()

    def _announce(self):
        # for the page to lay out what it shows: one line per channel
        if self.listening:
            self._writeMeta({"protocol": "DSD", "channels": list(self.listening)})

    def _onMeta(self, channel, meta):
        self._writeMeta(dict(meta, channel=channel))

    def _writeMeta(self, meta):
        writer = self.metaWriter
        if writer is not None:
            meta["mode"] = self.mode
            writer.write(pickle.dumps(meta))
