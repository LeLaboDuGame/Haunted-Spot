import socket
import sys
import time

from pyreverb.reverb import ReverbManager, ReverbSide
from pyreverb.reverb_kernel import server_event_registry, Server

TICK_RATE = 60


class RoomManager:
    def __init__(self):
        self.players_name = {}

    def add_player(self, name: str, sock: socket.socket):
        self.players_name[name] = sock

    def remove_player(self, name):
        self.players_name.pop(name)

    def get_name_by_socket(self, sock: socket.socket) -> str:
        for k, v in self.players_name:
            if sock == v:
                return k
        return None

    def change_name(self, orignal_name: str, new_name: str):
        sock = self.get_sock(orignal_name)
        self.remove_player(orignal_name)
        self.add_player(new_name, sock)

    def get_sock(self, name: str) -> socket.socket:
        return self.players_name[name]

    def list_players_name(self) -> list[str]:
        return list(self.players_name.values())

    def is_name_taken(self, name: str) -> bool:
        return name in list(self.players_name.keys())


rm = RoomManager()


@server_event_registry.on_event("joining_server")
def on_joining_server(clt: socket.socket):
    i = 0
    while True:
        pseudo = f"Player {i}"
        i += 1
        if not rm.is_name_taken(pseudo):
            break

    ReverbManager.REVERB_CONNECTION.send_to(clt, "give_default_pseudo", pseudo)
    ReverbManager.REVERB_CONNECTION.send_to_all("list_players_name", rm.list_players_name())


@server_event_registry.on_event("client_disconnection")
def on_client_disconnecting(clt: socket.socket, *args):
    name = rm.get_name_by_socket(clt)
    rm.remove_player(name)

    ReverbManager.REVERB_CONNECTION.send_to_all("list_players_name", rm.list_players_name())


@server_event_registry.on_event("change_name")
def on_player_change_name(clt: socket.socket, name: str):
    if rm.is_name_taken(name):
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", f"This name is already taken!")
    else:
        rm.change_name(rm.get_name_by_socket(clt), name)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ReverbManager.ADMIN_KEY = sys.argv[1]

    ReverbManager.REVERB_SIDE = ReverbSide.SERVER
    serv = Server()
    ReverbManager.REVERB_CONNECTION = serv
    serv.start_server()
    while True:
        time.sleep(1 / TICK_RATE)
        ReverbManager.server_sync()

