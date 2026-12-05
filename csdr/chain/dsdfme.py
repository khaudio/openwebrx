from csdr.chain.demodulator import BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, \
    DialFrequencyReceiver, MetaProvider, TunerUser, ChannelScanUser
from csdr.module.dsdfme import DsdFmeModule, PhaseStepModule
from owrx.dsdfme import INPUT_RATE, OUTPUT_RATE, MODES
from pycsdr.modules import FmDemod, DcBlock, Gain, Limit, Convert, Writer
from pycsdr.types import Format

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
