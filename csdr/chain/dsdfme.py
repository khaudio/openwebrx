from csdr.chain.bank import ChannelBank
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


class DsdFmeBank(ChannelBank):
    """
    One decoder for each of several channels, all at work at once, and their voice mixed into what
    the listener hears. A decoder that is taken from channel to channel misses the call that begins
    where it is not; here no call is missed, at the price of a decoder per channel.
    """

    AUDIO_RATE = OUTPUT_RATE
    # what of a call the page is told
    CALL_KEYS = ("target", "source", "type", "encrypted", "emergency", "targetname", "sourcename")

    def __init__(self, mode: str, system: str, channels: list, bandpass: tuple, names: dict = None, most: int = None):
        self.mode = mode
        self.system = system
        # what is on each channel right now: whether there is a signal, and the calls by time slot
        self.state = {}
        super().__init__(channels, bandpass, names, most)

    def channelRate(self) -> int:
        return INPUT_RATE

    def _workers(self, channel: int) -> list:
        module = DsdFmeModule(self.mode, self.system)
        module.setCallListener(lambda meta: self._onMeta(channel, meta))
        return decoderWorkers(self.mode, module)

    def _begin(self) -> None:
        self.state = {channel: {"signal": False, "calls": {}} for channel in self.listening}

    def _end(self) -> None:
        self.state = {}

    def _table(self) -> dict:
        state = self.state
        channels = []
        for channel in self.listening:
            if channel not in state:
                continue
            line = {
                "frequency": channel,
                "signal": state[channel]["signal"],
                "calls": [dict(call, slot=slot) for slot, call in sorted(state[channel]["calls"].items())],
            }
            if channel in self.names:
                line["name"] = self.names[channel]
            channels.append(line)
        return {"protocol": "DSD", "mode": self.mode, "channels": channels}

    def _onMeta(self, channel, meta):
        """What the decoder of one channel reports: a signal or its loss, a call on a time slot or its end."""
        state = self.state.get(channel)
        if state is None:
            return
        if "signal" in meta:
            state["signal"] = meta["signal"] is not None
            if not state["signal"]:
                state["calls"] = {}
        if "slot" in meta:
            if meta.get("sync") == "voice":
                state["signal"] = True
                state["calls"][meta["slot"]] = {key: meta[key] for key in self.CALL_KEYS if meta.get(key) is not None}
            else:
                state["calls"].pop(meta["slot"], None)
        self._announce()
