from owrx.source import SdrSourceEventClient, SdrSourceState, SdrClientClass
from owrx.property import PropertyStack, PropertyLayer, PropertyValidator, PropertyDeleted, PropertyDeletion
from owrx.property.validators import OrValidator, RegexValidator, BoolValidator, Validator
from owrx.modes import Modes, DigitalMode
from owrx.rigcontrol import RigControl
from csdr.chain import Chain
from csdr.chain.demodulator import BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, HdAudio, HdStereo, \
    SecondaryDemodulator, DialFrequencyReceiver, MetaProvider, SlotFilterChain, SecondarySelectorChain, TunerUser, \
    ChannelScanUser, WidebandUser, WideIfChain, \
    DeemphasisTauChain, DemodulatorError, RdsChain, AudioServiceSelector
from csdr.chain.selector import Selector, SecondarySelector
from csdr.chain.clientaudio import ClientAudioChain
from csdr.chain.fft import FftChain
from csdr.chain.dummy import DummyDemodulator
from owrx.dsdfme import MODES as DSDFME_MODES
from owrx.scanner import ChannelPowers, ChannelScanner, fftSizeFor, parseChannels
from owrx.zones import Zones, MODES as ZONE_MODES, candidates as zoneCandidates, parseMix, switchedOn
from owrx.zones import structure as zoneStructure
from owrx.feature import FeatureDetector
from csdr.module.spectrum import SpectrumWatch
from pycsdr.modules import Buffer, Writer
from pycsdr.types import Format, AgcProfile
from typing import Union, Optional
from io import BytesIO
from abc import ABC, abstractmethod
import threading
import re
import pickle

import logging

logger = logging.getLogger(__name__)


# now that's a name. help, i've reached enterprise level OOP here
class ClientDemodulatorSecondaryDspEventClient(ABC):
    @abstractmethod
    def onSecondaryDspRateChange(self, rate):
        pass

    @abstractmethod
    def onSecondaryDspBandwidthChange(self, bw):
        pass


class ClientDemodulatorChain(Chain):
    def __init__(self, demod: BaseDemodulatorChain, sampleRate: int, outputRate: int, hdOutputRate: int, audioCompression: str, nrEnabled: bool, nrThreshold: int, secondaryDspEventReceiver: ClientDemodulatorSecondaryDspEventClient):
        self.sampleRate = sampleRate
        self.outputRate = outputRate
        self.hdOutputRate = hdOutputRate
        self.nrEnabled = nrEnabled
        self.nrThreshold = nrThreshold
        self.secondaryDspEventReceiver = secondaryDspEventReceiver
        self.selector = Selector(sampleRate, outputRate)
        self.selectorBuffer = Buffer(Format.COMPLEX_FLOAT)
        self.audioBuffer = None
        self.demodulator = demod
        self.secondaryDemodulator = None
        # a demodulator that takes its channel wider does so from the start (WideIfChain): the
        # first one of a connection is not set as later ones are
        if self._wideIf():
            self.selector.setOutputRate(demod.getIfSampleRate(outputRate))
            demod.setSampleRate(outputRate)
            self._updateWide()
        self.centerFrequency = None
        self.frequencyOffset = None
        self.wfmDeemphasisTau = 50e-6
        self.rdsRbds = False
        inputRate = demod.getFixedAudioRate() if isinstance(demod, FixedAudioRateChain) else outputRate
        oRate = hdOutputRate if isinstance(demod, HdAudio) else outputRate
        self.clientAudioChain = ClientAudioChain(demod.getOutputFormat(), inputRate, oRate, audioCompression, nrEnabled, nrThreshold)
        self.secondaryFftSize = 2048
        self.secondaryFftOverlapFactor = 0.3
        self.secondaryFftFps = 9
        self.secondaryFftCompression = "adpcm"
        self.secondaryFftChain = None
        self.metaWriter = None
        self.powerWriter = None
        self.tuner = None
        self.secondaryFftWriter = None
        self.secondaryWriter = None
        self.squelchLevel = -150
        self.secondarySelector = None
        self.secondaryFrequencyOffset = None
        super().__init__([self.selector, self.demodulator, self.clientAudioChain])

    def stop(self):
        super().stop()
        if self.secondaryFftChain is not None:
            self.secondaryFftChain.stop()
            self.secondaryFftChain = None
        if self.secondaryDemodulator is not None:
            self.secondaryDemodulator.stop()
            self.secondaryDemodulator = None
        if self.secondarySelector is not None:
            self.secondarySelector.stop()
            self.secondarySelector = None
        if self.clientAudioChain is not None:
            self.clientAudioChain.stop()
            self.clientAudioChain = None
        if self.demodulator is not None:
            self.demodulator.stop()
            self.demodulator = None
        if self.selector is not None:
            self.selector.stop()
            self.selector = None
        self.selectorBuffer = None

    def _connect(self, w1, w2, buffer: Optional[Buffer] = None) -> None:
        if w1 is self.selector:
            super()._connect(w1, w2, self.selectorBuffer)
        elif w2 is self.clientAudioChain:
            format = w1.getOutputFormat()
            if self.audioBuffer is None or self.audioBuffer.getFormat() != format:
                self.audioBuffer = Buffer(format)
                if self.secondaryDemodulator is not None and self.secondaryDemodulator.getInputFormat() is not Format.COMPLEX_FLOAT:
                    self.secondaryDemodulator.setReader(self.audioBuffer.getReader())
            super()._connect(w1, w2, self.audioBuffer)
        else:
            super()._connect(w1, w2)

    def setDemodulator(self, demodulator: BaseDemodulatorChain):
        if demodulator is self.demodulator:
            return

        try:
            self.clientAudioChain.setFormat(demodulator.getOutputFormat())
        except ValueError:
            # this will happen if the new format does not match the current demodulator.
            # it's expected and should be mended when swapping out the demodulator in the next step
            pass

        if self.demodulator is not None:
            self.demodulator.stop()

        self.demodulator = demodulator

        self.selector.setOutputRate(self._getSelectorOutputRate())

        clientRate = self._getClientAudioInputRate()
        self.demodulator.setSampleRate(clientRate)
        self._updateWide()

        if isinstance(self.demodulator, DeemphasisTauChain):
            self.demodulator.setDeemphasisTau(self.wfmDeemphasisTau)

        if isinstance(self.demodulator, RdsChain):
            self.demodulator.setRdsRbds(self.rdsRbds)

        self._updateDialFrequency()
        self._syncSquelch()

        if self.metaWriter is not None and isinstance(demodulator, MetaProvider):
            demodulator.setMetaWriter(self.metaWriter)

        if isinstance(demodulator, TunerUser):
            demodulator.setTuner(self.tuner)

        if isinstance(demodulator, WidebandUser):
            demodulator.setPowerWriter(self.powerWriter)

        self.replace(1, demodulator)

        self.clientAudioChain.setInputRate(clientRate)
        outputRate = self.hdOutputRate if isinstance(self.demodulator, HdAudio) else self.outputRate
        self.clientAudioChain.setClientRate(outputRate)

    def stopDemodulator(self):
        if self.demodulator is None:
            return

        # we need to get the currrent demodulator out of the chain so that it can be deallocated properly
        # so we just replace it with a dummy here
        # in order to avoid any client audio chain hassle, the dummy simply imitates the output format of the current
        # demodulator
        self.replace(1, DummyDemodulator(self.demodulator.getOutputFormat()))

        self.demodulator.stop()
        self.demodulator = None

        self.setSecondaryDemodulator(None)

    def _wideIf(self) -> bool:
        # a demodulator that may take its channel wider than its audio, with nothing on top of it
        # that takes the channel at the audio rate
        return isinstance(self.demodulator, WideIfChain) and self.secondaryDemodulator is None

    def _updateWide(self) -> None:
        if isinstance(self.demodulator, WideIfChain):
            self.demodulator.setWide(self._wideIf())

    def _getSelectorOutputRate(self):
        if isinstance(self.demodulator, FixedIfSampleRateChain):
            return self.demodulator.getFixedIfSampleRate()
        elif isinstance(self.secondaryDemodulator, FixedAudioRateChain):
            if isinstance(self.demodulator, FixedAudioRateChain) and self.demodulator.getFixedAudioRate() != self.secondaryDemodulator.getFixedAudioRate():
                raise ValueError("secondary and primary demodulator chain audio rates do not match!")
            return self.secondaryDemodulator.getFixedAudioRate()
        elif self._wideIf():
            return self.demodulator.getIfSampleRate(self.outputRate)
        else:
            return self.hdOutputRate if isinstance(self.demodulator, HdAudio) else self.outputRate

    def _getClientAudioInputRate(self):
        if isinstance(self.demodulator, FixedAudioRateChain):
            return self.demodulator.getFixedAudioRate()
        elif isinstance(self.secondaryDemodulator, FixedAudioRateChain):
            return self.secondaryDemodulator.getFixedAudioRate()
        else:
            return self.hdOutputRate if isinstance(self.demodulator, HdAudio) else self.outputRate

    def setSecondaryDemodulator(self, demod: Optional[SecondaryDemodulator]):
        if demod is self.secondaryDemodulator:
            return

        if self.secondaryDemodulator is not None:
            self.secondaryDemodulator.stop()

        self.secondaryDemodulator = demod

        rate = self._getSelectorOutputRate()
        self.selector.setOutputRate(rate)

        clientRate = self._getClientAudioInputRate()
        self.clientAudioChain.setInputRate(clientRate)
        if self.demodulator is not None:
            self.demodulator.setSampleRate(clientRate)
            self._updateWide()

        self._updateDialFrequency()
        self._syncSquelch()

        if isinstance(self.secondaryDemodulator, SecondarySelectorChain):
            bandwidth = self.secondaryDemodulator.getBandwidth()
            self.secondarySelector = SecondarySelector(rate, bandwidth)
            self.secondarySelector.setReader(self.selectorBuffer.getReader())
            self.secondarySelector.setFrequencyOffset(self.secondaryFrequencyOffset)
            self.secondaryDspEventReceiver.onSecondaryDspBandwidthChange(bandwidth)
        else:
            self.secondarySelector = None

        if self.secondaryDemodulator is not None:
            self.secondaryDemodulator.setSampleRate(rate)
            if self.secondarySelector is not None:
                buffer = Buffer(Format.COMPLEX_FLOAT)
                self.secondarySelector.setWriter(buffer)
                self.secondaryDemodulator.setReader(buffer.getReader())
            elif self.secondaryDemodulator.getInputFormat() is Format.COMPLEX_FLOAT:
                self.secondaryDemodulator.setReader(self.selectorBuffer.getReader())
            else:
                self.secondaryDemodulator.setReader(self.audioBuffer.getReader())
            self.secondaryDemodulator.setWriter(self.secondaryWriter)

        if (self.secondaryDemodulator is None or not self.secondaryDemodulator.isSecondaryFftShown()) and self.secondaryFftChain is not None:
            self.secondaryFftChain.stop()
            self.secondaryFftChain = None

        if (self.secondaryDemodulator is not None and self.secondaryDemodulator.isSecondaryFftShown()) and self.secondaryFftChain is None:
            self._createSecondaryFftChain()

        if self.secondaryFftChain is not None:
            self.secondaryFftChain.setSampleRate(rate)
            self.secondaryDspEventReceiver.onSecondaryDspRateChange(rate)

    def _createSecondaryFftChain(self):
        if self.secondaryFftChain is not None:
            self.secondaryFftChain.stop()
        self.secondaryFftChain = FftChain(self._getSelectorOutputRate(), self.secondaryFftSize, self.secondaryFftOverlapFactor, self.secondaryFftFps, self.secondaryFftCompression)
        self.secondaryFftChain.setReader(self.selectorBuffer.getReader())
        self.secondaryFftChain.setWriter(self.secondaryFftWriter)

    def _syncSquelch(self):
        if self.demodulator is not None and not self.demodulator.supportsSquelch() or (self.secondaryDemodulator is not None and not self.secondaryDemodulator.supportsSquelch()):
            self.selector.setSquelchLevel(-150)
        else:
            self.selector.setSquelchLevel(self.squelchLevel)
        if isinstance(self.demodulator, WidebandUser):
            # it has its channels cut out itself, and has to see to this itself
            self.demodulator.setSquelchLevel(self.squelchLevel)

    def setLowCut(self, lowCut: Union[float, None]):
        self.selector.setLowCut(lowCut)
        self._syncBandpass()

    def setHighCut(self, highCut: Union[float, None]):
        self.selector.setHighCut(highCut)
        self._syncBandpass()

    def setBandpass(self, lowCut, highCut):
        self.selector.setBandpass(lowCut, highCut)
        self._syncBandpass()

    def _syncBandpass(self):
        # a demodulator that has its channels cut out itself makes them as wide as the listener's
        if isinstance(self.demodulator, WidebandUser):
            self.demodulator.setBandpass(*self.selector.bandpassCutoffs)

    def setFrequencyOffset(self, offset: int) -> None:
        if offset == self.frequencyOffset:
            return
        self.frequencyOffset = offset
        self.selector.setFrequencyOffset(offset)
        self._updateDialFrequency()

    def setCenterFrequency(self, frequency: int) -> None:
        if frequency == self.centerFrequency:
            return
        self.centerFrequency = frequency
        self._updateDialFrequency()

    def _updateDialFrequency(self):
        if self.centerFrequency is None or self.frequencyOffset is None:
            return
        dialFrequency = self.centerFrequency + self.frequencyOffset
        if isinstance(self.demodulator, DialFrequencyReceiver):
            self.demodulator.setDialFrequency(dialFrequency)
        if isinstance(self.secondaryDemodulator, DialFrequencyReceiver):
            if self.secondarySelector and self.secondaryFrequencyOffset:
                dialFrequency += self.secondaryFrequencyOffset
            self.secondaryDemodulator.setDialFrequency(dialFrequency)

    def setAudioCompression(self, compression: str) -> None:
        self.clientAudioChain.setAudioCompression(compression)

    def setNrEnabled(self, nrEnabled: bool) -> None:
        self.clientAudioChain.setNrEnabled(nrEnabled)

    def setNrThreshold(self, nrThreshold: int) -> None:
        self.clientAudioChain.setNrThreshold(nrThreshold)

    def setSquelchLevel(self, level: float) -> None:
        if level == self.squelchLevel:
            return
        self.squelchLevel = level
        self._syncSquelch()

    def setOutputRate(self, outputRate) -> None:
        if outputRate == self.outputRate:
            return

        self.outputRate = outputRate

        if isinstance(self.demodulator, HdAudio):
            return
        self._updateDemodulatorOutputRate(outputRate)

    def setHdOutputRate(self, outputRate) -> None:
        if outputRate == self.hdOutputRate:
            return

        self.hdOutputRate = outputRate

        if not isinstance(self.demodulator, HdAudio):
            return
        self._updateDemodulatorOutputRate(outputRate)

    def _updateDemodulatorOutputRate(self, outputRate):
        if not isinstance(self.demodulator, FixedIfSampleRateChain):
            # what the channel is taken at follows the audio rate, and is a multiple of it where
            # the demodulator takes its channel wider (WideIfChain)
            rate = self.demodulator.getIfSampleRate(outputRate) if self._wideIf() else outputRate
            self.selector.setOutputRate(rate)
            self.demodulator.setSampleRate(outputRate)
            self._updateWide()
            if self.secondaryDemodulator is not None:
                self.secondaryDemodulator.setSampleRate(outputRate)
        if not isinstance(self.demodulator, FixedAudioRateChain):
            self.clientAudioChain.setClientRate(outputRate)

    def setSampleRate(self, sampleRate: int) -> None:
        if sampleRate == self.sampleRate:
            return
        self.sampleRate = sampleRate
        self.selector.setInputRate(sampleRate)

    def setPowerWriter(self, writer: Writer) -> None:
        self.powerWriter = writer
        self.selector.setPowerWriter(writer)
        if isinstance(self.demodulator, WidebandUser):
            self.demodulator.setPowerWriter(writer)

    def setMetaWriter(self, writer: Writer) -> None:
        if writer is self.metaWriter:
            return
        self.metaWriter = writer
        if isinstance(self.demodulator, MetaProvider):
            self.demodulator.setMetaWriter(self.metaWriter)

    def setTuner(self, tuner) -> None:
        self.tuner = tuner
        if isinstance(self.demodulator, TunerUser):
            self.demodulator.setTuner(self.tuner)

    def setSecondaryFftWriter(self, writer: Writer) -> None:
        if writer is self.secondaryFftWriter:
            return
        self.secondaryFftWriter = writer

        if self.secondaryFftChain is not None:
            self.secondaryFftChain.setWriter(writer)

    def setSecondaryWriter(self, writer: Writer) -> None:
        if writer is self.secondaryWriter:
            return
        self.secondaryWriter = writer
        if self.secondaryDemodulator is not None:
            self.secondaryDemodulator.setWriter(writer)

    def setSlotFilter(self, filter: int) -> None:
        if not isinstance(self.demodulator, SlotFilterChain):
            return
        self.demodulator.setSlotFilter(filter)

    def setAudioServiceId(self, serviceId: int) -> None:
        if not isinstance(self.demodulator, AudioServiceSelector):
            return
        self.demodulator.setAudioServiceId(serviceId)

    def setSecondaryFftSize(self, size: int) -> None:
        if size == self.secondaryFftSize:
            return
        self.secondaryFftSize = size
        if not self.secondaryFftChain:
            return
        self._createSecondaryFftChain()

    def setSecondaryFrequencyOffset(self, freq: int) -> None:
        if self.secondaryFrequencyOffset == freq:
            return
        self.secondaryFrequencyOffset = freq
        if self.secondarySelector:
            self.secondarySelector.setFrequencyOffset(self.secondaryFrequencyOffset)
        self._updateDialFrequency()

    def setSecondaryFftCompression(self, compression: str) -> bool:
        if compression == self.secondaryFftCompression:
            return False
        self.secondaryFftCompression = compression
        if not self.secondaryFftChain:
            return False
        # compressions may have different formats
        try:
            self.secondaryFftChain.setCompression(self.secondaryFftCompression)
        except ValueError:
            return True
        # formats matched
        return False

    def setSecondaryFftOverlapFactor(self, overlap: float) -> None:
        if overlap == self.secondaryFftOverlapFactor:
            return
        self.secondaryFftOverlapFactor = overlap
        if not self.secondaryFftChain:
            return
        self.secondaryFftChain.setVOverlapFactor(self.secondaryFftOverlapFactor)

    def setSecondaryFftFps(self, fps: int) -> None:
        if fps == self.secondaryFftFps:
            return
        self.secondaryFftFps = fps
        if not self.secondaryFftChain:
            return
        self.secondaryFftChain.setFps(self.secondaryFftFps)

    def getSecondaryFftOutputFormat(self) -> Format:
        # if we already have an FFT chain, query its output format
        if self.secondaryFftChain is not None:
            return self.secondaryFftChain.getOutputFormat()
        # ADPCM compression produces chars
        elif self.secondaryFftCompression == "adpcm":
            return Format.CHAR
        # uncompressed FFT uses floats
        return Format.FLOAT

    def setWfmDeemphasisTau(self, tau: float) -> None:
        if tau == self.wfmDeemphasisTau:
            return
        self.wfmDeemphasisTau = tau
        if isinstance(self.demodulator, DeemphasisTauChain):
            self.demodulator.setDeemphasisTau(self.wfmDeemphasisTau)

    def setRdsRbds(self, rdsRbds: bool) -> None:
        if rdsRbds == self.rdsRbds:
            return
        self.rdsRbds = rdsRbds
        if isinstance(self.demodulator, RdsChain):
            self.demodulator.setRdsRbds(self.rdsRbds)


class MixValidator(Validator):
    """What a listener has set at the mixer, as text. What is in it is looked at where it is used (owrx.zones.parseMix)."""

    def isValid(self, value):
        return isinstance(value, str) and len(value) <= 50000


class ModulationValidator(OrValidator):
    """
    This validator only allows alphanumeric characters and dashes, but no spaces or special characters
    """

    def __init__(self):
        super().__init__(BoolValidator(), RegexValidator(re.compile("^[a-z0-9\\-]+$")))


class DspManager(SdrSourceEventClient, ClientDemodulatorSecondaryDspEventClient):
    def __init__(self, handler, sdrSource):
        self.handler = handler
        self.sdrSource = sdrSource

        self.props = PropertyStack()

        # taking the listener to whichever channel of the profile's list has a call
        self.scanner = None
        self.scanWatch = None
        self.scanWatchFed = False
        # the thread that is tuning for the listener right now, as opposed to the listener tuning
        self.tuningThread = None
        # whether the listener's chain is being given what the SDR receives: not before it is
        # started, and not while a demodulator is at work that takes what it needs itself
        self.feeding = False
        self.chainFed = None
        self.widebandFed = None
        self.idleBuffer = None

        # current audio mode. should be "audio" or "hd_audio" depending on what demodulator is in use.
        self.audioOutput = None

        # local demodulator properties not forwarded to the sdr
        # ensure strict validation since these can be set from the client
        # and are used to build executable commands
        validators = {
            "output_rate": "int",
            "hd_output_rate": "int",
            "squelch_level": "num",
            "secondary_mod": ModulationValidator(),
            "low_cut": "num",
            "high_cut": "num",
            "offset_freq": "int",
            "mod": ModulationValidator(),
            "secondary_offset_freq": "int",
            "dmr_filter": "int",
            "audio_service_id": "int",
            "nr_enabled": "bool",
            "nr_threshold": "int",
            "rig_transmit": "bool",
            # the zones a listener has switched on, by what they are remembered by, with commas
            "zones": RegexValidator(re.compile(r"^[a-z0-9,-]{0,4000}$")),
            # and what they have set for what they hear of them
            "zone_mix": MixValidator(),
        }
        self.localProps = PropertyValidator(PropertyLayer().filter(*validators.keys()), validators)

        self.props.addLayer(0, self.localProps)
        # properties that we inherit from the sdr
        self.props.addLayer(
            1,
            self.sdrSource.getProps().filter(
                "audio_compression",
                "fft_compression",
                "digimodes_fft_size",
                "samp_rate",
                "center_freq",
                "start_mod",
                "start_freq",
                "wfm_deemphasis_tau",
                "wfm_rds_rbds",
                "digital_voice_codecserver",
                "rig_enabled",
                "rig_tx_enabled",
                "dab_output_rate",
                "dsd_p25_system",
                "scan_channels",
                "ssb_agc_profile",
                "nfm_agc_profile",
                "am_agc_profile",
                # which band plan: how wide the channels of a service are depends on it (owrx.widths)
                "bandplan_region"
            ),
        )

        # defaults for values that may not be set
        self.props.addLayer(
            2,
            PropertyLayer(
                output_rate=12000,
                hd_output_rate=48000,
                digital_voice_codecserver="",
                nr_enabled=False,
                nr_threshold=0
            ).readonly()
        )

        self.chain = ClientDemodulatorChain(
            self._getDemodulator("nfm"),
            self.props["samp_rate"],
            self.props["output_rate"],
            self.props["hd_output_rate"],
            self.props["audio_compression"],
            self.props["nr_enabled"],
            self.props["nr_threshold"],
            self
        )

        self.readers = {}

        mode = None
        if "start_mod" in self.props:
            mode = Modes.findByModulation(self.props["start_mod"])
            if mode:
                self.setDemodulator(mode.get_modulation())
                if isinstance(mode, DigitalMode):
                    self.setSecondaryDemodulator(mode.modulation)
                if mode.bandpass:
                    bpf = [mode.bandpass.low_cut, mode.bandpass.high_cut]
                    self.chain.setBandpass(*bpf)
                    self.props["low_cut"] = mode.bandpass.low_cut
                    self.props["high_cut"] = mode.bandpass.high_cut
                else:
                    self.chain.setBandpass(None, None)
            else:
                # TODO modes should be mandatory
                self.setDemodulator(self.props["start_mod"])

        if "start_freq" in self.props and "center_freq" in self.props:
            self.chain.setFrequencyOffset(self.props["start_freq"] - self.props["center_freq"])
        else:
            self.chain.setFrequencyOffset(0)

        self.subscriptions = [
            self.props.wireProperty("audio_compression", self.setAudioCompression),
            self.props.wireProperty("fft_compression", self.setSecondaryFftCompression),
            self.props.wireProperty("fft_voverlap_factor", self.chain.setSecondaryFftOverlapFactor),
            self.props.wireProperty("fft_fps", self.chain.setSecondaryFftFps),
            self.props.wireProperty("digimodes_fft_size", self.setSecondaryFftSize),
            self.props.wireProperty("samp_rate", self.chain.setSampleRate),
            self.props.wireProperty("output_rate", self.chain.setOutputRate),
            self.props.wireProperty("hd_output_rate", self.chain.setHdOutputRate),
            self.props.wireProperty("offset_freq", self.chain.setFrequencyOffset),
            self.props.wireProperty("center_freq", self.chain.setCenterFrequency),
            self.props.wireProperty("squelch_level", self.chain.setSquelchLevel),
            self.props.wireProperty("low_cut", self.setLowCut),
            self.props.wireProperty("high_cut", self.setHighCut),
            self.props.wireProperty("mod", self.setDemodulator),
            self.props.wireProperty("dmr_filter", self.chain.setSlotFilter),
            self.props.wireProperty("audio_service_id", self.chain.setAudioServiceId),
            self.props.wireProperty("wfm_deemphasis_tau", self.chain.setWfmDeemphasisTau),
            self.props.wireProperty("wfm_rds_rbds", self.chain.setRdsRbds),
            self.props.wireProperty("secondary_mod", self.setSecondaryDemodulator),
            self.props.wireProperty("secondary_offset_freq", self.chain.setSecondaryFrequencyOffset),
            self.props.wireProperty("nr_enabled", self.chain.setNrEnabled),
            self.props.wireProperty("nr_threshold", self.chain.setNrThreshold),
            self.props.wireProperty("offset_freq", self._onOffsetFrequency),
            self.props.wireProperty("center_freq", self._restartScanner),
            self.props.wireProperty("samp_rate", self._restartScanner),
            self.props.wireProperty("zones", self._onZones),
            self.props.wireProperty("zone_mix", self._onZones),
            Zones.getSharedInstance().subscribe(self._onZones),
        ]

        # wire power level output
        buffer = Buffer(Format.FLOAT)
        self.chain.setPowerWriter(buffer)
        self.wireOutput("smeter", buffer)

        # wire meta output
        buffer = Buffer(Format.CHAR)
        self.chain.setMetaWriter(buffer)
        self.wireOutput("meta", buffer)

        # demodulators that follow calls from channel to channel
        self.chain.setTuner(self.tune)

        # wire secondary FFT
        buffer = Buffer(self.chain.getSecondaryFftOutputFormat())
        self.chain.setSecondaryFftWriter(buffer)
        self.wireOutput("secondary_fft", buffer)

        # wire secondary demodulator
        buffer = Buffer(Format.CHAR)
        self.chain.setSecondaryWriter(buffer)
        self.wireOutput("secondary_demod", buffer)

        self.startOnAvailable = False

        self.sdrSource.addClient(self)

        self.rigControl = RigControl(self.props)


    def setSecondaryFftSize(self, size):
        self.chain.setSecondaryFftSize(size)
        self.handler.write_secondary_dsp_config({"secondary_fft_size": size})

    def _getDemodulator(self, demod: Union[str, BaseDemodulatorChain]) -> Optional[BaseDemodulatorChain]:
        if isinstance(demod, BaseDemodulatorChain):
            return demod
        # TODO: move this to Modes
        if demod == "nfm":
            from csdr.chain.analog import NFm
            return NFm(self.props["output_rate"], AgcProfile(self.props["nfm_agc_profile"]))
        elif demod == "wfm":
            from csdr.chain.analog import WFm
            return WFm(self.props["hd_output_rate"], self.props["wfm_deemphasis_tau"], self.props["wfm_rds_rbds"])
        elif demod == "bcfm":
            from csdr.chain.analog import BCFm
            return BCFm(self.props["hd_output_rate"], self.props["wfm_deemphasis_tau"], self.props["wfm_rds_rbds"])
        elif demod == "am":
            from csdr.chain.analog import Am
            return Am(AgcProfile(self.props["am_agc_profile"]))
        elif demod == "sam":
            from csdr.chain.analog import SAm
            return SAm(self.props["output_rate"], AgcProfile(self.props["am_agc_profile"]))
        elif demod in ["usb", "lsb", "cw"]:
            from csdr.chain.analog import Ssb
            return Ssb(AgcProfile(self.props["ssb_agc_profile"]))
        elif demod == "dmr":
            from csdr.chain.digiham import Dmr
            return Dmr(self.props["digital_voice_codecserver"])
        elif demod == "dstar":
            from csdr.chain.digiham import Dstar
            return Dstar(self.props["digital_voice_codecserver"])
        elif demod == "ysf":
            from csdr.chain.digiham import Ysf
            return Ysf(self.props["digital_voice_codecserver"])
        elif demod == "nxdn":
            from csdr.chain.digiham import Nxdn
            return Nxdn(self.props["digital_voice_codecserver"])
        elif demod == "p25":
            from csdr.chain.digiham import P25
            return P25(self.props["digital_voice_codecserver"])
        elif demod == "tetra":
            from csdr.chain.tetra import Tetra
            return Tetra()
        elif demod == "hdr":
            from csdr.chain.hdradio import HdRadio
            return HdRadio()
        elif demod == "m17":
            from csdr.chain.m17 import M17
            return M17()
        elif demod in DSDFME_MODES:
            from csdr.chain.dsdfme import DsdFme
            system = self.props["dsd_p25_system"] if "dsd_p25_system" in self.props else None
            return DsdFme(demod, system)
        elif demod == "zones":
            from csdr.chain.bank import ZoneBank
            # Nothing to listen to is not an error: the page shows which zones there are, and says
            # so if none of them is switched on or has a channel here.
            self.zonesHeard, mix = self._zoneChannels()
            return ZoneBank(self.zonesHeard, agc={
                "fm": AgcProfile(self.props["nfm_agc_profile"]),
                "am": AgcProfile(self.props["am_agc_profile"]),
            }, mix=mix, region=self.props["bandplan_region"] if "bandplan_region" in self.props else 0)
        elif demod == "drm":
            from csdr.chain.drm import Drm
            return Drm()
        elif demod == "freedv":
            from csdr.chain.freedv import FreeDV
            return FreeDV()
        elif demod in ["radel", "radeu"]:
            from csdr.chain.freedv import RADE
            return RADE()
        elif demod == "dab":
            from csdr.chain.dablin import Dablin
            return Dablin(self.props["dab_output_rate"])
        elif demod == "empty":
            from csdr.chain.analog import Empty
            return Empty()
        elif demod == "iq":
            from csdr.chain.analog import IqStream
            return IqStream()

    def setDemodulator(self, mod):
        # this kills both primary and secondary demodulators
        self.demodulatorName = mod if isinstance(mod, str) else None
        self._stopScanner()
        self.chain.stopDemodulator()

        try:
            demodulator = self._getDemodulator(mod)
            if demodulator is None:
                raise ValueError("unsupported demodulator: {}".format(mod))
            self.chain.setDemodulator(demodulator)
            self._feedChain()
            self._startScanner(demodulator)

            if isinstance(demodulator, HdStereo):
                output = "hd_stereo"
            elif isinstance(demodulator, HdAudio):
                output = "hd_audio"
            else:
                output = "audio"

            if output != self.audioOutput:
                self.audioOutput = output
                # re-wire the audio to the correct client API
                buffer = Buffer(self.chain.getOutputFormat())
                self.chain.setWriter(buffer)
                self.wireOutput(self.audioOutput, buffer)

            # recreate secondary demodulator, if present
            mod2 = self.props["secondary_mod"] if "secondary_mod" in self.props else ""
            desc = Modes.findByModulation(mod2)
            if hasattr(desc, "underlying") and mod in desc.underlying:
                self.setSecondaryDemodulator(mod2)

        except DemodulatorError as de:
            self.handler.write_demodulator_error(str(de))

    def _getSecondaryDemodulator(self, mod) -> Optional[SecondaryDemodulator]:
        if isinstance(mod, SecondaryDemodulator):
            return mod
        if mod in ["ft8", "wspr", "jt65", "jt9", "ft4", "fst4", "fst4w", "q65"]:
            from csdr.chain.digimodes import AudioChopperDemodulator
            from owrx.wsjt import WsjtParser
            return AudioChopperDemodulator(mod, WsjtParser())
        elif mod == "msk144":
            from csdr.chain.digimodes import Msk144Demodulator
            return Msk144Demodulator()
        elif mod == "js8":
            from csdr.chain.digimodes import AudioChopperDemodulator
            from owrx.js8 import Js8Parser
            return AudioChopperDemodulator(mod, Js8Parser())
        elif mod == "packet":
            from csdr.chain.digimodes import PacketDemodulator
            return PacketDemodulator()
        elif mod == "ais":
            from csdr.chain.digimodes import PacketDemodulator
            return PacketDemodulator(ais = True)
        elif mod == "pocsag":
            from csdr.chain.digiham import PocsagDemodulator
            return PocsagDemodulator()
        elif mod == "page":
            from csdr.chain.toolbox import PageDemodulator
            return PageDemodulator()
        elif mod == "selcall":
            from csdr.chain.toolbox import SelCallDemodulator
            return SelCallDemodulator()
        elif mod == "eas":
            from csdr.chain.toolbox import EasDemodulator
            return EasDemodulator()
        elif mod == "zvei":
            from csdr.chain.toolbox import ZveiDemodulator
            return ZveiDemodulator()
        elif mod == "bpsk31":
            from csdr.chain.digimodes import PskDemodulator
            return PskDemodulator(31.25)
        elif mod == "bpsk63":
            from csdr.chain.digimodes import PskDemodulator
            return PskDemodulator(62.5)
        elif mod == "rtty170":
            from csdr.chain.digimodes import RttyDemodulator
            return RttyDemodulator(45.45, 170)
        elif mod == "rtty450":
            from csdr.chain.digimodes import RttyDemodulator
            return RttyDemodulator(50, 450, invert=True)
        elif mod == "rtty85":
            from csdr.chain.digimodes import RttyDemodulator
            return RttyDemodulator(50, 85, invert=True)
        elif mod == "sitorb":
            from csdr.chain.digimodes import SitorBDemodulator
            return SitorBDemodulator(100, 170 + 40)
        elif mod == "navtex":
            from csdr.chain.digimodes import NavtexDemodulator
            return NavtexDemodulator(100, 170 + 40)
        elif mod == "dsc":
            from csdr.chain.digimodes import DscDemodulator
            return DscDemodulator(100, 170 + 40)
        elif mod == "cwdecoder":
            from csdr.chain.digimodes import CwDemodulator
            return CwDemodulator(75.0)
        elif mod == "cwskimmer":
            from csdr.chain.toolbox import CwSkimmerDemodulator
            return CwSkimmerDemodulator()
        elif mod == "rttyskimmer":
            from csdr.chain.toolbox import RttySkimmerDemodulator
            return RttySkimmerDemodulator()
        elif mod == "mfrtty170":
            from csdr.chain.digimodes import MFRttyDemodulator
            return MFRttyDemodulator(170.0, 45.45, reverse = False)
        elif mod == "mfrtty450":
            from csdr.chain.digimodes import MFRttyDemodulator
            return MFRttyDemodulator(450.0, 50.0, reverse = True)
        elif mod == "sstv":
            from csdr.chain.digimodes import SstvDemodulator
            return SstvDemodulator()
        elif mod == "fax":
            from csdr.chain.digimodes import FaxDemodulator
            return FaxDemodulator()
        elif mod == "ism":
            from csdr.chain.toolbox import IsmDemodulator
            return IsmDemodulator(250000)
        elif mod == "wmbus":
            # WMBus likes 1.2Msps, which does not work for other ISM
            from csdr.chain.toolbox import IsmDemodulator
            return IsmDemodulator(1200000)
        elif mod == "speech":
            from csdr.chain.toolbox import AudioTranscriber
            return AudioTranscriber()
        elif mod == "hfdl":
            from csdr.chain.aircraft import HfdlDemodulator
            return HfdlDemodulator()
        elif mod == "vdl2":
            from csdr.chain.aircraft import Vdl2Demodulator
            return Vdl2Demodulator()
        elif mod == "acars":
            from csdr.chain.aircraft import AcarsDemodulator
            return AcarsDemodulator()
        elif mod == "adsb":
            from csdr.chain.aircraft import AdsbDemodulator
            return AdsbDemodulator()
        elif mod == "uat":
            from csdr.chain.aircraft import UatDemodulator
            return UatDemodulator()
        elif mod == "lora-wan":
            from csdr.chain.lora import LoraWanDemodulator
            return LoraWanDemodulator()
        elif mod == "lora-aprs":
            from csdr.chain.lora import LoraAprsDemodulator
            return LoraAprsDemodulator()
        elif mod == "lora-fanet":
            from csdr.chain.lora import LoraFanetDemodulator
            return LoraFanetDemodulator()
        elif mod == "meshtastic":
            from csdr.chain.lora import MeshtasticDemodulator
            return MeshtasticDemodulator()
        elif mod == "meshcore":
            from csdr.chain.lora import MeshcoreDemodulator
            return MeshcoreDemodulator()
        elif mod == "meshcom":
            from csdr.chain.lora import MeshComDemodulator
            return MeshComDemodulator()
        elif mod == "sonde-mts01":
            from csdr.chain.sonde import Mts01Demodulator
            return Mts01Demodulator()
        elif mod == "sonde-rs41":
            from csdr.chain.sonde import Rs41Demodulator
            return Rs41Demodulator()
        elif mod == "sonde-dfm9":
            from csdr.chain.sonde import Dfm9Demodulator
            return Dfm9Demodulator()
        elif mod == "sonde-dfm17":
            from csdr.chain.sonde import Dfm17Demodulator
            return Dfm17Demodulator()
        elif mod == "sonde-m10":
            from csdr.chain.sonde import M10Demodulator
            return M10Demodulator()
        elif mod == "sonde-m20":
            from csdr.chain.sonde import M20Demodulator
            return M20Demodulator()
        elif mod == "audio":
            # this should only run as a service though
            from csdr.chain.toolbox import AudioRecorder
            return AudioRecorder()
        elif mod == "noaa-apt-15":
            # this should only run as a service though
            from csdr.chain.satellite import NoaaAptDemodulator
            return NoaaAptDemodulator(satellite=15)
        elif mod == "noaa-apt-19":
            # this should only run as a service though
            from csdr.chain.satellite import NoaaAptDemodulator
            return NoaaAptDemodulator(satellite=19)
        elif mod == "meteor-lrpt":
            # this should only run as a service though
            from csdr.chain.satellite import MeteorLrptDemodulator
            return MeteorLrptDemodulator()
        elif mod == "elektro-lrit":
            # this should only run as a service though
            from csdr.chain.satellite import ElektroLritDemodulator
            return ElektroLritDemodulator()

    def setSecondaryDemodulator(self, mod):
        demodulator = self._getSecondaryDemodulator(mod)
        if not demodulator:
            self.chain.setSecondaryDemodulator(None)
        else:
            self.chain.setSecondaryDemodulator(demodulator)

    def setAudioCompression(self, comp):
        try:
            self.chain.setAudioCompression(comp)
        except ValueError:
            # wrong output format... need to re-wire
            buffer = Buffer(self.chain.getOutputFormat())
            self.chain.setWriter(buffer)
            self.wireOutput(self.audioOutput, buffer)

    def setSecondaryFftCompression(self, compression):
        try:
            self.chain.setSecondaryFftCompression(compression)
        except ValueError:
            # wrong output format... need to re-wire
            pass

        buffer = Buffer(self.chain.getSecondaryFftOutputFormat())
        self.chain.setSecondaryFftWriter(buffer)
        self.wireOutput("secondary_fft", buffer)

    def setLowCut(self, lowCut: Union[float, PropertyDeletion]):
        self.chain.setLowCut(None if lowCut is PropertyDeleted else lowCut)

    def setHighCut(self, highCut: Union[float, PropertyDeletion]):
        self.chain.setHighCut(None if highCut is PropertyDeleted else highCut)

    def start(self):
        self.feeding = True
        if not self.sdrSource.isAvailable():
            self.startOnAvailable = True
        self._feedChain()
        self._feedScanner()

    def _feedChain(self):
        """
        Gives the listener's chain what the SDR receives. A demodulator that takes several channels
        from all of it is given that instead, and the chain, which would cut out a channel that
        nobody listens to, is given nothing to do.
        """
        if not self.feeding or not self.sdrSource.isAvailable():
            return
        demodulator = self.chain.demodulator
        if isinstance(demodulator, WidebandUser):
            if self.chainFed is not False:
                if self.idleBuffer is None:
                    self.idleBuffer = Buffer(Format.COMPLEX_FLOAT)
                self.chain.setReader(self.idleBuffer.getReader())
                self.chainFed = False
            if self.widebandFed is not demodulator:
                demodulator.setWideband(self.sdrSource.getBuffer(), self.props["center_freq"], self.props["samp_rate"])
                self.widebandFed = demodulator
        else:
            self.widebandFed = None
            if self.chainFed is not True:
                self.chain.setReader(self.sdrSource.getBuffer().getReader())
                self.chainFed = True

    def unwireOutput(self, t: str):
        if t in self.readers:
            self.readers[t].stop()
            del self.readers[t]

    def wireOutput(self, t: str, buffer: Buffer):
        logger.debug("wiring new output of type %s", t)
        writers = {
            "audio": self.handler.write_dsp_data,
            "hd_audio": self.handler.write_hd_audio,
            "hd_stereo": self.handler.write_hd_stereo,
            "smeter": self.handler.write_s_meter_level,
            "secondary_fft": self.handler.write_secondary_fft,
            "secondary_demod": self._unpickle(self.handler.write_secondary_demod),
            "meta": self._unpickle(self.handler.write_metadata),
        }

        write = writers[t]

        self.unwireOutput(t)

        reader = buffer.getReader()
        self.readers[t] = reader
        threading.Thread(target=self.chain.pump(reader.read, write), name="dsp_pump_{}".format(t)).start()

    def _unpickle(self, callback):
        def unpickler(data):
            b = data.tobytes()
            # If we know it's not pickled, let us not unpickle
            if len(b) < 2 or b[0] != 0x80 or not 3 <= b[1] <= pickle.HIGHEST_PROTOCOL:
                try:
                    callback(b.decode("ascii", errors="replace"))
                except Exception as e:
                    logger.debug("Unpickler: %s" % e)
                return

            io = BytesIO(b)
            try:
                while True:
                    callback(pickle.load(io))
            except EOFError:
                pass
            except pickle.UnpicklingError:
                callback(b.decode("ascii", errors="replace"))

        return unpickler

    def stop(self):
        self.feeding = False
        self._stopScanner()
        self.chain.stop()
        for reader in self.readers.values():
            reader.stop()
        self.readers = {}

        self.startOnAvailable = False
        self.sdrSource.removeClient(self)
        for sub in self.subscriptions:
            sub.cancel()
        self.subscriptions = []
        self.rigControl.stop()

    # how close to the edge of what the SDR receives a followed call may be
    TUNE_MARGIN = 10000

    def tune(self, frequency: int) -> bool:
        """
        A demodulator that follows calls asks to be tuned to the channel a call is on. All that takes
        is to move this listener within what the SDR receives already, so it is immediate, and nobody
        else is affected. What is outside of that cannot be followed.
        """
        try:
            offset = int(frequency) - self.props["center_freq"]
            if abs(offset) > self.props["samp_rate"] / 2 - self.TUNE_MARGIN:
                logger.debug("cannot follow to %i Hz: not within what the SDR receives", frequency)
                return False
            if "offset_freq" in self.localProps and self.localProps["offset_freq"] == offset:
                return True
            self.tuningThread = threading.get_ident()
            try:
                self.setProperty("offset_freq", offset)
            finally:
                self.tuningThread = None
            # the page has not asked for this; tell it where its listener is now
            self.handler.write_tuned(offset)
            return True
        except Exception:
            logger.exception("error while tuning to %s", frequency)
            return False

    def _zoneChannels(self):
        """
        The channels of the zones this listener has switched on, as far as this receiver can decode
        them, with what the listener has set for what they hear of them: every channel that might be
        listened to, wherever the SDR is. Which of them it is, the bank decides when it knows what
        the SDR receives.
        """
        selected = None
        if "zones" in self.props and self.props["zones"] is not None:
            selected = [ident for ident in self.props["zones"].split(",") if ident]
        mix = parseMix(self.props["zone_mix"] if "zone_mix" in self.props else None)
        decodes = FeatureDetector().is_available("digital_voice_dsdfme")
        supported = {key for key, mode in ZONE_MODES.items() if mode.decoder is None or decodes}
        zones = Zones.getSharedInstance().getZones()
        # which zones that is, for the page to see that what it asked for is what it has
        mix["zones"] = [zone["id"] for zone in switchedOn(zones, selected)]
        return zoneCandidates(zones, selected, supported, mix), mix

    def _onZones(self, *args):
        """
        The listener has switched a zone on or off, picked or muted a channel, or moved something at
        the mixer, or somebody has changed what is in the zones. Most of that the bank can be told
        as it runs. Other channels, or a decoder more or less, take another bank.
        """
        try:
            if getattr(self, "demodulatorName", None) != "zones":
                return
            channels, mix = self._zoneChannels()
            bank = self.chain.demodulator
            before = getattr(self, "zonesHeard", None)
            if before is not None and hasattr(bank, "update") and zoneStructure(channels) == zoneStructure(before):
                # the same channels, done the same with: it can be told (also that other zones are on now)
                self.zonesHeard = channels
                bank.update(channels, mix)
            else:
                self.setDemodulator("zones")
        except Exception:
            logger.exception("error while taking up a change of zones")

    # how often to look at which channels are in use, per second
    SCANS_PER_SECOND = 10

    def _startScanner(self, demodulator):
        """
        For a demodulator that can be taken from channel to channel, in a profile that lists the
        channels: watch all of them at once, which a wide SDR can, and take the listener to the one
        that has a call. See owrx.scanner.
        """
        if not isinstance(demodulator, ChannelScanUser) or not demodulator.scans():
            return
        try:
            center = self.props["center_freq"]
            rate = self.props["samp_rate"]
            listed = parseChannels(self.props["scan_channels"] if "scan_channels" in self.props else None)
            size = fftSizeFor(rate)
            powers = ChannelPowers(
                [c for c in listed if abs(c - center) <= rate / 2 - self.TUNE_MARGIN], center, rate, size
            )
            if not powers.bins:
                return

            def scanTo(frequency):
                if not self.tune(frequency):
                    return False
                demodulator.reportTuned(frequency)
                return True

            scanner = ChannelScanner(list(powers.bins), scanTo)
            if "offset_freq" in self.props:
                scanner.startAt(center + self.props["offset_freq"])
            demodulator.setCallListener(scanner.onDecoder)
            self.scanner = scanner
            self.scanWatch = SpectrumWatch(
                rate, size, self.SCANS_PER_SECOND, lambda spectrum: scanner.onSpectrum(powers.measure(spectrum))
            )
            self.scanWatchFed = False
            self._feedScanner()
            logger.debug("scanning %i channels", len(powers.bins))
        except Exception:
            logger.exception("error while setting up scanning")
            self._stopScanner()

    def _feedScanner(self):
        if self.scanWatch is not None and not self.scanWatchFed and self.sdrSource.isAvailable():
            self.scanWatch.setReader(self.sdrSource.getBuffer().getReader())
            self.scanWatchFed = True

    def _stopScanner(self):
        watch, self.scanWatch, self.scanner = self.scanWatch, None, None
        if watch is not None:
            watch.stop()

    def _restartScanner(self, *args):
        # what the SDR receives has changed, and with it where the channels are in it
        if self.scanner is not None:
            demodulator = self.chain.demodulator
            self._stopScanner()
            self._startScanner(demodulator)
        if self.widebandFed is not None:
            self.widebandFed = None
            self._feedChain()

    def _onOffsetFrequency(self, offset):
        scanner = self.scanner
        # not what we have done ourselves, to follow a call
        if scanner is not None and self.tuningThread != threading.get_ident():
            scanner.onListenerTuned(self.props["center_freq"] + offset)

    def setProperties(self, props):
        for k, v in props.items():
            self.setProperty(k, v)

    def setProperty(self, prop, value):
        if value is None:
            if prop in self.localProps:
                del self.localProps[prop]
        else:
            self.localProps[prop] = value

    def getClientClass(self) -> SdrClientClass:
        return SdrClientClass.USER

    def onStateChange(self, state: SdrSourceState):
        if state is SdrSourceState.RUNNING:
            logger.debug("received STATE_RUNNING, attempting DspSource restart")
            if self.startOnAvailable:
                self.startOnAvailable = False
            self._feedChain()
            self._feedScanner()
        elif state is SdrSourceState.STOPPING:
            logger.debug("received STATE_STOPPING, shutting down DspSource")
            self.stop()

    def onFail(self):
        logger.debug("received onFail(), shutting down DspSource")
        self.stop()

    def onShutdown(self):
        self.stop()

    def onSecondaryDspBandwidthChange(self, bw):
        self.handler.write_secondary_dsp_config({"secondary_bw": bw})

    def onSecondaryDspRateChange(self, rate):
        self.handler.write_secondary_dsp_config({"if_samp_rate": rate})
