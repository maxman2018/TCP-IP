#!/usr/bin/env python3
#client.py 

import argparse
import socket

def main():
    parser = argparse.ArgumentParser(description = 'multitool_client')
    parser.add_argument('host',help='Sever hostname or IP')
    parser.add_argument('-p',type=int,default=1060,help='Port')
    args = parser.parse_args()
    
    address = (args.host, args.p)
    
    sock = socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    try:
        sock.connect(address)
        print(f'Connected to{address}')
        print('Type "help for commands,"quit to exit\n')
        while True:
            question = input('Q:')
            if question.lower() == 'quit':
                break
            elif question.lower() == 'help':
                print('Commands:')
                print('-Type your question (will auto add"?")')
                print('-quit :Exit the client')
                print('-help:Show this help')
                continue
            if not question.endswith('?'):
                question += '?'
            sock.sendall(question.encode("utf-8"))
            
            answer = sock.recv(4096)
            print(f'A:{answer.decode("utf-8")}\n')
    except ConnectionRefusedError:
            print(f'Error:Cannot connect to {address}')
    finally: sock.close()
    if __name__ == '__main__':main()
        
