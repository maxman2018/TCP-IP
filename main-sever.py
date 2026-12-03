#main-sever.py


import my_utils


def main():
    print('wellcome to 4 in 1 multitool sever')
    address = my_utils.parse_command_line('Custom multitool Sever')
    listener = my_utils.create_srv_socket(address)
    my_utils.accept_connections_forever(listener)
    
if __name__ == '__main__':
    main()



