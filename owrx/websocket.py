from owrx.jsons import Encoder
import base64
import hashlib
import json
from multiprocessing import Pipe
import select
import struct
import threading
import time
from abc import ABC, abstractmethod
from datetime import datetime
from ssl import SSLWantReadError, SSLWantWriteError

import logging

logger = logging.getLogger(__name__)

OPCODE_CONTINUATION = 0x00
OPCODE_TEXT_MESSAGE = 0x01
OPCODE_BINARY_MESSAGE = 0x02
OPCODE_CLOSE = 0x08
OPCODE_PING = 0x09
OPCODE_PONG = 0x0A

# status codes for close frames, see RFC 6455 section 7.4.1
CLOSE_PROTOCOL_ERROR = 1002
CLOSE_INVALID_DATA = 1007
CLOSE_MESSAGE_TOO_BIG = 1009

# the largest message we accept from a client, in bytes. what clients send us is small, so this is generous.
MAX_MESSAGE_SIZE = 1024 * 1024
# the time a client gets to deliver the rest of a frame once the first part of it has arrived, in seconds
FRAME_TIMEOUT = 30
# control frames cannot carry more payload than this, see RFC 6455 section 5.5
MAX_CONTROL_PAYLOAD = 125
# the time for which a client may take no data at all before we consider the connection dead, in seconds.
# a phone that goes through a bad spot, or whose browser is in the background for a moment, should survive this.
SEND_TIMEOUT = 30


class WebSocketException(IOError):
    pass


class SendTimeout(WebSocketException):
    """
    The client has not taken any data for too long.
    """

    pass


class ProtocolError(WebSocketException):
    """
    The client has sent something we cannot accept. The code is what we tell it in our close frame.
    """

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Handler(ABC):
    @abstractmethod
    def handleTextMessage(self, connection, message: str):
        pass

    @abstractmethod
    def handleBinaryMessage(self, connection, data: bytes):
        pass

    @abstractmethod
    def handleClose(self):
        pass


class WebSocketConnection(object):
    connections = []

    @staticmethod
    def closeAll():
        for c in WebSocketConnection.connections:
            try:
                c.close()
            except:
                logger.exception("exception while shutting down websocket connections")

    def __init__(self, handler, messageHandler: Handler):
        self.startTime = datetime.now()
        self.handler = handler
        self.handler.connection.setblocking(0)
        self.messageHandler = None
        self.setMessageHandler(messageHandler)
        (self.interruptPipeRecv, self.interruptPipeSend) = Pipe(duplex=False)
        self.open = True
        self.socketError = False
        self.sendLock = threading.Lock()
        # bytes that have been received, but do not make up a complete frame yet
        self.recvBuffer = bytearray()
        # point in time since which recvBuffer has been holding on to an incomplete frame; None if there is no such frame
        self.partialSince = None
        # opcode and payloads of a fragmented message that is still missing its final frame
        self.fragmentOpcode = None
        self.fragments = []
        self.fragmentSize = 0
        # status code to put into our close frame; None for no status
        self.closeCode = None
        # what has made us close the connection, and the level at which that is worth logging
        self.closeReason = None
        self.closeLogLevel = logging.DEBUG
        # number of frames received, and how many of them took more than one read to arrive
        self.framesReceived = 0
        self.splitFrames = 0

        headers = {key.lower(): value for key, value in self.handler.headers.items()}
        self.client = self._describeClient(headers)
        logger.debug("websocket connection from %s, user agent: %s", self.client, headers.get("user-agent", "unknown"))
        if "upgrade" not in headers:
            raise WebSocketException("Upgrade header not found")
        if headers["upgrade"].lower() != "websocket":
            raise WebSocketException("Upgrade header does not contain expected value")
        if "sec-websocket-key" not in headers:
            raise WebSocketException("Websocket key not provided")

        ws_key = headers["sec-websocket-key"]
        shakey = hashlib.sha1()
        shakey.update("{ws_key}258EAFA5-E914-47DA-95CA-C5AB0DC85B11".format(ws_key=ws_key).encode())
        ws_key_toreturn = base64.b64encode(shakey.digest())
        self.handler.wfile.write(
            "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {0}\r\nCQ-CQ-de: HA5KFU\r\n\r\n".format(
                ws_key_toreturn.decode()
            ).encode()
        )
        self.pingTimer = None
        self.resetPing()

    def setMessageHandler(self, messageHandler: Handler):
        self.messageHandler = messageHandler

    def _describeClient(self, headers):
        """
        Tells who is on the other end, for the log.
        """
        address = getattr(self.handler, "client_address", None)
        if isinstance(address, tuple) and len(address) >= 2:
            ip = str(address[0])
            if ip.startswith("::ffff:"):
                # IPv4 client on an IPv6 socket
                ip = ip[7:]
            client = "{0}:{1}".format("[{0}]".format(ip) if ":" in ip else ip, address[1])
        else:
            client = "unknown address"
        if "x-forwarded-for" in headers:
            client += " (forwarded for {0})".format(headers["x-forwarded-for"])
        return client

    def _setCloseReason(self, reason, level=logging.INFO):
        # the first reason is the real one. whatever comes after that is only a consequence of it.
        if self.closeReason is None:
            self.closeReason = reason
            self.closeLogLevel = level

    def get_header(self, size, opcode):
        ws_first_byte = 0b10000000 | (opcode & 0x0F)
        if size > 2 ** 16 - 1:
            # frame size can be increased up to 2^64 by setting the size to 127
            # anything beyond that would need to be segmented into frames. i don't really think we'll need more.
            return bytes(
                [
                    ws_first_byte,
                    127,
                    (size >> 56) & 0xFF,
                    (size >> 48) & 0xFF,
                    (size >> 40) & 0xFF,
                    (size >> 32) & 0xFF,
                    (size >> 24) & 0xFF,
                    (size >> 16) & 0xFF,
                    (size >> 8) & 0xFF,
                    size & 0xFF,
                ]
            )
        elif size > 125:
            # up to 2^16 can be sent using the extended payload size field by putting the size to 126
            return bytes([ws_first_byte, 126, (size >> 8) & 0xFF, size & 0xFF])
        else:
            # 125 bytes binary message in a single unmasked frame
            return bytes([ws_first_byte, size])

    def send(self, data):
        # convenience
        if type(data) == dict:
            # allow_nan = False disallows NaN and Infinty to be encoded. Browser JSON will not parse them anyway.
            data = json.dumps(data, allow_nan=False, cls=Encoder)

        # string-type messages are sent as text frames
        if type(data) == str:
            # encode first: the size in the header counts bytes, not characters
            data = data.encode("utf-8")
            header = self.get_header(len(data), OPCODE_TEXT_MESSAGE)
        # anything else as binary
        else:
            header = self.get_header(len(data), OPCODE_BINARY_MESSAGE)

        return self._sendBytes(header + data)

    def _sendBytes(self, data_to_send):
        # the lock is held until the frame is out completely, so that frames never get mixed up with each other
        with self.sendLock:
            if self.socketError:
                # whoever gets here is merely late. the reason for the error has been logged where it happened.
                logger.debug("_sendBytes() after socket error, ignoring")
            else:
                try:
                    self._write(data_to_send)
                except SendTimeout:
                    logger.debug("socket not returned from select; closing")
                    self.close(
                        socketError=True,
                        reason="client has not accepted any data for {0} seconds".format(SEND_TIMEOUT),
                    )
                # these exception happen when the socket is closed
                except (OSError, ValueError) as e:
                    if not self.open:
                        # we are closing already, so the socket may well be gone
                        logger.debug("%s while writing data: %s", type(e).__name__, e)
                    elif isinstance(e, (ConnectionError, TimeoutError)):
                        # the client is gone. that happens all the time and does not take a stack trace to explain.
                        logger.warning("OSError while writing data: %s", e)
                    elif isinstance(e, OSError):
                        logger.exception("OSError while writing data")
                    else:
                        logger.exception("ValueError while writing data")
                    self.close(socketError=True, reason="error while writing data: {0}".format(e))

        # if socked closed, we failed to send
        return self.open

    def isCongested(self):
        """
        Tells if the client is behind in taking its data, so that whatever we send now has to wait in line.

        This is for data that can be skipped. Holding it back while the client is behind leaves what little the
        connection can carry to the data that cannot be skipped, such as the audio.
        """
        try:
            (_, writable, _) = select.select([], [self.handler.connection], [], 0)
        except (OSError, ValueError):
            # the socket is gone
            return True
        return not writable

    def _write(self, data):
        """
        Hands a frame to the socket.

        The socket only takes what fits into its buffer. If the client is slow in taking its data, that can be less
        than the frame, or nothing at all. We wait for the socket to make room and carry on then: a frame that has
        gone out in part must go out in full, or the client cannot make sense of anything that comes after it.

        A client that takes nothing at all for SEND_TIMEOUT seconds is given up on. How long the frame takes as a
        whole does not matter as long as it keeps moving.
        """
        connection = self.handler.connection
        remaining = memoryview(data)
        lastProgress = time.monotonic()
        while len(remaining):
            readable, writable = [], [connection]
            try:
                sent = connection.send(remaining)
            except (BlockingIOError, SSLWantWriteError):
                sent = 0
            except SSLWantReadError:
                sent = 0
                readable, writable = [connection], []

            if sent:
                remaining = remaining[sent:]
                lastProgress = time.monotonic()
                continue

            if self.socketError:
                # the connection has failed somewhere else in the meantime, so there's no point in going on
                return
            patience = lastProgress + SEND_TIMEOUT - time.monotonic()
            if patience <= 0:
                raise SendTimeout()
            # don't wait for longer than a second at a time so that we notice if the connection fails elsewhere
            select.select(readable, writable, [], min(patience, 1))

    def interrupt(self):
        pipe = self.interruptPipeSend
        if pipe is None:
            logger.debug("interrupt with closed pipe")
            return
        try:
            pipe.send(bytes(0x00))
        except (OSError, ValueError):
            # the read loop has ended and closed the pipe while we were getting here
            logger.debug("interrupt with closed pipe")

    def handle(self):
        WebSocketConnection.connections.append(self)
        try:
            self.read_loop()
        finally:
            logger.debug("websocket loop ended; shutting down")

            self.messageHandler.handleClose()
            self.cancelPing()

            if self.socketError:
                logger.debug("websocket closed in error, skipping close frame")
            else:
                logger.debug("websocket loop ended; sending close frame")

                payload = b"" if self.closeCode is None else struct.pack("!H", self.closeCode)
                self._sendBytes(self.get_header(len(payload), OPCODE_CLOSE) + payload)

            try:
                WebSocketConnection.connections.remove(self)
            except ValueError:
                pass

            # one line per connection that tells why it has ended. without this, a dropped client is guesswork.
            logger.log(
                self.closeLogLevel,
                "websocket connection from %s closed after %.1f seconds: %s "
                "(%d frames received, %d of them in more than one piece)",
                self.client,
                (datetime.now() - self.startTime).total_seconds(),
                "unknown reason" if self.closeReason is None else self.closeReason,
                self.framesReceived,
                self.splitFrames,
            )

    def read_loop(self):
        self.open = True
        connection = self.handler.connection
        try:
            self._feed(self._takeBufferedInput())
            self._receive()
            while self.open:
                timeout = 15
                if self.partialSince is not None:
                    timeout = min(timeout, max(0, self.partialSince + FRAME_TIMEOUT - time.monotonic()))
                (read, _, _) = select.select([self.interruptPipeRecv, connection], [], [], timeout)
                if connection in read:
                    self.resetPing()
                    self._receive()
                if (
                    self.open
                    and self.partialSince is not None
                    and time.monotonic() - self.partialSince >= FRAME_TIMEOUT
                ):
                    logger.warning("timeout while waiting for the rest of a websocket frame; closing connection")
                    self._setCloseReason(
                        "client has not completed a frame within {0} seconds".format(FRAME_TIMEOUT)
                    )
                    self.socketError = True
                    self.open = False
        except ProtocolError as e:
            logger.warning("websocket protocol error: %s; closing connection", e)
            self._setCloseReason("protocol error: {0}".format(e))
            self.closeCode = e.code
        except (ConnectionError, TimeoutError) as e:
            # the network is gone, or the peer has dropped the connection without the usual formalities.
            logger.warning("OSError while reading data; closing connection: %s", e)
            self._setCloseReason("error while reading data: {0}".format(e))
            self.socketError = True
        except OSError as e:
            logger.exception("OSError while reading data; closing connection")
            self._setCloseReason("error while reading data: {0}".format(e))
            self.socketError = True
        finally:
            self.open = False

            pipe = self.interruptPipeSend
            self.interruptPipeSend = None
            pipe.close()
            # drain messages left in the queue so that the queue can be successfully closed
            # this is necessary since python keeps the file descriptors open otherwise
            try:
                while True:
                    self.interruptPipeRecv.recv()
            except EOFError:
                pass
            self.interruptPipeRecv.close()
            self.interruptPipeRecv = None

    def _takeBufferedInput(self):
        """
        The request that got us here has been parsed through handler.rfile, which is a buffered reader. If the client
        has sent its first frame right behind the request, that reader already holds it, and it will never show up on
        the socket. Everything after this comes from the socket directly.
        """
        peek = getattr(self.handler.rfile, "peek", None)
        if peek is None:
            return b""
        try:
            return peek()
        except (OSError, ValueError):
            return b""

    def _receive(self):
        """
        Reads whatever the socket has got for us right now.

        This is where a frame can arrive in parts. Nothing guarantees that a frame comes in a single read, since TCP
        delivers a stream of bytes that knows nothing about our frames. Whatever does not make up a complete frame
        yet stays in recvBuffer until the rest of it arrives.
        """
        # a frame that is already waiting in the buffer when we get here has not made it in one piece
        waitingSince = self.partialSince
        framesBefore = self.framesReceived
        while self.open:
            try:
                data = self.handler.connection.recv(4096)
            except (BlockingIOError, SSLWantReadError, SSLWantWriteError):
                # nothing left to read for now
                break
            if not data:
                if self.recvBuffer:
                    logger.warning("incomplete read on websocket; closing connection")
                    self._setCloseReason("connection closed by the client in the middle of a frame")
                else:
                    self._setCloseReason("connection closed by the client without a close frame", logging.DEBUG)
                self.socketError = True
                self.open = False
                return
            self._feed(data)
            if waitingSince is not None and self.framesReceived > framesBefore:
                self._reportSplitFrame(time.monotonic() - waitingSince)
                waitingSince = None

        # the socket has nothing more for us. if there's still part of a frame left, the rest of it is yet to arrive.
        if not self.recvBuffer:
            self.partialSince = None
        elif self.partialSince is None or self.framesReceived > framesBefore:
            # it's not the frame we have been waiting for before, so the clock starts now
            self.partialSince = time.monotonic()

    def _reportSplitFrame(self, waited):
        self.splitFrames += 1
        # the first one on a connection is worth a line in the log, since this is what used to get clients dropped.
        logger.log(
            logging.INFO if self.splitFrames == 1 else logging.DEBUG,
            "websocket frame from %s arrived in more than one piece, the last of them after %d ms",
            self.client,
            waited * 1000,
        )

    def _feed(self, data):
        """
        Adds received data to the buffer and handles all the frames that are complete.
        """
        self.recvBuffer += data
        while self.open:
            frame = self._parseFrame()
            if frame is None:
                break
            self.framesReceived += 1
            self._handleFrame(*frame)

    def _parseFrame(self):
        """
        Takes one frame off the start of the buffer and returns it as a (fin, opcode, payload) tuple.

        Returns None and leaves the buffer untouched if it does not hold a complete frame.
        """
        buffer = self.recvBuffer
        available = len(buffer)
        if available < 2:
            return None
        fin = bool(buffer[0] & 0x80)
        opcode = buffer[0] & 0x0F
        masked = buffer[1] & 0x80
        length = buffer[1] & 0x7F
        offset = 2
        if length == 126:
            if available < 4:
                return None
            (length,) = struct.unpack_from("!H", buffer, 2)
            offset = 4
        elif length == 127:
            if available < 10:
                return None
            (length,) = struct.unpack_from("!Q", buffer, 2)
            offset = 10
        # check this before the payload arrives. there's no point in buffering what we are going to turn down.
        if length > MAX_MESSAGE_SIZE:
            raise ProtocolError(CLOSE_MESSAGE_TOO_BIG, "frame of {0} bytes is too big".format(length))
        if masked:
            offset += 4
        end = offset + length
        if available < end:
            return None
        payload = bytes(buffer[offset:end])
        if masked:
            payload = self._unmask(bytes(buffer[offset - 4:offset]), payload)
        del buffer[:end]
        return fin, opcode, payload

    @staticmethod
    def _unmask(key, data):
        length = len(data)
        if not length:
            return data
        # XOR all of it in one go as big integers. this is a lot faster than doing it byte by byte.
        mask = (key * (length // 4 + 1))[:length]
        return (int.from_bytes(data, "big") ^ int.from_bytes(mask, "big")).to_bytes(length, "big")

    def _handleFrame(self, fin, opcode, payload):
        if opcode == OPCODE_TEXT_MESSAGE or opcode == OPCODE_BINARY_MESSAGE:
            if self.fragmentOpcode is not None:
                raise ProtocolError(CLOSE_PROTOCOL_ERROR, "new message started inside a fragmented message")
            if fin:
                self._handleMessage(opcode, payload)
            else:
                # first part of a fragmented message. the rest follows in continuation frames.
                self.fragmentOpcode = opcode
                self.fragments = [payload]
                self.fragmentSize = len(payload)
        elif opcode == OPCODE_CONTINUATION:
            if self.fragmentOpcode is None:
                raise ProtocolError(CLOSE_PROTOCOL_ERROR, "continuation frame without a message to continue")
            self.fragmentSize += len(payload)
            if self.fragmentSize > MAX_MESSAGE_SIZE:
                raise ProtocolError(
                    CLOSE_MESSAGE_TOO_BIG, "fragmented message of more than {0} bytes is too big".format(MAX_MESSAGE_SIZE)
                )
            self.fragments.append(payload)
            if fin:
                opcode = self.fragmentOpcode
                payload = b"".join(self.fragments)
                self.fragmentOpcode = None
                self.fragments = []
                self.fragmentSize = 0
                self._handleMessage(opcode, payload)
        elif opcode == OPCODE_PING:
            self.sendPong(payload)
        elif opcode == OPCODE_PONG:
            # since every read resets the ping timer, there's nothing to do here.
            pass
        elif opcode == OPCODE_CLOSE:
            logger.debug("websocket close frame received; closing connection")
            if len(payload) >= 2:
                # the status code goes back to the client in our own close frame
                (self.closeCode,) = struct.unpack_from("!H", payload)
                self._setCloseReason("close frame from the client, status {0}".format(self.closeCode), logging.DEBUG)
            else:
                self._setCloseReason("close frame from the client, no status", logging.DEBUG)
            self.open = False
        else:
            logger.warning("unsupported opcode: {0}".format(opcode))

    def _handleMessage(self, opcode, payload):
        if opcode == OPCODE_TEXT_MESSAGE:
            try:
                message = payload.decode("utf-8")
            except UnicodeDecodeError:
                raise ProtocolError(CLOSE_INVALID_DATA, "text message is not valid UTF-8")
            try:
                self.messageHandler.handleTextMessage(self, message)
            except Exception:
                logger.exception("Exception in websocket handler handleTextMessage()")
        else:
            try:
                self.messageHandler.handleBinaryMessage(self, payload)
            except Exception:
                logger.exception("Exception in websocket handler handleBinaryMessage()")

    def close(self, socketError: bool = False, reason: str = None):
        # only set flag if it is True
        if socketError:
            self.socketError = True
        if reason is not None:
            self._setCloseReason(reason, logging.INFO if socketError else logging.DEBUG)
        if not self.open:
            return
        # nobody has told us why, so all we know is that it was not the client's idea
        self._setCloseReason("closed by the server", logging.INFO if socketError else logging.DEBUG)
        self.open = False
        self.interrupt()

    def cancelPing(self):
        if self.pingTimer:
            old = self.pingTimer
            self.pingTimer = None
            old.cancel()

    def resetPing(self):
        self.cancelPing()
        if not self.open:
            logger.debug("resetPing() while closed. passing...")
            return
        self.pingTimer = threading.Timer(30, self.sendPing)
        self.pingTimer.start()

    def sendPing(self):
        header = self.get_header(0, OPCODE_PING)
        self._sendBytes(header)
        self.resetPing()

    def sendPong(self, payload: bytes = b""):
        # a pong carries the payload of the ping it answers, see RFC 6455 section 5.5.3
        payload = payload[:MAX_CONTROL_PAYLOAD]
        header = self.get_header(len(payload), OPCODE_PONG)
        self._sendBytes(header + payload)
