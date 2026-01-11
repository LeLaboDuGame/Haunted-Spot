import os
import socket
import sys
import time

import pyreverb.reverb
from pyreverb.reverb import ReverbManager, ReverbSide
from pyreverb.reverb_kernel import server_event_registry, Server

TICK_RATE = 60
pyreverb.reverb.PATH_LOG = "./logs/"

is_server_running = True
is_the_game_start = False
host_client: socket.socket = None


class RoomManager:
    def __init__(self):
        self.players_pseudo = {}

    def add_player(self, pseudo: str, sock: socket.socket):
        self.players_pseudo[pseudo] = sock

    def remove_player(self, pseudo):
        self.players_pseudo.pop(pseudo)

    def get_pseudo_by_socket(self, sock: socket.socket) -> str:
        for k, v in self.players_pseudo.items():
            if sock == v:
                return k
        return None

    def change_pseudo(self, orignal_pseudo: str, new_pseudo: str):
        sock = self.get_sock(orignal_pseudo)
        self.remove_player(orignal_pseudo)
        self.add_player(new_pseudo, sock)

    def get_sock(self, pseudo: str) -> socket.socket:
        return self.players_pseudo[pseudo]

    def list_players_pseudo(self) -> list[str]:
        return list(self.players_pseudo.keys())

    def is_pseudo_taken(self, pseudo: str) -> bool:
        return pseudo in list(self.players_pseudo.keys())


rm = RoomManager()


@server_event_registry.on_event("joining_server")
def on_joining_server(clt: socket.socket):
    global host_client
    if not host_client:
        host_client = clt
    i = 1
    while True:
        pseudo = f"Player {i}"
        i += 1
        if not rm.is_pseudo_taken(pseudo):
            break
    rm.add_player(pseudo, clt)

    ReverbManager.REVERB_CONNECTION.send_to(clt, "give_default_pseudo", pseudo)
    ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", rm.list_players_pseudo())


@server_event_registry.on_event("client_disconnection")
def on_client_disconnecting(clt: socket.socket, *args):
    pseudo = rm.get_pseudo_by_socket(clt)
    rm.remove_player(pseudo)
    if clt == host_client:
        global is_server_running
        is_server_running = False
        print("First player connected defined has the host disconnected! Closing the server!")

    ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", rm.list_players_pseudo())


@server_event_registry.on_event("change_pseudo")
def on_player_change_pseudo(clt: socket.socket, pseudo: str):
    if rm.is_pseudo_taken(pseudo):
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", f"This pseudo ({pseudo}) is already taken!")
    else:
        rm.change_pseudo(rm.get_pseudo_by_socket(clt), pseudo)
        ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", rm.list_players_pseudo())

@server_event_registry.on_event("start_game")
def on_start_game(clt: socket.socket):
    # Check if the client is the host
    if clt == host_client:
        print("Starting the game!")
        global is_the_game_start
        is_the_game_start = True
        ReverbManager.REVERB_CONNECTION.send_to_all("server_start_the_game")
    else:
        print("Only the host can start the game!")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Only the host can start the game!")

if __name__ == "__main__":
    try:
        if len(sys.argv) > 1:
            ReverbManager.ADMIN_KEY = sys.argv[1]

        ReverbManager.REVERB_SIDE = ReverbSide.SERVER
        serv = Server()
        ReverbManager.REVERB_CONNECTION = serv
        serv.start_server()

        while is_server_running:
            time.sleep(1 / TICK_RATE)
            ReverbManager.server_sync()
        serv.stop_server()
    except:
        pass

