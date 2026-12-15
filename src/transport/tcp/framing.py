"""Length-prefixed TCP message framing."""

HEADER_SIZE=4
MAX_FRAME_SIZE=16*1024*1024


class ConnectionClosedError(Exception):
    pass


class FrameTooLargeError(Exception):
    pass


def encodemessage(data):
    if len(data)>MAX_FRAME_SIZE:
        raise FrameTooLargeError("frame too large: "+str(len(data))+" bytes")
    header=len(data).to_bytes(HEADER_SIZE,"big")
    return header+data


def decodemessage(data):
    if len(data)<HEADER_SIZE:
        return None,data
    length=int.from_bytes(data[0:HEADER_SIZE],"big")
    if length>MAX_FRAME_SIZE:
        raise FrameTooLargeError("frame too large: "+str(length)+" bytes")
    end=HEADER_SIZE+length
    if len(data)<end:
        return None,data
    payload=data[HEADER_SIZE:end]
    rest=data[end:]
    return payload,rest


def recvexact(sock,n):
    # recv() can return fewer bytes than asked, so keep reading until we have n
    recvdata=b""
    while len(recvdata)<n:
        part=sock.recv(n-len(recvdata))
        if part==b"":
            raise ConnectionClosedError("peer closed connection after "+str(len(recvdata))+" of "+str(n)+" bytes")
        recvdata+=part
    return recvdata


def sendframe(sock,data):
    # one sendall() avoids the Nagle + delayed ACK stall
    frame=encodemessage(data)
    sock.sendall(frame)


def recvframe(sock):
    header=recvexact(sock,HEADER_SIZE)
    length=int.from_bytes(header,"big")
    if length>MAX_FRAME_SIZE:
        raise FrameTooLargeError("frame too large: "+str(length)+" bytes")
    if length==0:
        return b""
    return recvexact(sock,length)
