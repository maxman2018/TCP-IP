#main-sever.py
import argparse
import socket
import threading
import json
import os
import sys
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
from common.my_utils import send_json,recv_json

bind = ('127.0.0.1',6000)


def main():
    testdata ={
        "type":1,
        "account":"admin",
        "password":"1234",
    }
    address = bind
    server_sock = socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind(address)
    server_sock.listen()
    while True:
        
        conn,addr = server_sock.accept()
        print("Connected by:",addr)
        getted_payload = recv_json(conn)
        print("Recived:",getted_payload)
        if not isinstance(getted_payload,dict) :
            print("error Format careful! someone tried to hack server!")
            reply ={"type":1,"ok":False,"msg":"login false ! wrong Fomat!"}
        elif getted_payload == testdata:
            print(f"success logn in wellcome {testdata['account']}")
            reply ={"type":1,"ok":True,"msg":f"wellcome{testdata['account']}!"}  
        else: 
            reply = {"type":1,"ok":False,"msg":"Wrong password or account!"}
            
        send_json(conn,reply)
        conn.close()    
    
        
        
    

if __name__ == '__main__':
    main()
    
    
