from csdr.chain import Chain
from csdr.chain.demodulator import BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, \
    MetaProvider, WidebandUser
from csdr.chain.selector import Selector
from csdr.module import Module
from owrx.mixer import AudioMixer
from owrx.slices import plan, saving
from owrx.squelch import AutoSquelch
from pycsdr.modules import Buffer, Shift, FirDecimate, Convert, Writer
from pycsdr.types import Format, AgcProfile
from threading import Event, Lock, Thread
import pickle
import struct
import time

import logging

logger = logging.getLogger(__name__)


class BankOutlet(Module):
    """
    Where a bank of channels sits in the chain of a listener. What that chain cuts out for it, it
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


class ChannelBank(BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, MetaProvider, WidebandUser):
    """
    Several channels listened to at once, and what is heard on them mixed into what the listener
    hears. Each channel is cut out of what the SDR receives and has a demodulator or decoder of its
    own. Channels that are close to each other are cut out of a slice of the band that they share,
    which is what makes many of them affordable (owrx.slices).

    What kind of channels they are is up to the classes that are made of this one: what a channel
    is cut down to (channelRate), what turns it into audio (_workers), and what the page is told
    about it (_table).
    """

    # how close to the edge of what the SDR receives a channel may be, in Hz
    MARGIN = 10000
    # how often the page is told what is on every channel even if nothing has changed, in seconds.
    # A page that has just come, or has cleared what it showed, is up to date again after that long.
    REPEAT = 5
    # samples per second of what a channel puts out, and of what is mixed
    AUDIO_RATE = 8000

    def __init__(self, channels: list, bandpass: tuple, names: dict = None, most: int = None):
        self.channels = list(channels)
        self.bandpass = tuple(bandpass)
        self.names = dict(names) if names else {}
        # how many channels to listen to at most: the first of the list that are received
        self.most = most
        self.metaWriter = None
        self.lock = Lock()
        self.slices = []
        self.branches = []
        self.selectors = {}
        self.listening = []
        # when each channel last put out audio
        self.heard = {}
        self.mixer = None
        self.stopped = None
        self.outlet = BankOutlet()
        super().__init__([self.outlet])

    # what the classes made of this one say about their channels

    def channelRate(self) -> int:
        """Samples per second a channel is cut down to."""
        raise NotImplementedError()

    def _squelched(self) -> bool:
        """Whether a channel is only passed on while there is something on it."""
        return False

    def _workers(self, channel: int) -> list:
        """What turns a channel into audio: 16 bit, one channel, AUDIO_RATE samples per second."""
        raise NotImplementedError()

    def _prepare(self, channel: int, selector: Selector) -> None:
        """A channel is about to be started."""
        pass

    def _begin(self) -> None:
        """All channels have been started."""
        pass

    def _muted(self, channel: int) -> bool:
        """Whether what a channel puts out right now is to be left out of what is heard."""
        return False

    def _end(self) -> None:
        """All channels are about to be stopped."""
        pass

    def _table(self) -> dict:
        """What the page is told: what is on every channel, all of it every time."""
        raise NotImplementedError()

    # what a listener's chain asks of its demodulator

    def getFixedIfSampleRate(self) -> int:
        return self.channelRate()

    def getFixedAudioRate(self) -> int:
        return self.AUDIO_RATE

    def supportsSquelch(self) -> bool:
        return False

    def setMetaWriter(self, writer: Writer) -> None:
        self.metaWriter = writer
        self._announce()

    def setBandpass(self, lowCut, highCut) -> None:
        if lowCut is None or highCut is None:
            return
        # no wider than a channel is cut down to
        most = self.channelRate() / 2
        lowCut, highCut = max(lowCut, -most), min(highCut, most)
        if lowCut >= highCut:
            return
        with self.lock:
            self.bandpass = (lowCut, highCut)
            for selector in self.selectors.values():
                selector.setBandpass(lowCut, highCut)

    def setWideband(self, buffer, centerFrequency: int, sampleRate: int) -> None:
        with self.lock:
            self._stopBranches()
            received = [c for c in self.channels if abs(c - centerFrequency) <= sampleRate / 2 - self.MARGIN]
            if self.most is not None and len(received) > self.most:
                logger.warning("%i channels are listed; listening to the first %i", len(received), self.most)
                received = received[:self.most]
            self.mixer = mixer = AudioMixer(self.AUDIO_RATE)
            # all that a channel is cut down to has to come through a slice undisturbed, so that it
            # does not matter how wide the listener makes the channels afterwards
            slices = plan(received, sampleRate, self.channelRate(), self.channelRate())
            try:
                for made in slices:
                    if made.shared():
                        cut = Chain([
                            Shift(-(made.center - centerFrequency) / sampleRate),
                            FirDecimate(made.decimation, made.transition / made.decimation, 0.5),
                        ])
                        source = Buffer(Format.COMPLEX_FLOAT)
                        # known before it is started, so that it is stopped if starting it fails
                        self.slices.append(cut)
                        cut.setWriter(source)
                        cut.setReader(buffer.getReader())
                        sourceCenter, sourceRate = made.center, made.rate(sampleRate)
                    else:
                        source, sourceCenter, sourceRate = buffer, centerFrequency, sampleRate
                    for channel in made.channels:
                        self._startBranch(channel, source, sourceCenter, sourceRate, mixer)
                # in the order of the list, which is the order whoever wrote it wants to see
                self.listening = received
                self._begin()
            except Exception:
                # not half a bank
                self._stopBranches()
                raise
            Thread(target=mixer.run, args=(self.outlet.write,), name="bank-mixer", daemon=True).start()
            self.stopped = stopped = Event()
            Thread(target=self._repeat, args=(stopped,), name="bank-repeat", daemon=True).start()
        logger.debug(
            "listening to %i channels at once, %i of them in %i shared slices, for %i %% of the work of each on its own",
            len(self.listening),
            sum(len(made.channels) for made in slices if made.shared()),
            sum(1 for made in slices if made.shared()),
            round(100 * saving(slices, sampleRate)),
        )
        self._announce()

    def _startBranch(self, channel, source, sourceCenter, sourceRate, mixer):
        selector = Selector(sourceRate, self.channelRate(), withSquelch=self._squelched())
        selector.setFrequencyOffset(channel - sourceCenter)
        selector.setBandpass(*self.bandpass)
        branch = Chain([selector] + self._workers(channel))
        voice = Buffer(Format.SHORT)
        reader = voice.getReader()
        # known before it is started, so that it is stopped if starting it fails
        self.branches.append((branch, reader))
        self.selectors[channel] = selector
        branch.setWriter(voice)
        self._prepare(channel, selector)
        branch.setReader(source.getReader())
        Thread(target=self._pump, args=(channel, reader, mixer), name="bank-voice", daemon=True).start()

    def _pump(self, channel, reader, mixer):
        while True:
            data = reader.read()
            if data is None:
                break
            if self._muted(channel):
                continue
            self.heard[channel] = time.monotonic()
            mixer.feed(channel, data.tobytes())

    def _repeat(self, stopped):
        while not stopped.wait(self.REPEAT):
            self._announce()

    def _stopBranches(self):
        if self.stopped is not None:
            self.stopped.set()
            self.stopped = None
        self._end()
        if self.mixer is not None:
            self.mixer.stop()
            self.mixer = None
        for branch, reader in self.branches:
            branch.stop()
            reader.stop()
        for cut in self.slices:
            cut.stop()
        self.branches = []
        self.slices = []
        self.selectors = {}
        self.listening = []
        self.heard = {}

    def stop(self):
        with self.lock:
            self._stopBranches()
        super().stop()

    def _announce(self):
        writer = self.metaWriter
        if writer is None or not self.listening:
            return
        try:
            table = self._table()
        except Exception:
            logger.exception("error while putting together what is on the channels")
            return
        writer.write(pickle.dumps(table))


class FmBank(ChannelBank):
    """
    Narrow FM on every channel of a list at once: all the channels of a band of handheld radios,
    say. A channel is heard while somebody is on it. How much there has to be on a channel for that
    is found without the listener having to set it (owrx.squelch); they can ask for more.
    """

    # A channel is demodulated the way the receiver's FM mode does it, at the samples per second a
    # listener usually gets, so that it sounds the same and nothing has to be converted on the way.
    # (The library's filter for the treble of FM at 8000 samples per second is broken.)
    AUDIO_RATE = 12000
    # the level, in dB, that nothing reaches: a channel that is to stay closed
    CLOSED = 100.0
    # the squelch level that a listener has who has not set one
    UNSET = -150
    # by how many dB the level a channel has to reach has to move for the channel to be told
    STEP = 0.5
    # how often the levels are looked at, in seconds
    TICK = 0.25
    # a channel counts as heard for this many seconds after it last put out audio
    HEARD = 0.4
    # What decides whether a channel is passed on lets a moment of it through as it starts, as it
    # does when a signal has just gone, whatever level is set: a burst of noise from every
    # channel at once. Nothing is heard for this many seconds after the channels are started.
    SETTLE = 0.75

    def __init__(self, channels: list, bandpass: tuple, names: dict = None, most: int = None,
                 agcProfile: AgcProfile = AgcProfile.SLOW):
        super().__init__(channels, bandpass, names, most)
        self.agcProfile = agcProfile
        # the least a channel has to reach, as the listener has set it, in dB. None: none set.
        self.squelchLevel = None
        self.auto = None
        self.applied = {}
        self.powerWriter = None
        self.powerReaders = []
        self.tickLock = Lock()
        self.lastTick = 0.0
        self.settled = 0.0
        # the channels that were being heard when the page was last told
        self.shown = None
        # when each channel was last heard, by the clock on the wall
        self.lastHeard = {}

    def channelRate(self) -> int:
        return self.AUDIO_RATE

    def supportsSquelch(self) -> bool:
        return True

    def _squelched(self) -> bool:
        return True

    def _workers(self, channel: int) -> list:
        # here, not at the top: what it brings in with it brings in this
        from csdr.chain.analog import NFm
        return [NFm(self.AUDIO_RATE, self.agcProfile), Convert(Format.FLOAT, Format.SHORT)]

    def setSquelchLevel(self, level) -> None:
        """
        The level the listener has set, in dB. It does not replace the one that is found here: a
        level that suits one channel, as a profile may bring one along, is rarely right for all
        of them, and too low a level means noise from every channel. It can ask for more than
        what is found here: only what is strong, then.
        """
        # takes effect with the next look at the levels
        self.squelchLevel = None if level is None or level <= self.UNSET else level

    def setPowerWriter(self, writer: Writer) -> None:
        self.powerWriter = writer

    def _apply(self, channel, selector, level):
        selector.setSquelchLevel(level)
        self.applied[channel] = level

    def _prepare(self, channel: int, selector: Selector) -> None:
        # closed until it is known what the noise is like
        self._apply(channel, selector, self.CLOSED)
        power = Buffer(Format.FLOAT)
        reader = power.getReader()
        self.powerReaders.append(reader)
        selector.setPowerWriter(power)
        Thread(target=self._power, args=(channel, reader), name="bank-power", daemon=True).start()

    def _begin(self) -> None:
        self.auto = AutoSquelch(self.listening)
        self.shown = None
        self.settled = time.monotonic() + self.SETTLE

    def _muted(self, channel: int) -> bool:
        return time.monotonic() < self.settled

    def _end(self) -> None:
        for reader in self.powerReaders:
            reader.stop()
        self.powerReaders = []
        self.applied = {}

    def _power(self, channel, reader):
        while True:
            data = reader.read()
            if data is None:
                break
            # may be more than one measurement: the last is the one that counts
            power, = struct.unpack("f", data.tobytes()[-4:])
            auto = self.auto
            if auto is None:
                continue
            auto.onPower(channel, power)
            now = time.monotonic()
            with self.tickLock:
                due = now - self.lastTick >= self.TICK
                if due:
                    self.lastTick = now
            if due:
                try:
                    self._look(auto, now)
                except Exception:
                    logger.exception("error while looking at the levels of the channels")

    def _look(self, auto, now):
        """Several times a second: set the level each channel has to reach, and say what is heard."""
        with self.lock:
            if auto is not self.auto:
                return
            heard = frozenset(c for c in self.listening if now - self.heard.get(c, float("-inf")) < self.HEARD)
            least = self.squelchLevel
            for channel, selector in self.selectors.items():
                # a channel that is being heard has less to reach to go on being heard
                level = auto.threshold(channel, channel in heard)
                if level is None:
                    continue
                if least is not None and least > level:
                    level = least
                if abs(level - self.applied.get(channel, self.CLOSED)) >= self.STEP:
                    self._apply(channel, selector, level)
        for channel in heard:
            self.lastHeard[channel] = time.time()
        # the listener's meter shows the strongest of the channels
        strongest = auto.strongest()
        writer = self.powerWriter
        if writer is not None and strongest is not None:
            writer.write(struct.pack("f", 10 ** (strongest / 10)))
        if heard != self.shown:
            self.shown = heard
            self._announce()

    def _table(self) -> dict:
        auto = self.auto
        now = time.monotonic()
        channels = []
        for channel in self.listening:
            line = {
                "frequency": channel,
                "active": now - self.heard.get(channel, float("-inf")) < self.HEARD,
            }
            if channel in self.names:
                line["name"] = self.names[channel]
            over = auto.over(channel) if auto is not None else None
            if over is not None:
                line["level"] = round(over)
            if channel in self.lastHeard:
                # how long ago, so that it does not matter what time the page thinks it is
                line["ago"] = max(0, round(time.time() - self.lastHeard[channel]))
            channels.append(line)
        return {"protocol": "CHANNELS", "mode": "fmchannels", "channels": channels}
