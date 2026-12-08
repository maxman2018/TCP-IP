import socket
import json
import threading


#傳送json
def send_json(sock,payload):
    data = (json.dumps(payload)+"\n").encode('utf-8')
    sock.sendall(data)
#接收json
def recv_json(sock):
    f = sock.makefile('r',encoding='utf-8')
    while(True):
        line = f.readline()
        if(not line):
            return None
        else:
             return json.loads(line)
            