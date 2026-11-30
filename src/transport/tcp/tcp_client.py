"""TCP client."""

import socket
import sys
import threading

from src.utils.constants import TCP_PORT
from src.transport.tcp.framing import sendframe, recvframe


class PeerConnection:
    def __init__(self,sock,addr):
        self.sock=sock
        self.addr=addr
        self.name=addr[0]+":"+str(addr[1])
        self.sendLock=threading.Lock()
        self.closed=False

    def send(self,data):
        # lock so two threads never mix their frames
        self.sendLock.acquire()
        try:
            sendframe(self.sock,data)
        finally:
            self.sendLock.release()

    def recv(self):
        return recvframe(self.sock)

    def close(self):
        if self.closed:
            return
        self.closed=True
        # shutdown wakes up any thread that is blocked in recv() on this socket
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()


class PeerRegistry:
    def __init__(self):
        self.peers={}
        self.lock=threading.Lock()

    def add(self,name,peer):
        self.lock.acquire()
        self.peers[name]=peer
        self.lock.release()

    def get(self,name):
        self.lock.acquire()
        peer=self.peers.get(name)
        self.lock.release()
        return peer

    def remove(self,name):
        self.lock.acquire()
        peer=self.peers.pop(name,None)
        self.lock.release()
        if peer!=None:
            peer.close()

    def getnames(self):
        self.lock.acquire()
        names=list(self.peers.keys())
        self.lock.release()
        return names

    def closeall(self):
        for name in self.getnames():
            self.remove(name)


def connecttopeer(host,port,timeout=5.0):
    sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    # without a timeout connect() can hang for a long time if the peer is down
    sock.settimeout(timeout)
    target=host+":"+str(port)
    try:
        sock.connect((host,port))
    except socket.timeout:
        sock.close()
        raise ConnectionError("could not connect to "+target+" (timed out after "+str(timeout)+" s)")
    except ConnectionRefusedError:
        sock.close()
        raise ConnectionError("could not connect to "+target+" (connection refused, is the peer running?)")
    except OSError as e:
        sock.close()
        raise ConnectionError("could not connect to "+target+" ("+str(e)+")")
    sock.settimeout(None)
    print("[client] connected to",target)
    return PeerConnection(sock,(host,port))


if __name__=="__main__":
    host="127.0.0.1"
    port=TCP_PORT
    if len(sys.argv)>1:
        host=sys.argv[1]
    if len(sys.argv)>2:
        port=int(sys.argv[2])
    peer=connecttopeer(host,port)
    print("Type a line and press Enter to send it as one frame. Empty line quits.")
    while True:
        line=input("> ")
        if line=="":
            break
        peer.send(line.encode("utf-8"))
    peer.close()
