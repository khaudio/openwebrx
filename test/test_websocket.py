import json
import logging
import os
import queue
import socket
import struct
import sys
import threading
import time
import unittest
from socketserver import _SocketWriter
from unittest.mock import patch

from owrx.websocket import WebSocketConnection, Handler

OPCODE_CONTINUATION = 0x00
OPCODE_TEXT = 0x01
OPCODE_BINARY = 0x02
OPCODE_CLOSE = 0x08
OPCODE_PING = 0x09
OPCODE_PONG = 0x0A

# how long we are willing to wait for the server to do something
TIMEOUT = 2
# pause between two parts of a frame; long enough for the server to pick up the first part on its own
GAP = 0.02

BODY = b'{"type":"dspcontrol","params":{"offset_freq":1500}}'


def client_frame(opcode, payload=b"", fin=True, mask=None, length_code=None):
    """
    Builds a frame the way a client sends it, which is masked.

    length_code forces a specific length encoding (126 or 127) even if the payload would fit a shorter one.
    """
    if mask is None:
        mask = os.urandom(4)
    first = (0x80 if fin else 0x00) | opcode
    size = len(payload)
    if length_code is None:
        length_code = 127 if size > 0xFFFF else 126 if size > 125 else size
    if length_code == 127:
        header = bytes([first, 0x80 | 127]) + struct.pack("!Q", size)
    elif length_code == 126:
        header = bytes([first, 0x80 | 126]) + struct.pack("!H", size)
    else:
        header = bytes([first, 0x80 | size])
    return header + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload))


class FakeRequestHandler(object):
    """
    Stands in for the http.server request handler that owns the socket in production.
    """

    def __init__(self, sock):
        self.connection = sock
        self.rfile = sock.makefile("rb", -1)
        self.wfile = _SocketWriter(sock)
        self.client_address = ("192.0.2.1", 54321)
        self.headers = {"Upgrade": "websocket", "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ=="}


class RecordingHandler(Handler):
    def __init__(self):
        self.messages = queue.Queue()
        self.closed = 0
        self.failOn = None

    def handleTextMessage(self, connection, message: str):
        if message == self.failOn:
            raise RuntimeError("handler failure requested by test")
        self.messages.put(("text", message))

    def handleBinaryMessage(self, connection, data: bytes):
        self.messages.put(("binary", data))

    def handleClose(self):
        self.closed += 1


class LogRecorder(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.records = []

    def emit(self, record):
        self.records.append(record)


@unittest.skipIf(sys.platform == "win32", "the websocket read loop uses select() on a pipe, which windows cannot do")
class WebSocketTestCase(unittest.TestCase):
    def setUp(self):
        self.serverSocket, self.clientSocket = socket.socketpair()
        self.clientSocket.settimeout(TIMEOUT)
        self.messageHandler = RecordingHandler()
        self.connection = None
        self.thread = None
        # exceptions that made it out of WebSocketConnection.handle()
        self.escaped = []

        self.log = LogRecorder()
        logger = logging.getLogger("owrx.websocket")
        self.previousLevel = logger.level
        logger.setLevel(logging.DEBUG)
        logger.addHandler(self.log)

    def tearDown(self):
        try:
            if self.connection is not None:
                self.connection.close()
                self.thread.join(TIMEOUT * 5)
                self.connection.cancelPing()
                self.assertFalse(self.thread.is_alive(), "websocket loop is still running")
                self.assertEqual([], self.escaped, "exception escaped from handle()")
        finally:
            logger = logging.getLogger("owrx.websocket")
            logger.removeHandler(self.log)
            logger.setLevel(self.previousLevel)
            if self.connection is not None:
                self.connection.handler.rfile.close()
            self.clientSocket.close()
            self.serverSocket.close()

    def connect(self, requestHandler=None):
        if requestHandler is None:
            requestHandler = FakeRequestHandler(self.serverSocket)
        self.connection = WebSocketConnection(requestHandler, self.messageHandler)
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

        response = b""
        while not response.endswith(b"\r\n\r\n"):
            response += self.readExactly(1)
        self.assertTrue(response.startswith(b"HTTP/1.1 101 "), response)

    def _serve(self):
        try:
            self.connection.handle()
        except Exception as e:
            self.escaped.append(e)

    def send(self, *parts):
        """
        Sends the parts as separate writes, pausing in between so that the server sees them one at a time.
        """
        for index, part in enumerate(parts):
            if index:
                time.sleep(GAP)
            self.clientSocket.sendall(part)

    def readExactly(self, size):
        data = bytearray()
        while len(data) < size:
            chunk = self.clientSocket.recv(size - len(data))
            if not chunk:
                self.fail("server closed the connection while we were expecting {0} more bytes".format(size - len(data)))
            data += chunk
        return bytes(data)

    def readFrame(self):
        """
        Reads one frame as sent by the server and returns it as (opcode, payload).
        """
        header = self.readExactly(2)
        self.assertTrue(header[0] & 0x80, "server sent a fragmented frame")
        self.assertFalse(header[1] & 0x80, "server sent a masked frame")
        size = header[1] & 0x7F
        if size == 126:
            (size,) = struct.unpack("!H", self.readExactly(2))
        elif size == 127:
            (size,) = struct.unpack("!Q", self.readExactly(8))
        return header[0] & 0x0F, self.readExactly(size)

    def nextMessage(self, hint=None):
        try:
            return self.messageHandler.messages.get(timeout=TIMEOUT)
        except queue.Empty:
            self.fail("no message was delivered to the handler" + ("" if hint is None else " ({0})".format(hint)))

    def assertNoMessage(self):
        time.sleep(GAP * 3)
        self.assertTrue(self.messageHandler.messages.empty(), "unexpected message delivered to the handler")

    def assertAlive(self):
        """
        Checks that the connection is open and that the server has not lost its place in the stream.
        """
        self.clientSocket.sendall(client_frame(OPCODE_TEXT, b"still there?"))
        self.assertEqual(("text", "still there?"), self.nextMessage("connection should still be alive"))
        self.assertTrue(self.connection.open)
        self.assertEqual(0, self.messageHandler.closed)

    def assertClosed(self, timeout=TIMEOUT):
        self.thread.join(timeout)
        self.assertFalse(self.thread.is_alive(), "websocket loop is still running")
        self.assertFalse(self.connection.open)
        self.assertEqual(1, self.messageHandler.closed, "handleClose() must be called exactly once")
        self.assertIsNone(self.connection.interruptPipeRecv, "interrupt pipe has not been cleaned up")
        self.assertIsNone(self.connection.interruptPipeSend, "interrupt pipe has not been cleaned up")

    def warnings(self):
        return [r.getMessage() for r in self.log.records if r.levelno >= logging.WARNING]


class PartialFrameTest(WebSocketTestCase):
    """
    A frame may arrive in as many pieces as the network sees fit. None of that may be visible to the handler.
    """

    def testFrameInOnePiece(self):
        self.connect()
        self.send(client_frame(OPCODE_TEXT, BODY))
        self.assertEqual(("text", BODY.decode()), self.nextMessage())
        self.assertAlive()

    def testFrameOneByteAtATime(self):
        self.connect()
        for byte in client_frame(OPCODE_TEXT, BODY):
            self.clientSocket.sendall(bytes([byte]))
            time.sleep(0.002)
        self.assertEqual(("text", BODY.decode()), self.nextMessage())
        self.assertNoMessage()
        self.assertAlive()

    def testFrameSplitAtEveryPosition(self):
        self.connect()
        frame = client_frame(OPCODE_TEXT, BODY)
        for position in range(1, len(frame)):
            self.send(frame[:position], frame[position:])
            self.assertEqual(("text", BODY.decode()), self.nextMessage("split at byte {0}".format(position)))
        self.assertNoMessage()
        self.assertAlive()

    def testSplitDoesNotMakeParserLoseItsPlace(self):
        # with this masking key, a parser that forgets the header it has already read takes the key for a
        # complete unmasked text frame and hands "AB" to the handler
        frame = client_frame(OPCODE_TEXT, BODY, mask=bytes([0x81, 0x02, 0x41, 0x42]))
        self.connect()
        self.send(frame[:2], frame[2:])
        self.assertEqual(("text", BODY.decode()), self.nextMessage())
        self.assertNoMessage()
        self.assertAlive()

    def testPongSplitBetweenHeaderAndMaskingKey(self):
        pong = client_frame(OPCODE_PONG)
        self.connect()
        self.send(pong[:2], pong[2:])
        self.assertNoMessage()
        self.assertAlive()

    def testTwoFramesInOnePiece(self):
        self.connect()
        self.send(client_frame(OPCODE_TEXT, b"first") + client_frame(OPCODE_TEXT, b"second"))
        self.assertEqual(("text", "first"), self.nextMessage())
        self.assertEqual(("text", "second"), self.nextMessage())
        self.assertAlive()

    def testFrameBoundaryInsideAPiece(self):
        first = client_frame(OPCODE_TEXT, b"first")
        second = client_frame(OPCODE_TEXT, b"second")
        third = client_frame(OPCODE_TEXT, b"third")
        self.connect()
        self.send(first + second[:4], second[4:] + third[:1], third[1:])
        self.assertEqual(("text", "first"), self.nextMessage())
        self.assertEqual(("text", "second"), self.nextMessage())
        self.assertEqual(("text", "third"), self.nextMessage())
        self.assertAlive()

    def testSixteenBitLengthSplitInsidePayload(self):
        payload = os.urandom(3000)
        frame = client_frame(OPCODE_BINARY, payload)
        self.assertEqual(126, frame[1] & 0x7F)
        self.connect()
        self.send(frame[:3], frame[3:1000], frame[1000:])
        self.assertEqual(("binary", payload), self.nextMessage())
        self.assertAlive()

    def testFrameAlreadyBufferedByRequestParser(self):
        # the request is parsed through a buffered reader. if a client sends its first frame right behind the
        # request, that reader has already taken it off the socket by the time the websocket takes over.
        self.clientSocket.sendall(b"\n" + client_frame(OPCODE_TEXT, b"early bird"))
        requestHandler = FakeRequestHandler(self.serverSocket)
        self.assertEqual(b"\n", requestHandler.rfile.readline())
        self.connect(requestHandler)
        self.assertEqual(("text", "early bird"), self.nextMessage())
        self.assertAlive()


class FrameFormatTest(WebSocketTestCase):
    def testSixtyFourBitLength(self):
        payload = os.urandom(70000)
        frame = client_frame(OPCODE_BINARY, payload)
        self.assertEqual(127, frame[1] & 0x7F)
        self.connect()
        self.send(frame)
        self.assertEqual(("binary", payload), self.nextMessage())
        self.assertAlive()

    def testSixtyFourBitLengthForSmallPayload(self):
        self.connect()
        self.send(client_frame(OPCODE_TEXT, b"tiny", length_code=127))
        self.assertEqual(("text", "tiny"), self.nextMessage())
        self.assertAlive()

    def testOversizedFrameIsRejected(self):
        self.connect()
        # the header is all we send. the server must not wait for a payload it is not going to accept.
        self.send(bytes([0x80 | OPCODE_BINARY, 0x80 | 127]) + struct.pack("!Q", 16 * 1024 * 1024))
        self.assertEqual((OPCODE_CLOSE, struct.pack("!H", 1009)), self.readFrame())
        self.assertClosed()
        self.assertTrue(self.messageHandler.messages.empty())

    def testUnmaskedFrameIsAccepted(self):
        # not what the standard asks of a client, but we have always accepted it
        self.connect()
        self.send(bytes([0x80 | OPCODE_TEXT, 5]) + b"plain")
        self.assertEqual(("text", "plain"), self.nextMessage())
        self.assertAlive()

    def testEmptyMessage(self):
        self.connect()
        self.send(client_frame(OPCODE_TEXT))
        self.assertEqual(("text", ""), self.nextMessage())
        self.assertAlive()

    def testInvalidUtf8ClosesConnection(self):
        self.connect()
        self.send(client_frame(OPCODE_TEXT, b"\xff\xfe\xfd"))
        self.assertEqual((OPCODE_CLOSE, struct.pack("!H", 1007)), self.readFrame())
        self.assertClosed()
        self.assertTrue(self.messageHandler.messages.empty())

    def testPingIsAnsweredWithItsPayload(self):
        self.connect()
        self.send(client_frame(OPCODE_PING, b"marco"))
        self.assertEqual((OPCODE_PONG, b"marco"), self.readFrame())
        self.send(client_frame(OPCODE_PING))
        self.assertEqual((OPCODE_PONG, b""), self.readFrame())
        self.assertAlive()

    def testHandlerExceptionDoesNotCloseConnection(self):
        self.messageHandler.failOn = "boom"
        self.connect()
        self.send(client_frame(OPCODE_TEXT, b"boom"))
        self.assertAlive()


class FragmentationTest(WebSocketTestCase):
    def testFragmentedMessageWithPingInBetween(self):
        self.connect()
        self.send(
            client_frame(OPCODE_TEXT, b"one ", fin=False),
            client_frame(OPCODE_CONTINUATION, b"two ", fin=False),
            client_frame(OPCODE_PING, b"in between"),
            client_frame(OPCODE_CONTINUATION, b"three"),
        )
        self.assertEqual((OPCODE_PONG, b"in between"), self.readFrame())
        self.assertEqual(("text", "one two three"), self.nextMessage())
        self.assertNoMessage()
        self.assertAlive()

    def testFragmentedBinaryMessage(self):
        self.connect()
        self.send(client_frame(OPCODE_BINARY, b"\x00\x01", fin=False) + client_frame(OPCODE_CONTINUATION, b"\x02"))
        self.assertEqual(("binary", b"\x00\x01\x02"), self.nextMessage())
        self.assertAlive()

    def testMultiByteCharacterSplitAcrossFragments(self):
        encoded = "größer".encode("utf-8")
        self.connect()
        self.send(client_frame(OPCODE_TEXT, encoded[:3], fin=False) + client_frame(OPCODE_CONTINUATION, encoded[3:]))
        self.assertEqual(("text", "größer"), self.nextMessage())
        self.assertAlive()

    def testFragmentedMessageOverLimitIsRejected(self):
        with patch("owrx.websocket.MAX_MESSAGE_SIZE", 1000):
            self.connect()
            self.send(
                client_frame(OPCODE_BINARY, bytes(400), fin=False),
                client_frame(OPCODE_CONTINUATION, bytes(400), fin=False),
                client_frame(OPCODE_CONTINUATION, bytes(400)),
            )
            self.assertEqual((OPCODE_CLOSE, struct.pack("!H", 1009)), self.readFrame())
            self.assertClosed()
        self.assertTrue(self.messageHandler.messages.empty())

    def testContinuationWithoutMessageIsRejected(self):
        self.connect()
        self.send(client_frame(OPCODE_CONTINUATION, b"lost"))
        self.assertEqual((OPCODE_CLOSE, struct.pack("!H", 1002)), self.readFrame())
        self.assertClosed()
        self.assertTrue(self.messageHandler.messages.empty())

    def testNewMessageInsideFragmentedMessageIsRejected(self):
        self.connect()
        self.send(client_frame(OPCODE_TEXT, b"one ", fin=False) + client_frame(OPCODE_TEXT, b"two"))
        self.assertEqual((OPCODE_CLOSE, struct.pack("!H", 1002)), self.readFrame())
        self.assertClosed()
        self.assertTrue(self.messageHandler.messages.empty())


class CloseTest(WebSocketTestCase):
    def testPeerClosingConnectionIsNotAnError(self):
        self.connect()
        self.assertAlive()
        self.clientSocket.close()
        self.assertClosed()
        self.assertEqual([], self.warnings())

    def testPeerClosingConnectionInsideFrameIsReported(self):
        frame = client_frame(OPCODE_TEXT, BODY)
        self.connect()
        self.send(frame[:10])
        time.sleep(GAP)
        self.clientSocket.close()
        self.assertClosed()
        self.assertIn("incomplete read on websocket; closing connection", self.warnings())
        self.assertTrue(self.messageHandler.messages.empty())

    def testStalledFrameIsClosedAfterDeadline(self):
        frame = client_frame(OPCODE_TEXT, BODY)
        with patch("owrx.websocket.FRAME_TIMEOUT", 0.4):
            self.connect()
            start = time.monotonic()
            self.send(frame[:10])
            self.thread.join(0.2)
            self.assertTrue(self.thread.is_alive(), "connection closed before the deadline")
            self.assertClosed()
            elapsed = time.monotonic() - start
        self.assertGreaterEqual(elapsed, 0.4)
        self.assertLess(elapsed, 1.5)
        self.assertTrue(self.messageHandler.messages.empty())

    def testFrameCompletedBeforeDeadlineIsDelivered(self):
        frame = client_frame(OPCODE_TEXT, BODY)
        with patch("owrx.websocket.FRAME_TIMEOUT", 0.4):
            self.connect()
            self.send(frame[:10])
            time.sleep(0.2)
            self.send(frame[10:])
            self.assertEqual(("text", BODY.decode()), self.nextMessage())
            # the deadline of the completed frame must be gone now
            time.sleep(0.5)
            self.assertAlive()

    def testCloseFrameIsAnsweredWithSameStatus(self):
        self.connect()
        self.send(client_frame(OPCODE_CLOSE, struct.pack("!H", 1001) + b"going away"))
        self.assertEqual((OPCODE_CLOSE, struct.pack("!H", 1001)), self.readFrame())
        self.assertClosed()
        self.assertEqual([], self.warnings())

    def testCloseFrameWithoutStatus(self):
        self.connect()
        self.send(client_frame(OPCODE_CLOSE))
        self.assertEqual((OPCODE_CLOSE, b""), self.readFrame())
        self.assertClosed()
        self.assertEqual([], self.warnings())

    def testFramesBehindCloseFrameAreIgnored(self):
        self.connect()
        self.send(client_frame(OPCODE_CLOSE) + client_frame(OPCODE_TEXT, b"too late"))
        self.assertEqual((OPCODE_CLOSE, b""), self.readFrame())
        self.assertClosed()
        self.assertTrue(self.messageHandler.messages.empty())

    def testClosingFromServerSideSendsCloseFrame(self):
        self.connect()
        self.assertAlive()
        self.connection.close()
        self.assertEqual((OPCODE_CLOSE, b""), self.readFrame())
        self.assertClosed()
        self.assertEqual([], self.warnings())


class DiagnosticsTest(WebSocketTestCase):
    """
    When a client gets dropped, the log must tell why. It must also tell if a client delivers its frames in pieces.
    """

    def summary(self):
        records = [r for r in self.log.records if " closed after " in r.getMessage()]
        self.assertEqual(1, len(records), "expected exactly one line about the end of the connection")
        self.assertIn("websocket connection from 192.0.2.1:54321 closed after", records[0].getMessage())
        return records[0]

    def splitReports(self, level):
        return [
            r for r in self.log.records if "arrived in more than one piece" in r.getMessage() and r.levelno == level
        ]

    def testFrameInOnePieceIsNotCountedAsSplit(self):
        self.connect()
        self.send(client_frame(OPCODE_TEXT, BODY))
        self.assertEqual(("text", BODY.decode()), self.nextMessage())
        self.assertEqual(1, self.connection.framesReceived)
        self.assertEqual(0, self.connection.splitFrames)
        self.assertEqual([], self.splitReports(logging.INFO))

    def testFrameThatTakesSeveralReadsButIsAllThereIsNotCountedAsSplit(self):
        # this is more than we take off the socket in a single read, but all of it is there before we start
        payload = os.urandom(10000)
        self.clientSocket.sendall(client_frame(OPCODE_BINARY, payload))
        self.connect()
        self.assertEqual(("binary", payload), self.nextMessage())
        self.assertEqual(0, self.connection.splitFrames)

    def testSplitFramesAreCountedAndTheFirstOneIsReported(self):
        frame = client_frame(OPCODE_TEXT, BODY)
        self.connect()
        for position in (2, 6, 20):
            self.send(frame[:position])
            # make sure the server has seen the first part on its own
            time.sleep(GAP * 3)
            self.send(frame[position:])
            self.assertEqual(("text", BODY.decode()), self.nextMessage())
        self.assertEqual(3, self.connection.framesReceived)
        self.assertEqual(3, self.connection.splitFrames)
        self.assertEqual(1, len(self.splitReports(logging.INFO)))
        self.assertEqual(2, len(self.splitReports(logging.DEBUG)))
        self.assertIn("192.0.2.1:54321", self.splitReports(logging.INFO)[0].getMessage())

    def testSummaryForCloseFrame(self):
        self.connect()
        self.send(client_frame(OPCODE_TEXT, BODY) + client_frame(OPCODE_CLOSE, struct.pack("!H", 1001)))
        self.assertClosed()
        summary = self.summary()
        self.assertEqual(logging.DEBUG, summary.levelno)
        self.assertIn("close frame from the client, status 1001", summary.getMessage())
        self.assertIn("(2 frames received, 0 of them in more than one piece)", summary.getMessage())

    def testSummaryForPeerClosingConnection(self):
        self.connect()
        self.clientSocket.close()
        self.assertClosed()
        summary = self.summary()
        self.assertEqual(logging.DEBUG, summary.levelno)
        self.assertIn("connection closed by the client without a close frame", summary.getMessage())

    def testSummaryForPeerClosingConnectionInsideFrame(self):
        self.connect()
        self.send(client_frame(OPCODE_TEXT, BODY)[:10])
        time.sleep(GAP)
        self.clientSocket.close()
        self.assertClosed()
        summary = self.summary()
        self.assertEqual(logging.INFO, summary.levelno)
        self.assertIn("connection closed by the client in the middle of a frame", summary.getMessage())

    def testSummaryForStalledFrame(self):
        with patch("owrx.websocket.FRAME_TIMEOUT", 0.2):
            self.connect()
            self.send(client_frame(OPCODE_TEXT, BODY)[:10])
            self.assertClosed()
        summary = self.summary()
        self.assertEqual(logging.INFO, summary.levelno)
        self.assertIn("client has not completed a frame within 0.2 seconds", summary.getMessage())

    def testSummaryForProtocolError(self):
        self.connect()
        self.send(client_frame(OPCODE_CONTINUATION, b"lost"))
        self.assertClosed()
        summary = self.summary()
        self.assertEqual(logging.INFO, summary.levelno)
        self.assertIn("protocol error: continuation frame without a message to continue", summary.getMessage())

    def testSummaryForCloseFromServerSide(self):
        self.connect()
        self.connection.close()
        self.assertClosed()
        summary = self.summary()
        self.assertEqual(logging.DEBUG, summary.levelno)
        self.assertIn("closed by the server", summary.getMessage())

    def testSummaryForCloseWithReason(self):
        # this is how the client's send queue reports that it has overflown
        self.connect()
        self.connection.close(socketError=True, reason="send queue is full, client is not keeping up")
        # what follows is a consequence and must not replace the reason
        self.connection.close(socketError=True, reason="something else")
        self.connection.close()
        self.assertClosed()
        summary = self.summary()
        self.assertEqual(logging.INFO, summary.levelno)
        self.assertIn("send queue is full, client is not keeping up", summary.getMessage())
        self.assertNotIn("something else", summary.getMessage())

    def testClientDescription(self):
        requestHandler = FakeRequestHandler(self.serverSocket)
        requestHandler.client_address = ("::ffff:192.0.2.7", 1234, 0, 0)
        requestHandler.headers["X-Forwarded-For"] = "203.0.113.9"
        self.connect(requestHandler)
        self.assertEqual("192.0.2.7:1234 (forwarded for 203.0.113.9)", self.connection.client)

    def testClientDescriptionForIpv6(self):
        requestHandler = FakeRequestHandler(self.serverSocket)
        requestHandler.client_address = ("2001:db8::1", 1234, 0, 0)
        self.connect(requestHandler)
        self.assertEqual("[2001:db8::1]:1234", self.connection.client)

    def testClientDescriptionWithoutAddress(self):
        requestHandler = FakeRequestHandler(self.serverSocket)
        del requestHandler.client_address
        self.connect(requestHandler)
        self.assertEqual("unknown address", self.connection.client)


class WritePathTest(WebSocketTestCase):
    """
    A client takes its data at its own pace, which may be a lot slower than ours.
    """

    def useSmallSendBuffer(self):
        # this way the socket takes a frame in many small parts, and a reader that stops is felt at once
        self.serverSocket.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)

    def sendInBackground(self, data):
        result = []
        thread = threading.Thread(target=lambda: result.append(self.connection.send(data)), daemon=True)
        thread.start()
        return thread, result

    def errors(self):
        return [r.getMessage() for r in self.log.records if r.levelno >= logging.ERROR]

    def testTextBinaryAndJson(self):
        self.connect()
        self.assertTrue(self.connection.send("hello"))
        self.assertEqual((OPCODE_TEXT, b"hello"), self.readFrame())
        self.assertTrue(self.connection.send(b"\x01\x02\x03"))
        self.assertEqual((OPCODE_BINARY, b"\x01\x02\x03"), self.readFrame())
        self.assertTrue(self.connection.send({"type": "test", "value": [1, 2]}))
        opcode, payload = self.readFrame()
        self.assertEqual(OPCODE_TEXT, opcode)
        self.assertEqual({"type": "test", "value": [1, 2]}, json.loads(payload.decode("utf-8")))

    def testFrameSizes(self):
        self.connect()
        for size in (0, 1, 125, 126, 65535, 65536):
            payload = os.urandom(size)
            self.assertTrue(self.connection.send(payload))
            self.assertEqual((OPCODE_BINARY, payload), self.readFrame(), "frame of {0} bytes".format(size))

    def testTextSizeCountsBytesNotCharacters(self):
        text = "gr\u00f6\u00dfer als gedacht \u2013 " * 10
        self.assertNotEqual(len(text), len(text.encode("utf-8")))
        self.connect()
        self.connection.send(text)
        self.assertEqual((OPCODE_TEXT, text.encode("utf-8")), self.readFrame())
        # a wrong size would have thrown the stream out of step
        self.connection.send("next")
        self.assertEqual((OPCODE_TEXT, b"next"), self.readFrame())

    def testLargeFrameToReaderThatPauses(self):
        payload = os.urandom(1024 * 1024)
        self.useSmallSendBuffer()
        self.connect()
        thread, result = self.sendInBackground(payload)
        time.sleep(1)
        self.assertEqual([], result, "send() returned although the client has not read anything")
        self.assertEqual((OPCODE_BINARY, payload), self.readFrame())
        thread.join(TIMEOUT)
        self.assertEqual([True], result)
        self.assertAlive()

    def testReaderThatNeverReadsIsClosedAfterTimeout(self):
        self.useSmallSendBuffer()
        with patch("owrx.websocket.SEND_TIMEOUT", 0.5):
            self.connect()
            start = time.monotonic()
            self.assertFalse(self.connection.send(os.urandom(1024 * 1024)))
            elapsed = time.monotonic() - start
            self.assertClosed()
        self.assertGreaterEqual(elapsed, 0.5, "connection closed before the timeout")
        self.assertLess(elapsed, 2.5)
        self.assertEqual("client has not accepted any data for 0.5 seconds", self.connection.closeReason)
        self.assertEqual([], self.errors())

    def testSlowButSteadyReaderIsNotClosed(self):
        # the timeout is about a client that takes nothing at all, not about how long a frame takes to get out
        payload = os.urandom(256 * 1024)
        self.useSmallSendBuffer()
        with patch("owrx.websocket.SEND_TIMEOUT", 0.3):
            self.connect()
            start = time.monotonic()
            thread, result = self.sendInBackground(payload)
            received = bytearray()
            # 10 bytes of header for a frame of this size
            while len(received) < 10 + len(payload):
                received += self.clientSocket.recv(8192)
                time.sleep(0.02)
            elapsed = time.monotonic() - start
            thread.join(TIMEOUT)
        self.assertGreater(elapsed, 0.3, "this was too fast to prove anything")
        self.assertEqual(payload, bytes(received[10:]))
        self.assertEqual([True], result)
        self.assertAlive()

    def testConcurrentSendsDoNotGetMixedUp(self):
        senders = 6
        messages = 40

        def size(index):
            return 1 + (index * 997) % 5000

        def work(sender):
            for index in range(messages):
                self.connection.send(bytes([sender]) * size(index))

        self.useSmallSendBuffer()
        self.connect()
        threads = [threading.Thread(target=work, args=(s,), daemon=True) for s in range(senders)]
        for thread in threads:
            thread.start()
        seen = {s: 0 for s in range(senders)}
        for _ in range(senders * messages):
            opcode, payload = self.readFrame()
            self.assertEqual(OPCODE_BINARY, opcode)
            sender = payload[0]
            # every frame is one sender's message from start to end, and each sender's messages keep their order
            self.assertEqual(bytes([sender]) * size(seen[sender]), payload)
            seen[sender] += 1
        for thread in threads:
            thread.join(TIMEOUT)
        self.assertEqual({s: messages for s in range(senders)}, seen)
        self.assertAlive()

    def testSendToClientThatIsGone(self):
        self.connect()
        self.clientSocket.close()
        results = [self.connection.send(os.urandom(100000)) for _ in range(3)]
        self.assertFalse(results[-1])
        self.assertClosed()
        # a client that goes away is nothing to get upset about
        self.assertEqual([], self.errors())

    def testSendAfterCloseDoesNotComplain(self):
        self.connect()
        self.send(client_frame(OPCODE_CLOSE))
        self.assertClosed()
        self.clientSocket.close()
        self.assertFalse(self.connection.send("too late"))
        self.assertEqual([], self.errors())
        self.assertEqual([], self.warnings())

    def testCongestion(self):
        payload = os.urandom(1024 * 1024)
        self.useSmallSendBuffer()
        self.connect()
        self.assertFalse(self.connection.isCongested())

        # the client does not read, so this gets stuck
        thread, result = self.sendInBackground(payload)
        time.sleep(0.2)
        self.assertTrue(self.connection.isCongested())

        self.assertEqual((OPCODE_BINARY, payload), self.readFrame())
        thread.join(TIMEOUT)
        self.assertEqual([True], result)
        self.assertFalse(self.connection.isCongested())

    def testCongestionAfterClose(self):
        self.connect()
        self.connection.close()
        self.assertClosed()
        # this is what the http server does once we are done. the socket is only gone when the reader is closed, too
        self.connection.handler.rfile.close()
        self.serverSocket.close()
        self.assertTrue(self.connection.isCongested())
