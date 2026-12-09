import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

try:
    from owrx.source import SdrSource
    from owrx.connection import OpenWebRxReceiverClient
    from owrx.property import PropertyLayer
except ImportError:
    # these pull in the dsp modules, and those need the csdr bindings
    SdrSource = None


@unittest.skipIf(SdrSource is None, "owrx.source needs the csdr bindings, which are not installed here")
class ProfileBandTest(unittest.TestCase):
    """
    Where the band of an SDR is: where its profile has it, until a listener moves it. A band that has
    been moved is not the profile's any more, and choosing a profile puts it where that profile has it,
    the profile that is active included: that is how a listener asks for the band back.
    """

    def setUp(self):
        class Source(SdrSource):
            def onPropertyChange(self, changes):
                pass

            def reportProfileChange(self):
                pass

        profiles = PropertyLayer(
            a=PropertyLayer(name="A", center_freq=146000000, samp_rate=2400000),
            b=PropertyLayer(name="B", center_freq=446000000, samp_rate=2400000),
            # as A, and another width: what the two differ in is not where the band is
            c=PropertyLayer(name="C", center_freq=146000000, samp_rate=1200000),
        )
        props = PropertyLayer(name="Test", type="test", profiles=profiles)
        with patch("owrx.source.Config") as config, patch("owrx.source.getAvailablePort", return_value=4950):
            config.get.return_value = PropertyLayer()
            self.source = Source("test", props)

    def band(self):
        return self.source.getProps()["center_freq"]

    def testTheBandIsWhereTheProfileHasIt(self):
        self.assertEqual("a", self.source.getProfileId())
        self.assertEqual(146000000, self.band())
        self.assertEqual(146000000, self.source.getProfileCenterFreq())

    def testABandThatWasMovedIsKnownToHaveBeenElsewhere(self):
        self.source.setCenterFreq(147500000)
        self.assertEqual(147500000, self.band())
        self.assertEqual(146000000, self.source.getProfileCenterFreq())

    def testChoosingTheProfileThatIsActivePutsTheBandBack(self):
        self.source.setCenterFreq(147500000)
        self.source.activateProfile("a")
        self.assertEqual(146000000, self.band())

    def testAnotherProfileWithTheSameCenterPutsTheBandBackToo(self):
        self.source.setCenterFreq(147500000)
        self.source.activateProfile("c")
        self.assertEqual("c", self.source.getProfileId())
        self.assertEqual(146000000, self.band())

    def testAnotherProfileHasTheBandWhereItHasIt(self):
        self.source.setCenterFreq(147500000)
        self.source.activateProfile("b")
        self.assertEqual(446000000, self.band())
        self.assertEqual(446000000, self.source.getProfileCenterFreq())

    def testWhoeverListensIsToldOnceForEveryMove(self):
        told = []
        self.source.getProps().filter("center_freq").wire(lambda changes: told.append(changes["center_freq"]))
        self.source.setCenterFreq(147500000)
        self.source.activateProfile("a")
        # the profile that is active again, with the band where it has it: nothing has moved
        self.source.activateProfile("a")
        self.assertEqual([147500000, 146000000], told)


@unittest.skipIf(SdrSource is None, "owrx.connection needs the csdr bindings, which are not installed here")
class ProfileBandConfigTest(unittest.TestCase):
    """
    A page is told where the profile has the band along with where the band is, so that it can tell a
    band that has been moved, whoever moved it and whenever the page came.
    """

    def setUp(self):
        self.sdr = Mock()
        self.sdr.getId.return_value = "test"
        self.sdr.getGainStages.return_value = []
        self.sdr.getProfileCenterFreq.return_value = 146000000
        self.sdr.getProfileSampleRate.return_value = 2400000
        self.sdr.getSampleRates.return_value = [1200000, 2400000]
        self.client = SimpleNamespace(
            sdr=self.sdr,
            configSubs=[],
            bookmarkSub=None,
            write_config=Mock(),
            write_zones=Mock(),
            write_bands=Mock(),
            write_widths=Mock(),
            write_bookmarks=Mock(),
            write_dial_frequencies=Mock(),
        )
        names = ("Config", "Zones", "Bookmarks", "Bandplan", "EIBI", "Repeaters")
        self.patches = [patch("owrx.connection." + name) for name in names]
        mocks = dict(zip(names, [p.start() for p in self.patches]))
        mocks["Config"].get.return_value = PropertyLayer(eibi_bookmarks_range=0, repeater_range=0)
        mocks["Zones"].getSharedInstance.return_value.getZones.return_value = []
        mocks["Bookmarks"].getSharedInstance.return_value.getBookmarks.return_value = []
        mocks["Bandplan"].getSharedInstance.return_value.collectDialFrequencies.return_value = []
        mocks["Bandplan"].getSharedInstance.return_value.findBandsInRange.return_value = []
        self.client.stack = OpenWebRxReceiverClient.setupStack(self.client)
        # what the SDR has, as the receiver puts it into what a connection knows
        self.band = PropertyLayer(center_freq=146000000, samp_rate=2400000, start_freq=146520000, profile_id="a")
        self.client.stack.addLayer(0, self.band)

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def told(self):
        config = {}
        for call in self.client.write_config.call_args_list:
            config.update(call.args[0])
        return config

    def testAPageIsToldWhereTheProfileHasTheBand(self):
        config = self.told()
        self.assertEqual(146000000, config["center_freq"])
        self.assertEqual(146000000, config["profile_center_freq"])

    def testItIsToldAgainWithEveryMoveOfTheBand(self):
        self.client.write_config.reset_mock()
        self.band["center_freq"] = 147500000
        config = self.told()
        self.assertEqual(147500000, config["center_freq"])
        self.assertEqual(146000000, config["profile_center_freq"])

    def testAndWithAnotherProfile(self):
        self.client.write_config.reset_mock()
        self.sdr.getProfileCenterFreq.return_value = 446000000
        self.band["profile_id"] = "b"
        self.assertEqual(446000000, self.told()["profile_center_freq"])

    def testWithoutAnSdrThereIsNothingToTell(self):
        self.client.write_config.reset_mock()
        self.client.sdr = None
        self.band["center_freq"] = 147500000
        self.assertNotIn("profile_center_freq", self.told())
        self.assertNotIn("profile_samp_rate", self.told())

    def testAPageIsToldHowWideTheProfileHasTheBand(self):
        # and with a change of how wide it is, so that a band that was made wider or narrower is
        # known not to be the profile's, like one that was moved
        self.client.write_config.reset_mock()
        self.band["samp_rate"] = 1200000
        config = self.told()
        self.assertEqual(1200000, config["samp_rate"])
        self.assertEqual(2400000, config["profile_samp_rate"])
        self.assertEqual(146000000, config["profile_center_freq"])

    def testAndWhatItCanBeMadeWithEveryProfile(self):
        self.client.write_config.reset_mock()
        self.band["profile_id"] = "b"
        self.assertEqual([1200000, 2400000], self.told()["samp_rates"])
