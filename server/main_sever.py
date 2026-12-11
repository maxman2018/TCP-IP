#main-sever.py
import argparse
import socket
import asyncio
import threading
import sys
from pathlib import Path
SERVER_DIR = Path(__file__).resolve().parent
PROJECT_ROOT =SERVER_DIR.parent
for path in (str(PROJECT_ROOT),str(SERVER_DIR)):
    if path not in sys.path:
        sys.path.insert(0,path)
from common.my_utils import send_json,recv_json
from cogs.login_signup.authr import sign_in,sign_up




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
    
    
