"""TCP server."""

import socket
import sys
import threading

from src.utils.constants import TCP_PORT
from src.transport.tcp.framing import ConnectionClosedError, FrameTooLargeError
from src.transport.tcp.tcp_client import PeerConnection


class TCPServer:
    def __init__(self,host,port,onMessage=None):
        self.host=host
        self.port=port
        self.onMessage=onMessage
        self.sock=None
        self.running=False
        self.peerList=[]
        self.lock=threading.Lock()

    def start(self):
        self.sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        # lets us restart the server at once without "address already in use"
        self.sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        self.sock.bind((self.host,self.port))
        self.port=self.sock.getsockname()[1]
        self.sock.listen(10)
        # accept() wakes up every second so stop() can end the loop
        self.sock.settimeout(1.0)
        self.running=True
        t=threading.Thread(target=self.acceptloop,daemon=True)
        t.start()
        print("[server] listening on",self.host,self.port)

    def acceptloop(self):
        while self.running:
            try:
                conn,addr=self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            conn.settimeout(None)
            peer=PeerConnection(conn,addr)
            self.lock.acquire()
            self.peerList.append(peer)
            self.lock.release()
            t=threading.Thread(target=self.handlepeer,args=(peer,),daemon=True)
            t.start()

    def handlepeer(self,peer):
        print("[server] peer connected:",peer.name)
        while self.running:
            try:
                data=peer.recv()
            except ConnectionClosedError:
                break
            except FrameTooLargeError as e:
                print("[server] bad frame from",peer.name,":",e)
                break
            except OSError:
                break
            if self.onMessage==None:
                print("[server]",peer.name,"sent",len(data),"bytes")
                continue
            try:
                self.onMessage(peer,data)
            except Exception as e:
                print("[server] error while handling message from",peer.name,":",e)
        self.removepeer(peer)
        print("[server] peer disconnected:",peer.name)

    def removepeer(self,peer):
        self.lock.acquire()
        if peer in self.peerList:
            self.peerList.remove(peer)
        self.lock.release()
        peer.close()

    def getpeers(self):
        self.lock.acquire()
        peers=list(self.peerList)
        self.lock.release()
        return peers

    def stop(self):
        self.running=False
        if self.sock!=None:
            self.sock.close()
        for peer in self.getpeers():
            peer.close()
        print("[server] stopped")


def startserver(host,port,onMessage=None):
    server=TCPServer(host,port,onMessage)
    server.start()
    return server


if __name__=="__main__":
    port=TCP_PORT
    if len(sys.argv)>1:
        port=int(sys.argv[1])
    server=startserver("0.0.0.0",port)
    try:
        input("Press Enter to stop the server\n")
    except KeyboardInterrupt:
        pass
    server.stop()
