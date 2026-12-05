"""
Zones: named lists of channels, kept by the receiver, that a listener switches on and off.

The word is the one two-way radios use. A zone is a list of channels, and every channel says how it
is listened to: FM, AM, or one of the digital voice modes. The mode "Zones" listens to every channel
of the zones that are switched on, as far as they lie in what the SDR receives, all at once
(csdr.chain.bank). Zones belong to no profile: wherever the receiver is, the channels that are
there are the ones that are heard.

Nothing in here needs the DSP library, so that it can be tested without one.
"""

from decimal import Decimal, InvalidOperation
import copy
import csv
import io
import json
import math
import os
import re
import threading

import logging

logger = logging.getLogger(__name__)


class ZoneMode:
    def __init__(self, name: str, cost: int, decoder: str = None, aliases=()):
        # what it is called on the pages
        self.name = name
        # what listening to a channel of it costs, in channels of FM. A digital channel has a
        # decoder of its own, a process, and is cut out of the band four times as wide.
        self.cost = cost
        # the mode of DSD-FME that decodes it; None for what the receiver demodulates itself
        self.decoder = decoder
        # what else it is called in the files of other programs
        self.aliases = aliases


# How a channel can be listened to, in the order in which the modes are offered. These are names of
# their own, not the receiver's modulations: what decodes a mode may change, what it is called
# in a list of channels should not.
MODES = {
    "fm": ZoneMode("FM", 1, aliases=("nfm", "fmn", "nbfm", "narrow fm", "fm narrow", "analog", "a analog")),
    "am": ZoneMode("AM", 1),
    "p25": ZoneMode("P25", 6, "dsdp25", ("p25p1", "p25 phase 1", "p25 phase i", "apco25", "apco 25", "p 25")),
    "p25q": ZoneMode("P25 QPSK", 6, "dsdp25q", ("p25 simulcast", "p25 lsm", "p25 cqpsk", "p25 phase 1 simulcast")),
    "p25p2": ZoneMode("P25 Phase 2", 6, "dsdp25p2", ("p25 phase ii", "p25 phase2", "p25 tdma", "p25 p2")),
    "dmr": ZoneMode("DMR", 6, "dsddmr", ("mototrbo", "trbo", "digital", "d digital", "dmr tier 2", "dmr tier ii")),
    "nxdn48": ZoneMode("NXDN48", 6, "dsdnxdn48", ("nxdn", "nxdn 48", "nxdn4800", "nxdn 4800", "nxdn 6 25")),
    "nxdn96": ZoneMode("NXDN96", 6, "dsdnxdn96", ("nxdn 96", "nxdn9600", "nxdn 9600", "nxdn 12 5")),
}

# how much may be listened to at once, in channels of FM
BUDGET = 48
# how close to the edge of what the SDR receives a channel may be, in Hz
MARGIN = 10000

MOST_ZONES = 200
MOST_CHANNELS = 1000
LONGEST_NAME = 40
LONGEST_TONE = 20
LONGEST_COMMENT = 120
LOWEST, HIGHEST = 10_000, 30_000_000_000

# What can be set for a channel at the mixer, with what it is if nobody sets it and how far it goes.
# "level" is how loud the channel is in the mix, in dB; "squelch" is how much further than the others
# it has to stand out of the noise to be heard, in dB.
CHANNEL_SETTINGS = {"level": (0.0, -30.0, 12.0), "squelch": (0.0, -10.0, 30.0)}
# And for all of what a listener hears: how far a channel has to stand out of the noise to be heard
# (dB), how long it stays open after what was on it has gone (seconds), whether the sum is turned
# down by how many are talking, and where the limiter keeps it (dB below full scale; None: no limiter).
MIX_SETTINGS = {"margin": (8.0, 0.0, 40.0), "hold": (0.0, 0.0, 5.0), "limit": (-3.0, -24.0, 0.0)}


def _plain(text) -> str:
    """Text as it is compared: small letters and digits, everything else one space."""
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def parseMode(text):
    """The mode a file or a person means: "NFM", "P25 Phase II", "p25p2". None if it is none of ours."""
    wanted = _plain(text)
    if not wanted:
        return None
    for key, mode in MODES.items():
        if wanted == key or wanted == _plain(mode.name) or wanted in mode.aliases:
            return key
    return None


_UNITS = {"hz": 1, "khz": 1_000, "mhz": 1_000_000, "ghz": 1_000_000_000}


def parseFrequency(text):
    """
    A frequency in Hz, from the way it is written in lists of channels: "462.5625", "462.5625 MHz",
    "462562500", "146520 kHz". A number without a unit is taken for what it is most likely to be:
    MHz below ten thousand, as lists of channels are written, kHz below a million, Hz from there.
    None if it is not a frequency.
    """
    if isinstance(text, bool):
        return None
    if isinstance(text, int):
        return text if LOWEST <= text <= HIGHEST else None
    match = re.match(r"^\s*([0-9][0-9.,\s]*?)\s*([kMG]?Hz)?\s*$", str(text), re.IGNORECASE)
    if not match:
        return None
    digits = match.group(1).replace(" ", "")
    if "," in digits and "." in digits:
        # 462,562,500.0
        digits = digits.replace(",", "")
    elif re.match(r"^[0-9]+,[0-9]+$", digits):
        # 462,5625, as it is written where a comma is the decimal point
        digits = digits.replace(",", ".")
    else:
        digits = digits.replace(",", "")
    try:
        value = Decimal(digits)
    except InvalidOperation:
        return None
    if match.group(2):
        value *= _UNITS[match.group(2).lower()]
    elif value < 10_000:
        value *= 1_000_000
    elif value < 1_000_000:
        value *= 1_000
    frequency = int(value.to_integral_value())
    return frequency if LOWEST <= frequency <= HIGHEST else None


def formatMHz(frequency: int) -> str:
    """462.5625, 162.400, 769.24375: as many decimals as it takes, and at least three."""
    whole, rest = divmod(int(frequency), 1_000_000)
    decimals = "{:06d}".format(rest).rstrip("0")
    return "{}.{}".format(whole, decimals.ljust(3, "0"))


def _text(value, longest: int) -> str:
    """What somebody typed, as one line of plain text."""
    text = "" if value is None else str(value)
    text = "".join(c if c.isprintable() else " " for c in text)
    return re.sub(r"\s+", " ", text).strip()[:longest]


def _number(value):
    """A number as somebody wrote it ("-6", "+3.5 dB", 4), or None."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 1) if math.isfinite(value) else None
    match = re.match(r"^\s*([+-]?[0-9]+(?:[.,][0-9]+)?)\s*(?:dB)?\s*$", str(value), re.IGNORECASE)
    return round(float(match.group(1).replace(",", ".")), 1) if match else None


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:LONGEST_NAME] or "zone"


def clean(data):
    """
    Zones as they are stored, from what a page sends: (zones, errors). Whatever is wrong is said in
    errors, each with the zone and the channel it is about by their place in the list, and nothing is
    to be stored while there are any.
    """
    from owrx.dsdfme import parseP25System

    zones = []
    errors = []

    def wrong(zone, channel, field, message):
        errors.append({"zone": zone, "channel": channel, "field": field, "message": message})

    if not isinstance(data, list):
        return [], [{"zone": None, "channel": None, "field": None, "message": "This is not a list of zones."}]
    if len(data) > MOST_ZONES:
        wrong(None, None, None, "More than {} zones.".format(MOST_ZONES))
        data = data[:MOST_ZONES]

    names = set()
    ids = set()
    for z, given in enumerate(data):
        if not isinstance(given, dict):
            wrong(z, None, None, "This is not a zone.")
            continue
        name = _text(given.get("name"), LONGEST_NAME)
        if not name:
            wrong(z, None, "name", "A zone needs a name.")
        elif name.lower() in names:
            wrong(z, None, "name", "There is another zone called {}.".format(name))
        names.add(name.lower())

        # what a page remembers a zone by: stays the same when the zone is given another name
        wanted = given.get("id")
        ident = wanted if isinstance(wanted, str) and re.match(r"^[a-z0-9-]{1,40}$", wanted) else _slug(name)
        base, n = ident, 2
        while ident in ids:
            ident = "{}-{}".format(base[:LONGEST_NAME - 4], n)
            n += 1
        ids.add(ident)

        zone = {"id": ident, "name": name, "on": bool(given.get("on")), "channels": []}
        system = _text(given.get("system"), 40)
        if system:
            if parseP25System(system) is None:
                wrong(z, None, "system",
                      "A P25 system is three numbers: WACN, system ID and NAC, like BEE00 123 456.")
            zone["system"] = system

        channels = given.get("channels")
        if channels is None:
            channels = []
        if not isinstance(channels, list):
            wrong(z, None, "channels", "These are not channels.")
            channels = []
        if len(channels) > MOST_CHANNELS:
            wrong(z, None, "channels", "More than {} channels in one zone.".format(MOST_CHANNELS))
            channels = channels[:MOST_CHANNELS]
        seen = set()
        for c, entry in enumerate(channels):
            if not isinstance(entry, dict):
                wrong(z, c, None, "This is not a channel.")
                continue
            frequency = parseFrequency(entry.get("frequency"))
            if frequency is None:
                wrong(z, c, "frequency", "This is not a frequency. Write it in MHz, like 462.5625.")
            elif frequency in seen:
                # level cannot tell two modes on one frequency apart, so it would be heard in the first only
                wrong(z, c, "frequency", "{} MHz is in this zone already.".format(formatMHz(frequency)))
            seen.add(frequency)
            mode = entry.get("mode")
            mode = mode if mode in MODES else parseMode(mode)
            if mode is None:
                wrong(z, c, "mode", "This is not a mode a channel can be listened to in.")
            channel = {"name": _text(entry.get("name"), LONGEST_NAME), "frequency": frequency, "mode": mode}
            for key, longest in (("tone", LONGEST_TONE), ("comment", LONGEST_COMMENT)):
                value = _text(entry.get(key), longest)
                if value:
                    channel[key] = value
            for key, (usual, least, most) in CHANNEL_SETTINGS.items():
                value = _number(entry.get(key))
                if value is None and _text(entry.get(key), 20):
                    wrong(z, c, key, "This is not a number of dB.")
                elif value is not None and not least <= value <= most:
                    wrong(z, c, key, "This has to be between {:g} and {:g} dB.".format(least, most))
                elif value is not None and value != usual:
                    channel[key] = value
            zone["channels"].append(channel)
        zones.append(zone)
    return zones, errors


# What a column is called in the files of other programs, by what it holds. The first that a file
# has is the one that is taken, so the surest names come first.
COLUMNS = {
    "frequency": ("frequency", "freq", "frequency output", "output frequency", "rx frequency", "receive frequency",
                  "rx freq", "frequency mhz", "freq mhz", "frequency rx", "output", "downlink"),
    "name": ("name", "alpha tag", "channel name", "alias", "label", "channel"),
    "mode": ("mode", "modulation", "channel type", "type"),
    "zone": ("zone", "group", "bank", "category", "agency category", "system"),
    "tone": ("pl output tone", "output tone", "rx tone", "ctcss decode", "ctcss", "pl", "tone"),
    "comment": ("comment", "comments", "notes", "note", "description", "tag"),
    "level": ("level", "gain", "volume"),
    "squelch": ("squelch", "squelch offset", "sql"),
}


def _delimiter(line: str):
    counts = {d: line.count(d) for d in ("\t", ";", ",")}
    best = max(counts, key=lambda d: counts[d])
    return best if counts[best] > 0 else None


def _cells(line: str, delimiter):
    if delimiter is None:
        return [line.strip()]
    try:
        return [cell.strip() for cell in next(csv.reader([line], delimiter=delimiter))]
    except (csv.Error, StopIteration):
        return [cell.strip() for cell in line.split(delimiter)]


def _chirpTone(row: dict) -> str:
    """What a receiver has to hear to open, out of the columns CHIRP has for tones."""
    kind = row.get("tone", "").strip().lower()
    if kind == "tsql":
        return row.get("ctonefreq", "").strip()
    if kind == "dtcs":
        code = (row.get("rxdtcscode") or row.get("dtcscode") or "").strip()
        return "D" + code.zfill(3) if code else ""
    # "Tone" is what is sent to a repeater, which says nothing about what comes back
    return ""


def importText(text: str, mode: str = None) -> dict:
    """
    Channels out of what somebody has pasted or a file they have: a table with a line of column names
    (as CHIRP, RadioReference and most programs for radios write them), a table without one, or a
    list as people type it ("462.5625 Ch 1, 462.5875 Ch 2", or a channel per line).

    Gives the channels by the zone the file puts them in (None where it names none), and every line
    that was left out with the reason. Nothing is stored here.
    """
    default = mode if mode in MODES else "fm"
    lines = [(n + 1, line) for n, line in enumerate(str(text).lstrip("﻿").splitlines()) if line.strip()]
    zones = {}
    order = []
    skipped = []
    result = {"format": "list", "columns": {}, "zones": [], "count": 0, "skipped": skipped}
    if not lines:
        return result

    def add(zone, channel):
        key = zone or None
        if key not in zones:
            zones[key] = []
            order.append(key)
        zones[key].append(channel)

    def skip(number, line, reason):
        skipped.append({"line": number, "text": line.strip()[:80], "reason": reason})

    delimiter = _delimiter(lines[0][1])
    head = [_plain(cell) for cell in _cells(lines[0][1], delimiter)]
    columns = {}
    for what, names in COLUMNS.items():
        for name in names:
            if name in head and head.index(name) not in columns.values():
                columns[what] = head.index(name)
                break
    # "description" is the name where a file has nothing better, and a comment where it has
    if "name" not in columns and "comment" in columns:
        columns["name"] = columns.pop("comment")

    if "frequency" in columns:
        result["format"] = "table"
        shown = _cells(lines[0][1], delimiter)
        result["columns"] = {what: shown[index] for what, index in columns.items()}
        chirp = "ctonefreq" in head or "rtonefreq" in head
        for number, line in lines[1:]:
            cells = _cells(line, delimiter)

            def cell(what):
                index = columns.get(what)
                return cells[index] if index is not None and index < len(cells) else ""

            frequency = parseFrequency(cell("frequency"))
            if frequency is None:
                # CHIRP writes a line for every memory, the empty ones included
                if cell("frequency") or cell("name"):
                    skip(number, line, "no frequency")
                continue
            given = cell("mode")
            found = parseMode(given) if given else default
            if found is None:
                skip(number, line, "{} is not a mode a zone can listen to".format(given))
                continue
            channel = {"name": _text(cell("name"), LONGEST_NAME), "frequency": frequency, "mode": found}
            tone = _chirpTone(dict(zip(head, cells))) if chirp else cell("tone")
            if _text(tone, LONGEST_TONE):
                channel["tone"] = _text(tone, LONGEST_TONE)
            if _text(cell("comment"), LONGEST_COMMENT):
                channel["comment"] = _text(cell("comment"), LONGEST_COMMENT)
            for key, (usual, least, most) in CHANNEL_SETTINGS.items():
                value = _number(cell(key))
                if value is not None and value != usual:
                    channel[key] = max(least, min(most, value))
            add(_text(cell("zone"), LONGEST_NAME), channel)
    else:
        def channelEach(parts):
            return all(parseFrequency(part.split()[0]) is not None for part in parts if part)

        split = [(number, line, _cells(line, _delimiter(line))) for number, line in lines]
        # One line that is a line of a table makes all of it a table: "462.5875,2" is channel 2 then,
        # and not two frequencies.
        table = any(len(parts) > 1 and not channelEach(parts) for _, _, parts in split)
        for number, line, parts in split:
            if len(parts) > 1 and not table:
                # several channels on a line, each a frequency and what it is called
                entries = [part for part in parts if part]
            elif len(parts) > 1:
                # a line of a table: the frequency is the first number, the mode whatever names one
                where = next((i for i, p in enumerate(parts) if parseFrequency(p) is not None), None)
                if where is None:
                    skip(number, line, "no frequency")
                    continue
                frequency = parseFrequency(parts[where])
                rest = [p for i, p in enumerate(parts) if p and i != where]
                found = next((parseMode(p) for p in rest if parseMode(p)), None)
                rest = [p for p in rest if parseMode(p) is None]
                channel = {"name": _text(rest[0] if rest else "", LONGEST_NAME), "frequency": frequency,
                           "mode": found or default}
                if len(rest) > 1 and _text(rest[1], LONGEST_COMMENT):
                    channel["comment"] = _text(rest[1], LONGEST_COMMENT)
                add(None, channel)
                continue
            else:
                entries = [line.strip()]
            for entry in entries:
                words = entry.split()
                frequency = parseFrequency(words[0])
                if frequency is None:
                    skip(number, entry, "does not begin with a frequency")
                    continue
                name = " ".join(words[1:])
                # "462.5625 MHz Ch 1"
                if len(words) > 1 and words[1].lower() in _UNITS:
                    frequency = parseFrequency(" ".join(words[:2])) or frequency
                    name = " ".join(words[2:])
                add(None, {"name": _text(name, LONGEST_NAME), "frequency": frequency, "mode": default})

    result["zones"] = [{"name": key, "channels": zones[key]} for key in order]
    result["count"] = sum(len(zones[key]) for key in order)
    return result


def exportCsv(zones: list) -> str:
    """Zones as a table that importText reads back, and that programs for radios can take."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(["Zone", "Name", "Frequency", "Mode", "Tone", "Comment", "Level", "Squelch"])
    for zone in zones:
        for channel in zone["channels"]:
            writer.writerow([
                zone["name"], channel.get("name", ""), formatMHz(channel["frequency"]),
                MODES[channel["mode"]].name, channel.get("tone", ""), channel.get("comment", ""),
                "{:g}".format(channel["level"]) if "level" in channel else "",
                "{:g}".format(channel["squelch"]) if "squelch" in channel else "",
            ])
    return out.getvalue()


def switchedOn(zones: list, selected=None) -> list:
    """The zones a listener has switched on, or, if they have not chosen, the ones that are on by themselves."""
    if selected is None:
        return [zone for zone in zones if zone.get("on")]
    wanted = list(selected)
    return [zone for zone in zones if zone["id"] in wanted]


def parseMix(text) -> dict:
    """
    What a listener has set for what they hear, from what their page sends, with everything in it
    that is not what it should be left out or put within its limits. Nothing a page can send here
    makes more than a mix: which channels of the zones are heard, how loud, and how easily.

      picks    {zone: [frequency, ...]}  the channels of a zone that are picked: only those are heard
      mutes    [frequency, ...]          channels that are not heard for now
      open     [frequency, ...]          channels that are heard whether somebody is on them or not
      levels   {frequency: dB}           how loud a channel is in the mix, where the zone's own is not wanted
      squelch  {frequency: dB}           how much further it has to stand out, likewise
      margin, hold, auto, limit          see MIX_SETTINGS
      meters   whether the page shows meters, and wants to be told what they show
    """
    mix = {key: usual for key, (usual, _, _) in MIX_SETTINGS.items()}
    mix.update(auto=True, meters=False, picks={}, mutes=set(), open=set(), levels={}, squelch={})
    try:
        given = json.loads(text) if isinstance(text, str) else text
    except ValueError:
        given = None
    if not isinstance(given, dict):
        return mix

    def frequencies(value):
        if not isinstance(value, list):
            return set()
        return {f for f in value[:MOST_CHANNELS] if isinstance(f, int) and not isinstance(f, bool)}

    for key, (usual, least, most) in MIX_SETTINGS.items():
        value = given.get(key)
        if key == "limit" and key in given and value is None:
            mix[key] = None
        elif isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
            mix[key] = max(least, min(most, float(value)))
    for key in ("auto", "meters"):
        if isinstance(given.get(key), bool):
            mix[key] = given[key]
    if isinstance(given.get("picks"), dict):
        for zone, picked in list(given["picks"].items())[:MOST_ZONES]:
            if isinstance(zone, str) and frequencies(picked):
                mix["picks"][zone] = frequencies(picked)
    mix["mutes"] = frequencies(given.get("mutes"))
    mix["open"] = frequencies(given.get("open"))
    for key, (usual, least, most) in CHANNEL_SETTINGS.items():
        target = "levels" if key == "level" else key
        if isinstance(given.get(target), dict):
            for frequency, value in list(given[target].items())[:MOST_CHANNELS]:
                try:
                    frequency = int(frequency)
                except (TypeError, ValueError):
                    continue
                if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                    mix[target][frequency] = max(least, min(most, float(value)))
    return mix


def candidates(zones: list, selected=None, supported=None, mix: dict = None) -> list:
    """
    The channels of the zones that are switched on, in the order of the zones, each frequency once:
    a channel that is in two zones is listened to once, and where two zones want the same frequency
    in different modes, the first has it. With `supported`, only channels in those modes.

    With what the listener has set (`mix`), each channel says what that makes of it:
      heard    whether it is in what the listener hears: a zone with channels that are picked is
               heard on those only, and a channel that is muted not at all
      run      whether anything is done with it. A decoder is only run for a channel that is picked,
               or in a zone where none is; an analog channel always, so that it can be seen when
               somebody is on it.
    """
    mix = mix if mix is not None else parseMix(None)
    seen = set()
    result = []
    for zone in switchedOn(zones, selected):
        picks = mix["picks"].get(zone["id"], set()) & {channel["frequency"] for channel in zone["channels"]}
        for channel in zone["channels"]:
            frequency = channel["frequency"]
            if frequency in seen:
                continue
            if supported is not None and channel["mode"] not in supported:
                continue
            seen.add(frequency)
            entry = dict(channel, zone=zone["name"], id=zone["id"])
            if zone.get("system"):
                entry["system"] = zone["system"]
            entry["picked"] = frequency in picks
            wanted = not picks or frequency in picks
            entry["muted"] = frequency in mix["mutes"]
            entry["heard"] = wanted and not entry["muted"]
            entry["run"] = wanted or MODES[channel["mode"]].decoder is None
            entry["open"] = frequency in mix["open"]
            entry["level"] = mix["levels"].get(frequency, channel.get("level", 0.0))
            entry["squelch"] = mix["squelch"].get(frequency, channel.get("squelch", 0.0))
            result.append(entry)
    return result


def structure(channels: list) -> list:
    """What of a list of channels a bank has to be built anew for when it changes: the rest it can be told."""
    return [(c["frequency"], c["mode"], c.get("system"), c.get("run", True)) for c in channels]


def inBand(channels: list, center: int, rate: int, margin: int = 0) -> list:
    return [c for c in channels if abs(c["frequency"] - center) <= rate / 2 - margin]


def afford(channels: list, budget: int = BUDGET):
    """
    As many of the channels, from the first, as can be listened to at once, and how many are left out.
    A channel that nothing is done with costs nothing.
    """
    taken = []
    spent = 0
    for channel in channels:
        cost = MODES[channel["mode"]].cost if channel.get("run", True) else 0
        if spent + cost > budget:
            continue
        spent += cost
        taken.append(channel)
    return taken, len(channels) - len(taken)


def summary(zones: list, center: int = None, rate: int = None, margin: int = 0) -> list:
    """What a receiver page is told about the zones: which there are, and how much of each is in the band."""
    result = []
    for zone in zones:
        here = len(inBand(zone["channels"], center, rate, margin)) if center is not None and rate else 0
        result.append({"id": zone["id"], "name": zone["name"], "on": bool(zone.get("on")),
                       "channels": len(zone["channels"]), "here": here})
    return result


class ZoneSubscription:
    def __init__(self, zones, subscriber):
        self.zones = zones
        self.subscriber = subscriber

    def cancel(self):
        self.zones._unsubscribe(self)


class Zones:
    """The zones of this receiver, in a file next to its settings."""

    sharedInstance = None
    creationLock = threading.Lock()

    @staticmethod
    def getSharedInstance():
        with Zones.creationLock:
            if Zones.sharedInstance is None:
                Zones.sharedInstance = Zones()
        return Zones.sharedInstance

    def __init__(self, path: str = None):
        self.path = path
        self.lock = threading.Lock()
        self.zones = []
        self.modified = None
        self.subscriptions = []

    def _path(self) -> str:
        if self.path is None:
            from owrx.config.core import CoreConfig
            self.path = "{}/zones.json".format(CoreConfig().get_data_directory())
        return self.path

    def _refresh(self):
        # somebody may have put another file there by hand
        try:
            modified = os.path.getmtime(self._path())
        except OSError:
            modified = None
        if modified == self.modified:
            return
        self.modified = modified
        if modified is None:
            self.zones = []
            return
        try:
            with open(self._path(), "r", encoding="utf-8") as file:
                stored = json.load(file)
            zones, errors = clean(stored["zones"] if isinstance(stored, dict) else stored)
            for error in errors:
                logger.warning("in the file of zones: %s", error["message"])
            # what is wrong with one channel does not take the others away
            for zone in zones:
                zone["channels"] = [c for c in zone["channels"] if c["frequency"] is not None and c["mode"] is not None]
            self.zones = [zone for zone in zones if zone["name"]]
        except (OSError, ValueError, KeyError, TypeError) as e:
            logger.error("could not read the zones from %s: %s", self._path(), e)
            self.zones = []

    def getZones(self) -> list:
        with self.lock:
            self._refresh()
            return copy.deepcopy(self.zones)

    def setZones(self, zones: list) -> None:
        """Stores zones that `clean` has found nothing wrong with."""
        with self.lock:
            path = self._path()
            partial = path + ".partial"
            # not straight into the file: half a file is no zones at all
            with open(partial, "w", encoding="utf-8") as file:
                json.dump({"version": 1, "zones": zones}, file, indent=1)
            os.replace(partial, path)
            self.zones = copy.deepcopy(zones)
            self.modified = os.path.getmtime(path)
            subscriptions = list(self.subscriptions)
        for subscription in subscriptions:
            try:
                subscription.subscriber()
            except Exception:
                logger.exception("error while telling of changed zones")

    def subscribe(self, subscriber) -> ZoneSubscription:
        subscription = ZoneSubscription(self, subscriber)
        with self.lock:
            self.subscriptions.append(subscription)
        return subscription

    def _unsubscribe(self, subscription) -> None:
        with self.lock:
            if subscription in self.subscriptions:
                self.subscriptions.remove(subscription)
