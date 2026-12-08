
#client.py 

import argparse
import socket
import os
import sys
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
from common.my_utils import send_json,recv_json



def main():
    login_status = False
    parser = argparse.ArgumentParser(description = 'multitool_client')
    parser.add_argument('host',help='Sever hostname or IP')
    parser.add_argument('-p',type=int,default=1060,help='Port')
    args = parser.parse_args()
    
    address = (args.host, args.p)
    
    sock = socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    try:
        sock.connect(address)
        print(f'Connected to{address}')
        if(login_status==False):
            print('Type your account and your passwords!\n')
            print("If you forget your password please contact adminisrator for sing in!\n")        
            account = input("account:").strip()
            password = input("password:").strip()
            login_payloads ={
                "type" :1,
                "account":account,
                "password":password,
            }
            send_json(sock,login_payloads)
            res = recv_json(sock)
            print(res)
            if res and res.get("ok"):
                print(res.get("msg"))
                login_status = True
            
                
    except ConnectionRefusedError:
        print(f"Error:Cannot connect to{address}")
    finally:sock.close()
if __name__ == "__main__":
    main()
    
               
        