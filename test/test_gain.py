from owrx.gain import GainStage, parse, fit
from types import SimpleNamespace
from unittest import TestCase, skipIf
from unittest.mock import Mock

try:
    from owrx.connection import OpenWebRxReceiverClient
except ImportError:
    # owrx.connection pulls in the dsp modules, and those need the csdr bindings
    OpenWebRxReceiverClient = None

HACKRF = [GainStage("LNA", 0, 40, 8), GainStage("AMP", 0, 1, 1), GainStage("VGA", 0, 62, 2)]


class GainStageTest(TestCase):
    def testTakesTheNearestValueItHas(self):
        lna = GainStage("LNA", 0, 40, 8)
        self.assertEqual(lna.fit(24), 24)
        self.assertEqual(lna.fit(27), 24)
        self.assertEqual(lna.fit(29), 32)
        self.assertEqual(lna.fit("16"), 16)

    def testStaysWithinItsRange(self):
        vga = GainStage("VGA", 0, 62, 2)
        self.assertEqual(vga.fit(100), 62)
        self.assertEqual(vga.fit(-5), 0)
        self.assertEqual(vga.fit(63), 62)

    def testWhatIsNotANumberIsRefused(self):
        for value in ("loud", None, float("nan"), [1]):
            with self.assertRaises((TypeError, ValueError)):
                GainStage("VGA", 0, 62, 2).fit(value)

    def testDescribesItselfForThePage(self):
        self.assertEqual(GainStage("LNA", 0, 40, 8).__dict__(), {"name": "LNA", "min": 0, "max": 40, "step": 8})


class ParseTest(TestCase):
    def testStages(self):
        self.assertEqual(parse("LNA=40,AMP=1,VGA=8"), {"LNA": 40, "AMP": 1, "VGA": 8})
        self.assertEqual(parse(" LNA = 16 , VGA=20.5"), {"LNA": 16, "VGA": 20.5})

    def testGainThatIsNotGivenByStage(self):
        for value in (None, 30, 30.5, "auto", "30", "", "LNA=loud", "LNA=40,VGA"):
            self.assertEqual(parse(value), {}, value)


class FitTest(TestCase):
    def testKeepsWhatWasNotAskedFor(self):
        self.assertEqual(fit({"VGA": 20}, HACKRF, "LNA=40,AMP=1,VGA=8"), "LNA=40,AMP=1,VGA=20")

    def testFitsEveryValue(self):
        self.assertEqual(fit({"LNA": 30, "AMP": 14, "VGA": 21.4}, HACKRF, "LNA=40,AMP=0,VGA=8"), "LNA=32,AMP=1,VGA=22")

    def testStartsLowWhereNothingIsSet(self):
        self.assertEqual(fit({"LNA": 16}, HACKRF, "auto"), "LNA=16,AMP=0,VGA=0")
        self.assertEqual(fit({"LNA": 16}, HACKRF, None), "LNA=16,AMP=0,VGA=0")

    def testWhatIsSetNowIsFittedAsWell(self):
        # a profile may hold what the device takes, but the stage would not put it that way
        self.assertEqual(fit({"VGA": 10}, HACKRF, "LNA=40,AMP=14,VGA=8"), "LNA=40,AMP=1,VGA=10")

    def testRefusesWhatIsNotAStage(self):
        with self.assertRaises(ValueError):
            fit({"IF": 20}, HACKRF, "LNA=40,AMP=0,VGA=8")

    def testRefusesWhatCouldEndUpOnACommandLine(self):
        for requested in ({"VGA": "8 -d evil"}, {"VGA": "8,AMP=1"}, {"LNA,AMP": 8}, {"VGA": None}, {}, None, "VGA=8", [("VGA", 8)]):
            with self.assertRaises(ValueError, msg=requested):
                fit(requested, HACKRF, "LNA=40,AMP=0,VGA=8")

    def testDeviceWithoutStages(self):
        with self.assertRaises(ValueError):
            fit({"LNA": 8}, [], 30)


@skipIf(OpenWebRxReceiverClient is None, "owrx.connection needs the csdr bindings, which are not installed here")
class SetGainMessageTest(TestCase):
    """What the receiver does when a page asks for another gain."""

    def setUp(self):
        self.sdr = Mock()
        self.sdr.getName.return_value = "Test SDR"
        self.sdr.getProps.return_value = {"rf_gain": "LNA=40,AMP=0,VGA=8"}
        self.sdr.setGain.return_value = "LNA=40,AMP=0,VGA=20"
        self.config = {"allow_gain_changes": True, "magic_key": "secret"}
        self.client = SimpleNamespace(
            sdr=self.sdr,
            stack=self.config,
            conn=SimpleNamespace(client="192.0.2.1:54321"),
            write_log_message=Mock(),
            write_config=Mock(),
        )
        self.client._allowed = lambda params=None: OpenWebRxReceiverClient._allowed(self.client, params)

    def ask(self, params):
        OpenWebRxReceiverClient.handleSetGain(self.client, params)

    def assertRefused(self):
        self.sdr.setGain.assert_not_called()
        self.client.write_log_message.assert_called_once()
        # the page is told what is set, so that its controls go back there
        self.client.write_config.assert_called_once_with({"rf_gain": "LNA=40,AMP=0,VGA=8"})

    def testSetsTheGain(self):
        self.ask({"gain": {"VGA": 20}, "key": "secret"})
        self.sdr.setGain.assert_called_once_with({"VGA": 20})
        self.client.write_log_message.assert_not_called()

    def testNeedsTheKey(self):
        self.ask({"gain": {"VGA": 20}})
        self.assertRefused()

    def testNeedsTheRightKey(self):
        self.ask({"gain": {"VGA": 20}, "key": "guess"})
        self.assertRefused()

    def testNoKeyNeededWhereNoneIsSet(self):
        self.config["magic_key"] = ""
        self.ask({"gain": {"VGA": 20}})
        self.sdr.setGain.assert_called_once_with({"VGA": 20})

    def testHasToBeAllowedInTheSettings(self):
        self.config["allow_gain_changes"] = False
        self.ask({"gain": {"VGA": 20}, "key": "secret"})
        self.assertRefused()

    def testSaysSoWhenTheDeviceRefuses(self):
        self.sdr.setGain.side_effect = ValueError("\"IF\" is not a gain stage of this device")
        self.ask({"gain": {"IF": 20}, "key": "secret"})
        self.client.write_log_message.assert_called_once_with("Gain not changed: \"IF\" is not a gain stage of this device.")
        self.client.write_config.assert_called_once_with({"rf_gain": "LNA=40,AMP=0,VGA=8"})

    def testMessageWithoutContent(self):
        for params in (None, {}, {"key": "secret"}, "VGA=20", "key", ["key"], 5):
            self.client.write_log_message.reset_mock()
            self.client.write_config.reset_mock()
            self.ask(params)
            self.assertRefused()

    def testWithoutAnSdr(self):
        self.client.sdr = None
        self.ask({"gain": {"VGA": 20}, "key": "secret"})
        self.client.write_log_message.assert_not_called()


class GainSettingTest(TestCase):
    def testWhoeverAllowsItIsToldWhoseItIs(self):
        # said where it is allowed, in the settings, not to every listener next to what sets it
        try:
            from owrx.controllers.settings.general import GeneralSettingsController
        except ImportError as e:
            self.skipTest("the settings pages need what is not installed here: {0}".format(e))
        controller = SimpleNamespace(user=SimpleNamespace(name="somebody"))
        inputs = [i for section in GeneralSettingsController.getSections(controller) for i in section.inputs]
        allow = next(i for i in inputs if i.id == "allow_gain_changes")
        self.assertEqual("Gain is global", allow.infotext)
        self.assertIn("<small>Gain is global</small>", allow.bootstrap_decorate(allow.render_input(True, None)))
