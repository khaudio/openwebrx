from csdr.chain import Chain
from csdr.chain.demodulator import BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, \
    MetaProvider, WidebandUser
from csdr.chain.selector import Selector
from csdr.module import Module
from owrx.dsdfme import INPUT_RATE, OUTPUT_RATE
from owrx.mixer import AudioMixer
from owrx.slices import plan, saving
from owrx.squelch import AutoSquelch
from owrx.zones import MODES, BUDGET, MARGIN, MIX_SETTINGS, inBand, afford
from owrx import widths
from pycsdr.modules import Buffer, Shift, FirDecimate, Convert, Limit, AudioResampler, Writer
from pycsdr.types import Format, AgcProfile
from threading import Event, Lock, Thread
import math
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


class Kind:
    """
    What a channel of one mode is made of: what it is cut down to, how wide it is, whether it is
    only passed on while there is something on it, and what turns it into audio.
    """

    # samples per second a channel is cut down to
    rate = 12000
    # what of that comes through, in Hz either side
    bandpass = (-5000, 5000)
    # whether the channel is closed while nobody is on it. What has a decoder needs no such thing:
    # a decoder puts out nothing unless it finds a call.
    squelched = True
    # samples per second of the audio it puts out: 16 bit, one channel
    audioRate = 12000

    def spread(self) -> float:
        """
        How much more noise it takes in than a channel of the usual width, in dB. The noise of
        channels is compared (owrx.squelch): a wide channel would be the noisier all the time, and
        that much nearer to being opened by its noise than the others.
        """
        return 10 * math.log10((self.bandpass[1] - self.bandpass[0]) / (Kind.bandpass[1] - Kind.bandpass[0]))

    def workers(self, bank, channel: dict) -> list:
        raise NotImplementedError()


class FmKind(Kind):
    # Demodulated the way the receiver's FM mode does it, at the samples per second a listener usually
    # gets, so that it sounds the same and nothing has to be converted on the way. (The library's
    # filter for the treble of FM at 8000 samples per second is broken.)
    def __init__(self, wide: bool = False):
        self.wide = wide
        if wide:
            # FM voice with 5 kHz deviation is 16 kHz wide (owrx.widths), which 12 kS/s cannot hold:
            # cut down to twice that, and brought down to the audio as it is demodulated (NFm)
            self.rate = 2 * self.audioRate
            self.bandpass = (-widths.WIDE_FM // 2, widths.WIDE_FM // 2)

    def workers(self, bank, channel: dict) -> list:
        # here, not at the top: what it brings in with it brings in this
        from csdr.chain.analog import NFm
        fm = NFm(self.audioRate, bank.agc.get("fm", AgcProfile.SLOW))
        fm.setWide(self.wide)
        return [fm, Convert(Format.FLOAT, Format.SHORT)]


class AmKind(Kind):
    bandpass = (-4000, 4000)

    def workers(self, bank, channel: dict) -> list:
        from csdr.chain.analog import Am
        return [Am(bank.agc.get("am", AgcProfile.SLOW)), Limit(Format.FLOAT), Convert(Format.FLOAT, Format.SHORT)]


class DecodedKind(Kind):
    """Digital voice, by a decoder of its own for the channel (DSD-FME)."""

    rate = INPUT_RATE
    squelched = False
    audioRate = OUTPUT_RATE

    def __init__(self, decoder: str, bandpass: tuple = (-6250, 6250)):
        self.decoder = decoder
        self.bandpass = bandpass

    def workers(self, bank, channel: dict) -> list:
        from csdr.chain.dsdfme import decoderWorkers
        from csdr.module.dsdfme import DsdFmeModule
        module = DsdFmeModule(self.decoder, channel.get("system"))
        frequency = channel["frequency"]
        module.setCallListener(lambda meta: bank._onMeta(frequency, meta))
        return decoderWorkers(self.decoder, module)


# what a channel is made of, by the mode a zone gives it (owrx.zones.MODES)
KINDS = {"fm": FmKind(), "am": AmKind()}
for _key, _mode in MODES.items():
    if _mode.decoder is not None:
        KINDS[_key] = DecodedKind(_mode.decoder, (-3250, 3250) if _key == "nxdn48" else (-6250, 6250))
# FM on a channel of a service whose voice swings 5 kHz: GMRS main channels, marine, the weather radio
WIDE_FM = FmKind(wide=True)


def kindOf(channel: dict, region: int = 0) -> Kind:
    """What a channel is made of: by its mode, and for FM by how wide its service is (owrx.widths)."""
    kind = KINDS[channel["mode"]]
    if channel["mode"] == "fm":
        width = widths.at(channel["frequency"], "nfm", region)
        if width is not None and width.width >= widths.WIDE_FM:
            return WIDE_FM
    return kind


class ZoneBank(BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, MetaProvider, WidebandUser):
    """
    Several channels listened to at once, and what is heard on them mixed into what the listener
    hears: the channels of the zones a listener has switched on (owrx.zones). Each channel is cut
    out of what the SDR receives and has a demodulator or a decoder of its own, by its mode (Kind).
    Channels that are close to each other are cut out of a slice of the band that they share, which
    is what makes many of them affordable (owrx.slices).

    An analog channel is heard while somebody is on it: it has a gate that is keyed by how much
    there is on the channel, and opens so many dB over the noise (owrx.squelch). A digital channel
    is heard while its decoder finds a call. A decoder that is taken from channel to channel misses
    the call that begins where it is not; here no call is missed, at the price of a decoder per
    channel.

    What the listener has set for what they hear (owrx.zones.parseMix) comes with the channels and
    in `mix`: which channels are heard at all, how loud each is, how far a channel has to stand out
    of the noise and how long it stays open, and what is done to the sum. All of that can be changed
    while the bank runs (update). Only which channels there are, and which of them have a decoder,
    takes another bank.
    """

    # how close to the edge of what the SDR receives a channel may be, in Hz
    MARGIN = MARGIN
    # how often the page is told what is on every channel even if nothing has changed, in seconds.
    # A page that has just come, or has cleared what it showed, is up to date again after that long.
    REPEAT = 5
    # samples per second of what is mixed, where the channels do not all put out the same
    AUDIO_RATE = 12000
    # what the listener's own chain cuts out for the bank, which the bank never reads
    IF_RATE = 12000
    # the level, in dB, that nothing reaches: a channel that is to stay closed
    CLOSED = 100.0
    # the level, in dB, that everything reaches: a channel that is to be open whatever is on it
    OPEN = -200.0
    # how often the page is told what the meters show, while it shows them, in seconds
    METERS = 0.2
    # by how many dB the level a channel has to reach has to move for the channel to be told
    STEP = 0.5
    # how often the levels are looked at, in seconds
    TICK = 0.25
    # a channel counts as heard for this many seconds after it last put out audio
    HEARD = 0.4
    # What decides whether a channel is passed on lets a moment of it through as it starts, as it
    # does when a signal has just gone, whatever level is set: a burst of noise from every
    # channel at once. Nothing of a channel is heard for this many seconds after the first that
    # comes out of it. Counted from there, not from when the channels are started: with many of
    # them on a busy machine, the first comes out later than this.
    SETTLE = 0.75
    # how long after the channels are started the first that comes out of one is taken for that burst
    STARTING = 10.0
    # what of a call the page is told
    CALL_KEYS = ("target", "source", "type", "encrypted", "emergency", "targetname", "sourcename")

    def __init__(self, channels: list, budget: int = BUDGET, agc: dict = None, mix: dict = None, region: int = 0):
        # which band plan, which says how wide the channels of a service are (owrx.widths)
        self.region = region
        # every channel that might be listened to, each frequency once, with what the listener has set
        # for it (owrx.zones.candidates). Which of them are listened to is decided when it is known
        # what the SDR receives.
        self.channels = [dict(channel) for channel in channels if channel["mode"] in KINDS]
        self.byFrequency = {channel["frequency"]: channel for channel in self.channels}
        self.budget = budget
        self.settings = self._settings(mix)
        # the zones the channels are of, switched on: said back to the page, which shows a zone as
        # on its way in or out until what is listened to has caught up with what was asked for
        self.zonesOn = list(mix["zones"]) if mix is not None and "zones" in mix else None
        # how fast the gain of the analog channels follows, by mode
        self.agc = dict(agc) if agc else {}
        # nothing to convert where all the channels put out the same
        rates = {self._kindOf(channel).audioRate for channel in self.channels}
        self.audioRate = rates.pop() if len(rates) == 1 else self.AUDIO_RATE
        self.metaWriter = None
        self.lock = Lock()
        self.started = False
        self.slices = []
        self.branches = []
        self.selectors = {}
        # the frequencies that are listened to, in the order of the zones, and how many are left out
        self.listening = []
        self.leftOut = 0
        # when each channel last put out audio: for what is heard now, and by the clock on the wall
        self.heard = {}
        self.lastHeard = {}
        self.mixer = None
        self.stopped = None
        # the analog channels: what is found about their noise, the level each has been told to reach,
        # when each was last over it, and how many of them can be heard
        self.auto = None
        self.applied = {}
        self.above = {}
        self.audible = 0
        self.powerWriter = None
        self.powerReaders = []
        self.tickLock = Lock()
        self.lastTick = 0.0
        # when the channels were started
        self.began = 0.0
        # the channels that were being heard when the page was last told
        self.shown = None
        # the digital channels: whether there is a signal, and the calls by time slot
        self.state = {}
        self.outlet = BankOutlet()
        super().__init__([self.outlet])

    def _kindOf(self, channel: dict) -> Kind:
        return kindOf(channel, self.region)

    def _kind(self, frequency: int) -> Kind:
        return self._kindOf(self.byFrequency[frequency])

    @staticmethod
    def _settings(mix) -> dict:
        settings = {key: usual for key, (usual, _, _) in MIX_SETTINGS.items()}
        settings.update(auto=True, meters=False)
        for key in settings:
            if mix is not None and key in mix:
                settings[key] = mix[key]
        return settings

    def update(self, channels: list, mix: dict = None) -> None:
        """
        What the listener has changed that the bank as it is can take: which channels are heard, how
        loud, how easily, and what is done to the sum. The channels have to be the ones it has.
        """
        with self.lock:
            for channel in channels:
                mine = self.byFrequency.get(channel["frequency"])
                if mine is not None:
                    mine.update(channel)
            self.settings = self._settings(mix)
            if mix is not None and "zones" in mix:
                self.zonesOn = list(mix["zones"])
            self._applyMix()
        self._announce()

    def _applyMix(self) -> None:
        """Tells the mixer how loud everything is, and counts what can be heard."""
        mixer = self.mixer
        audible = 0
        for frequency in self.listening:
            channel = self.byFrequency[frequency]
            heard = channel.get("heard", True)
            if mixer is not None:
                mixer.setGain(frequency, 10 ** (channel.get("level", 0.0) / 20) if heard else 0.0)
            if heard and frequency in self.applied:
                audible += 1
        self.audible = audible
        if mixer is not None:
            mixer.setAuto(self.settings["auto"])
            mixer.setLimit(self.settings["limit"])

    # what a listener's chain asks of its demodulator

    def getFixedIfSampleRate(self) -> int:
        return self.IF_RATE

    def getFixedAudioRate(self) -> int:
        return self.audioRate

    def supportsSquelch(self) -> bool:
        return any(self._kindOf(channel).squelched for channel in self.channels)

    def setMetaWriter(self, writer: Writer) -> None:
        self.metaWriter = writer
        self._announce()

    def setPowerWriter(self, writer: Writer) -> None:
        self.powerWriter = writer

    def setWideband(self, buffer, centerFrequency: int, sampleRate: int) -> None:
        with self.lock:
            self._stopBranches()
            taken, self.leftOut = afford(inBand(self.channels, centerFrequency, sampleRate, self.MARGIN), self.budget)
            if self.leftOut:
                logger.warning("%i channels are more than can be listened to at once; left out", self.leftOut)
            self.mixer = mixer = AudioMixer(self.audioRate, auto=self.settings["auto"], limit=self.settings["limit"])
            self.began = time.monotonic()
            # Channels that are cut down to the same can share a slice. All that a channel is cut down
            # to has to come through a slice undisturbed.
            slices = []
            # a channel that is listed and not run (a digital one that is not picked) is cut out of nothing
            running = [channel for channel in taken if channel.get("run", True)]
            # Channels of different kinds may share a slice, which is then as wide as the widest of
            # them needs: wide FM channels lie between narrow ones on GMRS and FRS.
            rates = {channel["frequency"]: self._kindOf(channel).rate for channel in running}
            slices += plan(list(rates), sampleRate, rates, rates)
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
                    for frequency in made.channels:
                        self._startBranch(self.byFrequency[frequency], source, sourceCenter, sourceRate, mixer)
                # in the order of the zones, which is the order whoever wrote them wants to see
                self.listening = [channel["frequency"] for channel in taken]
                squelched = [f for f in self.listening if f in self.applied]
                self.auto = AutoSquelch(squelched) if squelched else None
                self.state = {f: {"signal": False, "calls": {}} for f in self.selectors if not self._kind(f).squelched}
                self.shown = None
                self._applyMix()
            except Exception:
                # not half a bank
                self._stopBranches()
                raise
            self.started = True
            Thread(target=mixer.run, args=(self.outlet.write,), name="bank-mixer", daemon=True).start()
            self.stopped = stopped = Event()
            Thread(target=self._repeat, args=(stopped,), name="bank-repeat", daemon=True).start()
            Thread(target=self._meter, args=(stopped,), name="bank-meters", daemon=True).start()
        logger.debug(
            "listening to %i channels at once, %i of them in %i shared slices, for %i %% of the work of each on its own",
            len(self.listening),
            sum(len(made.channels) for made in slices if made.shared()),
            sum(1 for made in slices if made.shared()),
            round(100 * saving(slices, sampleRate)) if slices else 100,
        )
        self._announce()

    def _startBranch(self, channel, source, sourceCenter, sourceRate, mixer):
        frequency = channel["frequency"]
        kind = self._kindOf(channel)
        selector = Selector(sourceRate, kind.rate, withSquelch=kind.squelched)
        selector.setFrequencyOffset(frequency - sourceCenter)
        selector.setBandpass(*kind.bandpass)
        workers = kind.workers(self, channel)
        if kind.audioRate != self.audioRate:
            workers += [
                Convert(Format.SHORT, Format.FLOAT),
                AudioResampler(Format.FLOAT, kind.audioRate, self.audioRate),
                Limit(Format.FLOAT),
                Convert(Format.FLOAT, Format.SHORT),
            ]
        branch = Chain([selector] + workers)
        voice = Buffer(Format.SHORT)
        reader = voice.getReader()
        # known before it is started, so that it is stopped if starting it fails
        self.branches.append((branch, reader))
        self.selectors[frequency] = selector
        branch.setWriter(voice)
        if kind.squelched:
            # closed until it is known what the noise is like
            self._apply(frequency, selector, self.CLOSED)
            power = Buffer(Format.FLOAT)
            powerReader = power.getReader()
            self.powerReaders.append(powerReader)
            selector.setPowerWriter(power)
            Thread(target=self._power, args=(frequency, powerReader), name="bank-power", daemon=True).start()
        branch.setReader(source.getReader())
        Thread(target=self._pump, args=(frequency, kind, reader, mixer), name="bank-voice", daemon=True).start()

    def _pump(self, frequency, kind, reader, mixer):
        began = self.began
        first = None
        while True:
            data = reader.read()
            if data is None:
                break
            if kind.squelched:
                now = time.monotonic()
                if first is None:
                    first = now if now - began < self.STARTING else float("-inf")
                if now - first < self.SETTLE:
                    continue
            self.heard[frequency] = time.monotonic()
            self.lastHeard[frequency] = time.time()
            mixer.feed(frequency, data.tobytes())

    def _repeat(self, stopped):
        while not stopped.wait(self.REPEAT):
            self._announce()

    def _stopBranches(self):
        if self.stopped is not None:
            self.stopped.set()
            self.stopped = None
        for reader in self.powerReaders:
            reader.stop()
        self.powerReaders = []
        self.applied = {}
        self.above = {}
        self.auto = None
        self.state = {}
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

    # the analog channels

    def _apply(self, frequency, selector, level):
        # what the squelch is told is the power of the channel as it is, not as it is compared
        selector.setSquelchLevel(level + self._kind(frequency).spread())
        self.applied[frequency] = level

    def _power(self, frequency, reader):
        while True:
            data = reader.read()
            if data is None:
                break
            # may be more than one measurement: the last is the one that counts
            power, = struct.unpack("f", data.tobytes()[-4:])
            auto = self.auto
            if auto is None:
                continue
            # as if it were as wide as the others: the noise of channels is compared
            auto.onPower(frequency, power / 10 ** (self._kind(frequency).spread() / 10))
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

    def _heardNow(self, frequency, now) -> bool:
        return now - self.heard.get(frequency, float("-inf")) < self.HEARD

    def _look(self, auto, now):
        """Several times a second: set the level each channel has to reach, and say what is heard."""
        with self.lock:
            if auto is not self.auto:
                return
            margin, hold = self.settings["margin"], self.settings["hold"]
            heard = frozenset(f for f in self.applied if self._heardNow(f, now))
            for frequency in list(self.applied):
                channel = self.byFrequency[frequency]
                # a channel that is being heard has less to reach to go on being heard; and the fewer
                # can be heard at all, the less any of them has to
                level = auto.threshold(frequency, frequency in heard, margin, self.audible)
                if level is None:
                    continue
                # this channel's own share of it
                level += channel.get("squelch", 0.0)
                measured = auto.level(frequency)
                if measured is not None and measured >= level:
                    self.above[frequency] = now
                # open whatever is on it because the listener wants it so, or for a while after what
                # was on it has gone, so that a signal that fades for a moment is not cut to pieces
                if channel.get("open") or (hold > 0 and now - self.above.get(frequency, float("-inf")) < hold):
                    level = self.OPEN
                if abs(level - self.applied[frequency]) >= self.STEP:
                    self._apply(frequency, self.selectors[frequency], level)
        # the listener's meter shows the strongest of the channels
        strongest = auto.strongest()
        writer = self.powerWriter
        if writer is not None and strongest is not None:
            writer.write(struct.pack("f", 10 ** (strongest / 10)))
        if heard != self.shown:
            self.shown = heard
            self._announce()

    # the digital channels

    def _onMeta(self, frequency, meta):
        """What the decoder of one channel reports: a signal or its loss, a call on a time slot or its end."""
        state = self.state.get(frequency)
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

    # what the page is told: what is on every channel, all of it every time

    def _table(self) -> dict:
        auto = self.auto
        state = self.state
        now = time.monotonic()
        channels = []
        for frequency in self.listening:
            channel = self.byFrequency[frequency]
            line = {"frequency": frequency, "mode": MODES[channel["mode"]].name}
            for key in ("name", "zone", "id"):
                if channel.get(key):
                    line[key] = channel[key]
            # what the listener has made of it: only what is not as it is by itself
            for key in ("picked", "muted", "open"):
                if channel.get(key):
                    line[key] = True
            if not channel.get("heard", True) and not channel.get("muted"):
                # in a zone of which other channels are picked
                line["aside"] = True
            for key, name in (("level", "trim"), ("squelch", "sq")):
                if channel.get(key):
                    line[name] = channel[key]
            if frequency not in self.selectors:
                # listed, and nothing done with it: a digital channel that is not picked
                line["off"] = True
                line["active"] = False
            elif frequency in state:
                calls = state[frequency]["calls"]
                line["signal"] = state[frequency]["signal"]
                line["calls"] = [dict(call, slot=slot) for slot, call in sorted(calls.items())]
                line["active"] = any(not call.get("encrypted") for call in calls.values())
            else:
                line["active"] = self._heardNow(frequency, now)
                over = auto.over(frequency) if auto is not None else None
                if over is not None:
                    line["level"] = round(over)
            if frequency in self.lastHeard:
                # how long ago, so that it does not matter what time the page thinks it is
                line["ago"] = max(0, round(time.time() - self.lastHeard[frequency]))
            channels.append(line)
        table = {"protocol": "CHANNELS", "mode": "zones", "channels": channels}
        if self.zonesOn is not None:
            table["on"] = self.zonesOn
        if self.leftOut:
            table["more"] = self.leftOut
        if auto is not None:
            # how far a channel has to stand out of the noise to open, and to stay open, as it is now
            table["margin"] = [round(m, 1) for m in auto.margins(self.settings["margin"], self.audible)]
        return table

    def _announce(self):
        writer = self.metaWriter
        if writer is None or not self.started:
            return
        try:
            table = self._table()
        except Exception:
            logger.exception("error while putting together what is on the channels")
            return
        writer.write(pickle.dumps(table))

    # what the meters of a mixer show, for a page that shows them

    @staticmethod
    def _decibels(part: float):
        return round(20 * math.log10(part), 1) if part > 0 else None

    def _meters(self) -> dict:
        auto = self.auto
        mixer = self.mixer
        now = time.monotonic()
        peaks, out, reduction = mixer.takeMeters() if mixer is not None else ({}, 0.0, 0.0)
        channels = {}
        for frequency in self.listening:
            if frequency not in self.selectors:
                continue
            over = auto.over(frequency) if auto is not None and frequency in self.applied else None
            # how far it stands out of its noise, whether it is open, and how loud it is in the mix
            channels[str(frequency)] = [
                None if over is None else round(over, 1),
                self._heardNow(frequency, now),
                self._decibels(peaks.get(frequency, 0.0)),
            ]
        return {"protocol": "CHANNELS", "mode": "zones", "meters": channels,
                "out": [self._decibels(out), round(reduction, 1)]}

    def _meter(self, stopped):
        while not stopped.wait(self.METERS):
            writer = self.metaWriter
            if writer is None or not self.settings.get("meters"):
                continue
            try:
                writer.write(pickle.dumps(self._meters()))
            except Exception:
                logger.exception("error while putting together what the meters show")
