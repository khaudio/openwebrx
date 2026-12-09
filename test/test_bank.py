from types import SimpleNamespace
from unittest import TestCase, skipIf
from unittest.mock import patch
import os
import pickle
import shutil
import tempfile
import time

from owrx.zones import Zones, clean

try:
    from owrx.dsp import DspManager
    from csdr.chain.bank import ZoneBank, KINDS, kindOf
    from pycsdr.modules import Buffer, AudioResampler
    from pycsdr.types import Format
except ImportError:
    # these pull in the dsp modules, and those need the csdr bindings
    DspManager = None

A, B, C = 851012500, 851512500, 852012500
SYSTEM = "BEE00 123 456"


def digital(frequency, name=None):
    channel = {"frequency": frequency, "mode": "p25p2", "system": SYSTEM}
    if name:
        channel["name"] = name
    return channel


def fm(frequency, name=None, mode="fm"):
    channel = {"frequency": frequency, "mode": mode}
    if name:
        channel["name"] = name
    return channel


@skipIf(DspManager is None, "needs the csdr bindings, which are not installed here")
class ZoneChannelsTest(TestCase):
    """Which channels a listener's bank is given: those of the zones they have switched on."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.before = Zones.sharedInstance
        Zones.sharedInstance = Zones(os.path.join(self.directory.name, "zones.json"))
        zones, errors = clean([
            {"name": "Handhelds", "on": True, "channels": [
                {"name": "Ch 1", "frequency": "462.5625", "mode": "fm"}, {"frequency": "462.5875", "mode": "fm"}]},
            {"name": "Site", "system": SYSTEM, "channels": [{"frequency": "851.0125", "mode": "p25p2"}]},
            {"name": "Tower", "channels": [{"frequency": "462.5625", "mode": "am"}, {"frequency": "118.3", "mode": "am"}]},
        ])
        self.assertEqual(errors, [])
        Zones.sharedInstance.setZones(zones)

    def tearDown(self):
        Zones.sharedInstance = self.before
        self.directory.cleanup()

    def channels(self, decodes=True, **props):
        with patch("owrx.dsp.FeatureDetector") as detector:
            detector.return_value.is_available.return_value = decodes
            return DspManager._zoneChannels(SimpleNamespace(props=props))[0]

    def testWhatIsOnByItselfForAListenerWhoHasNotChosen(self):
        self.assertEqual([c["frequency"] for c in self.channels()], [462562500, 462587500])

    def testWhatTheListenerHasSwitchedOn(self):
        channels = self.channels(zones="site,tower")
        self.assertEqual([(c["frequency"], c["mode"]) for c in channels],
                         [(851012500, "p25p2"), (462562500, "am"), (118300000, "am")])
        self.assertEqual(channels[0]["system"], SYSTEM)
        self.assertEqual(self.channels(zones=""), [])
        self.assertEqual(self.channels(zones="nothing"), [])

    def testAFrequencyBelongsToTheFirstZoneThatHasIt(self):
        channels = self.channels(zones="handhelds,tower")
        self.assertEqual([(c["frequency"], c["mode"]) for c in channels],
                         [(462562500, "fm"), (462587500, "fm"), (118300000, "am")])

    def testWhatTheListenerHasPickedAndMuted(self):
        channels = self.channels(zones="handhelds,site", zone_mix='{"picks": {"handhelds": [462587500]}, "mutes": [851012500]}')
        self.assertEqual([(c["frequency"], c["heard"], c["run"]) for c in channels],
                         [(462562500, False, True), (462587500, True, True), (851012500, False, True)])
        # and what nobody would send does no harm
        self.assertEqual(len(self.channels(zones="handhelds", zone_mix="not a mix")), 2)

    def testThePageIsToldWhichZonesWhatItHearsIsMadeOf(self):
        with patch("owrx.dsp.FeatureDetector"):
            mix = DspManager._zoneChannels(SimpleNamespace(props={"zones": "tower,nothing,handhelds"}))[1]
            self.assertEqual(mix["zones"], ["handhelds", "tower"])
            # the zones that are on by themselves, for whoever has not chosen
            self.assertEqual(DspManager._zoneChannels(SimpleNamespace(props={}))[1]["zones"], ["handhelds"])
        bank = ZoneBank([fm(F1)], mix=mix)
        try:
            bank.setWideband(Buffer(Format.COMPLEX_FLOAT), FM_CENTER, FM_RATE)
            self.assertEqual(bank._table()["on"], ["handhelds", "tower"])
            bank.update([fm(F1)], dict(mix, zones=["tower"]))
            self.assertEqual(bank._table()["on"], ["tower"])
        finally:
            bank.stop()

    def testNoDigitalChannelsWithoutADecoder(self):
        self.assertEqual(self.channels(decodes=False, zones="site,handhelds"), self.channels())


@skipIf(DspManager is None, "needs the csdr bindings, which are not installed here")
@skipIf(shutil.which("dsd-fme") is None, "needs dsd-fme, which is not installed here")
class DigitalChannelsTest(TestCase):
    def setUp(self):
        self.bank = ZoneBank([digital(A), digital(B), digital(860000000)])
        self.meta = Buffer(Format.CHAR)
        self.reader = self.meta.getReader()
        self.bank.setMetaWriter(self.meta)

    def tearDown(self):
        self.bank.stop()

    def nextMeta(self):
        return pickle.loads(self.reader.read().tobytes())

    def idle(self, frequency):
        return {"frequency": frequency, "mode": "P25 Phase 2", "signal": False, "calls": [], "active": False}

    def testPutsOutTheVoiceAsTheDecodersDo(self):
        # nothing but decoders: nothing to convert
        self.assertEqual(self.bank.getOutputFormat(), Format.SHORT)
        self.assertEqual(self.bank.getFixedAudioRate(), 8000)
        self.assertFalse(self.bank.supportsSquelch())

    def testADecoderForEveryChannelThatIsReceived(self):
        self.bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
        self.assertEqual(self.bank.listening, [A, B])
        self.assertEqual(len(self.bank.branches), 2)
        self.assertEqual(self.nextMeta(), {"protocol": "CHANNELS", "mode": "zones", "channels": [self.idle(A), self.idle(B)]})

    def testSaysWhichChannelACallIsOn(self):
        self.bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
        self.nextMeta()
        self.bank._onMeta(B, {"protocol": "DSD", "slot": 1, "sync": "voice", "target": "1234", "source": "56",
                              "encrypted": False, "type": None, "nac": "123"})
        self.assertEqual(self.nextMeta()["channels"], [
            self.idle(A),
            dict(self.idle(B), signal=True, active=True,
                 calls=[{"slot": 1, "target": "1234", "source": "56", "encrypted": False}]),
        ])
        self.bank._onMeta(B, {"protocol": "DSD", "slot": 0, "sync": "voice", "target": "7", "source": "8", "encrypted": True})
        self.assertEqual([call["slot"] for call in self.nextMeta()["channels"][1]["calls"]], [0, 1])
        self.bank._onMeta(B, {"protocol": "DSD", "slot": 1, "sync": None})
        line = self.nextMeta()["channels"][1]
        self.assertEqual([call["slot"] for call in line["calls"]], [0])
        # what is left is encrypted: a signal, and nothing to listen to
        self.assertEqual((line["signal"], line["active"]), (True, False))
        # losing the signal ends what was on it
        self.bank._onMeta(B, {"protocol": "DSD", "signal": None})
        self.assertEqual(self.nextMeta()["channels"][1], self.idle(B))

    def testSaysItAgainEveryFewSeconds(self):
        self.bank.REPEAT = 0.2
        self.bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
        first = self.nextMeta()
        # nothing has happened, and it comes again
        self.assertEqual(self.nextMeta(), first)

    def testStartsAfreshWhenWhatTheSdrReceivesChanges(self):
        self.bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
        first = [branch for branch, _ in self.bank.branches]
        self.bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 858000000, 8000000)
        self.assertEqual(self.bank.listening, [860000000])
        self.assertTrue(all(branch not in first for branch, _ in self.bank.branches))

    def testStopsItsDecoders(self):
        self.bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
        modules = [next(w for w in branch.workers if hasattr(w, "process")) for branch, _ in self.bank.branches]
        time.sleep(0.3)
        processes = [module.process for module in modules]
        self.assertTrue(all(process is not None and process.poll() is None for process in processes))
        self.bank.stop()
        self.assertTrue(all(process.poll() is not None for process in processes))
        self.assertEqual(self.bank.branches, [])

    def testSaysSoWhereNothingIsReceived(self):
        # a page that showed channels has to be told that there are none now
        self.bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 100000000, 8000000)
        self.assertEqual(self.nextMeta()["channels"], [])


@skipIf(DspManager is None, "needs the csdr bindings, which are not installed here")
@skipIf(shutil.which("dsd-fme") is None, "needs dsd-fme, which is not installed here")
class DigitalSlicesTest(TestCase):
    def testChannelsThatAreCloseShareASlice(self):
        bank = ZoneBank([digital(A), dict(digital(B, "Dispatch"), zone="Site"), digital(855000000)])
        try:
            meta = Buffer(Format.CHAR)
            reader = meta.getReader()
            bank.setMetaWriter(meta)
            bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
            # one slice for the two that are half a MHz apart, and the third out of the band itself
            self.assertEqual(len(bank.slices), 1)
            self.assertEqual(bank.listening, [A, B, 855000000])
            table = pickle.loads(reader.read().tobytes())
            self.assertEqual([(line.get("name"), line.get("zone")) for line in table["channels"]],
                             [(None, None), ("Dispatch", "Site"), (None, None)])
        finally:
            bank.stop()
        self.assertEqual(bank.slices, [])

    def testADigitalChannelThatIsNotPickedHasNoDecoder(self):
        # a system of many channels of which two are listened to: only those cost anything
        bank = ZoneBank([dict(digital(A), run=False, heard=False), digital(B), dict(digital(C), run=False, heard=False)], budget=6)
        try:
            bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
            self.assertEqual(bank.listening, [A, B, C])
            self.assertEqual(len(bank.branches), 1)
            lines = bank._table()["channels"]
            self.assertEqual([line.get("off", False) for line in lines], [True, False, True])
            self.assertNotIn("more", bank._table())
        finally:
            bank.stop()

    def testNoMoreChannelsThanCanBeCarried(self):
        # room for two decoders
        bank = ZoneBank([digital(A), digital(B), digital(C)], budget=12)
        try:
            meta = Buffer(Format.CHAR)
            reader = meta.getReader()
            bank.setMetaWriter(meta)
            bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
            self.assertEqual(bank.listening, [A, B])
            self.assertEqual(pickle.loads(reader.read().tobytes())["more"], 1)
        finally:
            bank.stop()

    def testAnalogAndDigitalChannelsInOneBank(self):
        # a narrow channel (owrx.widths): 800 MHz channels are wide, and would be brought down too
        bank = ZoneBank([fm(849500000, "Analog"), digital(A)])
        try:
            # mixed at the rate of the analog ones, which the voice of a decoder is brought to
            self.assertEqual(bank.getFixedAudioRate(), 12000)
            self.assertTrue(bank.supportsSquelch())
            bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
            self.assertEqual(bank.listening, [849500000, A])
            converted = [any(isinstance(w, AudioResampler) for w in branch.workers) for branch, _ in bank.branches]
            self.assertEqual(sorted(converted), [False, True])
            self.assertEqual([line["mode"] for line in bank._table()["channels"]], ["FM", "P25 Phase 2"])
            # each is cut down to what its kind takes, out of one slice that the two share: a slice
            # can be as wide as the widest of its channels needs (owrx.slices)
            self.assertEqual(len(bank.slices), 1)
        finally:
            bank.stop()


# three channels of handheld radios, and what an SDR would receive around them
F1, F2, F3 = 462550000, 462562500, 462650000
FM_CENTER, FM_RATE = 462600000, 960000


def band(frequency, am=False):
    """
    A tenth of a second of a band with noise all over it and somebody on one frequency, with a tone of
    1 kHz: FM that moves the carrier by 2.5 kHz, or AM. It can be played over and over: everything in
    it fits into it whole.
    """
    import math
    import random
    from array import array
    random.seed(7)
    samples = array("f")
    carrier = 2 * math.pi * (frequency - FM_CENTER) / FM_RATE
    tone = 2 * math.pi * 1000 / FM_RATE
    for n in range(FM_RATE // 10):
        if am:
            phase, level = carrier * n, 0.2 * (1 + 0.5 * math.sin(tone * n))
        else:
            phase, level = carrier * n + 2.5 * math.sin(tone * n), 0.2
        samples.append(level * math.cos(phase) + random.gauss(0, 0.01))
        samples.append(level * math.sin(phase) + random.gauss(0, 0.01))
    return samples.tobytes()


class Receiving(TestCase):
    """A bank that is given a band the way an SDR gives it, and what it puts out collected."""

    CHANNELS = []

    def setUp(self):
        from threading import Event, Thread
        self.bank = ZoneBank(self.CHANNELS)
        self.meta = Buffer(Format.CHAR)
        self.metaReader = self.meta.getReader()
        self.bank.setMetaWriter(self.meta)
        self.audio = Buffer(Format.SHORT)
        self.audioReader = self.audio.getReader()
        self.bank.setWriter(self.audio)
        self.heard = bytearray()
        self.tables = []
        self.meters = []
        self.sdr = Buffer(Format.COMPLEX_FLOAT)
        self.stopped = Event()
        self.threads = [
            Thread(target=self.collect, args=(self.audioReader, self.heard.extend), daemon=True),
            Thread(target=self.collect, args=(self.metaReader, self.told), daemon=True),
        ]
        for thread in self.threads:
            thread.start()

    def tearDown(self):
        self.stopped.set()
        self.bank.stop()
        self.audioReader.stop()
        self.metaReader.stop()

    def told(self, data):
        said = pickle.loads(data)
        (self.meters if "meters" in said else self.tables).append(said)

    @staticmethod
    def collect(reader, take):
        while True:
            data = reader.read()
            if data is None:
                break
            take(data.tobytes())

    def receive(self):
        """The SDR runs: the band comes in at the pace of a real one."""
        from threading import Thread

        def feed():
            due = time.monotonic()
            while not self.stopped.is_set():
                self.sdr.write(self.band)
                due += 0.1
                self.stopped.wait(max(0, due - time.monotonic()))

        Thread(target=feed, daemon=True).start()

    def waitFor(self, condition, seconds=6.0):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if condition():
                return True
            time.sleep(0.05)
        return False

    def line(self, frequency):
        return next(line for line in self.tables[-1]["channels"] if line["frequency"] == frequency)

    def tone(self):
        """How many waves a second of what is heard has, and how loud it gets."""
        from array import array
        self.assertTrue(self.waitFor(lambda: len(self.heard) >= 2 * 18000))
        samples = array("h", bytes(self.heard[2 * 6000:2 * 18000]))
        crossings = sum(1 for a, b in zip(samples, samples[1:]) if a < 0 <= b)
        return crossings, max(abs(sample) for sample in samples)


@skipIf(DspManager is None, "needs the csdr bindings, which are not installed here")
class FmChannelsTest(Receiving):
    CHANNELS = [fm(F1, "One"), fm(F2), fm(F3), fm(470000000)]

    @classmethod
    def setUpClass(cls):
        cls.band = band(F1)

    def testPutsOutAudio(self):
        self.assertEqual(self.bank.getOutputFormat(), Format.SHORT)
        self.assertEqual(self.bank.getFixedAudioRate(), 12000)
        self.assertTrue(self.bank.supportsSquelch())

    def testTheChannelsThatAreReceivedShareASlice(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.assertEqual(self.bank.listening, [F1, F2, F3])
        self.assertEqual(len(self.bank.slices), 1)
        self.assertTrue(self.waitFor(lambda: self.tables))
        self.assertEqual(self.tables[0], {"protocol": "CHANNELS", "mode": "zones", "channels": [
            {"frequency": F1, "mode": "FM", "name": "One", "active": False},
            {"frequency": F2, "mode": "FM", "active": False},
            {"frequency": F3, "mode": "FM", "active": False},
        # three channels can be heard: of so few, less is asked than of many
        ], "margin": [4.0, 1.0]})
        # A GMRS main channel is wide, 5 kHz deviation, and is cut out wide; an FRS channel between
        # two of them is narrow (owrx.widths). The two narrow ones share the slice.
        self.assertEqual(self.bank.selectors[F1].bandpassCutoffs, [-8000, 8000])
        self.assertEqual(self.bank.selectors[F2].bandpassCutoffs, [-5000, 5000])

    def testWideAndNarrowFmAreHeardAtOneRate(self):
        # the wide channels are brought down to what the narrow ones put out, and mixed with them
        self.assertEqual(self.bank.audioRate, ZoneBank.AUDIO_RATE)
        self.assertEqual(kindOf(fm(F1)).rate, 24000)
        self.assertEqual(kindOf(fm(F2)).rate, 12000)
        # where the band plan has no GMRS, it is FM as anywhere
        self.assertEqual(kindOf(fm(F1), region=1).rate, 12000)
        # a wide channel takes in 2 dB more noise, which is taken off before channels are compared
        self.assertAlmostEqual(kindOf(fm(F1)).spread(), 2.04, places=2)
        self.assertEqual(kindOf(fm(F2)).spread(), 0.0)

    def testTheChannelSomebodyIsOnIsHeardAndTheOthersAreNot(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.receive()
        self.assertTrue(self.waitFor(lambda: self.tables and self.line(F1)["active"]), self.tables[-1:])
        self.assertFalse(self.line(F2)["active"])
        self.assertFalse(self.line(F3)["active"])
        # and never were: not for the moment in which everything starts either
        self.assertFalse(any(line["active"] for table in self.tables for line in table["channels"][1:]))
        # well out of the noise, which the free channels are not
        self.assertGreater(self.line(F1)["level"], 20)
        self.assertLess(abs(self.line(F3)["level"]), 3)
        self.assertEqual(self.line(F1)["ago"], 0)
        self.assertNotIn("ago", self.line(F3))
        # what is heard is the tone: a second of it has a thousand waves
        crossings, loudest = self.tone()
        self.assertGreater(crossings, 950)
        self.assertLess(crossings, 1050)
        # and it is loud enough to be listened to, and not so loud that it is cut off
        self.assertGreater(loudest, 3000)
        self.assertLess(loudest, 32000)

    def change(self, mix=None, **channels):
        """The listener sets something: for all of it (mix), or for a channel by its place in the list."""
        changed = [dict(channel, **channels.get("c{}".format(n), {})) for n, channel in enumerate(self.CHANNELS)]
        self.bank.update(changed, mix)

    def testTheListenerSaysHowFarAChannelHasToStandOut(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.receive()
        self.assertTrue(self.waitFor(lambda: self.tables and self.line(F1)["active"]))
        self.assertEqual(self.tables[-1]["margin"], [4.0, 1.0])
        # further than the one on the first channel stands out, with what that channel asks on top
        self.change({"margin": 40}, c0={"squelch": 30.0})
        self.assertTrue(self.waitFor(lambda: not self.line(F1)["active"]))
        self.assertEqual(self.tables[-1]["margin"], [36.0, 32.0])
        # as it was
        self.change({"margin": 8})
        self.assertTrue(self.waitFor(lambda: self.line(F1)["active"]))
        self.assertFalse(any(line["active"] for table in self.tables for line in table["channels"][1:]))

    def testAChannelCanBeHeldOpen(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.receive()
        self.assertTrue(self.waitFor(lambda: self.tables and self.line(F1)["active"]))
        # nobody is on the third channel, and the listener wants to hear what there is anyway
        self.change(c2={"open": True})
        self.assertTrue(self.waitFor(lambda: self.line(F3)["active"]))
        self.assertTrue(self.line(F3)["open"])
        self.assertFalse(self.line(F2)["active"])
        self.change(c2={"open": False})
        self.assertTrue(self.waitFor(lambda: not self.line(F3)["active"]))
        self.assertNotIn("open", self.line(F3))

    def testAChannelThatIsNotHeardStillShowsThatSomebodyIsOnIt(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.receive()
        self.assertTrue(self.waitFor(lambda: self.tables and self.line(F1)["active"]))
        self.assertTrue(self.waitFor(lambda: len(self.heard) > 6000))
        self.change(c0={"heard": False, "muted": True})
        time.sleep(0.6)
        before = len(self.heard)
        time.sleep(1.0)
        # nothing of it reaches the listener, and the list goes on saying that somebody is there
        self.assertEqual(len(self.heard), before)
        self.assertTrue(self.line(F1)["active"])
        self.assertTrue(self.line(F1)["muted"])
        self.change(c0={"heard": True, "muted": False})
        self.assertTrue(self.waitFor(lambda: len(self.heard) > before + 6000))
        self.assertNotIn("muted", self.line(F1))

    def testAChannelHasALevelOfItsOwnInTheMix(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.change(c0={"level": -6.0}, c1={"level": 3.0, "squelch": 2.0})
        self.assertAlmostEqual(self.bank.mixer.gains[F1], 0.501, places=3)
        self.assertAlmostEqual(self.bank.mixer.gains[F2], 1.413, places=3)
        self.assertNotIn(F3, self.bank.mixer.gains)
        table = self.bank._table()
        self.assertEqual([(line.get("trim"), line.get("sq")) for line in table["channels"]],
                         [(-6.0, None), (3.0, 2.0), (None, None)])

    def testTheSumIsTurnedDownAndLimitedAsTheListenerSetsIt(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.assertTrue(self.bank.mixer.auto)
        self.assertEqual(self.bank.mixer.limit, -3.0)
        self.change({"auto": False, "limit": None})
        self.assertFalse(self.bank.mixer.auto)
        self.assertIsNone(self.bank.mixer.limit)

    def testThePageIsToldWhatTheMetersShowWhileItShowsThem(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.receive()
        self.assertTrue(self.waitFor(lambda: self.tables and self.line(F1)["active"]))
        self.assertEqual(self.meters, [])
        self.change({"meters": True})
        self.assertTrue(self.waitFor(lambda: len(self.meters) >= 6))
        said = self.meters[-1]
        over, isOpen, loud = said["meters"][str(F1)]
        self.assertGreater(over, 20)
        self.assertTrue(isOpen)
        # as loud as one channel is, and what goes out no louder than the limiter lets it be
        self.assertGreater(loud, -20)
        self.assertLessEqual(said["out"][0], -2.9)
        self.assertEqual(said["meters"][str(F3)][1:], [False, None])
        self.change({"meters": False})
        time.sleep(0.5)
        count = len(self.meters)
        time.sleep(0.6)
        self.assertEqual(len(self.meters), count)

    def testTheMeterShowsTheStrongestChannel(self):
        import math
        import struct
        power = Buffer(Format.FLOAT)
        reader = power.getReader()
        self.bank.setPowerWriter(power)
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.receive()
        self.assertTrue(self.waitFor(lambda: self.tables and self.line(F1)["active"]))
        # what has been written so far, the last of it
        time.sleep(0.5)
        value, = struct.unpack("f", reader.read().tobytes()[-4:])
        # the carrier has an amplitude of 0.2
        self.assertLess(abs(10 * math.log10(value) - 10 * math.log10(0.04)), 3)
        reader.stop()

    def testStopsWhatItStarted(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.receive()
        self.assertTrue(self.waitFor(lambda: self.tables and self.line(F1)["active"]))
        self.bank.stop()
        self.assertEqual(self.bank.branches, [])
        self.assertEqual(self.bank.slices, [])
        self.assertEqual(self.bank.powerReaders, [])

    def testTheChannelsComeInTheOrderTheyAreGiven(self):
        bank = ZoneBank([fm(F3), fm(F1), fm(F2)])
        try:
            bank.setWideband(Buffer(Format.COMPLEX_FLOAT), FM_CENTER, FM_RATE)
            self.assertEqual(bank.listening, [F3, F1, F2])
            self.assertEqual([line["frequency"] for line in bank._table()["channels"]], [F3, F1, F2])
        finally:
            bank.stop()

    def testAModeThatIsNotKnownIsNotListenedTo(self):
        bank = ZoneBank([fm(F1), fm(F2, mode="morse")])
        try:
            bank.setWideband(Buffer(Format.COMPLEX_FLOAT), FM_CENTER, FM_RATE)
            self.assertEqual(bank.listening, [F1])
        finally:
            bank.stop()


@skipIf(DspManager is None, "needs the csdr bindings, which are not installed here")
class AmChannelsTest(Receiving):
    # an AM channel among FM ones: an airfield's tower in a zone with the radios of its ground crew
    CHANNELS = [fm(F1), fm(F2), fm(F3, "Tower", mode="am")]

    @classmethod
    def setUpClass(cls):
        cls.band = band(F3, am=True)

    def testAnAmChannelIsHeardAsAm(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        # analog channels are all cut down to the same, whatever their mode, and share their slice
        self.assertEqual(len(self.bank.slices), 1)
        self.assertEqual(self.bank.selectors[F3].bandpassCutoffs, [-4000, 4000])
        self.receive()
        self.assertTrue(self.waitFor(lambda: self.tables and self.line(F3)["active"]), self.tables[-1:])
        self.assertEqual(self.line(F3)["mode"], "AM")
        self.assertFalse(self.line(F1)["active"])
        self.assertFalse(self.line(F2)["active"])
        # the tone that was put on the carrier, which an FM demodulator would not find there
        crossings, loudest = self.tone()
        self.assertGreater(crossings, 950)
        self.assertLess(crossings, 1050)
        self.assertGreater(loudest, 3000)
        self.assertLess(loudest, 32768)
