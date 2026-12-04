from csdr.module import PopenModule, ThreadModule
from pycsdr.types import Format
from pycsdr.modules import Writer
from owrx.config.core import CoreConfig
from owrx.dsdfme import CallParser, Mixdown, PhaseStep, RigControlEndpoint, MODES, command
from subprocess import Popen, PIPE, TimeoutExpired
from threading import Thread
import io
import pickle
import tempfile

import logging

logger = logging.getLogger(__name__)


class PhaseStepModule(ThreadModule):
    """The change of phase per symbol of the channel, for dsd-fme to decode. See PhaseStep."""

    def __init__(self, delay: int):
        self.step = PhaseStep(delay)
        super().__init__()

    def getInputFormat(self) -> Format:
        return Format.COMPLEX_FLOAT

    def getOutputFormat(self) -> Format:
        return Format.SHORT

    def run(self):
        while self.doRun:
            data = self.reader.read()
            if data is None:
                break
            result = self.step.process(data.tobytes())
            if result:
                self.writer.write(result)


class DsdFmeModule(PopenModule):
    """
    Runs dsd-fme: demodulated FM goes in, decoded voice comes out. What it prints about the calls it
    decodes is passed on as metadata, and where it wants to be tuned to is passed on to whoever set
    themselves up as its tuner.
    """

    def __init__(self, mode: str, system: str = None):
        self.mode = mode
        self.system = system
        self.metawriter = None
        self.parser = CallParser()
        self.mixdown = Mixdown(MODES[mode].channels)
        self.dialFrequency = None
        self.tuner = None
        self.rigControl = None
        self.callListener = None
        self.feeder = None
        super().__init__()

    def getInputFormat(self) -> Format:
        return Format.SHORT

    def getOutputFormat(self) -> Format:
        return Format.SHORT

    def getCommand(self):
        return command(self.mode, self.rigControl.port if self.rigControl is not None else None, self.system)

    def _getProcess(self):
        if MODES[self.mode].follow:
            # the connection has to be there before dsd-fme looks for it, which it does once, as it starts
            self.rigControl = RigControlEndpoint(self._getFrequency, self._setFrequency)
        return Popen(
            self.getCommand(),
            stdin=PIPE,
            stdout=PIPE,
            stderr=PIPE,
            # nothing held back on the way in or out. It also keeps Python from complaining, when it
            # cleans up, that it could not write what it still held for a decoder that is gone.
            bufsize=0,
            # it keeps its files where it is started
            cwd=self._workingDirectory(),
        )

    @staticmethod
    def _workingDirectory():
        try:
            return CoreConfig().get_temporary_directory()
        except Exception:
            # no receiver around us that has been set up, as when this is tested
            return tempfile.gettempdir()

    def start(self):
        self.process = self._getProcess()
        # resume in case the reader has been stop()ed before
        self.reader.resume()
        process = self.process
        self.feeder = Thread(target=self.pump(self.reader.read, process.stdin.write))
        self.feeder.start()
        Thread(target=self._readAudio, args=(process, self.writer)).start()
        Thread(target=self._readMessages, args=(process,)).start()

    def stop(self):
        if self.rigControl is not None:
            self.rigControl.stop()
            self.rigControl = None
        process, self.process = self.process, None
        feeder, self.feeder = self.feeder, None
        if self.reader is not None:
            self.reader.stop()
        if feeder is not None:
            # nobody writes to the decoder any more when its input is closed
            feeder.join(1)
        if process is not None:
            # dsd-fme takes a request to terminate for a wish to finish what it reads, and sits
            # waiting for more. The end of its input is what makes it leave at once.
            try:
                process.stdin.close()
            except (OSError, ValueError):
                pass
            try:
                process.wait(2)
            except TimeoutExpired:
                process.terminate()
                try:
                    process.wait(2)
                except TimeoutExpired:
                    process.kill()
                    process.wait()
        super().stop()

    def _readAudio(self, process, writer):
        while True:
            try:
                data = process.stdout.read(4096)
            except (OSError, ValueError):
                break
            if not data:
                break
            data = self.mixdown.process(data)
            # half a frame may have been held back, leaving nothing to pass on for now
            if data:
                try:
                    writer.write(data)
                except BrokenPipeError:
                    break

    def _readMessages(self, process):
        # it prints a lot; read that in pieces, not byte by byte
        for line in io.BufferedReader(process.stderr):
            try:
                meta = self.parser.parse(line.decode("utf-8", errors="replace"))
            except Exception:
                logger.exception("error while reading what dsd-fme prints")
                continue
            if meta is not None:
                self._writeMeta(meta)

    def setCallListener(self, listener) -> None:
        """listener(meta) is told what is told to the page about calls, as it happens."""
        self.callListener = listener

    def reportTuned(self, frequency: int) -> None:
        """For the page to show: this decoder has been taken to another channel."""
        self._writeMeta({"protocol": "DSD", "tuned": frequency})

    def _writeMeta(self, meta):
        listener = self.callListener
        if listener is not None:
            try:
                listener(meta)
            except Exception:
                logger.exception("error while passing on what dsd-fme reports")
        writer = self.metawriter
        if writer is not None:
            meta["mode"] = self.mode
            writer.write(pickle.dumps(meta))

    def setMetaWriter(self, writer: Writer) -> None:
        self.metawriter = writer

    def setDialFrequency(self, frequency: int) -> None:
        self.dialFrequency = frequency

    def setTuner(self, tuner) -> None:
        """tuner(frequency) tunes this decoder's listener to a frequency in Hz, and says if it could."""
        self.tuner = tuner

    def _getFrequency(self):
        return self.dialFrequency

    def _setFrequency(self, frequency: int) -> bool:
        tuner = self.tuner
        if tuner is None or not tuner(frequency):
            return False
        self._writeMeta({"protocol": "DSD", "tuned": frequency})
        return True
