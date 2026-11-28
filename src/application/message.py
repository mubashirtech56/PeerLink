CHAT=1
FILE_META=2
FILE_CHUNK=3
FILE_END=4
PING=5
PONG=6
ERROR=7
FILE_ACCEPT=8
CONNECT_REQUEST=9
CONNECT_ACCEPT=10
CONNECT_REJECT=11

TYPE_NAMES={
    CHAT:"CHAT",
    FILE_META:"FILE_META",
    FILE_CHUNK:"FILE_CHUNK",
    FILE_END:"FILE_END",
    PING:"PING",
    PONG:"PONG",
    ERROR:"ERROR",
    FILE_ACCEPT:"FILE_ACCEPT",
    CONNECT_REQUEST:"CONNECT_REQUEST",
    CONNECT_ACCEPT:"CONNECT_ACCEPT",
    CONNECT_REJECT:"CONNECT_REJECT",
}


class MessageError(Exception):
    pass


def createmessage(message_type,payload):
    if message_type not in TYPE_NAMES:
        raise MessageError("unknown message type: "+str(message_type))
    if payload==None:
        payload=b""
    if isinstance(payload,str):
        payload=payload.encode("utf-8")
    return message_type.to_bytes(1,"big")+payload


def parsemessage(data):
    if len(data)==0:
        raise MessageError("empty message, there is no type byte")
    msgType=data[0]
    if msgType not in TYPE_NAMES:
        raise MessageError("unknown message type: "+str(msgType))
    payload=data[1:]
    return msgType,payload


def gettypename(message_type):
    if message_type in TYPE_NAMES:
        return TYPE_NAMES[message_type]
    return "UNKNOWN("+str(message_type)+")"
