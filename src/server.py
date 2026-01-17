import random
import socket
import sys
import time

import pyreverb.reverb
from pygame import Vector2
from pyreverb.reverb import ReverbManager, ReverbSide
from pyreverb.reverb_kernel import server_event_registry, Server

from src.config import *
from src.entities.player import Player
from src.entities.ghost import Ghost
from src.game import TilesManager

TICK_RATE = 60
pyreverb.reverb.PATH_LOG = "./logs/"

is_server_running = True
is_the_game_start = False
host_client: socket.socket = None

client_ready_dict = {}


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
    global is_the_game_start

    if not is_the_game_start:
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


@server_event_registry.on_event("client_connection")
def on_client_connecting(clt: socket.socket, *args):
    global is_the_game_start

    if is_the_game_start:
        clt.close()
        print("A client tried to connect, but the game already started!")


@server_event_registry.on_event("client_disconnection")
def on_client_disconnecting(clt: socket.socket, *args):
    global is_the_game_start

    if not is_the_game_start:
        pseudo = rm.get_pseudo_by_socket(clt)
        rm.remove_player(pseudo)
        if clt == host_client:
            global is_server_running
            is_server_running = False
            print("Host player connected defined has the host disconnected! Closing the server!")

        ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", rm.list_players_pseudo())


@server_event_registry.on_event("change_pseudo")
def on_player_change_pseudo(clt: socket.socket, pseudo: str):
    global is_the_game_start
    if not is_the_game_start:
        if rm.is_pseudo_taken(pseudo):
            ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", f"This pseudo ({pseudo}) is already taken!")
        else:
            rm.change_pseudo(rm.get_pseudo_by_socket(clt), pseudo)
            ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", rm.list_players_pseudo())


@server_event_registry.on_event("start_game")
def on_start_game(clt: socket.socket):
    global client_ready_dict
    client_ready_dict = dict(zip(ReverbManager.REVERB_CONNECTION.clients.values(), [False] * len(ReverbManager.REVERB_CONNECTION.clients)))

    global is_the_game_start
    if not is_the_game_start:
        # Check if the client is the host
        if clt == host_client:
            print("Starting the game!")
            is_the_game_start = True
            ReverbManager.REVERB_CONNECTION.send_to_all("server_start_the_game")
        else:
            print("Only the host can start the game!")
            ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Only the host can start the game!")


@server_event_registry.on_event("game_ready")
def on_game_ready(clt: socket.socket):
    client_ready_dict[clt] = True
    print(f"Client {clt.getpeername()[0]} is ready!")


@server_event_registry.on_event("host_close_the_game")
def on_host_close_the_game(clt: socket.socket):
    if host_client == clt:
        ReverbManager.REVERB_CONNECTION.send_to_all("server_close_the_game")
        global is_server_running
        is_server_running = False
        print("Host player disconnected! Closing the server!")
    else:
        print("Only the host can close the game!")


def choose_random_pos(tile=".") -> tuple[int, int]:
    x, y = random.randint(0, len(TILEMAP[0]) - 1), random.randint(0, len(TILEMAP) - 1)
    while TILEMAP[y][x] != tile:
        x, y = random.randint(0, len(TILEMAP[0]) - 1), random.randint(0, len(TILEMAP) - 1)

    return x, y


def on_game_start():
    """
    Call one time at the start of the game.
    """
    print("Loading tiles...")
    TilesManager.load_tile_map()

    print("Waiting to everyone to be ready...")
    while not all(client_ready_dict.values()):
        time.sleep(1 / TICK_RATE)

    print("Spawning players...")
    # Spawn a player for each client
    for clt in ReverbManager.REVERB_CONNECTION.clients.keys():
        pos = Vector2(choose_random_pos()) * TILESIZE
        ReverbManager.add_new_reverb_object(
            Player(pos=list(pos), belonging_membership=clt[1])
        )

    print("Spawning the ghost...")
    if ReverbManager.REVERB_SIDE == ReverbSide.SERVER:

        # Spawn the ghost server side
        gx, gy = choose_random_pos(tile=".")
        ghost_pos = Vector2(gx, gy) * TILESIZE
        ReverbManager.add_new_reverb_object(
            Ghost(ghost_pos.x, ghost_pos.y)
        )

        print("Ghost created, server:", ReverbManager.IS_HOST) # DEBUG

    print("Game init!")


if __name__ == "__main__":
    try:
        if len(sys.argv) > 1:
            ReverbManager.ADMIN_KEY = sys.argv[1]

        ReverbManager.REVERB_SIDE = ReverbSide.SERVER
        serv = Server()
        ReverbManager.REVERB_CONNECTION = serv
        serv.start_server()

        _already_called_on_game_start = False

        while is_server_running:
            time.sleep(1 / TICK_RATE)

            if is_the_game_start:
                if not _already_called_on_game_start:
                    on_game_start()
                    _already_called_on_game_start = True

            ReverbManager.server_sync()
        serv.stop_server()
    except BaseException as e:
        print(f"An error occurred on the server: \n\n{e}")
        raise e
