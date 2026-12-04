import threading
import time
import unittest
from unittest.mock import Mock, call

try:
    from owrx.connection import Client
except ImportError:
    # owrx.connection pulls in the dsp modules, and those need the csdr bindings
    Client = None


@unittest.skipIf(Client is None, "owrx.connection needs the csdr bindings, which are not installed here")
class ClientSendQueueTest(unittest.TestCase):
    def testFullSendQueueTellsConnectionWhyItIsClosed(self):
        class TestClient(Client):
            def handleTextMessage(self, conn, message):
                pass

        release = threading.Event()
        conn = Mock()
        # a client that does not take any data: the first message never gets out
        conn.send.side_effect = lambda data: release.wait(10) or True

        client = TestClient(conn)
        try:
            # one message is stuck in send(), 100 more fit into the queue. the next one is one too many.
            for i in range(200):
                client.mp_send(i)
                if conn.close.called:
                    break
            self.assertTrue(conn.close.called, "connection has not been closed")
            self.assertEqual(
                call(socketError=True, reason="send queue is full, client is not keeping up"),
                conn.close.call_args_list[0],
            )
        finally:
            release.set()
            client.close()
            # the queue thread unsets the queue on its way out
            deadline = time.monotonic() + 5
            while client.multithreadingQueue is not None and time.monotonic() < deadline:
                time.sleep(0.01)
        self.assertIsNone(client.multithreadingQueue, "queue thread is still running")
