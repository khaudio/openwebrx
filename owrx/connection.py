from owrx.details import ReceiverDetails
from owrx.dsp import DspManager
from owrx.cpu import CpuUsageThread
from owrx.sdr import SdrService
from owrx.source import SdrSourceState, SdrClientClass, SdrSourceEventClient
from owrx.client import ClientRegistry, TooManyClientsException, BannedClientException
from owrx.feature import FeatureDetector
from owrx.version import openwebrx_version
from owrx.bands import Bandplan
from owrx import widths
from owrx.bookmarks import Bookmarks
from owrx.zones import Zones, summary as zoneSummary, MARGIN as ZONE_MARGIN
from owrx.web.repeaters import Repeaters
from owrx.web.eibi import EIBI
from owrx.map import Map
from owrx.property import PropertyStack, PropertyDeleted
from owrx.modes import Modes, DigitalMode
from owrx.config import Config
from owrx.waterfall import WaterfallOptions
from owrx.websocket import Handler
from queue import Queue, Full, Empty
from abc import ABCMeta, abstractmethod
import json
import os
import threading
import struct
import time

import logging

logger = logging.getLogger(__name__)

PoisonPill = object()

# With OPENWEBRX_CLIENT_DEBUG=1 in the environment of the server, the receiver pages are asked to report what is going
# on at their end: what their screen looks like, where touches go and what comes of them, what the browser does to
# the audio. Their reports end up in our log. This is for finding out what happens on a device one cannot look into.
CLIENT_DEBUG = os.environ.get("OPENWEBRX_CLIENT_DEBUG", "") not in ("", "0")
# what a single connection gets to write into our log: this many reports, each no longer than that
CLIENT_LOG_LIMIT = 500
CLIENT_LOG_MAX_LENGTH = 500

# number of messages that may be waiting for a client to take them
SEND_QUEUE_SIZE = 100
# perishable data may only take up this many of them. the rest stays free for the messages that must not get lost.
PERISHABLE_QUEUE_LIMIT = 60
# perishable data that has been waiting for longer than this is not worth sending any more, in seconds
PERISHABLE_MAX_AGE = 1
# number of perishable messages a client must have missed before that is worth a line in the log
PERISHABLE_REPORT_THRESHOLD = 30


class Perishable(object):
    """
    Data that is only worth something while it is fresh, like a line of the waterfall.

    A client that cannot take its data as fast as we produce it should not have to wade through all of it later, and it
    should not lose its connection over it either. So this kind of data is dropped once the client has fallen behind.
    """

    def __init__(self, data):
        self.data = data
        self.created = time.monotonic()

    def isFresh(self):
        return time.monotonic() - self.created <= PERISHABLE_MAX_AGE


class Client(Handler, metaclass=ABCMeta):
    def __init__(self, conn):
        self.conn = conn
        self.multithreadingQueue = Queue(SEND_QUEUE_SIZE)
        # number of perishable messages this client has missed since it was not keeping up
        self.dropped = 0
        # number of reports this client has written into our log
        self.clientLogCount = 0

        def mp_passthru():
            run = True
            while run:
                try:
                    data = self.multithreadingQueue.get()
                    if data is PoisonPill:
                        run = False
                    elif isinstance(data, Perishable):
                        # if the client is behind, whatever its connection can carry belongs to the audio
                        if data.isFresh() and not self.conn.isCongested():
                            self.send(data.data)
                        else:
                            self._drop()
                    else:
                        self.send(data)
                    self.multithreadingQueue.task_done()
                except (EOFError, OSError, ValueError):
                    run = False
                except Exception:
                    logger.exception("Exception on client multithreading queue")

            # unset the queue object to free shared memory file descriptors
            self.multithreadingQueue = None

        threading.Thread(target=mp_passthru, name="connection_mp_passthru").start()

    def send(self, data):
        try:
            if self.conn.send(data):
                return
        except IOError:
            logger.exception("error in Client::send()")
        # either exception happened or connection closed
        logger.warning("other side must have closed connection")
        self.close(error=True)

    def close(self, error: bool = False):
        # the queue thread unsets this on its way out, so hold on to it
        queue = self.multithreadingQueue
        if queue is not None:
            while True:
                try:
                    queue.get(block=False)
                except Empty:
                    break
            try:
                queue.put(PoisonPill, block=False)
            except Full:
                # this shouldn't happen, we just emptied the queue, but it's not worth risking the exception
                logger.exception("impossible queue state: Full after Empty")
        if self.dropped >= PERISHABLE_REPORT_THRESHOLD:
            logger.info(
                "client %s has not been keeping up, %d messages of waterfall data were not sent to it",
                getattr(self.conn, "client", "unknown"),
                self.dropped,
            )
        self.dropped = 0
        self.conn.close(socketError=error)

    def mp_send(self, data, perishable: bool = False):
        # the queue thread unsets this on its way out, so hold on to it
        queue = self.multithreadingQueue
        if queue is None:
            return
        if perishable:
            if queue.qsize() >= PERISHABLE_QUEUE_LIMIT:
                # the client is behind. it will not miss this, and the rest of the queue stays free for what matters.
                self._drop()
                return
            data = Perishable(data)
        try:
            queue.put(data, block=False)
        except Full:
            if perishable:
                self._drop()
                return
            # tell the connection why. it would not know otherwise, and neither would the log.
            self.conn.close(socketError=True, reason="send queue is full, client is not keeping up")
            self.close(error=True)

    def handleClientLog(self, message):
        """
        Puts a report from the page into our log, if we have asked for those.
        """
        if not CLIENT_DEBUG or self.clientLogCount >= CLIENT_LOG_LIMIT:
            return
        self.clientLogCount += 1
        text = str(message["value"] if "value" in message else "")[:CLIENT_LOG_MAX_LENGTH]
        # this comes from somebody else and goes into our log, so it is plain text on a single line or nothing
        text = "".join(c if c.isprintable() else " " for c in text)
        logger.info("client %s: %s", getattr(self.conn, "client", "unknown"), text)

    def _drop(self):
        self.dropped += 1
        # a few of these happen to any client, for example while it is busy with all that we send it at the start
        if self.dropped == PERISHABLE_REPORT_THRESHOLD:
            logger.info(
                "client %s is not keeping up, skipping waterfall data for it", getattr(self.conn, "client", "unknown")
            )

    @abstractmethod
    def handleTextMessage(self, conn, message):
        pass

    def handleBinaryMessage(self, conn, data):
        logger.error("unsupported binary message, discarding")

    def handleClose(self):
        self.close()


class OpenWebRxClient(Client, metaclass=ABCMeta):
    def __init__(self, conn):
        super().__init__(conn)

        receiver_details = ReceiverDetails()

        def send_receiver_info(*args):
            receiver_info = receiver_details.__dict__()
            self.write_receiver_details(receiver_info)

        self._detailsSubscription = receiver_details.wire(send_receiver_info)
        send_receiver_info()

    def write_receiver_details(self, details):
        self.send({"type": "receiver_details", "value": details})

    def close(self, error: bool = False):
        self._detailsSubscription.cancel()
        super().close(error)


class OpenWebRxReceiverClient(OpenWebRxClient, SdrSourceEventClient):
    sdr_config_keys = [
        "waterfall_levels",
        "waterfall_auto_level_default_mode",
        "samp_rate",
        "start_mod",
        "start_freq",
        "center_freq",
        "tuning_step",
        "initial_squelch_level",
        "initial_nr_level",
        "sdr_id",
        "profile_id",
        "squelch_auto_margin",
        "rf_gain",
    ]

    global_config_keys = [
        "waterfall_scheme",
        "waterfall_colors",
        "waterfall_auto_levels",
        "waterfall_auto_min_range",
        "fft_size",
        "audio_compression",
        "fft_compression",
        "max_clients",
        "tuning_precision",
        "allow_center_freq_changes",
        "allow_gain_changes",
        "allow_samp_rate_changes",
        "allow_audio_recording",
        "allow_chat",
        "callsign_url",
        "vessel_url",
        "flight_url",
        "modes_url",
        "receiver_gps",
        "ui_theme",
    ]

    def __init__(self, conn):
        super().__init__(conn)

        self.dsp = None
        self.dspLock = threading.RLock()
        self.sdr = None
        self.configSubs = []
        self.bookmarkSub = None
        self.connectionProperties = {}
        # whether this listener looks at the waterfall: one who does not is not sent it
        self.waterfall = True

        # Get initial robot score based on the number of recent connections
        self.lastProfileChange = time.time()
        self.robotAlert = ClientRegistry.getSharedInstance().robotScore(self)
        # Ban the suspected robot
        if self.robotAlert >= 30 and self.stack["bot_ban_enabled"]:
            ClientRegistry.getSharedInstance().banClient(self, 60 * 12)

        try:
            ClientRegistry.getSharedInstance().addClient(self)
        except TooManyClientsException:
            self.write_backoff_message("Too many clients")
            self.close()
            raise
        except BannedClientException:
            self.write_backoff_message("Client address banned")
            self.close()
            raise

        self.setupGlobalConfig()
        self.stack = self.setupStack()

        self.setSdr()

        features = FeatureDetector().feature_availability()
        self.write_features(features)

        modes = Modes.getAvailableClientModes()
        self.write_modes(modes)

        self.configSubs.append(SdrService.getActiveSources().wire(self._onSdrDeviceChanges))
        self.configSubs.append(SdrService.getAvailableProfiles().wire(self._sendProfiles))
        self._sendProfiles()

        CpuUsageThread.getSharedInstance().add_client(self)

    def setupStack(self):
        stack = PropertyStack()
        # stack layer 0 reserved for sdr properties
        # stack.addLayer(0, self.sdr.getProps())
        stack.addLayer(1, Config.get())
        configProps = stack.filter(*OpenWebRxReceiverClient.sdr_config_keys)

        def sendConfig(changes=None):
            if changes is None:
                config = configProps.__dict__()
            else:
                # transform deletions into Nones
                config = {k: v if v is not PropertyDeleted else None for k, v in changes.items()}
            if (
                (changes is None or "start_freq" in changes or "center_freq" in changes)
                and "start_freq" in configProps
                and "center_freq" in configProps
            ):
                config["start_offset_freq"] = configProps["start_freq"] - configProps["center_freq"]
            # once: a connection that closes on another thread meanwhile leaves None behind
            sdr = self.sdr
            if (changes is None or "profile_id" in changes) and sdr is not None:
                config["sdr_id"] = sdr.getId()
                # what a page needs to offer the gain of this device for setting
                config["gain_stages"] = [stage.__dict__() for stage in sdr.getGainStages()]
                # and how wide the band can be
                config["samp_rates"] = sdr.getSampleRates()
            if (
                changes is None or "profile_id" in changes or "center_freq" in changes or "samp_rate" in changes
            ) and sdr is not None:
                # Where the profile has the band, and how wide. A page that is told another center
                # or another width knows by this that the band has been changed, by whomever, and
                # is not the profile's any more.
                config["profile_center_freq"] = sdr.getProfileCenterFreq()
                config["profile_samp_rate"] = sdr.getProfileSampleRate()
            self.write_config(config)

        def sendBookmarks(*args):
            cf = configProps["center_freq"]
            srh = configProps["samp_rate"] / 2
            dial_frequencies = []
            bookmarks = []
            if "center_freq" in configProps and "samp_rate" in configProps:
                frequencyRange = (cf - srh, cf + srh)
                dial_frequencies = Bandplan.getSharedInstance().collectDialFrequencies(frequencyRange)
                # a page is sent the tags a bookmark is shown under, which for one that carries
                # none are read off where it is in the band plan (owrx.tags)
                region = self.stack["bandplan_region"] if "bandplan_region" in self.stack else 0
                bookmarks = [b.forPage(region) for b in Bookmarks.getSharedInstance().getBookmarks(frequencyRange)]
                # Search EIBI schedule for bookmarks, if enabled
                range = self.stack["eibi_bookmarks_range"]
                if range > 0:
                    bookmarks += [b.forPage(region) for b in EIBI.getSharedInstance().currentBookmarks(frequencyRange, rangeKm=range)]
                # Search RepeaterBook for bookmarks, if enabled
                range = self.stack["repeater_range"]
                if range > 0:
                    bookmarks += [b.forPage(region) for b in Repeaters.getSharedInstance().getBookmarks(frequencyRange, rangeKm=range)]
            self.write_dial_frequencies(dial_frequencies)
            self.write_bookmarks(bookmarks)

        def sendBands(*args):
            if "center_freq" in configProps and "samp_rate" in configProps:
                cf = configProps["center_freq"]
                srh = configProps["samp_rate"] / 2
                bands = Bandplan.getSharedInstance().findBandsInRange(cf - srh, cf + srh)
                self.write_bands([{
                    "name"       : x.getName(),
                    "low_bound"  : x.getBounds()[0],
                    "high_bound" : x.getBounds()[1],
                    "tags"       : x.getTags()
                } for x in bands])
                # how wide a filter the channels of the services in the band want (owrx.widths)
                region = stack["bandplan_region"] if "bandplan_region" in stack else 0
                self.write_widths([w.__dict__() for w in widths.within(cf - srh, cf + srh, region)])

        def updateBookmarkSubscription(*args):
            if self.bookmarkSub is not None:
                self.bookmarkSub.cancel()
                self.bookmarkSub = None
            if "center_freq" in configProps and "samp_rate" in configProps:
                cf = configProps["center_freq"]
                srh = configProps["samp_rate"] / 2
                frequencyRange = (cf - srh, cf + srh)
                self.bookmarkSub = Bookmarks.getSharedInstance().subscribe(frequencyRange, sendBookmarks)
                sendBookmarks()

        def sendZones(*args):
            # which zones there are, and how much of each is in what the SDR receives
            center = configProps["center_freq"] if "center_freq" in configProps else None
            rate = configProps["samp_rate"] if "samp_rate" in configProps else None
            self.write_zones(zoneSummary(Zones.getSharedInstance().getZones(), center, rate, ZONE_MARGIN))

        self.configSubs.append(configProps.wire(sendConfig))
        self.configSubs.append(stack.filter("center_freq", "samp_rate").wire(updateBookmarkSubscription))
        self.configSubs.append(stack.filter("center_freq", "samp_rate").wire(sendZones))
        self.configSubs.append(Zones.getSharedInstance().subscribe(sendZones))
        sendZones()
        self.configSubs.append(stack.filter("center_freq", "samp_rate").wire(sendBands))

        # send initial config
        sendConfig()
        return stack

    def setupGlobalConfig(self):
        def writeConfig(changes):
            # TODO it would be nicer to have all options available and switchable in the client
            # this restores the existing functionality for now, but there is lots of potential
            if "waterfall_scheme" in changes or "waterfall_colors" in changes:
                scheme = WaterfallOptions(globalConfig["waterfall_scheme"]).instantiate()
                changes["waterfall_colors"] = scheme.getColors()
            self.write_config(changes)

        globalConfig = Config.get().filter(*OpenWebRxReceiverClient.global_config_keys)
        self.configSubs.append(globalConfig.wire(writeConfig))
        config = globalConfig.__dict__()
        if CLIENT_DEBUG:
            # ask the page to tell us what is going on at its end, and note what it is that we are talking to
            config["client_debug"] = True
            headers = getattr(self.conn.handler, "headers", None) or {}
            logger.info("client %s: user agent %s", getattr(self.conn, "client", "unknown"), headers.get("User-Agent"))
        writeConfig(config)

    def onStateChange(self, state: SdrSourceState):
        if state is SdrSourceState.RUNNING:
            self.handleSdrAvailable()

    def onFail(self):
        logger.warning('SDR device "%s" has failed, selecting new device', self.sdr.getName())
        self.write_log_message('SDR device "{0}" has failed, selecting new device'.format(self.sdr.getName()))
        self.setSdr()

    def onDisable(self):
        logger.warning('SDR device "%s" was disabled, selecting new device', self.sdr.getName())
        self.write_log_message('SDR device "{0}" was disabled, selecting new device'.format(self.sdr.getName()))
        self.setSdr()

    def onShutdown(self):
        logger.warning('SDR device "%s" is shutting down, selecting new device', self.sdr.getName())
        self.write_log_message('SDR device "{0}" is shutting down, selecting new device'.format(self.sdr.getName()))
        self.setSdr()

    def getClientClass(self) -> SdrClientClass:
        return SdrClientClass.USER

    def _onSdrDeviceChanges(self, changes):
        # restart the client if an sdr has become available
        if self.sdr is None and any(s is not PropertyDeleted for s in changes.values()):
            self.setSdr()

    def _sendProfiles(self, *args):
        profiles = [{"id": pid, "name": name} for pid, name in SdrService.getAvailableProfileNames().items()]
        self.write_profiles(profiles)

    def _allowed(self, params = None):
        # if the magic key is set in the settings, it must match received key
        magic = self.stack["magic_key"]
        key   = params["key"] if params and "key" in params else None
        return magic == "" or key == magic

    def handleTextMessage(self, conn, message):
        try:
            message = json.loads(message)
            if "type" in message:
                if message["type"] == "dspcontrol":
                    dsp = self.getDsp()
                    if dsp is None:
                        logger.warning("DSP not available; discarding client dspcontrol message")
                    else:
                        if "action" in message and message["action"] == "start":
                            dsp.start()
                        if "params" in message:
                            params = message["params"]
                            dsp.setProperties(params)

                elif message["type"] == "setsdr":
                    if "params" in message and "sdr" in message["params"]:
                        self.setSdr(message["params"]["sdr"])

                elif message["type"] == "selectprofile":
                    if "params" in message and "profile" in message["params"]:
                        params  = message["params"]
                        profile = params["profile"].split("|")
                        self.setProfile(profile[0], profile[1], self._allowed(params))

                elif message["type"] == "setfrequency":
                    # If the magic key is set in the settings, only allow
                    # changes if it matches the received key
                    if "params" in message and "frequency" in message["params"]:
                        params = message["params"]
                        freq   = params["frequency"]
                        if self.stack["allow_center_freq_changes"] and self._allowed(params) and freq >= 0:
                            self.sdr.setCenterFreq(freq)

                elif message["type"] == "setgain":
                    self.handleSetGain(message["params"] if "params" in message else None)

                elif message["type"] == "setsamplerate":
                    self.handleSetSampleRate(message["params"] if "params" in message else None)

                elif message["type"] == "waterfall":
                    self.handleWaterfall(message["params"] if "params" in message else None)

                elif message["type"] == "connectionproperties":
                    if "params" in message:
                        self.connectionProperties.update(message["params"])
                        if self.dsp:
                            self.getDsp().setProperties(self.connectionProperties)

                elif message["type"] == "sendmessage":
                    if "text" in message:
                        ClientRegistry.getSharedInstance().broadcastChatMessage(
                            self,
                            message["text"],
                            message["name"] if "name" in message else None
                        )

                elif message["type"] == "clientlog":
                    self.handleClientLog(message)

                elif message["type"] == "txcontrol":
                    if "action" in message and "params" in message:
                        dsp = self.getDsp()
                        if dsp is not None and self._allowed(message["params"]):
                            dsp.setProperty("rig_transmit", message["action"] == "start")

            else:
                logger.warning("received message without type: {0}".format(message))

        except json.JSONDecodeError:
            logger.warning("message is not json: {0}".format(message))

    def handleSetGain(self, params):
        """
        A page wants to change the gain of the SDR. That changes what every listener of that SDR
        receives, so it has to be allowed in the settings, and takes the key if there is one.
        """
        sdr = self.sdr
        if sdr is None:
            return
        try:
            if not isinstance(params, dict):
                raise ValueError("no gain given")
            if not self.stack["allow_gain_changes"] or not self._allowed(params):
                raise ValueError("changing the gain is not allowed")
            if "gain" not in params:
                raise ValueError("no gain given")
            gain = sdr.setGain(params["gain"])
            logger.info("client %s set the gain of %s to %s", getattr(self.conn, "client", "unknown"), sdr.getName(), gain)
        except ValueError as e:
            self.write_log_message("Gain not changed: {}.".format(e))
            # put the page's controls back to what is set
            props = sdr.getProps()
            self.write_config({"rf_gain": props["rf_gain"] if "rf_gain" in props else None})

    def handleSetSampleRate(self, params):
        """
        A page wants the band of the SDR wider or narrower. That is another band for every listener
        of that SDR, whose demodulators all start anew for it, and more or less work for the
        machine. So it has to be allowed in the settings, and takes the key if there is one.
        """
        sdr = self.sdr
        if sdr is None:
            return
        try:
            if not isinstance(params, dict):
                raise ValueError("no sample rate given")
            if not self.stack["allow_samp_rate_changes"] or not self._allowed(params):
                raise ValueError("changing the sample rate is not allowed")
            if "rate" not in params:
                raise ValueError("no sample rate given")
            rate = sdr.setSampleRate(params["rate"])
            logger.info(
                "client %s set the sample rate of %s to %s", getattr(self.conn, "client", "unknown"), sdr.getName(), rate
            )
        except ValueError as e:
            self.write_log_message("Sample rate not changed: {}.".format(e))
            # put what the page shows back to what is set
            self.write_sample_rate(sdr.getProps()["samp_rate"] if "samp_rate" in sdr.getProps() else None)

    def write_sample_rate(self, rate):
        # Not as part of the configuration: a page takes every word about that as a reason to start
        # its demodulator anew, and nothing has changed here.
        self.send({"type": "samp_rate", "value": rate})

    def setProfile(self, sdr: str, profile: str, allowed: bool = False):
        # Set new SDR source
        self.setSdr(sdr)

        # Locked source's profile can only be changed with a key
        if self.sdr.isLocked(profile) and not allowed:
            # Tell client of locked profile
            self.write_log_message("This profile is locked, keeping current profile.")
            # Force update back to the current profile
            self.resetSdr()

        else:
            # Keep track of frequent profile changes
            thisChange = time.time()
            robotScore = 10 - (thisChange - self.lastProfileChange)
            self.lastProfileChange = thisChange;

            # Keep the robot score
            if robotScore < 0:
                self.robotAlert = 0
            else:
                self.robotAlert += robotScore

            # If this may be a robot...
            if self.robotAlert >= 30 and self.stack["bot_ban_enabled"]:
                # Ban the suspected robot
                ClientRegistry.getSharedInstance().banClient(self, 60 * 12)
            else:
                # Select a new profile
                self.sdr.activateProfile(profile)

    def setSdr(self, id=None):
        next = None
        if id is not None:
            next = SdrService.getSource(id)
        if next is None:
            next = SdrService.getFirstSource()

        # exit condition: no change
        if next == self.sdr and next is not None:
            return

        self.stopDsp()
        self.stack.removeLayerByPriority(0)

        if self.sdr is not None:
            self.sdr.removeClient(self)

        self.sdr = next

        if next is None:
            # exit condition: no sdrs available
            logger.warning("no more SDR devices available")
            self.handleNoSdrsAvailable()
            return

        self.sdr.addClient(self)

    def resetSdr(self):
        if self.sdr is not None:
            self.stopDsp()
            self.stack.removeLayerByPriority(0)
            self.sdr.removeClient(self)
            self.sdr.addClient(self)

    def handleSdrAvailable(self):
        # The connection can be closed at any point of this: by another thread that has failed to send something to
        # the client, or by ourselves, when sending the configuration below fails. Closing lets go of the sdr.
        # The lock keeps other threads out until we are done, so that they find something complete to take down.
        # Every step of this may send something to the client, so every step may be the one that finds the client
        # gone and closes the connection. That's why we keep checking if the sdr is still ours.
        with self.dspLock:
            sdr = self.sdr
            if sdr is None:
                return
            dsp = self.getDsp()
            if dsp is None or self.sdr is not sdr:
                return
            dsp.setProperties(self.connectionProperties)
            if self.sdr is not sdr:
                return
            self.stack.replaceLayer(0, sdr.getProps())
            if self.sdr is not sdr:
                return
            if self.waterfall:
                sdr.addSpectrumClient(self)

    def handleWaterfall(self, params):
        if not isinstance(params, dict) or not isinstance(params.get("on"), bool):
            logger.warning("client %s: a message about the waterfall that says neither on nor off", self.conn.client)
            return
        self.setWaterfall(params["on"])

    def setWaterfall(self, on: bool):
        """
        The page says whether its listener looks at the waterfall.

        The waterfall is nearly all of what a listener is sent: with 8192 points 30 times a second, more than
        a megabit a second next to 50 kilobits of audio. So a listener who does not look at it is not sent it.
        The spectrum of an SDR is only worked out while somebody is sent it, so when nobody looks, that work
        is not done either.

        What is lost with it is what the page does with the waterfall besides drawing it: its scanner, and
        tuning to the next signal. The page knows that, and says so.
        """
        with self.dspLock:
            if on == self.waterfall:
                return
            self.waterfall = on
            logger.debug("client %s: waterfall %s", self.conn.client, "on" if on else "off")
            sdr = self.sdr
            if sdr is None:
                return
            if not on:
                sdr.removeSpectrumClient(self)
            elif self.dsp is not None and sdr.isAvailable():
                # an SDR that is still on its way takes us on when it has arrived, in handleSdrAvailable()
                sdr.addSpectrumClient(self)

    def handleNoSdrsAvailable(self):
        self.write_sdr_error("No SDR Devices available")

    def close(self, error: bool = False):
        with self.dspLock:
            self.stopDsp()
            if self.sdr is not None:
                self.sdr.removeClient(self)
                self.sdr = None
        CpuUsageThread.getSharedInstance().remove_client(self)
        ClientRegistry.getSharedInstance().removeClient(self)
        while self.configSubs:
            self.configSubs.pop().cancel()
        if self.bookmarkSub is not None:
            self.bookmarkSub.cancel()
            self.bookmarkSub = None
        super().close(error)

    def stopDsp(self):
        with self.dspLock:
            if self.dsp is not None:
                self.dsp.stop()
                self.dsp = None
            if self.sdr is not None:
                self.sdr.removeSpectrumClient(self)

    def getDsp(self):
        with self.dspLock:
            if self.dsp is None and self.sdr is not None:
                self.dsp = DspManager(self, self.sdr)
                self.dsp.setProperties(self.connectionProperties)
            return self.dsp

    def write_spectrum_data(self, data):
        # a line of the waterfall is of no use to a client that gets it late, and never worth its connection
        self.mp_send(bytes([0x01]) + data, perishable=True)

    def write_dsp_data(self, data):
        self.send(bytes([0x02]) + data)

    def write_hd_audio(self, data):
        self.send(bytes([0x04]) + data)

    def write_hd_stereo(self, data):
        self.send(bytes([0x06]) + data)

    def write_s_meter_level(self, level):
        # may contain more than one sample, so only take the last 4 bytes = 1 float
        level, = struct.unpack('f', level[-4:])
        try:
            self.send({"type": "smeter", "value": level})
        except ValueError:
            logger.warning("unable to send smeter value: %s", str(level))

    def write_cpu_usage(self, usage):
        self.mp_send({"type": "cpuusage", "value": usage})

    def write_temperature(self, temp):
        self.mp_send({"type": "temperature", "value": temp})

    def write_battery(self, battery):
        self.mp_send({"type": "battery", "value": battery})

    def write_clients(self, clients):
        self.mp_send({"type": "clients", "value": clients})

    def write_secondary_fft(self, data):
        self.send(bytes([0x03]) + data)

    def write_secondary_demod(self, message):
        self.send({"type": "secondary_demod", "value": message})

    def write_secondary_dsp_config(self, cfg):
        self.send({"type": "secondary_config", "value": cfg})

    def write_config(self, cfg):
        self.send({"type": "config", "value": cfg})

    def write_profiles(self, profiles):
        self.send({"type": "profiles", "value": profiles})

    def write_features(self, features):
        self.send({"type": "features", "value": features})

    def write_metadata(self, metadata):
        self.send({"type": "metadata", "value": metadata})

    def write_tuned(self, offset):
        # the server has moved this client's listener, to follow a call
        self.send({"type": "tuned", "value": {"offset_freq": offset}})

    def write_dial_frequencies(self, frequencies):
        self.send({"type": "dial_frequencies", "value": frequencies})

    def write_bookmarks(self, bookmarks):
        self.send({"type": "bookmarks", "value": bookmarks})

    def write_zones(self, zones):
        self.send({"type": "zones", "value": zones})

    def write_bands(self, bands):
        self.send({"type": "bands", "value": bands})

    def write_widths(self, entries):
        self.send({"type": "widths", "value": entries})

    def write_log_message(self, message):
        self.send({"type": "log_message", "value": message})

    def write_sdr_error(self, message):
        self.send({"type": "sdr_error", "value": message})

    def write_demodulator_error(self, message):
        self.send({"type": "demodulator_error", "value": message})

    def write_backoff_message(self, reason):
        self.send({"type": "backoff", "reason": reason})

    def write_chat_message(self, name, text, color = "white"):
        self.send({
            "type": "chat_message",
            "name": name,
            "text": text,
            "color": color
        })

    def write_modes(self, modes):
        def to_json(m):
            res = {
                "modulation": m.modulation,
                "name": m.name,
                "type": "digimode" if isinstance(m, DigitalMode) else "analog",
                "requirements": m.requirements,
                "squelch": m.squelch,
            }
            if m.bandpass is not None:
                res["bandpass"] = {"low_cut": m.bandpass.low_cut, "high_cut": m.bandpass.high_cut}
            if m.ifRate is not None:
                res["ifRate"] = m.ifRate
            if isinstance(m, DigitalMode):
                res["underlying"] = m.underlying
                res["secondaryFft"] = m.secondaryFft
            else:
                res["button"] = m.button
            return res

        self.send({"type": "modes", "value": [to_json(m) for m in modes]})


class MapConnection(OpenWebRxClient):
    def __init__(self, conn):
        super().__init__(conn)

        pm = Config.get()
        filtered_config = pm.filter(
            "google_maps_api_key",
            "openweathermap_api_key",
            "receiver_gps",
            "map_type",
            "map_position_retention_time",
            "map_ignore_indirect_reports",
            "map_prefer_recent_reports",
            "map_call_retention_time",
            "map_max_calls",
            "callsign_url",
            "vessel_url",
            "flight_url",
            "modes_url",
            "receiver_name",
        )
        self.configSub = filtered_config.wire(self.write_config)

        self.write_config(filtered_config.__dict__())

        Map.getSharedInstance().addClient(self)

    def handleTextMessage(self, conn, message):
        pass

    def close(self, error: bool = False):
        Map.getSharedInstance().removeClient(self)
        self.configSub.cancel()
        super().close(error)

    def write_config(self, cfg):
        self.send({"type": "config", "value": cfg})

    def write_update(self, update):
        self.mp_send({"type": "update", "value": update})


class HandshakeMessageHandler(Handler):
    """
    This handler receives text messages, but will only respond to the second handshake string.
    As soon as a valid handshake is received, the handler replaces itself with the corresponding handler type.
    """
    def handleTextMessage(self, conn, message):
        if message[:16] == "SERVER DE CLIENT":
            meta = message[17:].split(" ")
            handshake = {v[0]: "=".join(v[1:]) for v in map(lambda x: x.split("="), meta)}

            logger.debug("client connection initialized")

            client = None
            if "type" in handshake:
                if handshake["type"] == "receiver":
                    client = OpenWebRxReceiverClient
                elif handshake["type"] == "map":
                    client = MapConnection
                else:
                    logger.warning("invalid connection type: %s", handshake["type"])

            if client is not None:
                logger.debug("handshake complete, handing off to %s", client.__name__)
                # hand off all further communication to the correspondig connection
                conn.send("CLIENT DE SERVER server=openwebrx version={version}".format(version=openwebrx_version))
                conn.setMessageHandler(client(conn))
            else:
                logger.warning('invalid handshake received')
        else:
            logger.warning("not answering client request since handshake is not complete")

    def handleBinaryMessage(self, conn, data):
        pass

    def handleClose(self):
        pass
