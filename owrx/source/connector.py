from owrx.source import SdrSource, SdrDeviceDescription
from owrx.socket import getAvailablePort
from owrx.property import PropertyDeleted
import socket
import threading
from owrx.command import Flag, Option
from typing import List
from owrx.form.input import Input, NumberInput, CheckboxInput


class ConnectorSource(SdrSource):
    # by how much a frequency is told to the side of itself, in Hz, for a device to take it as
    # another one than it has
    RETUNE_BY = 1

    def __init__(self, id, props):
        self.controlSocket = None
        self.controlPort = getAvailablePort()
        super().__init__(id, props)

    def getCommandMapper(self):
        return (
            super()
            .getCommandMapper()
            .setMappings(
                {
                    "samp_rate": Option("-s"),
                    "tuner_freq": Option("-f"),
                    "port": Option("-p"),
                    "controlPort": Option("-c"),
                    "device": Option("-d"),
                    "iqswap": Flag("-i"),
                    "rtltcp_compat": Option("-r"),
                    "ppm": Option("-P"),
                    "rf_gain": Option("-g"),
                }
            )
        )

    def sendControlMessage(self, changes):
        with self.modificationLock:
            if self.controlSocket:
                for prop, value in changes.items():
                    if value is PropertyDeleted:
                        value = None
                    self.logger.debug("sending property change over control socket: {0} changed to {1}".format(prop, value))
                    self.controlSocket.sendall("{prop}:{value}\n".format(prop=prop, value=value).encode())

    def onPropertyChange(self, changes):
        if self.monitor is None:
            return
        if (
            ("center_freq" in changes or "lfo_offset" in changes)
            and "lfo_offset" in self.sdrProps
            and self.sdrProps["lfo_offset"] is not None
        ):
            changes["center_freq"] = self.sdrProps["center_freq"] + self.sdrProps["lfo_offset"]
            changes.pop("lfo_offset", None)
        if "samp_rate" in changes and changes["samp_rate"] is not PropertyDeleted:
            # A device may place its oscillator by the rate it samples at. A HackRF Pro that was
            # given another rate and nothing else was 2 MHz off afterwards, a quarter of the new
            # rate, until it was tuned anew. So the rate goes first, and where to tune is said
            # after it, whether that has changed or not. Both as they are when it is said, all of
            # it at once: a listener who moves the band meanwhile on another thread must not be
            # undone by an older frequency.
            with self.modificationLock:
                now = self.getCommandValues()
                rest = {prop: value for prop, value in changes.items() if prop not in ("samp_rate", "center_freq")}
                self.sendControlMessage({"samp_rate": now["samp_rate"], **rest})
                # Told the frequency it has, that device did nothing: it stayed where it was. Told
                # one a hertz to the side and then its own, it was right. So that is how it is said.
                self.sendControlMessage({"center_freq": now["tuner_freq"] + self.RETUNE_BY})
                self.sendControlMessage({"center_freq": now["tuner_freq"]})
            return
        self.sendControlMessage(changes)

    def postStart(self):
        self.logger.debug("opening control socket...")
        with self.modificationLock:
            self.controlSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.controlSocket.connect(("localhost", self.controlPort))

    def stop(self):
        with self.modificationLock:
            super().stop()
            if self.controlSocket:
                self.controlSocket.close()
                self.controlSocket = None

    def getControlPort(self):
        return self.controlPort

    def getCommandValues(self):
        values = super().getCommandValues()
        values["port"] = self.getPort()
        values["controlPort"] = self.getControlPort()
        return values


class ConnectorDeviceDescription(SdrDeviceDescription):
    def getInputs(self) -> List[Input]:
        return super().getInputs() + [
            NumberInput(
                "rtltcp_compat",
                "Port for rtl_tcp compatible data",
                infotext="Activate an rtl_tcp compatible interface on the port number specified.<br />"
                + "Note: Port is only available on the local machine, not on the network.<br />"
                + "Note: IQ data may be degraded by the downsampling process to 8 bits.",
            ),
            CheckboxInput(
                "iqswap",
                "Swap I and Q channels",
                infotext="Swapping inverts the spectrum, so this is useful in combination with an inverting mixer",
            ),
        ]

    def getDeviceOptionalKeys(self):
        return super().getDeviceOptionalKeys() + ["rtltcp_compat", "iqswap"]

    def getProfileOptionalKeys(self):
        return super().getProfileOptionalKeys() + ["iqswap"]
