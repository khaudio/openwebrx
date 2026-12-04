from csdr.chain import Chain
from pycsdr.modules import Buffer, Fft, FftSwap, LogAveragePower
from pycsdr.types import Format
from array import array
from threading import Thread

import logging

logger = logging.getLogger(__name__)


class SpectrumWatch:
    """
    Looks at all of what the SDR receives a few times a second and hands the spectrum to a function,
    as values in dB, lowest frequency first. For finding out on which channels somebody transmits.
    """

    # how many spectra go into one that is handed on
    AVERAGES = 2

    def __init__(self, sampleRate: int, size: int, perSecond: float, callback):
        self.size = size
        self.callback = callback
        self.chain = Chain([
            Fft(size=size, every_n_samples=int(sampleRate / perSecond / self.AVERAGES)),
            LogAveragePower(add_db=0, fft_size=size, avg_number=self.AVERAGES),
            FftSwap(fft_size=size),
        ])
        self.buffer = Buffer(Format.FLOAT)
        self.chain.setWriter(self.buffer)
        self.reader = self.buffer.getReader()
        Thread(target=self._run, name="spectrum-watch", daemon=True).start()

    def setReader(self, reader) -> None:
        self.chain.setReader(reader)

    def stop(self) -> None:
        self.chain.stop()
        self.reader.stop()

    def _run(self):
        retained = bytes()
        length = self.size * 4
        while True:
            data = self.reader.read()
            if data is None:
                break
            retained += data.tobytes()
            while len(retained) >= length:
                spectrum = array("f", retained[:length])
                retained = retained[length:]
                try:
                    self.callback(spectrum)
                except Exception:
                    logger.exception("error while looking at the spectrum")
