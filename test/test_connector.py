from unittest import TestCase, skipIf
from unittest.mock import Mock, patch

try:
    from owrx.source.connector import ConnectorSource
    from owrx.property import PropertyLayer
except ImportError:
    # these pull in the dsp modules, and those need the csdr bindings
    ConnectorSource = None


@skipIf(ConnectorSource is None, "owrx.source needs the csdr bindings, which are not installed here")
class ConnectorControlTest(TestCase):
    """
    What a running device is told when something about it changes. A device may place its oscillator
    by the rate it samples at: one that was given another rate and nothing else was 2 MHz off until
    it was tuned anew. So the rate goes first, and where to tune is said after it. And it is said
    as a frequency a hertz to the side and then the one that is meant: told the frequency it had,
    that device stayed where it was.
    """

    def setUp(self):
        profiles = PropertyLayer(a=PropertyLayer(name="A", center_freq=146000000, samp_rate=2400000))
        props = PropertyLayer(name="Test", type="test", profiles=profiles)
        with patch("owrx.source.Config") as config, patch("owrx.source.getAvailablePort", return_value=4950), patch(
            "owrx.source.connector.getAvailablePort", return_value=4951
        ):
            config.get.return_value = PropertyLayer()
            self.source = ConnectorSource("test", props)
        # as if it ran: something watches it, and there is a connection to tell it things over
        self.source.monitor = Mock()
        self.source.controlSocket = Mock()

    def told(self):
        return [call.args[0].decode() for call in self.source.controlSocket.sendall.call_args_list]

    def testAfterAnotherRateItIsToldWhereToTuneAgain(self):
        self.source.transientProps["samp_rate"] = 1200000
        self.assertEqual(["samp_rate:1200000\n", "center_freq:146000001\n", "center_freq:146000000\n"], self.told())

    def testTheLastWordIsWhereItIsToBe(self):
        self.source.transientProps["samp_rate"] = 1200000
        self.assertEqual("center_freq:146000000\n", self.told()[-1])
        self.assertNotEqual(self.told()[-1], self.told()[-2])

    def testWhatItIsToldIsHowThingsAreNotHowTheyWere(self):
        # Two listeners at once: one moves the band while the other's new rate is on its way. Where
        # the rate is told, the device is tuned to where the band is now, not to where it was when
        # the rate was asked for.
        self.source.transientProps["center_freq"] = 147000000
        self.source.controlSocket.sendall.reset_mock()
        self.source.props["samp_rate"] = 1200000
        self.source.onPropertyChange({"samp_rate": 1200000, "center_freq": 146000000})
        told = self.told()
        self.assertEqual("samp_rate:1200000\n", told[0])
        self.assertEqual("center_freq:147000000\n", told[-1])

    def testTheRateGoesFirstWhateverElseComesWithIt(self):
        self.source.props["samp_rate"] = 1200000
        self.source.controlSocket.sendall.reset_mock()
        self.source.onPropertyChange({"rf_gain": 30, "samp_rate": 1200000})
        told = self.told()
        self.assertEqual("samp_rate:1200000\n", told[0])
        self.assertIn("rf_gain:30\n", told)
        self.assertEqual(["center_freq:146000001\n", "center_freq:146000000\n"], told[-2:])
        self.assertEqual(4, len(told))

    def testWhereToTuneIsWhereTheOscillatorIsToBe(self):
        # with an offset between what is received and what the device is tuned to
        self.source.transientProps["lfo_offset"] = -125000000
        self.source.controlSocket.sendall.reset_mock()
        self.source.transientProps["samp_rate"] = 1200000
        self.assertEqual(["samp_rate:1200000\n", "center_freq:21000001\n", "center_freq:21000000\n"], self.told())

    def testAnythingElseIsToldAsItWas(self):
        self.source.transientProps["center_freq"] = 147000000
        self.source.transientProps["rf_gain"] = 30
        self.assertEqual(["center_freq:147000000\n", "rf_gain:30\n"], self.told())

    def testAListenersRateReachesTheDeviceThatWay(self):
        # through the settings of the source, as a page sets it
        description = Mock()
        description.getSampleRateRanges.return_value = [Mock(start=250000, end=3200000)]
        with patch("owrx.source.SdrDeviceDescription.getByType", return_value=description):
            self.source.props["profiles"]["b"] = PropertyLayer(name="B", center_freq=446000000, samp_rate=1000000)
            self.source.controlSocket.sendall.reset_mock()
            self.source.setSampleRate(1600000)
        self.assertEqual(["samp_rate:1600000\n", "center_freq:146000001\n", "center_freq:146000000\n"], self.told())

    def testNothingIsToldToADeviceThatDoesNotRun(self):
        self.source.monitor = None
        self.source.transientProps["samp_rate"] = 1200000
        self.assertEqual([], self.told())
