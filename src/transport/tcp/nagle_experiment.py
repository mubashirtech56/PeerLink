"""Nagle experiment: same TCP test with Nagle ON (default) and OFF (TCP_NODELAY=1)."""
import csv
import datetime
import os
import socket
import statistics
import sys
import threading
import time

from src.transport.tcp.framing import sendframe, recvframe, ConnectionClosedError

CSVPATH=os.path.join(os.path.dirname(__file__),"nagle_results.csv")


def echoserver(lsock,nodelay):
    conn,addr=lsock.accept()
    conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,nodelay)
    try:
        while True:
            sendframe(conn,recvframe(conn))
    except (ConnectionClosedError,OSError):
        pass
    conn.close()


def readall(sock,count):
    for i in range(count):
        recvframe(sock)


def runtest(nodelay,pattern,count,size):
    lsock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    lsock.bind(("127.0.0.1",0))
    lsock.listen(1)
    server=threading.Thread(target=echoserver,args=(lsock,nodelay))
    server.start()
    sock=socket.create_connection(lsock.getsockname())
    sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,nodelay)
    data=b"x"*size
    times=[]
    start=time.perf_counter()
    if pattern=="pingpong":
        for i in range(count):
            t0=time.perf_counter()
            sendframe(sock,data)
            recvframe(sock)
            times.append((time.perf_counter()-t0)*1000)
    else:
        reader=threading.Thread(target=readall,args=(sock,count))
        reader.start()
        for i in range(count):
            sendframe(sock,data)
        reader.join()
    total=(time.perf_counter()-start)*1000
    sock.close()
    server.join()
    lsock.close()
    return times,total


def main():
    count=int(sys.argv[1]) if len(sys.argv)>1 else 200
    size=int(sys.argv[2]) if len(sys.argv)>2 else 64
    pyver=sys.version.split()[0]
    date=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rows=[]
    print("mode        pattern   count  size  mean_ms  median_ms  p95_ms  total_ms  frames/s")
    for mode,nodelay in [("nagle_on",0),("nagle_off",1)]:
        for pattern in ["pingpong","burst"]:
            times,total=runtest(nodelay,pattern,count,size)
            mean=median=p95=""
            if times:
                mean="%.3f"%statistics.mean(times)
                median="%.3f"%statistics.median(times)
                p95="%.3f"%sorted(times)[int(0.95*(len(times)-1))]
            fps=count/(total/1000)
            print("%-11s %-9s %5d %5d %8s %10s %7s %9.1f %9.0f"%(mode,pattern,count,size,mean,median,p95,total,fps))
            rows.append([mode,pattern,count,size,mean,median,p95,"%.3f"%total,pyver,date])
    with open(CSVPATH,"w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["mode","pattern","count","size","mean_ms","median_ms","p95_ms","total_ms","python","date"])
        w.writerows(rows)
    print("saved",CSVPATH)
    print("Note: on localhost the difference can be small; the real Nagle effect shows with network delay (Ibrahim can run this under tc netem).")


if __name__=="__main__":
    main()
