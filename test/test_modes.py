from types import SimpleNamespace
from unittest import TestCase, skipIf

from owrx.modes import Modes, AnalogMode, DigitalMode

try:
    from owrx.connection import OpenWebRxReceiverClient
except ImportError:
    # owrx.connection pulls in the dsp modules, and those need the csdr bindings
    OpenWebRxReceiverClient = None


def mode(modulation):
    return next(m for m in Modes.getModes() if m.modulation == modulation)


class ModeButtonsTest(TestCase):
    """Which modes the page shows a button for, and which it keeps in its list."""

    def testWhatWorksWhereverOneTunesToItHasAButton(self):
        for modulation in ["nfm", "am", "usb", "bcfm", "dmr", "nxdn", "dstar", "ysf", "p25", "fmchannels"]:
            self.assertTrue(mode(modulation).button, modulation)

    def testWhatNeedsASystemToBeSetUpForItIsInTheList(self):
        for modulation in ["dsdp25", "dsdp25q", "dsdp25p2", "dsddmr", "dsdnxdn48", "dsdnxdn96"]:
            self.assertFalse(mode(modulation).button, modulation)

    def testTheButtonsAreFewEnoughToLookAt(self):
        # what upstream has, and FM Channels. Every row of them is a row less of waterfall on a phone.
        without = [m for m in Modes.getModes() if isinstance(m, AnalogMode) and not m.button]
        names = [m.name for m in Modes.getModes() if isinstance(m, AnalogMode) and m.button]
        self.assertEqual(len(without), 6)
        self.assertLessEqual(max(len(name) for name in names), len("FM Channels"), names)


@skipIf(OpenWebRxReceiverClient is None, "owrx.connection needs the csdr bindings, which are not installed here")
class ModesMessageTest(TestCase):
    def message(self, modes):
        sent = []
        OpenWebRxReceiverClient.write_modes(SimpleNamespace(send=sent.append), modes)
        self.assertEqual(sent[0]["type"], "modes")
        return {m["modulation"]: m for m in sent[0]["value"]}

    def testThePageIsToldWhichModesHaveAButton(self):
        told = self.message([mode("dmr"), mode("dsddmr"), mode("ft8")])
        self.assertIs(told["dmr"]["button"], True)
        self.assertIs(told["dsddmr"]["button"], False)
        # both are listened to in place of anything else, which is what tells them from a decoder
        self.assertEqual(told["dmr"]["type"], "analog")
        self.assertEqual(told["dsddmr"]["type"], "analog")

    def testADecoderIsInTheListAnyway(self):
        told = self.message([mode("ft8")])
        self.assertIsInstance(mode("ft8"), DigitalMode)
        self.assertEqual(told["ft8"]["type"], "digimode")
        self.assertNotIn("button", told["ft8"])
