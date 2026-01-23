import socket
import sys
import time

from pyreverb.reverb import ReverbManager, ReverbSide, Server
from pyreverb.reverb_kernel import server_event_registry

TICK_RATE = 60

class RoomManager:
    def __init__(self):
        self.players:dict[str, socket.socket] = {}

    def add_player(self, name:str, sock:socket.socket):
        self.players[name] = sock

    def remove_player(self, name):
        self.players.pop(name)



@server_event_registry.on_event("client_connection")
def on_client_connecting(clt: socket.socket, *args):
    ReverbManager.REVERB_CONNECTION.send_to_all("list_pseudo")

@server_event_registry.on_event("client_disconnection")
def on_client_disconnecting(clt: socket.socket, *args):
    ReverbManager.REVERB_CONNECTION.send_to_all("list_pseudo")

if __name__ == "__main__":
    print('room_starter launching')
    if len(sys.argv) > 1:
        if sys.argv[1] == "SERVER":
            ReverbManager.REVERB_SIDE = ReverbSide.SERVER
            serv = Server()
            ReverbManager.REVERB_CONNECTION = serv
            serv.start_server()
            while True:
                time.sleep(1 / TICK_RATE)
                ReverbManager.server_sync()
        else:
            print("You can only run this directly with the args of the server")
else:
    # TODO: Client side
    pass
