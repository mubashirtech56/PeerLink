import hashlib
import io
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest

from src.application.file_transfer import FileTransfer, makesafename, filesha256
from src.application.message import FILE_META, FILE_CHUNK, FILE_END, FILE_ACCEPT, ERROR, createmessage, parsemessage
from src.transport.tcp.tcp_client import PeerConnection, connecttopeer


def waitinbox(transfer):
    for i in range(250):
        if len(transfer.inbox)>0:
            return True
        time.sleep(0.02)
    return False


def waitmessage(got,msgtype):
    for i in range(250):
        if msgtype in got:
            return True
        time.sleep(0.02)
    return False


def reader(peer,transfer,got):
    try:
        while True:
            msgtype,payload=parsemessage(peer.recv())
            got.append(msgtype)
            transfer.handlemessage(peer,msgtype,payload)
    except Exception:
        pass


class TestFileTransfer(unittest.TestCase):
    def setUp(self):
        self.oldout=sys.stdout
        sys.stdout=io.StringIO()
        self.dir=tempfile.mkdtemp()
        self.inbox=os.path.join(self.dir,"inbox")
        listener=socket.create_server(("127.0.0.1",0))
        self.peer=connecttopeer("127.0.0.1",listener.getsockname()[1])
        conn,addr=listener.accept()
        listener.close()
        self.other=PeerConnection(conn,addr)
        self.sender=FileTransfer()
        self.receiver=FileTransfer(self.inbox)
        self.got=[]
        self.t1=threading.Thread(target=reader,args=(self.peer,self.sender,self.got))
        self.t2=threading.Thread(target=reader,args=(self.other,self.receiver,[]))
        self.t1.start()
        self.t2.start()

    def tearDown(self):
        self.peer.close()
        self.other.close()
        self.t1.join()
        self.t2.join()
        shutil.rmtree(self.dir)
        sys.stdout=self.oldout

    def send(self,name,data):
        path=os.path.join(self.dir,name)
        with open(path,"wb") as f:
            f.write(data)
        self.assertTrue(self.sender.sendfile(self.peer,path))

    def received(self,data):
        self.assertTrue(waitinbox(self.receiver))
        path=self.receiver.nextfile()
        self.assertEqual(filesha256(path),hashlib.sha256(data).hexdigest())
        with open(path,"rb") as f:
            self.assertEqual(f.read(),data)
        return path

    def test_text_empty_binary(self):
        for name,data in [("hello.txt",b"hello peer\n"),("empty.txt",b""),("data.bin",os.urandom(200*1024))]:
            self.send(name,data)
            self.received(data)

    def test_evilname(self):
        sha=hashlib.sha256(b"evil").hexdigest()
        self.peer.send(createmessage(FILE_META,"../evil.txt|4|"+sha+"|1024"))
        self.assertTrue(waitmessage(self.got,FILE_ACCEPT))
        self.peer.send(createmessage(FILE_CHUNK,b"evil"))
        self.peer.send(createmessage(FILE_END,sha))
        self.assertEqual(self.received(b"evil"),os.path.join(self.inbox,"evil.txt"))
        self.assertEqual(os.listdir(self.dir),["inbox"])

    def test_makesafename(self):
        self.assertEqual(makesafename("../evil.txt"),"evil.txt")
        self.assertEqual(makesafename("C:\\docs\\my file.txt"),"my_file.txt")
        self.assertEqual(makesafename("CON.txt"),"_CON.txt")
        self.assertEqual(makesafename("..."),"file")

    def test_corruptchunk(self):
        peer=self.peer

        # changes the one "Z" byte to "Y", so only one chunk is damaged on the wire
        def badsend(data):
            PeerConnection.send(peer,data.replace(b"Z",b"Y"))

        self.peer.send=badsend
        self.send("bad.bin",b"a"*1500+b"Z"+b"a"*1500)
        self.assertTrue(waitmessage(self.got,ERROR))
        self.assertEqual(self.receiver.inbox,[])
        self.assertEqual(os.listdir(self.inbox),[])

    def test_resume(self):
        data=os.urandom(5000)
        os.makedirs(self.inbox)
        with open(os.path.join(self.inbox,"big.bin.part"),"wb") as f:
            f.write(data[:2048])
        with open(os.path.join(self.inbox,"big.bin.part.info"),"w") as f:
            f.write("5000|"+hashlib.sha256(data).hexdigest())
        self.send("big.bin",data)
        self.received(data)
        self.assertEqual(self.sender.acceptoffset,2048)


if __name__=="__main__":
    unittest.main()
