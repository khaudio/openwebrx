from unittest import TestCase
import json
import os
import tempfile

from owrx.zones import MODES, BUDGET, parseMode, parseFrequency, formatMHz, clean, importText, exportCsv, \
    candidates, inBand, afford, summary, switchedOn, parseMix, structure, Zones


def zone(name, channels, **more):
    return dict({"name": name, "channels": [
        {"name": c[1] if len(c) > 1 else "", "frequency": c[0], "mode": c[2] if len(c) > 2 else "fm"} for c in channels
    ]}, **more)


class ParsingTest(TestCase):
    def testFrequenciesAsListsOfChannelsWriteThem(self):
        self.assertEqual(parseFrequency("462.5625"), 462562500)
        self.assertEqual(parseFrequency(" 769.24375 "), 769243750)
        self.assertEqual(parseFrequency("162.4 MHz"), 162400000)
        self.assertEqual(parseFrequency("146520 kHz"), 146520000)
        self.assertEqual(parseFrequency("1.2 GHz"), 1200000000)
        self.assertEqual(parseFrequency("462562500"), 462562500)
        self.assertEqual(parseFrequency("27185"), 27185000)
        self.assertEqual(parseFrequency("462,5625"), 462562500)
        self.assertEqual(parseFrequency("462,562,500"), 462562500)
        self.assertEqual(parseFrequency(462562500), 462562500)

    def testWhatIsNoFrequency(self):
        for text in ["", "Ch 1", "462.56.25", "-5", "0", "0.001", "99999 MHz", None, True, "1e3"]:
            self.assertIsNone(parseFrequency(text), text)

    def testFrequenciesAreShownAsTheyAreWritten(self):
        self.assertEqual(formatMHz(462562500), "462.5625")
        self.assertEqual(formatMHz(162400000), "162.400")
        self.assertEqual(formatMHz(769243750), "769.24375")
        self.assertEqual(formatMHz(121500000), "121.500")
        self.assertEqual(parseFrequency(formatMHz(853987500)), 853987500)

    def testModesByTheNamesOtherProgramsHaveForThem(self):
        self.assertEqual(parseMode("FM"), "fm")
        self.assertEqual(parseMode("NFM"), "fm")
        self.assertEqual(parseMode("FMN"), "fm")
        self.assertEqual(parseMode("am"), "am")
        self.assertEqual(parseMode("P25"), "p25")
        self.assertEqual(parseMode("P25 Phase II"), "p25p2")
        self.assertEqual(parseMode("P25 Phase 2"), "p25p2")
        self.assertEqual(parseMode("p25 qpsk"), "p25q")
        self.assertEqual(parseMode("DMR"), "dmr")
        self.assertEqual(parseMode("D-Digital"), "dmr")
        self.assertEqual(parseMode("A-Analog"), "fm")
        self.assertEqual(parseMode("NXDN"), "nxdn48")
        self.assertEqual(parseMode("NXDN96"), "nxdn96")
        for text in ["", "USB", "WFM", "DV", "D-STAR", None]:
            self.assertIsNone(parseMode(text), text)

    def testEveryModeIsFoundByItsOwnName(self):
        for key, mode in MODES.items():
            self.assertEqual(parseMode(mode.name), key)
            self.assertEqual(parseMode(key), key)


class CleanTest(TestCase):
    def testWhatAPageSendsBecomesWhatIsStored(self):
        zones, errors = clean([{"name": "  GMRS ", "on": True, "channels": [
            {"name": "Ch 1", "frequency": "462.5625", "mode": "fm", "comment": " calling ", "tone": ""},
            {"name": "", "frequency": 462587500, "mode": "FM"},
        ]}])
        self.assertEqual(errors, [])
        self.assertEqual(zones, [{"id": "gmrs", "name": "GMRS", "on": True, "channels": [
            {"name": "Ch 1", "frequency": 462562500, "mode": "fm", "comment": "calling"},
            {"name": "", "frequency": 462587500, "mode": "fm"},
        ]}])

    def testAZoneKeepsWhatItIsRememberedByWhenItIsRenamed(self):
        zones, _ = clean([{"id": "gmrs", "name": "Handhelds", "channels": []}])
        self.assertEqual(zones[0]["id"], "gmrs")

    def testNoTwoZonesAreRememberedByTheSame(self):
        zones, errors = clean([{"name": "A B", "channels": []}, {"name": "A-B", "channels": []},
                               {"id": "a-b", "name": "C", "channels": []}])
        self.assertEqual(errors, [])
        self.assertEqual(len({z["id"] for z in zones}), 3)

    def testWhatIsWrongIsSaidWithWhereItIs(self):
        _, errors = clean([
            {"name": "One", "channels": [{"frequency": "x", "mode": "fm"}, {"frequency": "462.5625", "mode": "usb"}]},
            {"name": "one", "channels": []},
            {"name": "", "channels": []},
        ])
        where = [(e["zone"], e["channel"], e["field"]) for e in errors]
        self.assertEqual(where, [(0, 0, "frequency"), (0, 1, "mode"), (1, None, "name"), (2, None, "name")])

    def testAFrequencyIsInAZoneOnce(self):
        # two modes on one frequency cannot be told apart by how strong the signal is
        _, errors = clean([zone("CB", [(27185000, "19", "am"), (27185000, "19 FM", "fm")])])
        self.assertEqual([(e["channel"], e["field"]) for e in errors], [(1, "frequency")])
        self.assertIn("27.185", errors[0]["message"])

    def testTheNumbersOfAP25System(self):
        zones, errors = clean([{"name": "Site", "system": "BEE00 123 456", "channels": []}])
        self.assertEqual(errors, [])
        self.assertEqual(zones[0]["system"], "BEE00 123 456")
        _, errors = clean([{"name": "Site", "system": "123", "channels": []}])
        self.assertEqual([e["field"] for e in errors], ["system"])

    def testTextIsOneLineOfPlainText(self):
        zones, _ = clean([{"name": "A\x1b[31m\nB", "channels": [{"name": "x" * 100, "frequency": "1", "mode": "am"}]}])
        self.assertEqual(zones[0]["name"], "A [31m B")
        self.assertEqual(len(zones[0]["channels"][0]["name"]), 40)

    def testHowLoudAChannelIsAndHowEasilyItOpens(self):
        zones, errors = clean([{"name": "A", "channels": [
            {"frequency": "462.5625", "mode": "fm", "level": "-6 dB", "squelch": 3},
            {"frequency": "462.5875", "mode": "fm", "level": 0, "squelch": ""},
        ]}])
        self.assertEqual(errors, [])
        self.assertEqual(zones[0]["channels"], [
            {"name": "", "frequency": 462562500, "mode": "fm", "level": -6.0, "squelch": 3.0},
            {"name": "", "frequency": 462587500, "mode": "fm"},
        ])
        _, errors = clean([{"name": "A", "channels": [
            {"frequency": "462.5625", "mode": "fm", "level": "loud"}, {"frequency": "462.5875", "mode": "fm", "squelch": 99},
        ]}])
        self.assertEqual([(e["channel"], e["field"]) for e in errors], [(0, "level"), (1, "squelch")])

    def testWhatIsNoListOfZones(self):
        for data in [None, {}, "zones", 5]:
            self.assertTrue(clean(data)[1])
        self.assertTrue(clean(["zone"])[1])
        self.assertTrue(clean([{"name": "A", "channels": "none"}])[1])


CHIRP = """Location,Name,Frequency,Duplex,Offset,Tone,rToneFreq,cToneFreq,DtcsCode,DtcsPolarity,RxDtcsCode,CrossMode,Mode,TStep,Skip,Power,Comment,URCALL,RPT1CALL,RPT2CALL,DVCODE
0,Calling,146.520000,,0.600000,,88.5,88.5,023,NN,023,Tone->Tone,FM,5.00,,50W,National simplex,,,,
1,Repeater,146.940000,-,0.600000,Tone,100.0,88.5,023,NN,023,Tone->Tone,FM,5.00,,50W,"North, linked",,,,
2,Club,444.100000,+,5.000000,TSQL,88.5,100.0,023,NN,023,Tone->Tone,NFM,5.00,,50W,,,,,
3,Digital,442.500000,+,5.000000,DTCS,88.5,88.5,023,NN,047,Tone->Tone,DMR,5.00,,50W,,,,,
4,Dstar,145.150000,-,0.600000,,88.5,88.5,023,NN,023,Tone->Tone,DV,5.00,,50W,,,,,
5,Tower,118.300000,,0.000000,,88.5,88.5,023,NN,023,Tone->Tone,AM,5.00,,50W,,,,,
"""

RADIOREFERENCE = '''"Frequency Output","Frequency Input","FCC Callsign","Agency/Category","Description","Alpha Tag","PL Output Tone","PL Input Tone","Mode","Class Station Code","Tag"
"155.25000","0.00000","WXYZ123","Fire","Fire Dispatch","FD Disp","127.3 PL","","FMN","BM","Fire Dispatch"
"453.10000","458.10000","WXYZ456","Schools","Bus Barn","Buses","CC 1","","DMR","FB2","Schools"
"460.50000","465.50000","WXYZ789","Schools","Security","Security","","","D-STAR","FB2","Schools"
'''


class ImportTest(TestCase):
    def testAFileFromChirp(self):
        result = importText(CHIRP)
        self.assertEqual(result["format"], "table")
        self.assertEqual(result["columns"]["frequency"], "Frequency")
        channels = result["zones"][0]["channels"]
        self.assertIsNone(result["zones"][0]["name"])
        self.assertEqual([c["name"] for c in channels], ["Calling", "Repeater", "Club", "Digital", "Tower"])
        self.assertEqual([c["frequency"] for c in channels], [146520000, 146940000, 444100000, 442500000, 118300000])
        self.assertEqual([c["mode"] for c in channels], ["fm", "fm", "fm", "dmr", "am"])
        # only what a receiver has to hear: not the tone that is sent to a repeater
        self.assertEqual([c.get("tone") for c in channels], [None, None, "100.0", "D047", None])
        self.assertEqual(channels[1]["comment"], "North, linked")
        self.assertEqual(result["count"], 5)
        self.assertEqual([(s["line"], s["reason"]) for s in result["skipped"]],
                         [(6, "DV is not a mode a zone can listen to")])

    def testAFileFromRadioReferenceMakesAZonePerCategory(self):
        result = importText(RADIOREFERENCE)
        self.assertEqual([z["name"] for z in result["zones"]], ["Fire", "Schools"])
        fire = result["zones"][0]["channels"][0]
        self.assertEqual(fire, {"name": "FD Disp", "frequency": 155250000, "mode": "fm", "tone": "127.3 PL",
                                "comment": "Fire Dispatch"})
        self.assertEqual(result["zones"][1]["channels"][0]["mode"], "dmr")
        self.assertEqual(len(result["skipped"]), 1)

    def testOtherWaysOfWritingATable(self):
        result = importText("Freq (MHz);Description;Type\n121,5;Guard;AM\n123,45;Air to air;AM\n")
        self.assertEqual(result["zones"][0]["channels"], [
            {"name": "Guard", "frequency": 121500000, "mode": "am"},
            {"name": "Air to air", "frequency": 123450000, "mode": "am"},
        ])
        result = importText("Channel Name\tReceive Frequency\tChannel Type\nBus 1\t453.10000\tD-Digital\n")
        self.assertEqual(result["zones"][0]["channels"], [{"name": "Bus 1", "frequency": 453100000, "mode": "dmr"}])

    def testATableWithoutColumnNames(self):
        result = importText("462.5625,Ch 1,FM\n121.5,Guard,AM,emergencies\n462.5875,2\n")
        self.assertEqual(result["format"], "list")
        self.assertEqual(result["zones"][0]["channels"], [
            {"name": "Ch 1", "frequency": 462562500, "mode": "fm"},
            {"name": "Guard", "frequency": 121500000, "mode": "am", "comment": "emergencies"},
            {"name": "2", "frequency": 462587500, "mode": "fm"},
        ])

    def testAListAsPeopleTypeIt(self):
        result = importText("462.5625 Ch 1, 462.5875 Ch 2\n162.550 MHz Weather\n\n467.7125\nCh 9 467.5\n", "fm")
        self.assertEqual(result["zones"][0]["channels"], [
            {"name": "Ch 1", "frequency": 462562500, "mode": "fm"},
            {"name": "Ch 2", "frequency": 462587500, "mode": "fm"},
            {"name": "Weather", "frequency": 162550000, "mode": "fm"},
            {"name": "", "frequency": 467712500, "mode": "fm"},
        ])
        self.assertEqual([(s["line"], s["reason"]) for s in result["skipped"]], [(5, "does not begin with a frequency")])

    def testTheModeForWhatNamesNone(self):
        self.assertEqual(importText("121.5 Guard", "am")["zones"][0]["channels"][0]["mode"], "am")
        self.assertEqual(importText("Name,Frequency\nGuard,121.5", "am")["zones"][0]["channels"][0]["mode"], "am")
        self.assertEqual(importText("121.5 Guard", "nothing")["zones"][0]["channels"][0]["mode"], "fm")

    def testNothing(self):
        self.assertEqual(importText("")["count"], 0)
        self.assertEqual(importText("\n \n")["zones"], [])

    def testWhatIsWrittenOutIsReadBack(self):
        zones, errors = clean([
            {"name": "Rail, north", "channels": [
                {"name": "Road", "frequency": "160.650", "mode": "fm", "comment": 'the "main"'},
                {"name": "Yard", "frequency": "161.100", "mode": "nxdn48", "tone": "D023", "level": -6, "squelch": 2.5}]},
            {"name": "Site", "channels": [{"name": "", "frequency": "769.24375", "mode": "p25p2"}]},
        ])
        self.assertEqual(errors, [])
        text = exportCsv(zones)
        self.assertTrue(text.startswith("Zone,Name,Frequency,Mode,Tone,Comment,Level,Squelch\r\n"))
        back = importText(text)
        self.assertEqual(back["skipped"], [])
        self.assertEqual([z["name"] for z in back["zones"]], ["Rail, north", "Site"])
        self.assertEqual([z["channels"] for z in back["zones"]], [z["channels"] for z in zones])


GMRS = zone("GMRS", [(462562500, "Ch 1"), (462587500, "Ch 2"), (467562500, "Ch 8")], id="gmrs", on=True)
FRS = zone("FRS", [(462562500, "FRS 1"), (467587500, "FRS 9")], id="frs")
SITE = zone("Site", [(769243750, "", "p25p2"), (769743750, "", "p25p2")], id="site", system="BEE00 123 456")


class ListeningTest(TestCase):
    def testTheZonesThatAreOnByThemselvesForWhoeverHasNotChosen(self):
        self.assertEqual([z["id"] for z in switchedOn([GMRS, FRS, SITE])], ["gmrs"])
        self.assertEqual([z["id"] for z in switchedOn([GMRS, FRS, SITE], ["site", "frs", "gone"])], ["frs", "site"])
        self.assertEqual(switchedOn([GMRS, FRS], []), [])

    def testAChannelThatIsInTwoZonesIsListenedToOnce(self):
        channels = candidates([GMRS, FRS], ["gmrs", "frs"])
        self.assertEqual([c["frequency"] for c in channels], [462562500, 462587500, 467562500, 467587500])
        # and the first zone says what it is
        self.assertEqual([(c["name"], c["zone"]) for c in channels][0], ("Ch 1", "GMRS"))
        self.assertEqual(channels[3]["zone"], "FRS")

    def testAChannelKnowsTheSystemOfItsZone(self):
        channels = candidates([GMRS, SITE], ["gmrs", "site"])
        self.assertNotIn("system", channels[0])
        self.assertEqual(channels[-1]["system"], "BEE00 123 456")

    def testOnlyWhatTheReceiverCanDecode(self):
        channels = candidates([GMRS, SITE], ["gmrs", "site"], supported={"fm", "am"})
        self.assertEqual({c["mode"] for c in channels}, {"fm"})

    def testOnlyWhatTheSdrReceives(self):
        channels = candidates([GMRS, SITE], ["gmrs", "site"])
        here = inBand(channels, 465000000, 10000000, 10000)
        self.assertEqual([c["frequency"] for c in here], [462562500, 462587500, 467562500])
        self.assertEqual(inBand(channels, 465000000, 4000000, 10000), [])

    def testAZoneWithChannelsThatArePickedIsHeardOnThoseOnly(self):
        mix = parseMix({"picks": {"gmrs": [462587500], "site": [769743750, 1]}})
        channels = {c["frequency"]: c for c in candidates([GMRS, FRS, SITE], ["gmrs", "frs", "site"], None, mix)}
        self.assertEqual([f for f, c in channels.items() if c["heard"]], [462587500, 467587500, 769743750])
        self.assertTrue(channels[462587500]["picked"])
        self.assertFalse(channels[462562500]["picked"])
        # a zone in which nothing is picked is heard as it was
        self.assertTrue(channels[467587500]["heard"])
        # an analog channel that is not heard still runs, so that it shows when somebody is on it;
        # a decoder is only run for what is heard
        self.assertTrue(channels[462562500]["run"])
        self.assertEqual([c["run"] for c in channels.values() if c["mode"] == "p25p2"], [False, True])
        # picks of a channel that is not in the zone do not make the zone go quiet
        mix = parseMix({"picks": {"gmrs": [123]}})
        self.assertTrue(all(c["heard"] for c in candidates([GMRS], ["gmrs"], None, mix)))

    def testAChannelThatIsMutedIsNotHeardAndGoesOn(self):
        mix = parseMix({"mutes": [462562500, 769243750]})
        channels = {c["frequency"]: c for c in candidates([GMRS, SITE], ["gmrs", "site"], None, mix)}
        self.assertEqual((channels[462562500]["muted"], channels[462562500]["heard"]), (True, False))
        # its decoder keeps running: it is to be heard again at a touch
        self.assertTrue(channels[769243750]["run"])
        self.assertFalse(channels[769243750]["heard"])

    def testWhatTheListenerSetsForAChannelGoesBeforeWhatItsZoneSays(self):
        zones, _ = clean([{"name": "A", "channels": [
            {"frequency": "462.5625", "mode": "fm", "level": -6, "squelch": 3}, {"frequency": "462.5875", "mode": "fm"}]}])
        plain = candidates(zones, ["a"])
        self.assertEqual([(c["level"], c["squelch"], c["open"]) for c in plain], [(-6.0, 3.0, False), (0.0, 0.0, False)])
        mix = parseMix({"levels": {"462562500": 2}, "squelch": {"462587500": -4}, "open": [462587500]})
        mine = candidates(zones, ["a"], None, mix)
        self.assertEqual([(c["level"], c["squelch"], c["open"]) for c in mine], [(2.0, 3.0, False), (0.0, -4.0, True)])

    def testOnlyWhatMakesSenseIsTakenFromAPage(self):
        mix = parseMix('{"margin": 99, "hold": -1, "limit": null, "auto": "yes", "meters": true, "picks": {"a": "all", "b": [1.5, true, 7]},'
                       ' "mutes": [3, "4"], "levels": {"5": 100, "x": 1, "6": "loud"}, "squelch": [], "more": 1}')
        self.assertEqual(mix, {"margin": 40.0, "hold": 0.0, "limit": None, "auto": True, "meters": True,
                               "picks": {"b": {7}}, "mutes": {3}, "open": set(), "levels": {5: 12.0}, "squelch": {}})
        for nothing in [None, "", "{", "[]", "5", 5]:
            self.assertEqual(parseMix(nothing)["margin"], 8.0)
            self.assertEqual(parseMix(nothing)["limit"], -3.0)

    def testWhatABankHasToBeBuiltAnewFor(self):
        before = structure(candidates([GMRS, SITE], ["gmrs", "site"]))
        # how loud, how easily, muted or not: told to the bank that is there
        mix = parseMix({"mutes": [462562500], "levels": {"462587500": -3}, "margin": 5, "picks": {"gmrs": [462587500]}})
        self.assertEqual(structure(candidates([GMRS, SITE], ["gmrs", "site"], None, mix)), before)
        # a decoder more or less: built anew
        mix = parseMix({"picks": {"site": [769743750]}})
        self.assertNotEqual(structure(candidates([GMRS, SITE], ["gmrs", "site"], None, mix)), before)

    def testAChannelNothingIsDoneWithCostsNothing(self):
        digital = [{"frequency": 851000000 + n * 12500, "mode": "p25p2", "run": n < 2} for n in range(12)]
        taken, left = afford(digital)
        self.assertEqual((len(taken), left), (12, 0))

    def testNoMoreThanAMachineCanCarry(self):
        fm = [{"frequency": 462000000 + n * 12500, "mode": "fm"} for n in range(60)]
        taken, left = afford(fm)
        self.assertEqual((len(taken), left), (BUDGET, 12))
        digital = [{"frequency": 770000000 + n * 12500, "mode": "p25p2"} for n in range(10)]
        taken, left = afford(digital)
        self.assertEqual((len(taken), left), (8, 2))
        # a digital channel takes the room of several analog ones, and what still fits is taken
        taken, left = afford(digital[:7] + fm[:10])
        self.assertEqual([c["mode"] for c in taken].count("fm"), 6)
        self.assertEqual(left, 4)

    def testWhatAPageIsToldAboutTheZones(self):
        self.assertEqual(summary([GMRS, SITE], 465000000, 10000000, 10000), [
            {"id": "gmrs", "name": "GMRS", "on": True, "channels": 3, "here": 3},
            {"id": "site", "name": "Site", "on": False, "channels": 2, "here": 0},
        ])
        self.assertEqual(summary([GMRS])[0]["here"], 0)


class StoreTest(TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.directory.name, "zones.json")
        self.store = Zones(self.path)

    def tearDown(self):
        self.directory.cleanup()

    def testThereAreNoZonesUntilSomebodyMakesSome(self):
        self.assertEqual(self.store.getZones(), [])

    def testWhatIsStoredIsThereForTheNextStart(self):
        zones, _ = clean([GMRS, SITE])
        self.store.setZones(zones)
        self.assertEqual(Zones(self.path).getZones(), zones)
        self.assertFalse(os.path.exists(self.path + ".partial"))

    def testWhoeverGetsTheZonesCannotChangeThem(self):
        zones, _ = clean([GMRS])
        self.store.setZones(zones)
        self.store.getZones()[0]["channels"].clear()
        self.assertEqual(len(self.store.getZones()[0]["channels"]), 3)

    def testThoseWhoAskAreToldOfAChange(self):
        told = []
        subscription = self.store.subscribe(lambda: told.append(len(self.store.getZones())))
        self.store.setZones(clean([GMRS])[0])
        self.assertEqual(told, [1])
        subscription.cancel()
        self.store.setZones([])
        self.assertEqual(told, [1])

    def testAFileThatSomebodyPutThereByHand(self):
        with open(self.path, "w") as file:
            json.dump({"zones": [{"name": "By hand", "channels": [
                {"name": "ok", "frequency": 121500000, "mode": "am"}, {"name": "bad", "frequency": "x", "mode": "am"},
            ]}]}, file)
        zones = self.store.getZones()
        self.assertEqual([z["name"] for z in zones], ["By hand"])
        self.assertEqual([c["name"] for c in zones[0]["channels"]], ["ok"])

    def testAFileThatIsNoZones(self):
        with open(self.path, "w") as file:
            file.write("{ not json")
        self.assertEqual(self.store.getZones(), [])
