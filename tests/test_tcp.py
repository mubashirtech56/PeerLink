import io
import socket
import sys
import time
import unittest

from src.transport.tcp.framing import encodemessage, decodemessage, FrameTooLargeError, MAX_FRAME_SIZE
from src.transport.tcp.tcp_server import TCPServer
from src.transport.tcp.tcp_client import connecttopeer


def waitfor(check,timeout=3):
    end=time.time()+timeout
    while time.time()<end:
        if check():
            return True
        time.sleep(0.02)
    return False


class TestFraming(unittest.TestCase):
    def test_roundtrip(self):
        payload,rest=decodemessage(encodemessage(b"hello")+b"next")
        self.assertEqual(payload,b"hello")
        self.assertEqual(rest,b"next")

    def test_emptyframe(self):
        self.assertEqual(decodemessage(encodemessage(b"")),(b"",b""))

    def test_twohalves(self):
        frame=encodemessage(b"split me in two")
        payload,buf=decodemessage(frame[:7])
        self.assertIsNone(payload)
        payload,buf=decodemessage(buf+frame[7:])
        self.assertEqual(payload,b"split me in two")

    def test_toolarge(self):
        with self.assertRaises(FrameTooLargeError):
            encodemessage(b"x"*(MAX_FRAME_SIZE+1))
        with self.assertRaises(FrameTooLargeError):
            decodemessage((MAX_FRAME_SIZE+1).to_bytes(4,"big"))


class TestConnection(unittest.TestCase):
    def setUp(self):
        self.oldout=sys.stdout
        sys.stdout=io.StringIO()

    def tearDown(self):
        sys.stdout=self.oldout

    def test_multipeer_and_stop(self):
        got=[]
        server=TCPServer("127.0.0.1",0,lambda peer,data:got.append(data))
        server.start()
        clients=[connecttopeer("127.0.0.1",server.port) for i in range(3)]
        for i in range(3):
            clients[i].send(("peer"+str(i)).encode())
        self.assertTrue(waitfor(lambda:len(got)==3))
        self.assertEqual(sorted(got),[b"peer0",b"peer1",b"peer2"])
        self.assertEqual(len(server.getpeers()),3)
        server.stop()
        for c in clients:
            c.close()
        self.assertTrue(waitfor(lambda:server.getpeers()==[]))
        self.assertFalse(server.running)

    def test_closedport(self):
        s=socket.socket()
        s.bind(("127.0.0.1",0))
        port=s.getsockname()[1]
        s.close()
        with self.assertRaises(ConnectionError):
            connecttopeer("127.0.0.1",port,timeout=3)


if __name__=="__main__":
    unittest.main()
