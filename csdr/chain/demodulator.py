from csdr.chain import Chain
from abc import ABC, ABCMeta, abstractmethod
from pycsdr.modules import Writer


class FixedAudioRateChain(ABC):
    @abstractmethod
    def getFixedAudioRate(self) -> int:
        pass


class FixedIfSampleRateChain(ABC):
    @abstractmethod
    def getFixedIfSampleRate(self) -> int:
        pass


class DialFrequencyReceiver(ABC):
    @abstractmethod
    def setDialFrequency(self, frequency: int) -> None:
        pass


class TunerUser(ABC):
    """
    A demodulator that follows what it decodes from channel to channel. It is given a function that
    takes a frequency in Hz, tunes the listener to it, and says whether it could.
    """
    @abstractmethod
    def setTuner(self, tuner) -> None:
        pass


class WidebandUser(ABC):
    """
    A demodulator that does not listen to the one channel the listener is tuned to. It takes what it
    needs from all that the SDR receives: several channels at once. It is given the buffer the SDR's
    samples go through, and what those samples are: the frequency in their middle and how many there
    are per second. It is given them again when either changes.
    """
    @abstractmethod
    def setWideband(self, buffer, centerFrequency: int, sampleRate: int) -> None:
        pass

    # What the listener sets for the channel they are tuned to does not reach such a demodulator by
    # way of what cuts that channel out. It is told, and makes of it what it can for its channels.

    def setBandpass(self, lowCut, highCut) -> None:
        pass

    def setSquelchLevel(self, level) -> None:
        pass

    def setPowerWriter(self, writer) -> None:
        pass


class ChannelScanUser(ABC):
    """
    A demodulator that listens to one channel of several that carry the calls of a system, and can
    be taken to the one that is in use. For that, whoever takes it there has to hear from it what
    the decoder makes of the channel it is on.
    """
    @abstractmethod
    def scans(self) -> bool:
        pass

    @abstractmethod
    def setCallListener(self, listener) -> None:
        pass

    @abstractmethod
    def reportTuned(self, frequency: int) -> None:
        pass


# marker interface
class HdAudio:
    pass


# marker interface
class HdStereo(HdAudio):
    pass


class MetaProvider(ABC):
    @abstractmethod
    def setMetaWriter(self, writer: Writer) -> None:
        pass


class SlotFilterChain(ABC):
    @abstractmethod
    def setSlotFilter(self, filter: int) -> None:
        pass


class SecondarySelectorChain(ABC):
    def getBandwidth(self) -> float:
        pass


class DeemphasisTauChain(ABC):
    @abstractmethod
    def setDeemphasisTau(self, tau: float) -> None:
        pass


class RdsChain(ABC):
    @abstractmethod
    def setRdsRbds(self, rdsRbds: bool) -> None:
        pass


class AudioServiceSelector(ABC):
    @abstractmethod
    def setAudioServiceId(self, serviceId: int) -> None:
        pass


class BaseDemodulatorChain(Chain):
    def supportsSquelch(self) -> bool:
        return True

    def setSampleRate(self, sampleRate: int) -> None:
        pass


class SecondaryDemodulator(Chain):
    def supportsSquelch(self) -> bool:
        return True

    def setSampleRate(self, sampleRate: int) -> None:
        pass

    def isSecondaryFftShown(self):
        return True


class ServiceDemodulator(SecondaryDemodulator, FixedAudioRateChain, metaclass=ABCMeta):
    pass


class DemodulatorError(Exception):
    pass
