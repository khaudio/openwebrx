import json
import logging
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

try:
    from owrx.connection import Client, OpenWebRxReceiverClient, PERISHABLE_QUEUE_LIMIT, SEND_QUEUE_SIZE
except ImportError:
    # owrx.connection pulls in the dsp modules, and those need the csdr bindings
    Client = None
    OpenWebRxReceiverClient = None


@unittest.skipIf(Client is None, "owrx.connection needs the csdr bindings, which are not installed here")
class ClientSendQueueTest(unittest.TestCase):
    """
    The queue that takes the waterfall and status messages to the client.
    """

    def setUp(self):
        class TestClient(Client):
            def handleTextMessage(self, conn, message):
                pass

        # set this to let the client take its data
        self.release = threading.Event()
        self.conn = Mock()
        self.conn.client = "192.0.2.1:54321"
        self.conn.send.side_effect = lambda data: self.release.wait(10) or True
        self.conn.isCongested.return_value = False
        self.client = TestClient(self.conn)

    def tearDown(self):
        self.release.set()
        self.client.close()
        # the queue thread unsets the queue on its way out
        deadline = time.monotonic() + 5
        while self.client.multithreadingQueue is not None and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertIsNone(self.client.multithreadingQueue, "queue thread is still running")

    def sent(self):
        return [c.args[0] for c in self.conn.send.call_args_list]

    def waitForSent(self, count):
        deadline = time.monotonic() + 5
        while len(self.conn.send.call_args_list) < count and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(count, len(self.conn.send.call_args_list))

    def testMessagesAreSentInOrder(self):
        self.release.set()
        self.client.mp_send("one")
        self.client.mp_send(b"two", perishable=True)
        self.client.mp_send("three")
        self.waitForSent(3)
        self.assertEqual(["one", b"two", "three"], self.sent())
        self.conn.close.assert_not_called()

    def testFullSendQueueTellsConnectionWhyItIsClosed(self):
        # one message is stuck in send(), the queue takes some more. after that there is one too many.
        for i in range(SEND_QUEUE_SIZE * 2):
            self.client.mp_send(i)
            if self.conn.close.called:
                break
        self.assertTrue(self.conn.close.called, "connection has not been closed")
        self.assertEqual(
            call(socketError=True, reason="send queue is full, client is not keeping up"),
            self.conn.close.call_args_list[0],
        )

    def testPerishableDataDoesNotCloseConnection(self):
        for i in range(SEND_QUEUE_SIZE * 5):
            self.client.mp_send(i, perishable=True)
        self.conn.close.assert_not_called()
        self.assertGreater(self.client.dropped, SEND_QUEUE_SIZE * 3)

    def testPerishableDataLeavesRoomForOtherMessages(self):
        for i in range(SEND_QUEUE_SIZE * 5):
            self.client.mp_send(i, perishable=True)
        self.assertLessEqual(self.client.multithreadingQueue.qsize(), PERISHABLE_QUEUE_LIMIT)
        # status messages still get in
        for i in range(SEND_QUEUE_SIZE - PERISHABLE_QUEUE_LIMIT):
            self.client.mp_send("status {0}".format(i))
        self.conn.close.assert_not_called()

    def testStalePerishableDataIsNotSent(self):
        with patch("owrx.connection.PERISHABLE_MAX_AGE", 0.05):
            # the first one goes out right away and gets stuck there
            self.client.mp_send(b"line 1", perishable=True)
            self.waitForSent(1)
            # these have to wait, and that is too long for the waterfall
            self.client.mp_send(b"line 2", perishable=True)
            self.client.mp_send(b"line 3", perishable=True)
            self.client.mp_send("status")
            time.sleep(0.15)
            self.release.set()
            self.waitForSent(2)
            # the client is taking data again, so this one makes it
            self.client.mp_send(b"line 4", perishable=True)
            self.waitForSent(3)
        self.assertEqual([b"line 1", "status", b"line 4"], self.sent())
        self.assertEqual(2, self.client.dropped)
        self.conn.close.assert_not_called()

    def testPerishableDataIsNotSentToCongestedClient(self):
        # the client is behind: what its connection can carry is left to the messages that matter
        self.conn.isCongested.return_value = True
        self.release.set()
        self.client.mp_send(b"line 1", perishable=True)
        self.client.mp_send("status")
        self.client.mp_send(b"line 2", perishable=True)
        self.waitForSent(1)
        # and once it has caught up, it gets its waterfall again
        self.conn.isCongested.return_value = False
        self.client.mp_send(b"line 3", perishable=True)
        self.waitForSent(2)
        self.assertEqual(["status", b"line 3"], self.sent())
        self.assertEqual(2, self.client.dropped)
        self.conn.close.assert_not_called()

    def clientLogLines(self, messages):
        with self.assertLogs("owrx.connection", level="INFO") as logs:
            # so that there is always something to assert on
            logging.getLogger("owrx.connection").info("start of test")
            for message in messages:
                self.client.handleClientLog(message)
        return [line.split(":", 2)[2] for line in logs.output[1:]]

    def testClientReportsGoToTheLogIfAskedFor(self):
        with patch("owrx.connection.CLIENT_DEBUG", True):
            lines = self.clientLogLines([{"type": "clientlog", "value": "touch 1: on canvas"}])
        self.assertEqual(["client 192.0.2.1:54321: touch 1: on canvas"], lines)

    def testClientReportsAreIgnoredUnlessAskedFor(self):
        with patch("owrx.connection.CLIENT_DEBUG", False):
            lines = self.clientLogLines([{"type": "clientlog", "value": "touch 1: on canvas"}])
        self.assertEqual([], lines)

    def testClientReportsCannotMessUpTheLog(self):
        with patch("owrx.connection.CLIENT_DEBUG", True), patch("owrx.connection.CLIENT_LOG_MAX_LENGTH", 20):
            lines = self.clientLogLines(
                [
                    {"type": "clientlog", "value": "one\ntwo\x1b[31m\x00"},
                    {"type": "clientlog", "value": "x" * 1000},
                    {"type": "clientlog", "value": {"not": "text"}},
                    {"type": "clientlog"},
                ]
            )
        self.assertEqual("client 192.0.2.1:54321: one two [31m ", lines[0])
        self.assertEqual("client 192.0.2.1:54321: " + "x" * 20, lines[1])
        self.assertEqual(4, len(lines))
        for line in lines:
            self.assertNotIn("\n", line)

    def testClientReportsAreLimited(self):
        with patch("owrx.connection.CLIENT_DEBUG", True), patch("owrx.connection.CLIENT_LOG_LIMIT", 3):
            lines = self.clientLogLines([{"type": "clientlog", "value": str(i)} for i in range(10)])
        self.assertEqual(3, len(lines))

    def testFreshPerishableDataIsSentAfterShortWait(self):
        self.client.mp_send(b"line 1", perishable=True)
        self.waitForSent(1)
        self.client.mp_send(b"line 2", perishable=True)
        time.sleep(0.05)
        self.release.set()
        self.waitForSent(2)
        self.assertEqual([b"line 1", b"line 2"], self.sent())
        self.assertEqual(0, self.client.dropped)


@unittest.skipIf(OpenWebRxReceiverClient is None, "owrx.connection needs the csdr bindings, which are not installed here")
class WaterfallSwitchTest(unittest.TestCase):
    """
    A listener who does not look at the waterfall is not sent it: the page says so, and the connection takes
    itself off the list of those the spectrum of its SDR is written to.
    """

    def setUp(self):
        self.sdr = Mock()
        self.sdr.isAvailable.return_value = True
        self.dsp = Mock()
        self.client = SimpleNamespace(
            waterfall=True,
            sdr=self.sdr,
            dsp=self.dsp,
            dspLock=threading.RLock(),
            connectionProperties={},
            stack=Mock(),
            conn=SimpleNamespace(client="192.0.2.1:54321"),
            getDsp=lambda: self.dsp,
        )
        self.client.setWaterfall = lambda on: OpenWebRxReceiverClient.setWaterfall(self.client, on)
        self.client.handleWaterfall = lambda params: OpenWebRxReceiverClient.handleWaterfall(self.client, params)

    def say(self, message):
        OpenWebRxReceiverClient.handleTextMessage(self.client, None, json.dumps(message))

    def testOffTakesTheListenerOffTheSpectrum(self):
        self.say({"type": "waterfall", "params": {"on": False}})
        self.assertFalse(self.client.waterfall)
        self.sdr.removeSpectrumClient.assert_called_once_with(self.client)
        self.sdr.addSpectrumClient.assert_not_called()

    def testOnPutsTheListenerBack(self):
        self.say({"type": "waterfall", "params": {"on": False}})
        self.say({"type": "waterfall", "params": {"on": True}})
        self.assertTrue(self.client.waterfall)
        self.sdr.addSpectrumClient.assert_called_once_with(self.client)

    def testSayingWhatIsTheCaseDoesNothing(self):
        # a page says it to every new connection, and most of them want the waterfall
        self.say({"type": "waterfall", "params": {"on": True}})
        self.sdr.addSpectrumClient.assert_not_called()
        self.sdr.removeSpectrumClient.assert_not_called()

    def testAnSdrThatIsOnItsWayTakesTheListenerOnWhenItHasArrived(self):
        self.say({"type": "waterfall", "params": {"on": False}})
        self.sdr.isAvailable.return_value = False
        self.say({"type": "waterfall", "params": {"on": True}})
        self.sdr.addSpectrumClient.assert_not_called()
        # it has arrived
        OpenWebRxReceiverClient.handleSdrAvailable(self.client)
        self.sdr.addSpectrumClient.assert_called_once_with(self.client)

    def testAnSdrThatArrivesDoesNotSendTheWaterfallToWhoeverSwitchedItOff(self):
        # a change of profile, or another SDR: the wish of the listener goes before it
        self.say({"type": "waterfall", "params": {"on": False}})
        OpenWebRxReceiverClient.handleSdrAvailable(self.client)
        self.sdr.addSpectrumClient.assert_not_called()

    def testWithoutAnSdrItIsRememberedOnly(self):
        self.client.sdr = None
        self.say({"type": "waterfall", "params": {"on": False}})
        self.assertFalse(self.client.waterfall)

    def testWhatSaysNeitherOnNorOffIsIgnored(self):
        for params in (None, "off", {}, {"on": "no"}, {"on": 0}, {"off": True}, [False]):
            with self.assertLogs("owrx.connection", level="WARNING"):
                self.say({"type": "waterfall", "params": params})
            self.assertTrue(self.client.waterfall, params)
        self.sdr.removeSpectrumClient.assert_not_called()
