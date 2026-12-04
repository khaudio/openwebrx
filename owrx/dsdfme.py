"""
What the receiver needs to know about DSD-FME (https://github.com/lwvmobile/dsd-fme), an external
decoder for digital voice: the modes it is used for, how to read what it prints, how to turn its
audio into one channel, and the other end of the connection it tunes its receiver over.

Nothing in here needs the DSP library, so that it can be tested without one.
"""

from array import array
from threading import Thread
import re
import socket
import sys

import logging

logger = logging.getLogger(__name__)


class DsdFmeMode:
    def __init__(self, options, channels):
        # what selects the decoder on the command line of dsd-fme
        self.options = options
        # how many channels of audio dsd-fme puts out for it: two for what has two time slots
        self.channels = channels


MODES = {
    # P25 phase 1 control and voice channels, phase 2 voice channels, and DMR
    "dsdp25": DsdFmeMode(["-ft"], 2),
    # the same, for transmitters that use a phase modulation (CQPSK, LSM), as simulcast systems do.
    # The choice of modulation has to come after the choice of decoder, which resets it.
    "dsdp25q": DsdFmeMode(["-ft", "-mq"], 2),
    "dsddmr": DsdFmeMode(["-fs"], 2),
    "dsdnxdn48": DsdFmeMode(["-fi"], 1),
    "dsdnxdn96": DsdFmeMode(["-fn"], 1),
}

# what dsd-fme is given, and what it gives
INPUT_RATE = 48000
OUTPUT_RATE = 8000


def command(mode: str, rigPort: int = None):
    result = ["dsd-fme"] + MODES[mode].options + ["-i", "-", "-s", str(INPUT_RATE), "-o", "-"]
    if rigPort is not None:
        # follow calls to the channels they are given, by tuning over this connection
        result += ["-T", "-U", str(rigPort)]
    return result


class Mixdown:
    """
    Turns the two channels dsd-fme puts out for some modes into one. The two are the two time slots
    of a channel. A call that has no slots is on both of them, and is passed on as it is; two calls
    at the same time are mixed.
    """

    def __init__(self, channels: int):
        self.channels = channels
        self.retained = bytes()

    def process(self, data: bytes) -> bytes:
        if self.channels == 1:
            return data
        data = self.retained + data
        # whole frames only: two samples of two bytes
        usable = len(data) - len(data) % 4
        self.retained = data[usable:]
        samples = array("h", data[:usable])
        if sys.byteorder != "little":
            samples.byteswap()
        left = samples[0::2]
        right = samples[1::2]
        for i in range(len(left)):
            if left[i] != right[i]:
                left[i] = max(-32768, min(32767, left[i] + right[i]))
        if sys.byteorder != "little":
            left.byteswap()
        return left.tobytes()


class CallParser:
    """
    Reads what dsd-fme prints. Of all it prints, two things are used:

    - "Sync: ..." lines, which say what kind of signal it has found, or that it has lost it
    - "OWRX CALL <slot> <system> TGT: ...; SRC: ...; ..." and "OWRX END <slot>", which say who is
      talking. These come from a patch this repository applies to dsd-fme (external/patches/dsd-fme);
      what follows the slot is the text dsd-fme composes for its own list of calls, which has the
      same form for every system.

    parse() returns what the page should be told, or None if a line changes nothing.
    """

    syncRegex = re.compile(r"Sync: (no sync|[+-]?\S+)")
    callRegex = re.compile(r"^OWRX CALL (\d) (.+?) (?:[A-Z]+: .*)$")
    endRegex = re.compile(r"^OWRX END (\d)")
    targetRegex = re.compile(r"\bTGT: (.*?)(?:;| SRC:)")
    sourceRegex = re.compile(r"\bSRC: (.*?)(?:;| CAN:|\s*$)")
    fieldRegexes = {
        "nac": re.compile(r"\bNAC: ([0-9A-Fa-f]+);"),
        "colorcode": re.compile(r"\bCC: (\d+);"),
        "ran": re.compile(r"\bRAN: (\d+);"),
        "targetname": re.compile(r"\bTName: (.*?); Mode:"),
        "sourcename": re.compile(r"\bSName: (.*?); Mode:"),
    }

    def __init__(self):
        self.signal = None

    def parse(self, line: str):
        line = line.strip()
        if line.startswith("OWRX "):
            return self._parseCall(line)
        match = self.syncRegex.search(line)
        if match:
            signal = None if match.group(1) == "no sync" else match.group(1).lstrip("+-")
            if signal != self.signal:
                self.signal = signal
                return {"protocol": "DSD", "signal": signal}
        return None

    def _parseCall(self, line: str):
        match = self.endRegex.match(line)
        if match:
            return {"protocol": "DSD", "slot": int(match.group(1)) - 1, "sync": None}
        match = self.callRegex.match(line)
        if not match:
            return None
        meta = {
            "protocol": "DSD",
            "slot": int(match.group(1)) - 1,
            "sync": "voice",
            "system": match.group(2),
            "type": "direct" if self._has(line, "Private;") else "group" if self._has(line, "Group;") else None,
            "encrypted": self._has(line, "ENC;") or self._has(line, "ALG: "),
            "emergency": self._has(line, "Emergency;"),
        }
        for key, regex in (("target", self.targetRegex), ("source", self.sourceRegex)):
            found = regex.search(line)
            if found:
                meta[key] = self._identity(found.group(1))
        for key, regex in self.fieldRegexes.items():
            found = regex.search(line)
            if found and found.group(1).strip():
                meta[key] = found.group(1).strip()
        return meta

    @staticmethod
    def _has(line: str, word: str) -> bool:
        # as a word of its own, not as the end of another
        return re.search(r"(?:^|\s)" + re.escape(word), line) is not None

    @staticmethod
    def _identity(text: str) -> str:
        # numbers are printed with leading zeros; names are not numbers
        text = text.strip()
        return text.lstrip("0") or "0" if text.isdigit() else text


class RigControlEndpoint:
    """
    dsd-fme follows a call by telling the receiver it gets its signal from to tune to the channel the
    call is on. It does that over a network connection, in the protocol of hamlib's rigctld, of which
    it uses a handful of commands. This is the other end of that connection, for one decoder.

    getFrequency() has to return the frequency the decoder is listening to, in Hz. setFrequency(hz)
    has to tune it, and to return False if it cannot.
    """

    def __init__(self, getFrequency, setFrequency):
        self.getFrequency = getFrequency
        self.setFrequency = setFrequency
        self.connection = None
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # this machine only, and whatever port is free
        self.socket.bind(("127.0.0.1", 0))
        self.socket.listen(1)
        self.port = self.socket.getsockname()[1]
        Thread(target=self._serve, name="dsdfme-rigctl", daemon=True).start()

    def stop(self):
        for s in (self.connection, self.socket):
            if s is not None:
                try:
                    # closing alone does not wake a thread that waits on it
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    s.close()
                except OSError:
                    pass
        self.connection = None
        self.socket = None

    def _serve(self):
        listener = self.socket
        try:
            # one decoder, one connection
            self.connection, _ = listener.accept()
        except OSError:
            return
        connection = self.connection
        retained = b""
        while True:
            try:
                data = connection.recv(1024)
            except OSError:
                break
            if not data:
                break
            retained += data
            *lines, retained = retained.split(b"\n")
            for line in lines:
                try:
                    connection.sendall(self.handle(line.decode("ascii", errors="replace")).encode("ascii"))
                except OSError:
                    return

    def handle(self, line: str) -> str:
        """The answer to one command. dsd-fme reads exactly one answer for each."""
        parts = line.split()
        if not parts:
            return "RPRT 1\n"
        command = parts[0].lstrip("\\")
        try:
            if command in ("f", "get_freq"):
                frequency = self.getFrequency()
                return "RPRT 1\n" if frequency is None else "{}\n".format(int(frequency))
            if command in ("F", "set_freq") and len(parts) > 1:
                return "RPRT 0\n" if self.setFrequency(int(float(parts[1]))) else "RPRT 1\n"
            if command in ("M", "set_mode"):
                # the receiver has its own idea of the bandwidth that goes with the mode
                return "RPRT 0\n"
            if command in ("l", "get_level"):
                # there is no level to report in the unit asked for. A zero is read as "none".
                return "0\n"
            if command in ("L", "set_level"):
                return "RPRT 0\n"
        except ValueError:
            pass
        except Exception:
            logger.exception("error while handling the tuning command \"%s\"", line)
        return "RPRT 1\n"
