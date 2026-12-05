from types import SimpleNamespace
from unittest import TestCase, skipIf
import pickle
import shutil
import time

try:
    from owrx.dsp import DspManager
    from csdr.chain.dsdfme import DsdFmeBank
    from pycsdr.modules import Buffer
    from pycsdr.types import Format
except ImportError:
    # these pull in the dsp modules, and those need the csdr bindings
    DspManager = None

A, B, C = 851012500, 851512500, 852012500


@skipIf(DspManager is None, "needs the csdr bindings, which are not installed here")
class ChannelsAtOnceTest(TestCase):
    """Which channels a listener gets a decoder each for."""

    def channels(self, mode="dsdp25p2", **props):
        settings = {"center_freq": 852000000, "samp_rate": 8000000}
        settings.update(props)
        manager = SimpleNamespace(props=settings, TUNE_MARGIN=DspManager.TUNE_MARGIN, MOST_AT_ONCE=DspManager.MOST_AT_ONCE)
        return DspManager._channelsAtOnce(manager, mode)

    def testTheChannelsOfTheProfile(self):
        self.assertEqual(self.channels(scan_channels="851.0125, 851.5125, 852.0125", scan_all_at_once=True), [A, B, C])

    def testOnlyIfTheProfileAsksForIt(self):
        self.assertEqual(self.channels(scan_channels="851.0125, 851.5125"), [])
        self.assertEqual(self.channels(scan_channels="851.0125, 851.5125", scan_all_at_once=False), [])

    def testOneChannelNeedsNoBank(self):
        self.assertEqual(self.channels(scan_channels="851.0125", scan_all_at_once=True), [])
        self.assertEqual(self.channels(scan_all_at_once=True), [])

    def testOnlyWhatTheSdrReceives(self):
        self.assertEqual(self.channels(scan_channels="851.0125, 860.0, 851.5125, 840.0", scan_all_at_once=True), [A, B])

    def testNoMoreThanAMachineCanBeExpectedToCarry(self):
        listed = ", ".join("%.4f" % (850.0 + i * 0.0125) for i in range(20))
        self.assertEqual(len(self.channels(scan_channels=listed, scan_all_at_once=True)), DspManager.MOST_AT_ONCE)

    def testNotForAModeThatFollowsCallsItself(self):
        self.assertEqual(self.channels("dsdp25", scan_channels="851.0125, 851.5125", scan_all_at_once=True), [])


@skipIf(DspManager is None, "needs the csdr bindings, which are not installed here")
@skipIf(shutil.which("dsd-fme") is None, "needs dsd-fme, which is not installed here")
class DsdFmeBankTest(TestCase):
    def setUp(self):
        self.bank = DsdFmeBank("dsdp25p2", "BEE00 123 456", [A, B, 860000000], (-6250, 6250))
        self.meta = Buffer(Format.CHAR)
        self.reader = self.meta.getReader()
        self.bank.setMetaWriter(self.meta)

    def tearDown(self):
        self.bank.stop()

    def nextMeta(self):
        return pickle.loads(self.reader.read().tobytes())

    def testPutsOutAudio(self):
        self.assertEqual(self.bank.getOutputFormat(), Format.SHORT)
        self.assertEqual(self.bank.getFixedAudioRate(), 8000)

    def testADecoderForEveryChannelThatIsReceived(self):
        self.bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
        self.assertEqual(self.bank.listening, [A, B])
        self.assertEqual(len(self.bank.branches), 2)
        self.assertEqual(self.nextMeta(), {"protocol": "DSD", "mode": "dsdp25p2", "channels": [
            {"frequency": A, "signal": False, "calls": []},
            {"frequency": B, "signal": False, "calls": []},
        ]})

    def testSaysWhichChannelACallIsOn(self):
        self.bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
        self.nextMeta()
        self.bank._onMeta(B, {"protocol": "DSD", "slot": 1, "sync": "voice", "target": "1234", "source": "56",
                              "encrypted": False, "type": None, "nac": "123"})
        self.assertEqual(self.nextMeta()["channels"], [
            {"frequency": A, "signal": False, "calls": []},
            {"frequency": B, "signal": True, "calls": [{"slot": 1, "target": "1234", "source": "56", "encrypted": False}]},
        ])
        self.bank._onMeta(B, {"protocol": "DSD", "slot": 0, "sync": "voice", "target": "7", "source": "8", "encrypted": True})
        self.assertEqual([call["slot"] for call in self.nextMeta()["channels"][1]["calls"]], [0, 1])
        self.bank._onMeta(B, {"protocol": "DSD", "slot": 1, "sync": None})
        self.assertEqual([call["slot"] for call in self.nextMeta()["channels"][1]["calls"]], [0])
        # losing the signal ends what was on it
        self.bank._onMeta(B, {"protocol": "DSD", "signal": None})
        self.assertEqual(self.nextMeta()["channels"][1], {"frequency": B, "signal": False, "calls": []})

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
        modules = [branch.workers[-1] for branch, _ in self.bank.branches]
        time.sleep(0.3)
        processes = [module.process for module in modules]
        self.assertTrue(all(process is not None and process.poll() is None for process in processes))
        self.bank.stop()
        self.assertTrue(all(process.poll() is not None for process in processes))
        self.assertEqual(self.bank.branches, [])


@skipIf(DspManager is None, "needs the csdr bindings, which are not installed here")
@skipIf(shutil.which("dsd-fme") is None, "needs dsd-fme, which is not installed here")
class DsdFmeBankSliceTest(TestCase):
    def testChannelsThatAreCloseShareASlice(self):
        bank = DsdFmeBank("dsdp25p2", "BEE00 123 456", [A, B, 855000000], (-6250, 6250), {B: "Dispatch"})
        try:
            meta = Buffer(Format.CHAR)
            reader = meta.getReader()
            bank.setMetaWriter(meta)
            bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
            # one slice for the two that are half a MHz apart, and the third out of the band itself
            self.assertEqual(len(bank.slices), 1)
            self.assertEqual(bank.listening, [A, B, 855000000])
            table = pickle.loads(reader.read().tobytes())
            self.assertEqual([line.get("name") for line in table["channels"]], [None, "Dispatch", None])
        finally:
            bank.stop()
        self.assertEqual(bank.slices, [])

    def testNoMoreChannelsThanItIsToldToTake(self):
        bank = DsdFmeBank("dsdp25p2", "BEE00 123 456", [A, B, C], (-6250, 6250), most=2)
        try:
            bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
            self.assertEqual(bank.listening, [A, B])
        finally:
            bank.stop()


# three channels of handheld radios, and what an SDR would receive around them
F1, F2, F3 = 462550000, 462562500, 462650000
FM_CENTER, FM_RATE = 462600000, 960000


def fmBand():
    """
    A tenth of a second of a band with noise all over it and somebody on F1: a carrier that a tone of
    1 kHz moves by 2.5 kHz. It can be played over and over: everything in it fits into it whole.
    """
    import math
    import random
    from array import array
    random.seed(7)
    samples = array("f")
    carrier = 2 * math.pi * (F1 - FM_CENTER) / FM_RATE
    tone = 2 * math.pi * 1000 / FM_RATE
    for n in range(FM_RATE // 10):
        phase = carrier * n + 2.5 * math.sin(tone * n)
        samples.append(0.2 * math.cos(phase) + random.gauss(0, 0.01))
        samples.append(0.2 * math.sin(phase) + random.gauss(0, 0.01))
    return samples.tobytes()


@skipIf(DspManager is None, "needs the csdr bindings, which are not installed here")
class FmBankTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.band = fmBand()

    def setUp(self):
        from csdr.chain.bank import FmBank
        from threading import Event, Thread
        self.bank = FmBank([F1, F2, F3, 470000000], (-5000, 5000), {F1: "One"})
        self.meta = Buffer(Format.CHAR)
        self.metaReader = self.meta.getReader()
        self.bank.setMetaWriter(self.meta)
        self.audio = Buffer(Format.SHORT)
        self.audioReader = self.audio.getReader()
        self.bank.setWriter(self.audio)
        self.heard = bytearray()
        self.tables = []
        self.sdr = Buffer(Format.COMPLEX_FLOAT)
        self.stopped = Event()
        self.threads = [
            Thread(target=self.collect, args=(self.audioReader, self.heard.extend), daemon=True),
            Thread(target=self.collect, args=(self.metaReader, lambda d: self.tables.append(pickle.loads(d))), daemon=True),
        ]
        for thread in self.threads:
            thread.start()

    def tearDown(self):
        self.stopped.set()
        self.bank.stop()
        self.audioReader.stop()
        self.metaReader.stop()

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

    def testPutsOutAudio(self):
        self.assertEqual(self.bank.getOutputFormat(), Format.SHORT)
        self.assertEqual(self.bank.getFixedAudioRate(), 12000)
        self.assertTrue(self.bank.supportsSquelch())

    def testTheChannelsThatAreReceivedShareASlice(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.assertEqual(self.bank.listening, [F1, F2, F3])
        self.assertEqual(len(self.bank.slices), 1)
        self.assertTrue(self.waitFor(lambda: self.tables))
        self.assertEqual(self.tables[0]["protocol"], "CHANNELS")
        self.assertEqual(
            self.tables[0]["channels"],
            [{"frequency": F1, "active": False, "name": "One"}, {"frequency": F2, "active": False},
             {"frequency": F3, "active": False}],
        )

    def testTheChannelSomebodyIsOnIsHeardAndTheOthersAreNot(self):
        from array import array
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
        self.assertTrue(self.waitFor(lambda: len(self.heard) >= 2 * 18000))
        samples = array("h", bytes(self.heard[2 * 6000:2 * 18000]))
        crossings = sum(1 for a, b in zip(samples, samples[1:]) if a < 0 <= b)
        self.assertGreater(crossings, 950)
        self.assertLess(crossings, 1050)
        # and it is loud enough to be listened to, and not so loud that it is cut off
        loudest = max(abs(sample) for sample in samples)
        self.assertGreater(loudest, 3000)
        self.assertLess(loudest, 32000)

    def testTheListenerCanAskForMoreThanIsFoundToBeEnough(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.receive()
        self.assertTrue(self.waitFor(lambda: self.tables and self.line(F1)["active"]))
        # higher than anything gets
        self.bank.setSquelchLevel(10)
        self.assertTrue(self.waitFor(lambda: not self.line(F1)["active"]))
        # between the noise and what is on the channel: as before
        self.bank.setSquelchLevel(-30)
        self.assertTrue(self.waitFor(lambda: self.line(F1)["active"]))
        # lower than the noise, as a level that was set for one channel may well be: this does
        # not open the channels nobody is on
        self.bank.setSquelchLevel(-100)
        time.sleep(1.5)
        self.assertEqual([line["active"] for line in self.tables[-1]["channels"]], [True, False, False])
        self.assertFalse(any(line["active"] for table in self.tables for line in table["channels"][1:]))
        self.bank.setSquelchLevel(-150)
        time.sleep(0.6)
        self.assertEqual([line["active"] for line in self.tables[-1]["channels"]], [True, False, False])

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

    def testTheChannelsComeInTheOrderOfTheList(self):
        from csdr.chain.bank import FmBank
        bank = FmBank([F3, F1, F2], (-5000, 5000))
        try:
            bank.setWideband(Buffer(Format.COMPLEX_FLOAT), FM_CENTER, FM_RATE)
            self.assertEqual(bank.listening, [F3, F1, F2])
            self.assertEqual([line["frequency"] for line in bank._table()["channels"]], [F3, F1, F2])
        finally:
            bank.stop()

    def testChannelsAreNoWiderThanTheyAreCutDownTo(self):
        self.bank.setWideband(self.sdr, FM_CENTER, FM_RATE)
        self.bank.setBandpass(-20000, 20000)
        self.assertEqual(self.bank.bandpass, (-6000, 6000))
        self.bank.setBandpass(-4000, 4000)
        self.assertEqual(self.bank.bandpass, (-4000, 4000))
        self.assertEqual(self.bank.selectors[F1].bandpassCutoffs, [-4000, 4000])
        # half of what a listener sets, as it comes while they change their mode, changes nothing
        self.bank.setBandpass(None, 3000)
        self.assertEqual(self.bank.bandpass, (-4000, 4000))
