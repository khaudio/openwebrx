from owrx.dsdfme import CallParser, Mixdown, PhaseStep, RigControlEndpoint, MODES, command, parseP25System
from array import array
from pathlib import Path
from unittest import TestCase
import cmath
import math
import re
import socket
import sys

REPO = Path(__file__).resolve().parent.parent


def samples(*values):
    data = array("h", values)
    if sys.byteorder != "little":
        data.byteswap()
    return data.tobytes()


class CommandTest(TestCase):
    def testReadsAndWritesStandardStreams(self):
        cmd = command("dsdp25")
        self.assertEqual(cmd[0], "dsd-fme")
        self.assertEqual(cmd[cmd.index("-i") + 1], "-")
        self.assertEqual(cmd[cmd.index("-o") + 1], "-")
        self.assertEqual(cmd[cmd.index("-s") + 1], "48000")
        self.assertNotIn("-T", cmd)

    def testFollowsCallsWhenGivenAPort(self):
        cmd = command("dsddmr", 12345)
        self.assertIn("-T", cmd)
        self.assertEqual(cmd[cmd.index("-U") + 1], "12345")

    def testModulationComesAfterDecoder(self):
        # dsd-fme resets the modulation when it reads the choice of decoder
        cmd = command("dsdp25q")
        self.assertLess(cmd.index("-ft"), cmd.index("-mq"))

    def testEveryModeIsOfferedByTheReceiver(self):
        source = (REPO / "owrx" / "modes.py").read_text(encoding="utf-8")
        offered = set(re.findall(r'AnalogMode\(\s*"(dsd[a-z0-9]+)"', source))
        self.assertEqual(offered, set(MODES))

    def testAModeEitherFollowsCallsItselfOrCanBeTakenToThem(self):
        self.assertFalse(MODES["dsdp25p2"].follow)
        for name in ("dsdp25", "dsdp25q", "dsddmr", "dsdnxdn48", "dsdnxdn96"):
            self.assertTrue(MODES[name].follow, name)

    def testModeNamesFitThePanelLookup(self):
        # the page finds the panel for a mode by this form of name
        for name in MODES:
            self.assertRegex(name, "^dsd[a-z0-9]+$")


class P25SystemTest(TestCase):
    def testReadsTheWaysItIsWritten(self):
        for text in ("BEE00123456", "bee00 123 456", "BEE00-123-456", " BEE00.123.456 ", "BEE00:123:456"):
            self.assertEqual(parseP25System(text), "BEE00123456", text)

    def testWhatIsNotASystem(self):
        for text in (None, "", 123, "BEE00 123", "BEE00 123 4567", "BEE00 12G 456", "BEE00123456; rm -rf /", "-X BEE00123456"):
            self.assertIsNone(parseP25System(text), text)

    def testIsGivenToTheDecoder(self):
        cmd = command("dsdp25p2", None, "BEE00 123 456")
        self.assertEqual(cmd[cmd.index("-X") + 1], "BEE00123456")
        # before what says where the signal comes from, as with every option of the decoder
        self.assertLess(cmd.index("-X"), cmd.index("-i"))

    def testIsLeftOutIfThereIsNone(self):
        self.assertNotIn("-X", command("dsdp25p2"))
        self.assertNotIn("-X", command("dsdp25p2", None, "nonsense"))

    def testOnlyForTheModeThatTakesIt(self):
        self.assertNotIn("-X", command("dsdp25", None, "BEE00 123 456"))


class PhaseStepTest(TestCase):
    """The change of phase over one symbol, which is what the decoder is fed for phase modulations."""

    def signal(self, turns):
        # one complex sample per entry, each turned by that much from the one before
        phase, values = 0.0, []
        for turn in turns:
            phase += turn
            values += [math.cos(phase), math.sin(phase)]
        data = array("f", values)
        if sys.byteorder != "little":
            data.byteswap()
        return data.tobytes()

    def result(self, data):
        values = array("h", data)
        if sys.byteorder != "little":
            values.byteswap()
        return list(values)

    def testGivesTheChangeOverTheStep(self):
        # turning by a sixteenth of a turn per sample is a quarter turn over four samples
        out = self.result(PhaseStep(4, 1.0).process(self.signal([math.pi / 8] * 40)))
        self.assertEqual(len(out), 40)
        for value in out[4:]:
            self.assertAlmostEqual(value / 32767, 0.5, places=3)

    def testDirection(self):
        out = self.result(PhaseStep(4, 1.0).process(self.signal([-math.pi / 16] * 40)))
        for value in out[4:]:
            self.assertAlmostEqual(value / 32767, -0.25, places=3)

    def testNothingBeforeTheFirstSample(self):
        out = self.result(PhaseStep(8).process(self.signal([0.3] * 8)))
        self.assertEqual(out, [0] * 8)

    def testDoesNotDependOnHowTheSignalIsCutUp(self):
        data = self.signal([0.1 * (i % 7) - 0.3 for i in range(200)])
        whole = PhaseStep(8).process(data)
        step = PhaseStep(8)
        pieces = b"".join(step.process(data[i:i + 13]) for i in range(0, len(data), 13))
        self.assertEqual(pieces, whole)

    def testStaysWithinRange(self):
        # half a turn is the most there is, and it must not wrap around
        out = self.result(PhaseStep(1, 0.9).process(self.signal([math.pi * 0.999] * 20)))
        self.assertTrue(all(abs(value) <= 32767 * 0.9 + 1 for value in out))

    def testTheModeForPhase2StepsByOneSymbol(self):
        self.assertEqual(MODES["dsdp25p2"].phaseStep, 8)
        self.assertIsNone(MODES["dsddmr"].phaseStep)


class MixdownTest(TestCase):
    def testOneChannelPassesThrough(self):
        data = samples(1, 2, 3)
        self.assertEqual(Mixdown(1).process(data), data)

    def testSameOnBothChannelsIsNotDoubled(self):
        self.assertEqual(Mixdown(2).process(samples(100, 100, -200, -200)), samples(100, -200))

    def testOneSilentChannel(self):
        self.assertEqual(Mixdown(2).process(samples(100, 0, 0, -200)), samples(100, -200))

    def testTwoCallsAreMixedWithoutWrapping(self):
        self.assertEqual(Mixdown(2).process(samples(100, 50, 30000, 30000, 30000, 20000, -30000, -20000)),
                         samples(150, 30000, 32767, -32768))

    def testHalfAFrameIsKeptForTheNextTime(self):
        mixdown = Mixdown(2)
        data = samples(100, 0, 200, 0)
        self.assertEqual(mixdown.process(data[:3]), b"")
        self.assertEqual(mixdown.process(data[3:6]), samples(100))
        self.assertEqual(mixdown.process(data[6:]), samples(200))


class CallParserTest(TestCase):
    def setUp(self):
        self.parser = CallParser()

    def testP25Call(self):
        meta = self.parser.parse(
            "OWRX CALL 1 P25p1 TGT: 00001234; SRC: 00567890; NAC: 293; NET_STS: BEE00:1AB:1.2; Group; \n")
        self.assertEqual(meta["protocol"], "DSD")
        self.assertEqual(meta["slot"], 0)
        self.assertEqual(meta["sync"], "voice")
        self.assertEqual(meta["system"], "P25p1")
        self.assertEqual(meta["target"], "1234")
        self.assertEqual(meta["source"], "567890")
        self.assertEqual(meta["nac"], "293")
        self.assertEqual(meta["type"], "group")
        self.assertFalse(meta["encrypted"])
        self.assertFalse(meta["emergency"])

    def testEncryptedEmergencyCallWithNames(self):
        meta = self.parser.parse(
            "OWRX CALL 2 P25p2 TGT: 00000101; SRC: 00000007; NAC: 293; ENC; ALG: 84; KID: 0001; Emergency; "
            "Private; TName: Fire Dispatch; Mode: A; SName: Engine 1; Mode: A; ")
        self.assertEqual(meta["slot"], 1)
        self.assertEqual(meta["system"], "P25p2")
        self.assertEqual(meta["type"], "direct")
        self.assertTrue(meta["encrypted"])
        self.assertTrue(meta["emergency"])
        self.assertEqual(meta["targetname"], "Fire Dispatch")
        self.assertEqual(meta["sourcename"], "Engine 1")

    def testDmrCall(self):
        meta = self.parser.parse("OWRX CALL 2 DMR TGT: 00003100; SRC: 03112345; CC: 01; Group; ")
        self.assertEqual((meta["system"], meta["target"], meta["source"], meta["colorcode"]),
                         ("DMR", "3100", "3112345", "01"))

    def testNxdnCall(self):
        meta = self.parser.parse("OWRX CALL 1 NXDN TGT: 00000010; SRC: 00000234; RAN: 01; ENC; ")
        self.assertEqual((meta["system"], meta["target"], meta["source"], meta["ran"]), ("NXDN", "10", "234", "01"))
        self.assertTrue(meta["encrypted"])
        self.assertIsNone(meta["type"])

    def testNamesInPlaceOfNumbers(self):
        meta = self.parser.parse("OWRX CALL 1 YSF TGT: ALL        SRC: W1AW       ")
        self.assertEqual((meta["system"], meta["target"], meta["source"]), ("YSF", "ALL", "W1AW"))

    def testSystemNameOfTwoWords(self):
        meta = self.parser.parse("OWRX CALL 1 X2TDMA VOICE TGT: 00000001; SRC: 00000002; CC: 01; ")
        self.assertEqual(meta["system"], "X2TDMA VOICE")

    def testZeroStaysANumber(self):
        meta = self.parser.parse("OWRX CALL 1 DMR TGT: 00000000; SRC: 00000009; CC: 01; ")
        self.assertEqual(meta["target"], "0")

    def testEndOfCall(self):
        self.assertEqual(self.parser.parse("OWRX END 2\n"), {"protocol": "DSD", "slot": 1, "sync": None})

    def testSignalIsReportedWhenItChanges(self):
        self.assertEqual(self.parser.parse("19:10:07 Sync: +P25p1  NAC: [293] TSBK"),
                         {"protocol": "DSD", "signal": "P25p1"})
        self.assertIsNone(self.parser.parse("19:10:07 Sync: +P25p1  NAC: [293] TSBK"))
        self.assertEqual(self.parser.parse("19:10:08 Sync: -DMR  [slot1]  slot2  | Color Code=01 | CSBK"),
                         {"protocol": "DSD", "signal": "DMR"})
        self.assertEqual(self.parser.parse("Sync: no sync"), {"protocol": "DSD", "signal": None})
        self.assertIsNone(self.parser.parse("Sync: no sync"))

    def testOtherLinesAreIgnored(self):
        for line in ("", "Build Version: AW", " Group Voice Channel User - Group 1234 Source 5678", "OWRX nonsense"):
            self.assertIsNone(self.parser.parse(line))

    def testWhatThePatchPrintsIsWhatIsRead(self):
        # the two ends of this are in two places; hold them together
        patchFile = REPO / "external" / "patches" / "dsd-fme" / "0001-say-who-is-talking.patch"
        if not patchFile.exists():
            self.skipTest("external/ is not here: this is not a checkout")
        patch = patchFile.read_text()
        self.assertIn('"\\nOWRX CALL %d %s\\n"', patch)
        self.assertIn('"\\nOWRX END %d\\n"', patch)


class RigControlTest(TestCase):
    def setUp(self):
        self.frequency = 851012500
        self.refuse = False
        self.endpoint = RigControlEndpoint(lambda: self.frequency, self.tune)
        self.client = socket.create_connection(("127.0.0.1", self.endpoint.port), timeout=5)

    def tearDown(self):
        self.client.close()
        self.endpoint.stop()

    def tune(self, frequency):
        if self.refuse:
            return False
        self.frequency = frequency
        return True

    def ask(self, command):
        self.client.sendall(command.encode())
        return self.client.recv(1024).decode()

    def testTellsTheFrequency(self):
        self.assertEqual(self.ask("f\n"), "851012500\n")

    def testTunes(self):
        self.assertEqual(self.ask("F 852012500\n"), "RPRT 0\n")
        self.assertEqual(self.frequency, 852012500)
        self.assertEqual(self.ask("f\n"), "852012500\n")

    def testSaysSoWhenItCannotTune(self):
        self.refuse = True
        self.assertEqual(self.ask("F 851000000\n"), "RPRT 1\n")
        self.assertEqual(self.frequency, 851012500)

    def testAcceptsTheModeItIsToldToUse(self):
        self.assertEqual(self.ask("M NFM 12000\n"), "RPRT 0\n")

    def testAnswersEveryCommandOnce(self):
        # dsd-fme waits for an answer to whatever it sends
        self.assertEqual(self.ask("l\n"), "0\n")
        self.assertEqual(self.ask("l SQL\n"), "0\n")
        self.assertEqual(self.ask("L SQL -50.000000\n"), "RPRT 0\n")
        self.assertEqual(self.ask("\\dump_state\n"), "RPRT 1\n")
        self.assertEqual(self.ask("F nonsense\n"), "RPRT 1\n")

    def testNoFrequencyYet(self):
        self.frequency = None
        self.assertEqual(self.ask("f\n"), "RPRT 1\n")

    def testStopsWithoutAClient(self):
        endpoint = RigControlEndpoint(lambda: 1, lambda f: True)
        endpoint.stop()
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", endpoint.port), timeout=1)
