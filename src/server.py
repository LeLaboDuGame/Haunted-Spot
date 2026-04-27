import socket
import sys
import threading
import time

import pyreverb.reverb
from colorama.ansi import Fore, Back, Style
from pyreverb.reverb import ReverbManager, ReverbSide
from pyreverb.reverb_kernel import server_event_registry, Server

from src.config import *
from src.entities.human import Human
from src.entities.vampire import Vampire
from src.entities.ghost import Ghost
from src.room import ROOM_MANAGER, load_room_manager

TICK_RATE = 60
pyreverb.reverb.PATH_LOG = "./logs/"


def print_server_game(msg):
    print(f"{Back.BLUE + Fore.RED}[{Fore.RESET}SERVER GAME{Fore.RED}]{Style.RESET_ALL} {msg}")


class ServerParam:
    """
    List of parameters of the server.
    """
    PORT = 25565
    # This is sorted by indices so indice 1 corresponding to the character_name[1]
    is_server_running = True
    is_the_game_start = False
    host_client: socket.socket = None
    clients_ready_list = []
    selected_vampire_pseudo: str | None = None
    player_character_indices: dict[str, int] = {}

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
        # Enforce lobby cap (5 players). Client stays in the Join screen with a temporary room_error.
        if len(lm.list_players_pseudo()) >= 5:
            ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Maximum number of players has been reached")
            ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
            return

        # First player in lobby becomes host reference for server-side permissions.
        if not ServerParam.host_client:
            ServerParam.host_client = clt
        # Build a unique default pseudo "Player N".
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

        # Send initial lobby state to everyone.
        ReverbManager.REVERB_CONNECTION.send_to(clt, "give_default_pseudo", pseudo)
        ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", lm.list_players_pseudo())
        ReverbManager.REVERB_CONNECTION.send_to_all("update_player_characters", ServerParam.player_character_indices.copy())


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
        ServerParam.player_character_indices.pop(pseudo, None)
        if ServerParam.selected_vampire_pseudo == pseudo:
            ServerParam.selected_vampire_pseudo = None
        if clt == ServerParam.host_client:
            ServerParam.is_server_running = False
            print_server_game("Client defined has the host is disconnected! Closing the server!")

        ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", lm.list_players_pseudo())
        ReverbManager.REVERB_CONNECTION.send_to_all("update_player_characters", ServerParam.player_character_indices.copy())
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
        # Clamp pseudo to Join/Host UI contract (max 10 chars), and reject blank names.
        pseudo = str(pseudo).strip()[:10]
        if pseudo == "":
            ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Pseudo cannot be empty")
            return
        if lm.is_pseudo_taken(pseudo):
            ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", f"This pseudo ({pseudo}) is already taken!")
        else:
            actual_pseudo = lm.get_pseudo_by_socket(clt)
            print_server_game(f"Change pseudo of {actual_pseudo} to {pseudo}!")
            lm.change_pseudo(actual_pseudo, pseudo)
            # Keep character selection mapped to the renamed pseudo.
            if actual_pseudo in ServerParam.player_character_indices:
                character_index = ServerParam.player_character_indices.pop(actual_pseudo)
                ServerParam.player_character_indices[pseudo] = character_index
            if ServerParam.selected_vampire_pseudo == actual_pseudo:
                ServerParam.selected_vampire_pseudo = pseudo
            ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", lm.list_players_pseudo())
            ReverbManager.REVERB_CONNECTION.send_to_all("update_player_characters", ServerParam.player_character_indices.copy())


@server_event_registry.on_event("set_character_selection")
def on_set_character_selection(clt: socket.socket, character_index: int):
    # Character choices are only editable before game start.
    if ServerParam.is_the_game_start:
        return

    pseudo = lm.get_pseudo_by_socket(clt)
    if pseudo is None:
        return

    # Reject duplicate character picks.
    for other_pseudo, other_character_index in ServerParam.player_character_indices.items():
        if other_pseudo != pseudo and other_character_index == int(character_index):
            return

    # Broadcast updated mapping so Join/Host pages can refresh live.
    ServerParam.player_character_indices[pseudo] = int(character_index)
    ReverbManager.REVERB_CONNECTION.send_to_all("update_player_characters", ServerParam.player_character_indices.copy())


@server_event_registry.on_event("clear_character_selection")
def on_clear_character_selection(clt: socket.socket):
    # Character choices are only editable before game start.
    if ServerParam.is_the_game_start:
        return

    pseudo = lm.get_pseudo_by_socket(clt)
    if pseudo is None:
        return

    # Broadcast updated mapping so Join/Host pages can refresh live.
    ServerParam.player_character_indices.pop(pseudo, None)
    ReverbManager.REVERB_CONNECTION.send_to_all("update_player_characters", ServerParam.player_character_indices.copy())


@server_event_registry.on_event("set_vampire_candidate")
def on_set_vampire_candidate(clt: socket.socket, pseudo: str):
    """
    Set the vampire manually (host only).
    """

    pseudo = pseudo.strip()

    host_pseudo = lm.get_pseudo_by_socket(ServerParam.host_client)
    sender_pseudo = lm.get_pseudo_by_socket(clt)

    # Only the host can select the vampire
    if sender_pseudo != host_pseudo or ServerParam.is_the_game_start:
        return

    # Validate pseudo
    if pseudo in lm.list_players_pseudo():
        ServerParam.selected_vampire_pseudo = pseudo
    else:
        ServerParam.selected_vampire_pseudo = None

    # Broadcast update to clients
    ReverbManager.REVERB_CONNECTION.send_to_all(
        "update_selected_vampire",
        ServerParam.selected_vampire_pseudo or ""
    )

@server_event_registry.on_event("start_game")
def on_start_game(clt: socket.socket):
    """
    When the host starts the game, send a message to all players to start the game.
    """

    # Find who selected vampire
    VAMPIRE_CHARACTER_INDEX = 4  # index of "vampire"

    vampires = [
        pseudo for pseudo, index in ServerParam.player_character_indices.items()
        if index == VAMPIRE_CHARACTER_INDEX
    ]

    if len(vampires) != 1:
        ReverbManager.REVERB_CONNECTION.send_to(
            clt,
            "room_error",
            "Exactly one player must select the vampire"
        )
        return

    ServerParam.selected_vampire_pseudo = vampires[0]
    print_server_game(f"Vampire selected: {ServerParam.selected_vampire_pseudo}")

    if not ServerParam.is_the_game_start:
        # Check if the client is the host
        if clt == ServerParam.host_client:
            # Host can start only when all connected players selected a character.
            connected_pseudos = lm.list_players_pseudo()
            all_selected = (
                len(connected_pseudos) > 0
                and all(pseudo in ServerParam.player_character_indices for pseudo in connected_pseudos)
            )
            if not all_selected:
                ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "All players must select a character")
                return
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
        print_server_game(f"Client {clt.getpeername()} is ready! Current players ready:"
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
    print_server_game("Waiting to everyone to be ready...")
    # Wait for all players to be ready
    while not lm.number_player_connected == ServerParam.number_client_ready and ServerParam.is_server_running:
        time.sleep(1 / TICK_RATE)

    if not ServerParam.is_server_running:  # Prevent the game from starting if the host disconnects
        print_server_game("The game was closed by the host during the player game ready waiting phase!")
        return

    load_room_manager(only_rect=True)  # Only load rect, as this is the server we don't care about images

    ######### Testing Objects #########

    from src.items import ROItem, HealItem
    test_item = ROItem(
        image_path="assets/textures/tiles/blue-wood.png",
        pos_x=320,
        pos_y=192,
        room_key=(0, 0),
        pickable=True,
        functionality=HealItem(heal_amount=1),
        belonging_membership=0,
    )
    ReverbManager.add_new_reverb_object(test_item)

    ######### End Testing #########


    # Spawn a player for each client
    print_server_game("Spawning players...")
    init_room = (0, 0)  # The initial room

    first_room = ROOM_MANAGER.rooms.get(init_room)  # Setting the first room as 0 0, to check later
    spawn_x = int(first_room.position.x) + int(
        TILE_SIZES * 3.0) * 2  # Giving random positions 100 after the top left corner is fine, we'll
    spawn_y = int(first_room.position.y) + int(TILE_SIZES * 3.0) * 2  # handle this later, I know how.

    # Instantiate the player objects
    for addr, sock in ReverbManager.REVERB_CONNECTION.clients.items():
        pseudo = lm.get_pseudo_by_socket(sock)
        print_server_game(f"Instantiating player {pseudo} at {spawn_x} {spawn_y}")

        is_vampire = (pseudo == ServerParam.selected_vampire_pseudo)
        print(f"DEBUG: pseudo={pseudo} | vampire={ServerParam.selected_vampire_pseudo}")

        if is_vampire:
            print_server_game(f"{pseudo} is the VAMPIRE 🧛")
            player_to_load = Vampire(
                pos=[spawn_x, spawn_y],
                current_room_key=init_room,
                player_character_indices=ServerParam.player_character_indices[pseudo],
                belonging_membership=addr[1]
            )
        else:
            print_server_game(f"{pseudo} is not VAMPIRE!")
            player_to_load = Human(
                pos=[spawn_x, spawn_y],
                current_room_key=init_room,
                player_character_indices=ServerParam.player_character_indices[pseudo],
                belonging_membership=addr[1]
            )

        ghost_to_load = Ghost(pos=[spawn_x+ 50, spawn_y], belonging_membership= 0)
        # belonging membership should be server_id
        ReverbManager.add_new_reverb_object(ghost_to_load)

        ReverbManager.add_new_reverb_object(player_to_load)
    print_server_game("Players spawned!")
    print_server_game("Game init!")


if __name__ == "__main__":
    try:
        if len(sys.argv) > 1:
            ReverbManager.ADMIN_KEY = sys.argv[1]

        ReverbManager.REVERB_SIDE = ReverbSide.SERVER
        serv = Server(port=ServerParam.PORT)
        ReverbManager.REVERB_CONNECTION = serv
        serv.start_server()

        _already_called_on_game_start = False

        while ServerParam.is_server_running:
            time.sleep(1 / TICK_RATE)
            if ServerParam.is_the_game_start:
                if not _already_called_on_game_start:
                    on_game_start()
                    _already_called_on_game_start = True

            for ghost in ReverbManager.get_all_ro_by_type(Ghost):
                ghost.server_tick()

            ReverbManager.server_sync()  # Sync the server with the clients
        serv.stop_server()
    except BaseException as e:
        print_server_game(f"An error occurred on the server: \n\n{e}")
        raise e
