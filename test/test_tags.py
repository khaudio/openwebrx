from unittest import TestCase

from owrx import tags
from owrx.bookmarks import Bookmark


class TagsTest(TestCase):
    def testSingleChannelBeatsRange(self):
        # the weather radio lies inside the marine band and is not the marine band
        self.assertEqual("Weather radio", tags.at(162400000, "nfm", 2))
        self.assertEqual("Marine", tags.at(157100000, "nfm", 2))

    def testNarrowRangeBeatsWide(self):
        # the public safety pool at the top of the 800 MHz band is not land mobile
        self.assertEqual("Public safety", tags.at(866500000, "nfm", 2))
        self.assertEqual("800 MHz", tags.at(855000000, "nfm", 2))

    def testRepeaterInputsAreTheirOwn(self):
        # so that they can be taken off the band without the channels they belong to
        self.assertEqual("GMRS", tags.at(462550000, "nfm", 2))
        self.assertEqual("GMRS input", tags.at(467550000, "nfm", 2))

    def testNearAChannelCounts(self):
        # a receiver's step may put a frequency a little to the side of the channel
        self.assertEqual("GMRS", tags.at(462550100, "nfm", 2))
        self.assertNotEqual("GMRS", tags.at(462560000, "nfm", 2))

    def testRegionsDiffer(self):
        # GMRS is an allocation of the Americas; 446 MHz is PMR446 elsewhere
        self.assertEqual("GMRS", tags.at(462550000, "nfm", 2))
        self.assertNotEqual("GMRS", tags.at(462550000, "nfm", 1))
        self.assertEqual("PMR446", tags.at(446100000, "nfm", 1))

    def testModeAnswersWhereNoAllocationDoes(self):
        self.assertEqual("Other", tags.at(999000000, "nfm", 2))
        self.assertEqual("Digital voice", tags.at(999000000, "dsdp25", 2))
        self.assertEqual("Digital voice", tags.at(999000000, "dmr", 2))

    def testAllocationBeatsMode(self):
        # where a channel is says more about what it is for than how it is sent
        self.assertEqual("Amateur", tags.at(144390000, "packet", 2))


class BookmarkTagsTest(TestCase):
    def _bookmark(self, **kwargs):
        d = {"name": "Test", "frequency": 462550000, "modulation": "nfm"}
        d.update(kwargs)
        return Bookmark(d)

    def testTagsOfItsOwnAreKept(self):
        b = self._bookmark(tags=["Business", "Schools"])
        self.assertEqual(["Business", "Schools"], b.getTags())
        self.assertEqual(["Business", "Schools"], b.tagsForPage(2))
        self.assertEqual(["Business", "Schools"], b.__dict__()["tags"])

    def testEmptyTagsAreNone(self):
        b = self._bookmark(tags=["", "  "])
        self.assertEqual([], b.getTags())
        self.assertNotIn("tags", b.__dict__())

    def testDerivedTagsAreNotStored(self):
        # a tag that was read off the band plan must not be frozen into the file
        b = self._bookmark()
        self.assertEqual([], b.getTags())
        self.assertNotIn("tags", b.__dict__())
        self.assertEqual(["GMRS"], b.tagsForPage(2))

    def testPageAlwaysGetsATag(self):
        # the page groups by tag, so every bookmark it is sent has at least one
        for b in [self._bookmark(), self._bookmark(tags=["Mine"]), self._bookmark(frequency=999000000)]:
            self.assertTrue(len(b.forPage(2)["tags"]) >= 1)

    def testOnlyListsAreTags(self):
        self.assertEqual([], self._bookmark(tags="Business").getTags())
