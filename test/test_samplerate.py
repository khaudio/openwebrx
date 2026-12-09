from types import SimpleNamespace
from unittest import TestCase, skipIf
from unittest.mock import Mock, patch

from owrx.samplerate import choices, fit, limits, ranges

try:
    from owrx.source import SdrSource
    from owrx.connection import OpenWebRxReceiverClient
    from owrx.property import PropertyLayer
    from owrx.form.input.validator import Range
except ImportError:
    # these pull in the dsp modules, and those need the csdr bindings
    SdrSource = None
    OpenWebRxReceiverClient = None

# a device that takes any rate between two, one that takes a few, and one with a gap
ANY = [(500000, 28000000)]
FEW = [(2500000, 2500000), (3000000, 3000000), (6000000, 6000000), (10000000, 10000000)]
GAP = [(225001, 300000), (900001, 3200000)]


class SampleRateTest(TestCase):
    """How wide the band of an SDR can be made by a page: what is offered, and what is refused."""

    def testBetweenTheNarrowestAndTheWidestProfile(self):
        # Beyond the widest, nobody has shown this receiver to keep up. Below the narrowest, a
        # device may take a rate that it does not filter for.
        profiles = [4000000, 20000000, 10000000]
        self.assertEqual((4000000, 20000000), limits(profiles, ANY))
        self.assertEqual(8000000, fit(8000000, ANY, profiles))
        self.assertEqual(4000000, fit(4000000, ANY, profiles))
        self.assertEqual(20000000, fit(20000000, ANY, profiles))
        for rate in (25000000, 2000000):
            with self.assertRaises(ValueError, msg=rate):
                fit(rate, ANY, profiles)

    def testWithoutProfilesWhateverTheDeviceTakes(self):
        self.assertEqual((500000, 28000000), limits([], ANY))
        self.assertEqual((None, None), limits([], []))
        self.assertEqual(2000000, fit(2000000, ANY))

    def testOnlyWhatTheDeviceTakes(self):
        self.assertEqual(6000000, fit(6000000, FEW))
        for rate in (5000000, 100, 600000, 4000000000):
            with self.assertRaises(ValueError, msg=rate):
                fit(rate, FEW if rate == 5000000 else GAP)
        with self.assertRaises(ValueError):
            fit(2400000, [])

    def testARateIsNotRoundedToAnotherBand(self):
        # between two rates that the device takes: refused, not moved to one of them
        with self.assertRaises(ValueError):
            fit(2900000, FEW)
        self.assertEqual(2400000, fit(2400000.4, GAP))

    def testOnlyNumbers(self):
        for rate in ("8000000", None, True, float("nan"), float("inf"), -8000000, 0, [8000000], {"rate": 8000000}, 10 ** 400):
            with self.assertRaises(ValueError, msg=repr(rate)):
                fit(rate, ANY)

    def testOffersTheRatesOfTheProfilesAndASeriesBetween(self):
        offered = choices(ANY, [4000000, 8000000, 10000000, 14000000, 20000000], 10000000)
        # what programs for SDRs offer for such a device, as far as the profiles go
        for rate in (4000000, 8000000, 10000000, 12500000, 16000000, 20000000):
            self.assertIn(rate, offered)
        # a profile's own, which is in no series
        self.assertIn(14000000, offered)
        self.assertEqual(sorted(offered), offered)
        self.assertEqual(20000000, offered[-1])
        self.assertEqual(4000000, offered[0])
        self.assertLessEqual(len(offered), 12)

    def testProfilesOfOneWidthLeaveNothingToChoose(self):
        self.assertEqual([2400000], choices(GAP, [2400000, 2400000], 2400000))

    def testOffersTheSingleRatesOfADeviceThatTakesAFew(self):
        self.assertEqual([2500000, 3000000, 6000000], choices(FEW, [2500000, 6000000], 6000000))
        self.assertEqual([3000000, 6000000, 10000000], choices(FEW, [10000000, 3000000], 3000000))

    def testNothingInAGap(self):
        offered = choices(GAP, [250000, 2400000], 2400000)
        self.assertTrue(all(any(low <= rate <= high for low, high in GAP) for rate in offered), offered)
        self.assertIn(250000, offered)
        self.assertIn(2400000, offered)
        self.assertNotIn(500000, offered)

    def testWhatIsSetIsOfferedWhateverItIs(self):
        # set in the settings to something no series has, or by somebody before the profiles changed
        self.assertIn(2880000, choices(GAP, [2400000], 2880000))
        self.assertIn(1000000, choices(GAP, [2400000], 1000000))

    def testTheRangesOfADescription(self):
        description = SimpleNamespace(getSampleRateRanges=lambda: [SimpleNamespace(start=250000, end=3200000), SimpleNamespace(start=96000, end=96000)])
        self.assertEqual([(250000, 3200000), (96000, 96000)], ranges(description))


@skipIf(SdrSource is None, "owrx.source needs the csdr bindings, which are not installed here")
class SourceSampleRateTest(TestCase):
    """
    How wide the band of an SDR is: as wide as its profile has it, until a listener sets it. Like a
    band that has been moved, it is not the profile's then, and choosing a profile puts it back.
    """

    def setUp(self):
        class Source(SdrSource):
            def onPropertyChange(self, changes):
                pass

            def reportProfileChange(self):
                pass

        profiles = PropertyLayer(
            a=PropertyLayer(name="A", center_freq=146000000, samp_rate=2400000),
            b=PropertyLayer(name="B", center_freq=446000000, samp_rate=1000000),
        )
        props = PropertyLayer(name="Test", type="test", profiles=profiles)
        description = SimpleNamespace(getSampleRateRanges=lambda: [Range(250000, 3200000)])
        self.patches = [
            patch("owrx.source.Config"),
            patch("owrx.source.getAvailablePort", return_value=4950),
            patch("owrx.source.SdrDeviceDescription.getByType", return_value=description),
        ]
        config = self.patches[0].start()
        for p in self.patches[1:]:
            p.start()
        config.get.return_value = PropertyLayer()
        self.source = Source("test", props)

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def rate(self):
        return self.source.getProps()["samp_rate"]

    def testTheBandIsAsWideAsTheProfileHasIt(self):
        self.assertEqual(2400000, self.rate())
        self.assertEqual(2400000, self.source.getProfileSampleRate())

    def testAListenerSetsIt(self):
        self.assertEqual(1600000, self.source.setSampleRate(1600000))
        self.assertEqual(1600000, self.rate())
        # and what the profile has is still known
        self.assertEqual(2400000, self.source.getProfileSampleRate())
        # where the band is has not changed for it
        self.assertEqual(146000000, self.source.getProps()["center_freq"])

    def testWhatIsOfferedGoesAsFarAsTheProfilesDo(self):
        offered = self.source.getSampleRates()
        self.assertEqual(1000000, offered[0])
        self.assertEqual(2400000, offered[-1])
        self.assertIn(1600000, offered)
        for rate in (3200000, 500000):
            with self.assertRaises(ValueError, msg=rate):
                self.source.setSampleRate(rate)
        self.assertEqual(2400000, self.rate())

    def testChoosingTheProfileThatIsActivePutsItBack(self):
        self.source.setSampleRate(1600000)
        self.source.activateProfile("a")
        self.assertEqual(2400000, self.rate())

    def testAnotherProfileHasItsOwn(self):
        self.source.setSampleRate(1600000)
        self.source.activateProfile("b")
        self.assertEqual(1000000, self.rate())
        self.assertEqual(1000000, self.source.getProfileSampleRate())

    def testSetToWhatTheProfileHasItIsTheProfilesAgain(self):
        self.source.setSampleRate(1600000)
        self.source.setSampleRate(2400000)
        self.assertEqual(2400000, self.rate())
        # nothing of the listener's is left over the profile: another profile is not held to it
        self.source.activateProfile("b")
        self.assertEqual(1000000, self.rate())

    def testWhoeverListensIsToldOnceForEveryChange(self):
        told = []
        self.source.getProps().filter("samp_rate").wire(lambda changes: told.append(changes["samp_rate"]))
        self.source.setSampleRate(1600000)
        self.source.setSampleRate(1600000)
        self.source.activateProfile("a")
        self.source.activateProfile("a")
        self.assertEqual([1600000, 2400000], told)

    def testTheProfilesOwnRateIsAlwaysAllowed(self):
        # A profile without a rate of its own has the device's. Its rate is the way back, whatever
        # the other profiles are.
        self.source.deviceProps["samp_rate"] = 500000
        self.source.props["profiles"]["c"] = PropertyLayer(name="C", center_freq=146000000)
        self.source.activateProfile("c")
        self.assertEqual(500000, self.rate())
        self.source.setSampleRate(2400000)
        self.assertEqual(500000, self.source.setSampleRate(500000))
        self.assertEqual(500000, self.rate())

    def testWhatASourceSetsItselfIsNotAListenersToTakeAway(self):
        # a source that works its rate out itself keeps it in the same layer as a listener's would be
        self.source.transientProps["samp_rate"] = 1800000
        self.source.activateProfile("a")
        self.assertEqual(1800000, self.rate())

    def testASourceThatCannotTakeAnotherRateOffersNone(self):
        with patch.object(type(self.source), "canSetSampleRate", return_value=False):
            self.assertEqual([], self.source.getSampleRates())
            with self.assertRaises(ValueError):
                self.source.setSampleRate(1600000)
        self.assertEqual(2400000, self.rate())

    def testADeviceThatDoesNotSayWhatItTakesOffersNothing(self):
        with patch("owrx.source.SdrDeviceDescription.getByType", side_effect=KeyError("test")):
            self.assertEqual([], self.source.getSampleRates())
            with self.assertRaises(ValueError):
                self.source.setSampleRate(1600000)


@skipIf(OpenWebRxReceiverClient is None, "owrx.connection needs the csdr bindings, which are not installed here")
class SetSampleRateMessageTest(TestCase):
    """What the receiver does when a page asks for a wider or a narrower band."""

    def setUp(self):
        self.sdr = Mock()
        self.sdr.getName.return_value = "Test SDR"
        self.sdr.getProps.return_value = {"samp_rate": 2400000}
        self.sdr.setSampleRate.return_value = 1000000
        self.config = {"allow_samp_rate_changes": True, "magic_key": "secret"}
        self.client = SimpleNamespace(
            sdr=self.sdr,
            stack=self.config,
            conn=SimpleNamespace(client="192.0.2.1:54321"),
            write_log_message=Mock(),
            write_sample_rate=Mock(),
        )
        self.client._allowed = lambda params=None: OpenWebRxReceiverClient._allowed(self.client, params)

    def ask(self, params):
        OpenWebRxReceiverClient.handleSetSampleRate(self.client, params)

    def assertRefused(self):
        self.sdr.setSampleRate.assert_not_called()
        self.client.write_log_message.assert_called_once()
        # the page is told what is set, so that what it shows goes back there
        self.client.write_sample_rate.assert_called_once_with(2400000)

    def testSetsIt(self):
        self.ask({"rate": 1000000, "key": "secret"})
        self.sdr.setSampleRate.assert_called_once_with(1000000)
        self.client.write_log_message.assert_not_called()
        self.client.write_sample_rate.assert_not_called()

    def testNeedsTheKey(self):
        self.ask({"rate": 1000000})
        self.assertRefused()

    def testNoKeyNeededWhereNoneIsSet(self):
        self.config["magic_key"] = ""
        self.ask({"rate": 1000000})
        self.sdr.setSampleRate.assert_called_once_with(1000000)

    def testHasToBeAllowedInTheSettings(self):
        self.config["allow_samp_rate_changes"] = False
        self.ask({"rate": 1000000, "key": "secret"})
        self.assertRefused()

    def testSaysSoWhenTheDeviceDoesNotTakeIt(self):
        self.sdr.setSampleRate.side_effect = ValueError("this device does not take 100 samples per second")
        self.ask({"rate": 100, "key": "secret"})
        self.client.write_log_message.assert_called_once_with(
            "Sample rate not changed: this device does not take 100 samples per second."
        )
        self.client.write_sample_rate.assert_called_once_with(2400000)

    def testMessageWithoutContent(self):
        for params in (None, {}, {"key": "secret"}, "1000000", "key", ["key"], 5):
            self.client.write_log_message.reset_mock()
            self.client.write_sample_rate.reset_mock()
            self.ask(params)
            self.assertRefused()

    def testWithoutAnSdr(self):
        self.client.sdr = None
        self.ask({"rate": 1000000, "key": "secret"})
        self.client.write_log_message.assert_not_called()


class SampleRateSettingTest(TestCase):
    def testItIsOffUnlessSomebodyAllowsIt(self):
        try:
            from owrx.config.defaults import defaultConfig
        except ImportError as e:
            self.skipTest("the defaults need what is not installed here: {0}".format(e))
        self.assertFalse(defaultConfig["allow_samp_rate_changes"])

    def testWhoeverAllowsItIsToldWhoseItIs(self):
        try:
            from owrx.controllers.settings.general import GeneralSettingsController
        except ImportError as e:
            self.skipTest("the settings pages need what is not installed here: {0}".format(e))
        controller = SimpleNamespace(user=SimpleNamespace(name="somebody"))
        inputs = [i for section in GeneralSettingsController.getSections(controller) for i in section.inputs]
        allow = next(i for i in inputs if i.id == "allow_samp_rate_changes")
        self.assertIn("Sample rate is global", allow.infotext)
