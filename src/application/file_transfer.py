"""File transfer application logic."""

import hashlib
import os
import threading

from src.utils.constants import CHUNK_SIZE
from src.application.message import FILE_META, FILE_ACCEPT, FILE_CHUNK, FILE_END, ERROR, createmessage

SAVE_FOLDER="received_files"
ACCEPT_TIMEOUT=10
SAFE_CHARS="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-_"
RESERVED_NAMES=["CON","PRN","AUX","NUL","COM1","COM2","COM3","COM4","LPT1","LPT2","LPT3"]


def filesha256(path):
    # read in pieces so a big file is never fully in memory
    sha=hashlib.sha256()
    with open(path,"rb") as f:
        while True:
            piece=f.read(65536)
            if piece==b"":
                break
            sha.update(piece)
    return sha.hexdigest()


def makesafename(name):
    name=name.replace("\\","/")
    name=name.split("/")[-1]
    safe=""
    for ch in name:
        if ch in SAFE_CHARS:
            safe+=ch
        else:
            safe+="_"
    while ".." in safe:
        safe=safe.replace("..",".")
    safe=safe.strip(".")
    if safe=="":
        safe="file"
    if safe.split(".")[0].upper() in RESERVED_NAMES:
        safe="_"+safe
    return safe[:100]


def makeuniquepath(folder,name):
    base,ext=os.path.splitext(name)
    path=os.path.join(folder,name)
    num=1
    while os.path.exists(path):
        path=os.path.join(folder,base+"_"+str(num)+ext)
        num+=1
    return path


def readtext(path):
    if not os.path.exists(path):
        return ""
    with open(path,"r") as f:
        return f.read()


def writetext(path,text):
    with open(path,"w") as f:
        f.write(text)


def removefile(path):
    if os.path.exists(path):
        os.remove(path)


class FileTransfer:
    def __init__(self,savefolder=SAVE_FOLDER):
        self.savefolder=savefolder
        self.inbox=[]
        self.states={}
        self.lock=threading.Lock()
        self.acceptevent=threading.Event()
        self.waitingname=None
        self.acceptoffset=-1

    def sendfile(self,peer,filepath):
        if not os.path.isfile(filepath):
            print("[file] file not found:",filepath)
            return False
        size=os.path.getsize(filepath)
        sha=filesha256(filepath)
        name=os.path.basename(filepath).replace("|","_")
        meta=name+"|"+str(size)+"|"+sha+"|"+str(CHUNK_SIZE)
        self.acceptevent.clear()
        self.acceptoffset=-1
        self.waitingname=peer.name
        try:
            peer.send(createmessage(FILE_META,meta))
        except OSError as e:
            print("[file] could not send FILE_META to",peer.name,":",e)
            return False
        # FILE_ACCEPT arrives on the reader thread, which sets the event
        gotreply=self.acceptevent.wait(ACCEPT_TIMEOUT)
        self.waitingname=None
        if not gotreply:
            print("[file] no FILE_ACCEPT from",peer.name,"after",ACCEPT_TIMEOUT,"seconds, transfer cancelled")
            return False
        offset=self.acceptoffset
        if offset<0 or offset>size:
            print("[file]",peer.name,"refused",name)
            return False
        if offset>0:
            print("[file] resuming",name,"from byte",offset,"of",size)
        else:
            print("[file] sending",name,"("+str(size),"bytes) to",peer.name)
        sent=offset
        nextpercent=10
        try:
            with open(filepath,"rb") as f:
                f.seek(offset)
                while True:
                    chunk=f.read(CHUNK_SIZE)
                    if chunk==b"":
                        break
                    peer.send(createmessage(FILE_CHUNK,chunk))
                    sent+=len(chunk)
                    percent=sent*100//size
                    if percent>=nextpercent:
                        print("[file] sent",str(percent)+"%")
                        nextpercent=percent-percent%10+10
            peer.send(createmessage(FILE_END,sha))
        except OSError as e:
            print("[file] sending",name,"stopped at byte",sent,":",e)
            return False
        print("[file] finished sending",name)
        return True

    def handlemessage(self,peer,msgtype,payload):
        if msgtype==FILE_META:
            self.startreceive(peer,payload)
        elif msgtype==FILE_CHUNK:
            self.writechunk(peer,payload)
        elif msgtype==FILE_END:
            self.finishreceive(peer)
        elif msgtype==FILE_ACCEPT:
            self.gotaccept(peer,payload)
        elif msgtype==ERROR:
            print("[file] error from",peer.name,":",payload.decode("utf-8","replace"))
            if peer.name==self.waitingname:
                self.acceptoffset=-1
                self.acceptevent.set()

    def gotaccept(self,peer,payload):
        if peer.name!=self.waitingname:
            return
        text=payload.decode("utf-8","replace")
        if text.isdigit():
            self.acceptoffset=int(text)
        else:
            self.acceptoffset=-1
        self.acceptevent.set()

    def senderror(self,peer,text):
        print("[file]",text)
        try:
            peer.send(createmessage(ERROR,text))
        except OSError:
            pass

    def startreceive(self,peer,payload):
        parts=payload.decode("utf-8","replace").split("|")
        if len(parts)!=4 or not parts[1].isdigit() or len(parts[2])!=64:
            self.senderror(peer,"bad FILE_META from "+peer.name)
            return
        name=makesafename(parts[0])
        size=int(parts[1])
        sha=parts[2].lower()
        if not os.path.isdir(self.savefolder):
            os.makedirs(self.savefolder)
        partpath=os.path.join(self.savefolder,name+".part")
        infopath=partpath+".info"
        info=str(size)+"|"+sha
        offset=0
        # resume only if the old .part belongs to the same file (same size and SHA-256)
        if os.path.exists(partpath) and readtext(infopath)==info:
            offset=os.path.getsize(partpath)
            if offset>size:
                offset=0
        if offset==0:
            open(partpath,"wb").close()
            writetext(infopath,info)
        state={"name":name,"size":size,"sha":sha,"partpath":partpath,"received":offset,"nextpercent":10}
        self.lock.acquire()
        self.states[peer.name]=state
        self.lock.release()
        if offset>0:
            print("[file] resuming",name,"from",peer.name,"at byte",offset,"of",size)
        else:
            print("[file] receiving",name,"("+str(size),"bytes) from",peer.name)
        peer.send(createmessage(FILE_ACCEPT,str(offset)))

    def writechunk(self,peer,payload):
        self.lock.acquire()
        state=self.states.get(peer.name)
        self.lock.release()
        if state==None:
            print("[file] FILE_CHUNK without FILE_META from",peer.name)
            return
        if state["received"]+len(payload)>state["size"]:
            self.dropstate(peer)
            removefile(state["partpath"])
            removefile(state["partpath"]+".info")
            self.senderror(peer,"more data than announced for "+state["name"]+", file deleted")
            return
        with open(state["partpath"],"ab") as f:
            f.write(payload)
        state["received"]+=len(payload)
        percent=state["received"]*100//state["size"]
        if percent>=state["nextpercent"]:
            print("[file] received",str(percent)+"%","of",state["name"])
            state["nextpercent"]=percent-percent%10+10

    def finishreceive(self,peer):
        state=self.dropstate(peer)
        if state==None:
            print("[file] FILE_END without FILE_META from",peer.name)
            return
        partpath=state["partpath"]
        if state["received"]!=state["size"]:
            removefile(partpath)
            removefile(partpath+".info")
            self.senderror(peer,"size mismatch for "+state["name"]+": got "+str(state["received"])+" of "+str(state["size"])+" bytes, file deleted")
            return
        if filesha256(partpath)!=state["sha"]:
            removefile(partpath)
            removefile(partpath+".info")
            self.senderror(peer,"SHA-256 mismatch for "+state["name"]+", the file is corrupted and was deleted")
            return
        finalpath=makeuniquepath(self.savefolder,state["name"])
        os.rename(partpath,finalpath)
        removefile(partpath+".info")
        self.lock.acquire()
        self.inbox.append(finalpath)
        self.lock.release()
        print("[file] saved",finalpath,"(SHA-256 OK)")

    def dropstate(self,peer):
        self.lock.acquire()
        state=self.states.pop(peer.name,None)
        self.lock.release()
        return state

    def nextfile(self):
        self.lock.acquire()
        if len(self.inbox)==0:
            path=None
        else:
            path=self.inbox.pop(0)
        self.lock.release()
        return path


defaulttransfer=FileTransfer()


def sendfile(peer,file_path):
    return defaulttransfer.sendfile(peer,file_path)


def receivefile():
    return defaulttransfer.nextfile()
