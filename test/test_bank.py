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
        self.assertEqual(self.nextMeta(), {"protocol": "DSD", "channels": [A, B], "mode": "dsdp25p2"})

    def testSaysWhichChannelACallIsOn(self):
        self.bank.setWideband(Buffer(Format.COMPLEX_FLOAT), 852000000, 8000000)
        self.nextMeta()
        self.bank._onMeta(B, {"protocol": "DSD", "slot": 0, "sync": "voice", "target": "1234"})
        meta = self.nextMeta()
        self.assertEqual((meta["channel"], meta["slot"], meta["target"], meta["mode"]), (B, 0, "1234", "dsdp25p2"))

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
