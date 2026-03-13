import random
import socket
import sys
import threading
import time
import os

import pygame
import pyreverb.reverb
from colorama.ansi import Fore, Back, Style
from pygame import Vector2
from pyreverb.reverb import ReverbManager, ReverbSide
from pyreverb.reverb_kernel import server_event_registry, Server

from src.config import *
from src.entities.player import Player
from src.entities.vampire import Vampire
from src.room import RoomManager, Room

TICK_RATE = 60
pyreverb.reverb.PATH_LOG = "./logs/"

room_manager = RoomManager()


def print_server_game(msg):
    print(f"{Back.BLUE + Fore.RED}[{Fore.RESET}SERVER GAME{Fore.RED}]{Style.RESET_ALL} {msg}")


class ServerParam:
    """
    List of parameters of the server.
    """
    PORT = 8080
    is_server_running = True
    is_the_game_start = False
    host_client: socket.socket = None
    clients_ready_list = []

    number_client_ready = 0


class LobbyManager:
    def __init__(self):
        """
        Manager of the lobby
        """

        self.players_pseudo = {}
        self.number_player_connected = 0

    def add_player(self, pseudo: str, sock: socket.socket):
        """
        Add a player to the lobby.
        :param pseudo: The pseudo of the player.
        :param sock: The socket of the player.
        :return: True if the player was added, False otherwise.
        """

        # Check if the socket is not already in the list of players or if the pseudo is already taken
        if sock in self.players_pseudo.values() or self.is_pseudo_taken(pseudo):
            return False
        self.players_pseudo[pseudo] = sock
        self.number_player_connected += 1
        return True

    def remove_player(self, pseudo):
        """
        Remove a player from the lobby.
        :param pseudo: The pseudo of the player to remove.
        :return: True if the player was removed, False otherwise.
        """

        if pseudo not in self.players_pseudo:
            return False

        self.players_pseudo.pop(pseudo)
        self.number_player_connected -= 1
        return True

    def get_pseudo_by_socket(self, sock: socket.socket) -> str:
        """
        Get the pseudo of a player by their socket.
        :param sock: The socket of the player.
        :return: The pseudo of the player, or None if the player is not found.
        """
        for k, v in self.players_pseudo.items():
            if sock == v:
                return k
        return None

    def change_pseudo(self, orignal_pseudo: str, new_pseudo: str):
        """
        Change the pseudo of a player.
        :param orignal_pseudo: The original pseudo of the player.
        :param new_pseudo: The new pseudo of the player.
        :return: True if the pseudo was changed, False otherwise.
        """
        sock = self.get_sock(orignal_pseudo)
        if sock is None:
            return False
        self.remove_player(orignal_pseudo)
        return self.add_player(new_pseudo, sock)

    def get_sock(self, pseudo: str) -> socket.socket:
        """
        Get the socket of a player by their pseudo.
        :return: The socket of the player, or None if the player is not found.
        """
        if pseudo not in self.players_pseudo:
            return None
        return self.players_pseudo[pseudo]

    def list_players_pseudo(self) -> list[str]:
        """
        List all the pseudos of the players in the lobby.
        :return: A list of pseudos.
        """
        return list(self.players_pseudo.keys())

    def is_pseudo_taken(self, pseudo: str) -> bool:
        """
        Return if a pseudo is already taken.
        :param pseudo: The pseudo to check.
        """
        return pseudo in list(self.players_pseudo.keys())


lm = LobbyManager()


@server_event_registry.on_event("joining_lobby")
def on_joining_lobby(clt: socket.socket):
    """
    Recv when a client is connected to the room
    """
    if not ServerParam.is_the_game_start:
        if not ServerParam.host_client:
            ServerParam.host_client = clt
        i = 1
        while True:
            pseudo = f"Player {i}"

            i += 1
            if not lm.is_pseudo_taken(pseudo):
                break

        if not lm.add_player(pseudo, clt):
            print_server_game(f"The pseudo {pseudo} is already taken!")
        else:
            print_server_game(f"Add a new player: {pseudo} to {clt.getpeername()}!")

        ReverbManager.REVERB_CONNECTION.send_to(clt, "give_default_pseudo", pseudo)
        ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", lm.list_players_pseudo())


@server_event_registry.on_event("client_connection")
def on_client_connecting(clt: socket.socket, *args):
    """
    Add the client to the list of players when he connects.
    """
    if ServerParam.is_the_game_start:
        clt.close()
        print_server_game("A client tried to connect, but the game already started!")


@server_event_registry.on_event("client_disconnection")
def on_client_disconnecting(clt: socket.socket, *args):
    """
    When a client disconnects, remove him from the list of players.
    """
    if not ServerParam.is_the_game_start:  # Only when the game is not started.
        pseudo = lm.get_pseudo_by_socket(clt)
        lm.remove_player(pseudo)
        if clt == ServerParam.host_client:
            ServerParam.is_server_running = False
            print_server_game("Client defined has the host is disconnected! Closing the server!")

        ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", lm.list_players_pseudo())
    elif ServerParam.is_server_running and ServerParam.is_the_game_start:
        if clt == ServerParam.host_client:
            ReverbManager.REVERB_CONNECTION.send_to_all("server_close_the_game")
            ServerParam.is_server_running = False
            print_server_game("Host player disconnected! Closing the server!")
        else:
            # Remove the player from the game
            for uid in ReverbManager.ros_to_uids(
                    ReverbManager.get_reverb_objects_by_belonging_membership(clt.getpeername()[1])):
                ReverbManager.remove_reverb_object(uid)



@server_event_registry.on_event("change_pseudo")
def on_player_change_pseudo(clt: socket.socket, pseudo: str):
    """
    When a player changes his pseudo, send a message to all players to update his pseudo.
    """
    if not ServerParam.is_the_game_start:
        if lm.is_pseudo_taken(pseudo):
            ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", f"This pseudo ({pseudo}) is already taken!")
        else:
            actual_pseudo = lm.get_pseudo_by_socket(clt)
            print_server_game(f"Change pseudo of {actual_pseudo} to {pseudo}!")
            lm.change_pseudo(actual_pseudo, pseudo)
            ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", lm.list_players_pseudo())


@server_event_registry.on_event("start_game")
def on_start_game(clt: socket.socket):
    """
    When the host starts the game, send a message to all players to start the game.
    """
    if not ServerParam.is_the_game_start:
        # Check if the client is the host
        if clt == ServerParam.host_client:
            ServerParam.client_not_ready_dict = ReverbManager.REVERB_CONNECTION.clients.copy()
            print_server_game("Starting the game!")
            ServerParam.is_the_game_start = True
            ReverbManager.REVERB_CONNECTION.send_to_all("server_start_the_game")
        else:
            print_server_game(f"Only the host can start the game! The client {clt.getpeername()} "
                              f"(Pseudo: {lm.get_pseudo_by_socket(clt)}) tried to start the game!")
            ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Only the host can start the game!")


@server_event_registry.on_event("game_ready")
def on_game_ready(clt: socket.socket):
    """
    When a player is ready, add him to the list of players ready.
    """
    if clt not in ServerParam.clients_ready_list and ServerParam.is_the_game_start:
        ServerParam.clients_ready_list.append(clt)
        ServerParam.number_client_ready += 1
        print_server_game(f"Client {clt.getpeername()} is ready! Current players connected:"
                          f" {ServerParam.number_client_ready}/{lm.number_player_connected}")


@server_event_registry.on_event("host_close_the_game")
def on_host_close_the_game(clt: socket.socket):
    """
    When the host disconnects, close the game.
    """
    if ServerParam.host_client == clt:
        ReverbManager.REVERB_CONNECTION.send_to_all("server_close_the_game")
        print_server_game("Host player disconnected! Closing the server!")

        def wait_for_everyone_to_close():
            while len(ReverbManager.REVERB_CONNECTION.clients) != 0:
                time.sleep(1 / TICK_RATE)
            ServerParam.is_server_running = False

        threading.Thread(target=wait_for_everyone_to_close, daemon=True).start()
    else:
        print_server_game(f"Only the host can close the game! the client {clt.getpeername()} "
                          f"(Pseudo: {lm.get_pseudo_by_socket(clt)}) tried to close the game!")



def on_game_start():
    """
    Call one time at the start of the game.
    """
    print_server_game("Loading rooms...")
    rooms_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../assets/rooms/")
    for file_name in os.listdir(rooms_dir):
        if file_name.endswith(".fdy"):
            name = file_name.replace(".fdy", "")
            rx, ry = map(int, name.split("_"))
            room_manager.add_room(RoomManager.load_room_from_fdy(rx, ry, file_name, scale=3.0))
    room_manager.build()

    print_server_game("Waiting to everyone to be ready...")
    # Wait for all players to be ready
    while not lm.number_player_connected == ServerParam.number_client_ready and ServerParam.is_server_running:
        time.sleep(1 / TICK_RATE)

    if not ServerParam.is_server_running:  # Prevent the game from starting if the host disconnects
        print_server_game("The game was closed by the host during the player game ready waiting phase!")
        return

    print_server_game("Spawning players...")
    # Spawn a player for each client
    first_room = room_manager.rooms.get((0, 0)) # Setting the first room as 0 0, to check later

    spawn_x = int(first_room.position.x) + int(TILESIZE * 3.0) * 2 # Giving random positions 100 after the top left corner is fine, we'll
    spawn_y = int(first_room.position.y) + int(TILESIZE * 3.0) * 2 # handle this later, I know how.

    for i, clt in enumerate(ReverbManager.REVERB_CONNECTION.clients.keys()):
        membership = clt[1]

        if i == 0:
            # FIRST CLIENT → PLAYER
            entity = Player(pos=[spawn_x, spawn_y], belonging_membership=membership)

        elif i == 1:
            print_server_game("Vampire Spawned")
            # SECOND CLIENT → VAMPIRE
            entity = Vampire(pos=[spawn_x, spawn_y], belonging_membership=membership)

            entity._room_manager = room_manager
            room_manager.set_player_room(entity.uid, 0, 0)
            entity.current_room.set([0, 0])

        else:
            # OPTIONAL: extra clients become players
            entity = Player(pos=[spawn_x, spawn_y], belonging_membership=membership)

        ReverbManager.add_new_reverb_object(entity)

        room_manager.set_player_room(entity.uid, 0, 0)

        if hasattr(entity, "current_room"):
            entity.current_room.set([0, 0])

        entity._room_manager = room_manager

    print_server_game("Game init!")

PORT = 62626
if __name__ == "__main__":
    try:
        if len(sys.argv) > 1:
            ReverbManager.ADMIN_KEY = sys.argv[1]

        ReverbManager.REVERB_SIDE = ReverbSide.SERVER
        serv = Server(port=PORT)
        ReverbManager.REVERB_CONNECTION = serv
        serv.start_server()

        _already_called_on_game_start = False

        while ServerParam.is_server_running:
            time.sleep(1 / TICK_RATE)

            if ServerParam.is_the_game_start:
                if not _already_called_on_game_start:
                    on_game_start()
                    _already_called_on_game_start = True
                else:
                    # Room transition check
                    for player in ReverbManager.get_all_ro_by_type(Player):
                        current_room_key = room_manager.player_rooms.get(player.uid)
                        if current_room_key is None:
                            continue
                        room = room_manager.rooms.get(current_room_key)
                        if room is None:
                            continue

                        for door in room.get_door_colliders():
                            if player.rect.colliderect(door.get_world_rect()):
                                neighbor_key = door.get_other_room(current_room_key)
                                if neighbor_key and neighbor_key in room_manager.rooms:
                                    neighbor_room = room_manager.rooms[neighbor_key]
                                    neighbor_rect = pygame.Rect(
                                        int(neighbor_room.position.x),
                                        int(neighbor_room.position.y),
                                        neighbor_room.scaled_surface.get_width(),
                                        neighbor_room.scaled_surface.get_height()
                                    )
                                    if neighbor_rect.collidepoint(player.rect.centerx, player.rect.centery):
                                        room_manager.set_player_room(player.uid, neighbor_key[0], neighbor_key[1])
                                        player.current_room.set(list(neighbor_key))
                                        break

            ReverbManager.server_sync()  # Sync the server with the clients
        serv.stop_server()
    except BaseException as e:
        print_server_game(f"An error occurred on the server: \n\n{e}")
        raise e
