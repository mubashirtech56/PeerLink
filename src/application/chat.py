import sys
import threading
import time

from src.application.message import CHAT, CONNECT_REQUEST, CONNECT_ACCEPT, CONNECT_REJECT, MessageError, createmessage, parsemessage
from src.application.file_transfer import defaulttransfer, sendfile
from src.discovery.broadcast import UDPBroadcastDiscovery
from src.transport.tcp.framing import ConnectionClosedError, FrameTooLargeError
from src.transport.tcp.tcp_client import PeerRegistry, connecttopeer
from src.transport.tcp.tcp_server import startserver

MAX_INBOX=1000

inbox=[]
inboxLock=threading.Lock()


def makechatpayload(name,text):
    name=name.replace("|","/")
    timeText=time.strftime("%H:%M:%S")
    return name+"|"+timeText+"|"+text


def parsechat(payload):
    text=payload.decode("utf-8","replace")
    # maxsplit=2 so a "|" inside the text is not cut
    parts=text.split("|",2)
    if len(parts)<3:
        return "unknown","--:--:--",text
    return parts[0],parts[1],parts[2]


def showline(line):
    try:
        print(line)
    except UnicodeEncodeError:
        print(line.encode("ascii","backslashreplace").decode("ascii"))


def addtoinbox(name,timeText,text):
    inboxLock.acquire()
    inbox.append((name,timeText,text))
    if len(inbox)>MAX_INBOX:
        inbox.pop(0)
    inboxLock.release()


def sendmessage(peer,message,name="anonymous"):
    data=createmessage(CHAT,makechatpayload(name,message))
    peer.send(data)


def receivemessage():
    inboxLock.acquire()
    if len(inbox)==0:
        msg=None
    else:
        msg=inbox.pop(0)
    inboxLock.release()
    return msg


class ChatApp:
    def __init__(self,name,port,host="0.0.0.0",onChat=None,otherHandler=None,rendezvous_server=None):
        self.name=name
        self.onChat=onChat
        self.otherHandler=otherHandler
        self.registry=PeerRegistry()
        self.pending_requests={}
        self.allowed_peers=set()
        self.server=startserver(host,port,self.handlemessage)
        self.port=self.server.port
        self.discovery=UDPBroadcastDiscovery(
            username=name,
            tcp_port=self.port,
            udp_port=5001,
            rendezvous_server=rendezvous_server,
        )
        self.discovery.start()

    def connect(self,host,port):
        peer=connecttopeer(host,port)
        self.registry.add(peer.name,peer)
        # the server does not read peers we connected to, so start a reader
        t=threading.Thread(target=self.readloop,args=(peer,),daemon=True)
        t.start()
        return peer

    def readloop(self,peer):
        while True:
            try:
                data=peer.recv()
            except (ConnectionClosedError,FrameTooLargeError,OSError):
                break
            self.handlemessage(peer,data)
        print("[chat] disconnected from",peer.name)
        self.registry.remove(peer.name)

    def handlemessage(self,peer,data):
        try:
            msgType,payload=parsemessage(data)
        except MessageError as e:
            print("[chat] bad message from",peer.name,":",e)
            return
        if msgType==CHAT:
            name,timeText,text=parsechat(payload)
            line="["+timeText+"] "+name+": "+text
            addtoinbox(name,timeText,text)
            if self.onChat!=None:
                self.onChat(line)
            showline(line)
        elif msgType==CONNECT_REQUEST:
            requester=payload.decode("utf-8","replace")
            self.pending_requests[requester]=peer
            print("[chat] connection request from",requester,"- use /accept",requester,"or /reject",requester)
        elif msgType==CONNECT_ACCEPT:
            requester=payload.decode("utf-8","replace")
            self.allowed_peers.add(peer)
            print("[chat]",requester,"accepted your connection")
        elif msgType==CONNECT_REJECT:
            print("[chat]",payload.decode("utf-8","replace"),"rejected your connection")
        elif self.otherHandler!=None:
            self.otherHandler(peer,msgType,payload)

    def getallpeers(self):
        peers=[]
        for peer in self.server.getpeers():
            if peer in self.allowed_peers:
                peers.append(peer)
        for name in self.registry.getnames():
            peer=self.registry.get(name)
            if peer!=None and peer in self.allowed_peers:
                peers.append(peer)
        return peers

    def getpeernames(self):
        names=[]
        for peer in self.getallpeers():
            names.append(peer.name)
        return names

    def sendtoall(self,text):
        if text.strip()=="":
            return 0
        count=0
        for peer in self.getallpeers():
            try:
                sendmessage(peer,text,self.name)
                count+=1
            except OSError as e:
                print("[chat] could not send to",peer.name,":",e)
        return count

    def stop(self):
        self.discovery.stop()
        self.server.stop()
        self.registry.closeall()

    def getonlinepeers(self):
        peers=[]
        for peer_id,info in self.discovery.get_peers().items():
            peers.append((peer_id,info))
        return peers

    def requestconnection(self,username):
        matches=[]
        for peer_id,info in self.discovery.get_peers().items():
            if info.get("username")==username:
                matches.append(info)
        if len(matches)==0:
            print("[chat] no online peer named",username)
            return
        info=matches[0]
        try:
            peer=self.connect(info["ip"],int(info["tcp_port"]))
            peer.send(createmessage(CONNECT_REQUEST,self.name))
            print("[chat] request sent to",username,"; waiting for acceptance")
        except Exception as e:
            print("[chat] could not request",username+":",e)

    def acceptrequest(self,username):
        peer=self.pending_requests.pop(username,None)
        if peer==None:
            print("[chat] no pending request from",username)
            return
        self.allowed_peers.add(peer)
        peer.send(createmessage(CONNECT_ACCEPT,self.name))
        print("[chat] accepted",username)

    def rejectrequest(self,username):
        peer=self.pending_requests.pop(username,None)
        if peer==None:
            print("[chat] no pending request from",username)
            return
        peer.send(createmessage(CONNECT_REJECT,self.name))
        peer.close()
        print("[chat] rejected",username)


def tryconnect(app,host,portText):
    if not portText.isdigit():
        print("[chat] port must be a number")
        return
    try:
        peer=app.connect(host,int(portText))
        app.allowed_peers.add(peer)
    except ConnectionError as e:
        print("[chat]",e)


def sendfiletoall(app,path):
    peers=app.getallpeers()
    if len(peers)==0:
        print("[chat] no peers connected, use /connect HOST PORT")
    for peer in peers:
        sendfile(peer,path)


def main():
    if len(sys.argv)<3 or not sys.argv[2].isdigit():
        print("usage: python -m src.application.chat NAME PORT [HOST PORT]")
        return
    app=ChatApp(sys.argv[1],int(sys.argv[2]),"0.0.0.0",None,defaulttransfer.handlemessage)
    if len(sys.argv)>=5:
        tryconnect(app,sys.argv[3],sys.argv[4])
    print("Type a message to send it to all peers. Commands: /online, /request NAME, /accept NAME, /reject NAME, /peers, /connect HOST PORT, /sendfile PATH, /quit")
    while True:
        try:
            line=input()
        except (EOFError,KeyboardInterrupt):
            break
        line=line.strip()
        if line=="":
            continue
        if line=="/quit":
            break
        if line=="/peers":
            names=app.getpeernames()
            if len(names)==0:
                print("[chat] no peers connected")
            for name in names:
                print("  ",name)
        elif line=="/online":
            online=app.getonlinepeers()
            if len(online)==0:
                print("[chat] no peers found")
            for peer_id,info in online:
                print("  "+info["username"]+" - "+info["ip"]+":"+str(info["tcp_port"])+" ("+peer_id+")")
        elif line.startswith("/request "):
            username=line[len("/request "):].strip()
            if username=="":
                print("usage: /request NAME")
            else:
                app.requestconnection(username)
        elif line.startswith("/accept "):
            username=line[len("/accept "):].strip()
            app.acceptrequest(username)
        elif line.startswith("/reject "):
            username=line[len("/reject "):].strip()
            app.rejectrequest(username)
        elif line.startswith("/connect"):
            parts=line.split()
            if len(parts)!=3:
                print("usage: /connect HOST PORT")
            else:
                tryconnect(app,parts[1],parts[2])
        elif line=="/sendfile" or line.startswith("/sendfile "):
            path=line[len("/sendfile"):].strip().strip('"')
            if path=="":
                print("usage: /sendfile PATH")
            else:
                sendfiletoall(app,path)
        else:
            count=app.sendtoall(line)
            if count==0:
                print("[chat] no peers connected, use /connect HOST PORT")
    app.stop()


if __name__=="__main__":
    main()
