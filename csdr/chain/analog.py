from csdr.chain.demodulator import BaseDemodulatorChain, FixedIfSampleRateChain, HdAudio, \
    HdStereo, FixedAudioRateChain, DeemphasisTauChain, MetaProvider, RdsChain, WideIfChain
from pycsdr.modules import AmDemod, DcBlock, FmDemod, BCFmDemod, Limit, NfmDeemphasis, \
    Agc, Afc, WfmDeemphasis, FractionalDecimator, StereoFractionalDecimator, RealPart, \
    Writer, Buffer, AudioResampler
from pycsdr.types import Format, AgcProfile
from csdr.chain.toolbox import RdsDemodulator
from typing import Optional
from owrx.feature import FeatureDetector


class Am(BaseDemodulatorChain, WideIfChain):
    # Wide, so that a filter can be as wide as a broadcast station on medium wave, which carries
    # audio to 10 kHz either side of its carrier. What AmDemod puts out does not depend on the rate.
    def __init__(self, agcProfile: AgcProfile = AgcProfile.SLOW):
        self.sampleRate = None
        self.wide = False
        agc = Agc(Format.FLOAT)
        agc.setProfile(agcProfile)
        agc.setInitialGain(200)
        workers = [
            AmDemod(),
            DcBlock(),
            agc,
        ]
        super().__init__(workers)

    def _down(self):
        return AudioResampler(Format.FLOAT, self.getIfSampleRate(self.sampleRate), self.sampleRate)

    def setSampleRate(self, sampleRate: int) -> None:
        if sampleRate == self.sampleRate:
            return
        known = self.sampleRate is not None
        self.sampleRate = sampleRate
        if self.wide:
            if known:
                self.replace(1, self._down())
            else:
                self.insert(1, self._down())

    def setWide(self, wide: bool) -> None:
        if wide == self.wide:
            return
        self.wide = wide
        if self.sampleRate is None:
            # what brings it down is put in when it is known to what
            return
        if wide:
            self.insert(1, self._down())
        else:
            self.remove(1)


class NFm(BaseDemodulatorChain, WideIfChain):
    # Wide, so that a filter can be as wide as FM voice with 5 kHz deviation (GMRS, marine, amateur
    # FM in the Americas, the weather radio), which is 16 to 20 kHz wide. At the audio rate its
    # peaks were cut off.
    MAX_GAIN = 3

    def __init__(self, sampleRate: int, agcProfile: AgcProfile = AgcProfile.SLOW):
        self.sampleRate = sampleRate
        self.wide = False
        self.agc = Agc(Format.FLOAT)
        self.agc.setProfile(agcProfile)
        self.agc.setMaxGain(self.MAX_GAIN)
        workers = [
            FmDemod(),
            Limit(Format.FLOAT),
            NfmDeemphasis(sampleRate),
            self.agc,
        ]
        super().__init__(workers)

    def _down(self):
        return AudioResampler(Format.FLOAT, self.getIfSampleRate(self.sampleRate), self.sampleRate)

    def setSampleRate(self, sampleRate: int) -> None:
        if sampleRate == self.sampleRate:
            return
        self.sampleRate = sampleRate
        if self.wide:
            self.replace(2, self._down())
            self.replace(3, NfmDeemphasis(sampleRate))
        else:
            self.replace(2, NfmDeemphasis(sampleRate))

    def setWide(self, wide: bool) -> None:
        if wide == self.wide:
            return
        self.wide = wide
        if wide:
            self.insert(2, self._down())
        else:
            self.remove(2)
        # FmDemod puts out how far the phase turned in a sample, which is half as far at twice the
        # rate: the AGC makes up for it, with as much more gain to go to and to start from
        factor = self.IF_FACTOR if wide else 1
        self.agc.setMaxGain(self.MAX_GAIN * factor)
        self.agc.setInitialGain(factor)


class BaseWFm(BaseDemodulatorChain, FixedIfSampleRateChain, DeemphasisTauChain, MetaProvider, RdsChain):
    def __init__(self, rdsRbds: bool, workers):
        self.rdsRbds = rdsRbds
        # this buffer is used to tap into the raw audio stream for redsea RDS decoding
        self.metaTapBuffer = Buffer(Format.FLOAT)
        self.metaChain = None
        self.metaWriter = None
        super().__init__(workers)

    def getFixedIfSampleRate(self):
        return self.getFixedAudioRate()

    def getFixedAudioRate(self) -> int:
        return 192000

    def _connect(self, w1, w2, buffer: Optional[Buffer] = None) -> None:
        if w1 is self.limit:
            buffer = self.metaTapBuffer
        super()._connect(w1, w2, buffer)

    def setMetaWriter(self, writer: Writer) -> None:
        if not FeatureDetector().is_available("rds"):
            return
        if self.metaChain is None:
            self.metaChain = RdsDemodulator(self.getFixedIfSampleRate(), self.rdsRbds)
            self.metaChain.setReader(self.metaTapBuffer.getReader())
        self.metaWriter = writer
        self.metaChain.setWriter(self.metaWriter)

    def stop(self):
        super().stop()
        if self.metaChain is not None:
            self.metaChain.stop()
            self.metaChain = None
            self.metaWriter = None

    def setRdsRbds(self, rdsRbds: bool) -> None:
        self.rdsRbds = rdsRbds
        if self.metaChain is not None:
            self.metaChain.stop()
            self.metaChain = RdsDemodulator(self.getFixedIfSampleRate(), self.rdsRbds)
            self.metaChain.setReader(self.metaTapBuffer.getReader())
            self.metaChain.setWriter(self.metaWriter)


class WFm(BaseWFm, HdAudio):
    def __init__(self, sampleRate: int, tau: float, rdsRbds: bool):
        self.sampleRate = sampleRate
        self.tau = tau
        self.limit = Limit(Format.FLOAT)
        workers = [
            FmDemod(),
            self.limit,
            self._createDecimator(),
            WfmDeemphasis(self.sampleRate, self.tau),
        ]
        super().__init__(rdsRbds, workers)

    def setDeemphasisTau(self, tau: float) -> None:
        if tau == self.tau:
            return
        self.tau = tau
        self.replace(3, WfmDeemphasis(self.sampleRate, self.tau))

    def setSampleRate(self, sampleRate: int) -> None:
        if sampleRate == self.sampleRate:
            return
        self.sampleRate = sampleRate
        self.replace(2, self._createDecimator())
        self.replace(3, WfmDeemphasis(self.sampleRate, self.tau))

    def _createDecimator(self):
        return FractionalDecimator(
            Format.FLOAT,
            self.getFixedIfSampleRate() / self.sampleRate,
            prefilter=True
        )


class BCFm(BaseWFm, HdStereo):
    def __init__(self, sampleRate: int, tau: float, rdsRbds: bool):
        self.sampleRate = sampleRate
        self.tau = tau
        self.limit = Limit(Format.FLOAT)
        workers = [
            BCFmDemod(),
            self.limit,
            self._createDecimator(),
        ]
        super().__init__(rdsRbds, workers)

    def setDeemphasisTau(self, tau: float) -> None:
        if tau == self.tau:
            return
        self.tau = tau
        self.replace(2, self._createDecimator())

    def setSampleRate(self, sampleRate: int) -> None:
        if sampleRate == self.sampleRate:
            return
        self.sampleRate = sampleRate
        self.replace(2, self._createDecimator())

    def _createDecimator(self):
        mpxRate = self.getFixedIfSampleRate()
        return StereoFractionalDecimator(
            Format.FLOAT,
            mpxRate,
            mpxRate / self.sampleRate,
            self.tau,
            numPolyPoints=12,
            prefilter=False
        )


class Ssb(BaseDemodulatorChain):
    def __init__(self, agcProfile: AgcProfile = AgcProfile.FAST):
        agc = Agc(Format.FLOAT)
        agc.setProfile(agcProfile)
        workers = [
            RealPart(),
            agc,
        ]
        super().__init__(workers)


class Empty(BaseDemodulatorChain):
    def __init__(self):
        super().__init__([])

    def getOutputFormat(self) -> Format:
        return Format.FLOAT

    def setWriter(self, writer):
        pass


class SAm(BaseDemodulatorChain):
    def __init__(self, sampleRate: int, agcProfile: AgcProfile = AgcProfile.SLOW):
        agc = Agc(Format.FLOAT)
        agc.setProfile(agcProfile)
        agc.setInitialGain(200)
        workers = [
            Afc(sampleRate),
            RealPart(),
            DcBlock(),
            agc,
        ]
        super().__init__(workers)


class IqStream(BaseDemodulatorChain, FixedAudioRateChain, HdStereo):
    def __init__(self, sampleRate: int = 48000):
        self.sampleRate = sampleRate
        workers = [
            Agc(Format.COMPLEX_FLOAT),
        ]
        super().__init__(workers)

    def getFixedAudioRate(self) -> int:
        return self.sampleRate
